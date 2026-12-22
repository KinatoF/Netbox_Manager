from django.conf import settings
from django.core.exceptions import ObjectDoesNotExist
from django.db import models
from django.urls import reverse
from django.utils.translation import gettext_lazy as _

from netbox.models import NetBoxModel, OrganizationalModel
from users.models import Group

from .choices import ChangeRequestStatusChoices, ReviewStatusChoices

__all__ = (
    'ChangeRequest',
    'ChangeRequestReview',
    'ReviewPolicy',
    'ReviewPolicyRule',
)


class ReviewPolicy(OrganizationalModel):
    """
    A named collection of rules governing who must approve a ChangeRequest, and how many
    approvals from each group are required, before the associated branch may be merged.
    """
    enabled = models.BooleanField(
        verbose_name=_('enabled'),
        default=True,
        help_text=_('Disabled policies are ignored when evaluating change requests.'),
    )

    class Meta:
        ordering = ('name',)
        verbose_name = _('review policy')
        verbose_name_plural = _('review policies')

    def get_absolute_url(self):
        return reverse('plugins:change_review:reviewpolicy', args=[self.pk])


class ReviewPolicyRule(NetBoxModel):
    """
    A single rule belonging to a ReviewPolicy: a group of eligible reviewers, and the
    minimum number of distinct approvals required from that group.
    """
    policy = models.ForeignKey(
        to=ReviewPolicy,
        on_delete=models.CASCADE,
        related_name='rules',
        verbose_name=_('policy'),
    )
    reviewer_group = models.ForeignKey(
        to=Group,
        on_delete=models.PROTECT,
        related_name='+',
        verbose_name=_('reviewer group'),
        help_text=_('Members of this group are eligible to satisfy this rule.'),
    )
    required_approvals = models.PositiveSmallIntegerField(
        verbose_name=_('required approvals'),
        default=1,
        help_text=_('Minimum number of distinct approvals required from the reviewer group.'),
    )

    clone_fields = ('policy', 'reviewer_group', 'required_approvals')

    class Meta:
        ordering = ('policy', 'reviewer_group')
        constraints = (
            models.UniqueConstraint(
                fields=('policy', 'reviewer_group'),
                name='%(app_label)s_%(class)s_unique_policy_group',
            ),
        )
        verbose_name = _('review policy rule')
        verbose_name_plural = _('review policy rules')

    def __str__(self):
        return f'{self.policy}: {self.reviewer_group} (≥{self.required_approvals})'

    def get_absolute_url(self):
        return reverse('plugins:change_review:reviewpolicyrule', args=[self.pk])


class ChangeRequest(NetBoxModel):
    """
    A request to merge a netbox-branching Branch, subject to review against one or more
    ReviewPolicy objects. Mirrors a pull-request-style approval workflow.
    """
    branch = models.OneToOneField(
        to='netbox_branching.Branch',
        on_delete=models.CASCADE,
        related_name='change_request',
        verbose_name=_('branch'),
    )
    title = models.CharField(
        verbose_name=_('title'),
        max_length=200,
    )
    description = models.TextField(
        verbose_name=_('description'),
        blank=True,
    )
    status = models.CharField(
        verbose_name=_('status'),
        max_length=30,
        choices=ChangeRequestStatusChoices,
        default=ChangeRequestStatusChoices.STATUS_NEEDS_REVIEW,
        editable=False,
    )
    policies = models.ManyToManyField(
        to=ReviewPolicy,
        related_name='change_requests',
        blank=True,
        verbose_name=_('policies'),
        help_text=_('The review policies which must be satisfied before this request is approved.'),
    )
    created_by = models.ForeignKey(
        to=settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name='+',
        blank=True,
        null=True,
        verbose_name=_('created by'),
    )

    clone_fields = ()

    class Meta:
        ordering = ('-created',)
        verbose_name = _('change request')
        verbose_name_plural = _('change requests')

    def __str__(self):
        return self.title or f'Change request for {self.branch}'

    def get_absolute_url(self):
        return reverse('plugins:change_review:changerequest', args=[self.pk])

    def get_status_color(self):
        return ChangeRequestStatusChoices.colors.get(self.status)

    def policy_names(self):
        """
        Comma-separated names of this change request's assigned policies. Backs the
        audit report table's Policies column.
        """
        return ', '.join(self.policies.order_by('name').values_list('name', flat=True))

    def reviews_summary(self):
        """
        A compact, one-line rendering of every review ever submitted against this
        change request (not just current ones - see current_reviews()), oldest first.
        Backs the audit report table's Reviews column: for a compliance export, the
        full history matters, including reviews later rendered stale by a branch sync.
        """
        reviews = self.reviews.select_related('reviewer').order_by('created')
        return '; '.join(
            f'{review.reviewer}: {review.get_status_display()}' for review in reviews
        )

    def merged_time(self):
        """
        When this change request's branch was actually merged, or None if it hasn't
        been (yet). Backs the audit report table's Merged column.
        """
        if self.status == ChangeRequestStatusChoices.STATUS_MERGED:
            return self.branch.merged_time
        return None

    def review_baseline(self):
        """
        The point in time after which a review is considered current. Reviews submitted
        before the branch's last sync are stale, since they were not made against the
        branch's latest changes.
        """
        return self.branch.last_sync or self.branch.created

    def current_reviews(self):
        """
        Return each reviewer's current standing - their most recent Approved or
        Changes-requested review, if any, falling back to a plain comment only if
        they've never actually voted - excluding any review rendered stale by a
        subsequent sync of the branch.

        A later comment never supersedes an earlier vote from the same reviewer here:
        every review carries a free-text comment regardless of its own status (see
        ChangeRequestReview.comment), so leaving a follow-up comment is a routine,
        expected thing to do after approving or requesting changes - it must not
        silently withdraw that vote from compliance()'s view, which a plain "most
        recent review wins" rule would do by conflating a comment with a decision.
        """
        baseline = self.review_baseline()
        queryset = self.reviews.select_related('reviewer').order_by('created')
        if baseline:
            queryset = queryset.filter(created__gte=baseline)

        current_by_reviewer = {}
        for review in queryset:
            existing = current_by_reviewer.get(review.reviewer_id)
            if (
                existing is not None
                and existing.status != ReviewStatusChoices.STATUS_COMMENTED
                and review.status == ReviewStatusChoices.STATUS_COMMENTED
            ):
                continue
            current_by_reviewer[review.reviewer_id] = review
        return list(current_by_reviewer.values())

    @classmethod
    def pending_for_reviewer(cls, user):
        """
        Return the open (non-Merged) change requests on which the given user is an
        eligible reviewer - a member of some rule's reviewer group on one of the
        request's own assigned, enabled policies - but hasn't yet submitted a current
        review (see current_reviews()). Backs the "My pending reviews" dashboard widget.
        """
        candidates = cls.objects.exclude(
            status=ChangeRequestStatusChoices.STATUS_MERGED,
        ).filter(
            policies__enabled=True,
            policies__rules__reviewer_group__in=user.groups.all(),
        ).distinct().select_related('branch')

        return [
            change_request for change_request in candidates
            if not any(review.reviewer_id == user.pk for review in change_request.current_reviews())
        ]

    def is_pending_for(self, user):
        """
        Same test as pending_for_reviewer(), applied to this one change request: is
        `user` an eligible reviewer who hasn't yet submitted a current review. Backs
        signals.handle_notification_read() - whether merely viewing a "please review"
        notification should count as having addressed it, or whether it should stay
        unread since nothing was actually done yet.
        """
        if self.status == ChangeRequestStatusChoices.STATUS_MERGED:
            return False
        if not self.policies.filter(enabled=True, rules__reviewer_group__in=user.groups.all()).exists():
            return False
        return not any(review.reviewer_id == user.pk for review in self.current_reviews())

    def compliance(self):
        """
        Evaluate this change request's current reviews against its assigned policies.

        Returns a 3-tuple: (is_approved, is_rejected, rule_results), where rule_results is
        a list of dicts describing each policy rule's current satisfaction state.
        """
        current_reviews = self.current_reviews()

        if any(review.status == ReviewStatusChoices.STATUS_REJECTED for review in current_reviews):
            return False, True, []

        approver_ids_by_status = {
            review.reviewer_id
            for review in current_reviews
            if review.status == ReviewStatusChoices.STATUS_APPROVED
        }

        rules = ReviewPolicyRule.objects.filter(
            policy__in=self.policies.filter(enabled=True)
        ).select_related('policy', 'reviewer_group')

        if not rules:
            # A change request bound to no (enabled) policy rules has nothing to satisfy,
            # and is therefore never automatically approved: it always awaits explicit review.
            return False, False, []

        rule_results = []
        all_satisfied = True
        for rule in rules:
            approvers = list(rule.reviewer_group.users.filter(pk__in=approver_ids_by_status))
            satisfied = len(approvers) >= rule.required_approvals
            all_satisfied = all_satisfied and satisfied
            rule_results.append({
                'rule': rule,
                'required': rule.required_approvals,
                'approved': len(approvers),
                'approvers': approvers,
                'satisfied': satisfied,
            })

        return all_satisfied, False, rule_results

    def evaluate(self, save=True):
        """
        Recompute this change request's status from its current reviews and assigned
        policies. Returns True if the status changed.

        A no-op once Merged: that status is set only by the branch actually being
        merged (see signals.handle_branch_merged) and is terminal - nothing about
        reviews, rules, or policies can move a change request off of it afterward.
        """
        if self.status == ChangeRequestStatusChoices.STATUS_MERGED:
            return False

        approved, rejected, _results = self.compliance()

        if rejected:
            new_status = ChangeRequestStatusChoices.STATUS_REJECTED
        elif approved:
            new_status = ChangeRequestStatusChoices.STATUS_APPROVED
        else:
            new_status = ChangeRequestStatusChoices.STATUS_NEEDS_REVIEW

        changed = new_status != self.status
        if changed:
            self.status = new_status
            if save:
                self.save()
                from .status_events import notify_status_change

                notify_status_change(self, new_status)

                # Only ever reached here with the request landing on Needs review
                # (changed implies new_status differs from whatever it was), i.e. it
                # just bounced back into the review queue - a stale or withdrawn
                # review on an Approved/Rejected request, never its initial creation
                # (which starts at Needs review already, so evaluate() has nothing to
                # change). Reviewers who already acted on it need telling again: the
                # same notify_reviewers() the initial policy assignment itself uses.
                if new_status == ChangeRequestStatusChoices.STATUS_NEEDS_REVIEW:
                    from .notifications import notify_reviewers

                    notify_reviewers(self)
        return changed

    @property
    def is_approved(self):
        return self.status == ChangeRequestStatusChoices.STATUS_APPROVED

    @property
    def is_merged(self):
        return self.status == ChangeRequestStatusChoices.STATUS_MERGED


class ChangeRequestReview(NetBoxModel):
    """
    A single reviewer's assessment of a ChangeRequest at a point in time.
    """
    change_request = models.ForeignKey(
        to=ChangeRequest,
        on_delete=models.CASCADE,
        related_name='reviews',
        verbose_name=_('change request'),
    )
    reviewer = models.ForeignKey(
        to=settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='+',
        verbose_name=_('reviewer'),
    )
    status = models.CharField(
        verbose_name=_('status'),
        max_length=30,
        choices=ReviewStatusChoices,
    )
    comment = models.TextField(
        verbose_name=_('comment'),
        blank=True,
    )

    clone_fields = ()

    class Meta:
        ordering = ('-created',)
        verbose_name = _('change request review')
        verbose_name_plural = _('change request reviews')

    def __str__(self):
        return f'{self.reviewer}: {self.get_status_display()}'

    def get_absolute_url(self):
        return self.change_request.get_absolute_url()

    def get_status_color(self):
        return ReviewStatusChoices.colors.get(self.status)

    @property
    def is_stale(self):
        try:
            baseline = self.change_request.review_baseline()
        except ObjectDoesNotExist:
            return False
        return bool(baseline) and self.created < baseline
