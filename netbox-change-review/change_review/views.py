from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db.models import Count
from django.shortcuts import get_object_or_404, redirect
from django.utils.translation import gettext_lazy as _
from django.utils.translation import ngettext
from django.views.generic import View
from netbox_branching.choices import BranchStatusChoices

from core.choices import JobStatusChoices
from netbox.object_actions import BulkExport
from netbox.plugins import get_plugin_config
from netbox.views import generic
from utilities.views import register_model_view

from . import filtersets, forms, tables
from .avatars import avatar_for
from .branch_changes import get_branch_changes
from .choices import ChangeRequestStatusChoices, ReviewStatusChoices
from .models import ChangeRequest, ChangeRequestReview, ReviewPolicy, ReviewPolicyRule


def _display_name(user):
    return user.get_full_name() or user.username

#
# Review policies
#


@register_model_view(ReviewPolicy, 'list', path='', detail=False)
class ReviewPolicyListView(generic.ObjectListView):
    queryset = ReviewPolicy.objects.annotate(rule_count=Count('rules', distinct=True))
    filterset = filtersets.ReviewPolicyFilterSet
    filterset_form = forms.ReviewPolicyFilterForm
    table = tables.ReviewPolicyTable


@register_model_view(ReviewPolicy)
class ReviewPolicyView(generic.ObjectView):
    queryset = ReviewPolicy.objects.all()
    template_name = 'change_review/reviewpolicy.html'

    def get_extra_context(self, request, instance):
        return {
            'rules': instance.rules.select_related('reviewer_group').all(),
        }


@register_model_view(ReviewPolicy, 'add', detail=False)
@register_model_view(ReviewPolicy, 'edit')
class ReviewPolicyEditView(generic.ObjectEditView):
    queryset = ReviewPolicy.objects.all()
    form = forms.ReviewPolicyForm


@register_model_view(ReviewPolicy, 'delete')
class ReviewPolicyDeleteView(generic.ObjectDeleteView):
    queryset = ReviewPolicy.objects.all()


@register_model_view(ReviewPolicy, 'bulk_edit', path='edit', detail=False)
class ReviewPolicyBulkEditView(generic.BulkEditView):
    queryset = ReviewPolicy.objects.all()
    filterset = filtersets.ReviewPolicyFilterSet
    table = tables.ReviewPolicyTable
    form = forms.ReviewPolicyForm


@register_model_view(ReviewPolicy, 'bulk_delete', path='delete', detail=False)
class ReviewPolicyBulkDeleteView(generic.BulkDeleteView):
    queryset = ReviewPolicy.objects.all()
    filterset = filtersets.ReviewPolicyFilterSet
    table = tables.ReviewPolicyTable


#
# Review policy rules
#


@register_model_view(ReviewPolicyRule, 'list', path='', detail=False)
class ReviewPolicyRuleListView(generic.ObjectListView):
    queryset = ReviewPolicyRule.objects.all()
    filterset = filtersets.ReviewPolicyRuleFilterSet
    filterset_form = forms.ReviewPolicyRuleFilterForm
    table = tables.ReviewPolicyRuleTable


@register_model_view(ReviewPolicyRule)
class ReviewPolicyRuleView(generic.ObjectView):
    queryset = ReviewPolicyRule.objects.all()


@register_model_view(ReviewPolicyRule, 'add', detail=False)
@register_model_view(ReviewPolicyRule, 'edit')
class ReviewPolicyRuleEditView(generic.ObjectEditView):
    queryset = ReviewPolicyRule.objects.all()
    form = forms.ReviewPolicyRuleForm


@register_model_view(ReviewPolicyRule, 'delete')
class ReviewPolicyRuleDeleteView(generic.ObjectDeleteView):
    queryset = ReviewPolicyRule.objects.all()


@register_model_view(ReviewPolicyRule, 'bulk_delete', path='delete', detail=False)
class ReviewPolicyRuleBulkDeleteView(generic.BulkDeleteView):
    queryset = ReviewPolicyRule.objects.all()
    filterset = filtersets.ReviewPolicyRuleFilterSet
    table = tables.ReviewPolicyRuleTable


#
# Change requests
#


@register_model_view(ChangeRequest, 'list', path='', detail=False)
class ChangeRequestListView(generic.ObjectListView):
    queryset = ChangeRequest.objects.all()
    filterset = filtersets.ChangeRequestFilterSet
    filterset_form = forms.ChangeRequestFilterForm
    table = tables.ChangeRequestTable
    template_name = 'change_review/changerequest_list.html'

    def get_extra_context(self, request):
        # Backs the quick status-filter buttons above the table (one click to
        # ?status=<value>, same FilterSet the Filters tab itself already uses - this
        # just surfaces its most common case) - counts come from one grouped query,
        # not a lookup per button. Built fully here, not in the template: Django
        # templates can't index a dict by a loop variable without a custom filter.
        counts = dict(ChangeRequest.objects.values_list('status').annotate(Count('status')))
        active_status = request.GET.get('status')

        return {
            'status_buttons': [
                {
                    'value': value,
                    'label': label,
                    'color': ChangeRequestStatusChoices.colors.get(value),
                    'count': counts.get(value, 0),
                    'active': value == active_status,
                }
                for value, label in ChangeRequestStatusChoices
            ],
            'total_count': sum(counts.values()),
        }


@register_model_view(ChangeRequest)
class ChangeRequestView(generic.ObjectView):
    queryset = ChangeRequest.objects.all()
    template_name = 'change_review/changerequest.html'

    def get_extra_context(self, request, instance):
        is_merged = instance.is_merged
        approved, rejected, rule_results = instance.compliance()
        current_reviews = instance.current_reviews()
        current_review_ids = {review.pk for review in current_reviews}

        for result in rule_results:
            result['progress_pct'] = (
                100 if result['required'] <= 0 else min(100, round(100 * result['approved'] / result['required']))
            )
            result['avatars'] = [
                {**avatar_for(user), 'name': _display_name(user)} for user in result['approvers']
            ]

        reviews = [
            {
                'review': review,
                'is_current': review.pk in current_review_ids,
                'avatar': avatar_for(review.reviewer),
            }
            for review in instance.reviews.select_related('reviewer').all()
        ]

        satisfied_count = sum(1 for result in rule_results if result['satisfied'])
        total_rules = len(rule_results)

        if is_merged:
            # The "on <date>" part is rendered in the template (isodatetime filter),
            # for proper timezone/locale handling rather than a raw Python format.
            hero_subtitle = None
            hero_color, hero_icon = 'primary', 'check-decagram'
        elif rejected:
            rejecting_review = next(
                (review for review in current_reviews if review.status == ReviewStatusChoices.STATUS_REJECTED), None,
            )
            hero_subtitle = (
                _('Changes requested by %(reviewer)s.') % {'reviewer': _display_name(rejecting_review.reviewer)}
                if rejecting_review else _('Changes requested.')
            )
            hero_color, hero_icon = 'danger', 'close-circle'
        elif total_rules == 0:
            hero_subtitle = _('No policy rules apply to this change request yet.')
            hero_color, hero_icon = ('success', 'check-circle') if approved else ('warning', 'clock-outline')
        else:
            hero_subtitle = ngettext(
                'Satisfies %(satisfied)s of %(total)s assigned policy rule.',
                'Satisfies %(satisfied)s of %(total)s assigned policy rules.',
                total_rules,
            ) % {'satisfied': satisfied_count, 'total': total_rules}
            hero_color, hero_icon = ('success', 'check-circle') if approved else ('warning', 'clock-outline')

        can_review_perm = request.user.has_perm('change_review.add_changerequestreview')
        is_author = instance.created_by_id == request.user.pk
        # Mirrors ChangeRequestDeleteView.has_permission()'s own author carve-out:
        # NetBox's standard "Delete" button (rendered via the generic action_buttons
        # tag) only checks change_review.delete_changerequest itself, with no notion
        # of that carve-out, so an author who lacks it would otherwise see no way to
        # delete their own change request at all. Shown as a separate button below
        # rather than relying on that one, so an admin who already has the permission
        # still sees NetBox's own standard button, not a duplicate.
        can_delete_perm = request.user.has_perm('change_review.delete_changerequest')
        show_author_delete = not is_merged and is_author and not can_delete_perm

        can_merge_perm = request.user.has_perm('netbox_branching.merge_branch')
        merge_blocked_reason = None
        if can_merge_perm and not is_merged and not approved:
            merge_blocked_reason = (
                _('This change request has changes requested and cannot be merged.') if rejected
                else _('This change request has not been approved yet.')
            )

        # Live progress: while the branch is actively merging, the hero card below
        # polls itself (hx-trigger) until the branch leaves that transitional status,
        # rather than requiring a manual page refresh to find out the merge finished.
        #
        # branch.status only flips to MERGING from *inside* the job's own run() -
        # netbox_branching's Branch.merge() - once a worker actually picks it up, but
        # Job.enqueue() creates the Job row (status=pending) synchronously in the same
        # request that redirects back here right after "Merge now" is clicked. Relying
        # on branch.status alone leaves a gap - however brief - where that very first
        # page load has nothing to poll on yet, and a user who doesn't reload again by
        # hand during the (often sub-second) window where branch.status actually reads
        # Merging never sees it update live at all. Checking for a pending/running
        # "Merge branch" Job closes that gap: it exists from the moment the request
        # that enqueues it returns, before any worker has touched it.
        last_job = instance.branch.jobs.order_by('created').last()
        merge_in_progress = (
            instance.branch.status == BranchStatusChoices.MERGING
            or (
                last_job is not None
                and last_job.name == 'Merge branch'
                and last_job.status in JobStatusChoices.ENQUEUED_STATE_CHOICES
            )
        )
        # Checks both STATUS_FAILED and STATUS_ERRORED, not just the former: a real
        # merge conflict - netbox_branching's MergeBranchJob.run() catching an
        # IntegrityError/ValidationError from Branch.merge() and re-raising it as-is
        # (see that job's own source) - is caught by JobRunner.handle()'s generic
        # `except Exception` fallback, which terminates the job as Errored.
        # JobRunner.handle() only ever terminates a job as Failed when the job's own
        # run() explicitly raises core.exceptions.JobFailed - something
        # MergeBranchJob.run() never does - so checking Failed alone silently missed
        # the one failure mode a merge conflict actually produces, and this banner
        # never appeared for a real-world merge failure.
        merge_failed = (
            not is_merged
            and last_job is not None
            and last_job.name == 'Merge branch'
            and last_job.status in (JobStatusChoices.STATUS_FAILED, JobStatusChoices.STATUS_ERRORED)
        )

        change_rows, changes_count = get_branch_changes(instance.branch, is_merged)
        remaining_changes_count = max(0, changes_count - len(change_rows))

        return {
            'reviews': reviews,
            'rule_results': rule_results,
            'is_approved': approved,
            'is_rejected': rejected,
            'is_merged': is_merged,
            'merge_in_progress': merge_in_progress,
            'merge_failed': merge_failed,
            'last_merge_job': last_job if merge_failed else None,
            'review_form': forms.ChangeRequestReviewForm(),
            'hero_subtitle': hero_subtitle,
            'hero_color': hero_color,
            'hero_icon': hero_icon,
            'can_merge_perm': can_merge_perm,
            'merge_blocked_reason': merge_blocked_reason,
            'can_review_perm': can_review_perm,
            'is_author': is_author,
            'show_author_delete': show_author_delete,
            'auto_merge_enabled': get_plugin_config('change_review', 'auto_merge'),
            'changes_count': changes_count,
            'change_rows': change_rows,
            'remaining_changes_count': remaining_changes_count,
        }


@register_model_view(ChangeRequest, name='audit', path='audit', detail=False)
class ChangeRequestAuditReportView(generic.ObjectListView):
    """
    A read-only compliance/audit report: every change request, its full review history
    (not just current reviews - see ChangeRequest.reviews_summary()), and when it was
    merged. Reuses ChangeRequestFilterSet, so an auditor can scope the report by status,
    branch, policy, or date range the same way the change requests list does.
    `?export` (NetBoxTable's own support, via the Export button below) produces a CSV
    of the same filtered rows - no separate export view needed.
    """
    queryset = ChangeRequest.objects.all()
    filterset = filtersets.ChangeRequestFilterSet
    filterset_form = forms.ChangeRequestFilterForm
    table = tables.ChangeRequestAuditTable
    template_name = 'change_review/changerequest_audit.html'
    actions = (BulkExport,)


@register_model_view(ChangeRequest, 'add', detail=False)
@register_model_view(ChangeRequest, 'edit')
class ChangeRequestEditView(generic.ObjectEditView):
    queryset = ChangeRequest.objects.all()
    form = forms.ChangeRequestForm

    def alter_object(self, obj, request, url_args, url_kwargs):
        if not obj.pk:
            obj.created_by = request.user
        return obj


@register_model_view(ChangeRequest, 'delete')
class ChangeRequestDeleteView(generic.ObjectDeleteView):
    queryset = ChangeRequest.objects.all()

    def has_permission(self):
        if super().has_permission():
            return True

        # A change request's own author may delete it even without the
        # change_review.delete_changerequest permission generally - mirrors the
        # author carve-out for comments in ChangeRequestReviewSubmitView below. Once
        # merged, though, it's a compliance record (see ChangeRequestAuditReportView)
        # rather than a request still theirs to withdraw, so this doesn't extend to
        # that case - same as "Merged is terminal" for reviews.
        user = self.request.user
        if not user.is_authenticated:
            return False
        change_request = self.get_object(**self.kwargs)
        return change_request.created_by_id == user.pk and not change_request.is_merged


@register_model_view(ChangeRequest, 'bulk_delete', path='delete', detail=False)
class ChangeRequestBulkDeleteView(generic.BulkDeleteView):
    queryset = ChangeRequest.objects.all()
    filterset = filtersets.ChangeRequestFilterSet
    table = tables.ChangeRequestTable


@register_model_view(ChangeRequest, name='review', path='review')
class ChangeRequestReviewSubmitView(LoginRequiredMixin, View):
    """
    Handles submission of a single review against a change request. Not a generic
    NetBoxModelForm view: a review always belongs to the requesting user and the change
    request identified in the URL, so a minimal dedicated view keeps that invariant.
    """
    queryset = ChangeRequest.objects.all()

    def post(self, request, pk):
        change_request = get_object_or_404(self.queryset, pk=pk)
        has_review_perm = request.user.has_perm('change_review.add_changerequestreview')
        is_author = change_request.created_by_id == request.user.pk

        # A change request's own author can always at least comment on it, even
        # without the add_changerequestreview permission generally (e.g. they aren't
        # in any policy's reviewer group) - approving or requesting changes is still
        # restricted to that permission, since those are reviewer decisions, not
        # something authorship alone should grant.
        if not has_review_perm and not is_author:
            messages.error(request, _('You do not have permission to review change requests.'))
            return redirect(change_request.get_absolute_url())

        form = forms.ChangeRequestReviewForm(request.POST)
        if form.is_valid():
            status = form.cleaned_data['status']

            if not has_review_perm and is_author and status != ReviewStatusChoices.STATUS_COMMENTED:
                messages.error(request, _('You do not have permission to review change requests.'))
                return redirect(change_request.get_absolute_url())

            # Merged is terminal (see ChangeRequest.evaluate()): an approval or
            # rejection submitted against it can no longer mean anything, since the
            # branch is already merged and can't be un-merged by a review. A comment
            # is still fine - it never affects status - so only those two are blocked.
            if change_request.is_merged and status != ReviewStatusChoices.STATUS_COMMENTED:
                messages.error(
                    request,
                    _('This change request has already been merged; only comments can be added.'),
                )
                return redirect(change_request.get_absolute_url())

            review = form.save(commit=False)
            review.change_request = change_request
            review.reviewer = request.user
            review.save()
            messages.success(request, _('Your review has been recorded.'))
        else:
            messages.error(request, _('Unable to save review: %(errors)s') % {'errors': form.errors.as_text()})

        return redirect(change_request.get_absolute_url())


@register_model_view(ChangeRequest, name='merge', path='merge')
class ChangeRequestMergeView(LoginRequiredMixin, View):
    """
    Handles the "Merge now" action on an approved change request's page: a manual
    shortcut to enqueue the branch's merge (equivalent to clicking "Merge" on the branch's
    own page), without requiring the reviewer to go find the branch first. See merge.py
    for the actual enqueue logic, which this shares with the optional auto_merge setting.
    """
    queryset = ChangeRequest.objects.all()

    def post(self, request, pk):
        from .merge import enqueue_merge

        change_request = get_object_or_404(self.queryset, pk=pk)

        if not request.user.has_perm('netbox_branching.merge_branch'):
            messages.error(request, _('You do not have permission to merge branches.'))
            return redirect(change_request.get_absolute_url())

        if not change_request.is_approved:
            messages.error(request, _('This change request has not been approved yet.'))
            return redirect(change_request.get_absolute_url())

        if enqueue_merge(change_request.branch, request.user):
            messages.success(
                request,
                _('Merging of branch {branch} in progress').format(branch=change_request.branch),
            )
        else:
            messages.error(request, _('This branch cannot be merged right now.'))

        return redirect(change_request.get_absolute_url())


#
# Change request reviews
#


@register_model_view(ChangeRequestReview, 'list', path='', detail=False)
class ChangeRequestReviewListView(generic.ObjectListView):
    queryset = ChangeRequestReview.objects.all()
    filterset = filtersets.ChangeRequestReviewFilterSet
    table = tables.ChangeRequestReviewTable


@register_model_view(ChangeRequestReview, 'delete')
class ChangeRequestReviewDeleteView(generic.ObjectDeleteView):
    queryset = ChangeRequestReview.objects.all()
