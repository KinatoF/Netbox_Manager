"""
Keeps ChangeRequest.status in sync with:

* new reviews being submitted, edited, or withdrawn
* review policy rules being added, changed, or removed
* reviewer group membership changes
* the associated branch receiving new changes from main (which renders
  existing reviews stale, per netbox_branching's `post_sync` signal)
* the associated branch actually being merged, per netbox_branching's
  `post_merge` signal - which locks the change request at Merged for good

Once a change request reaches Approved, the first three of the reevaluation triggers
above are treated as indirect/environmental: something changed elsewhere, not a decision
about *this* change request. They're only allowed to promote (Needs review -> Approved),
never to demote an already-Approved request - see
_reevaluate_without_demoting_approval(). Only a direct action can still revert approval:
a new review explicitly requesting changes, or the branch itself receiving new changes
(which makes the approving review stale).

Merged goes further still: once the branch is actually merged, nothing can move the
change request off that status at all - see ChangeRequest.evaluate().

Also notifies reviewers when a policy is assigned to a change request - see
notifications.notify_reviewers(), called from handle_policies_changed() below - and
notifies a change request's author whenever it reaches Approved, Rejected, or Merged
(status_events.notify_status_change(), called from ChangeRequest.evaluate() and from
handle_branch_merged() below) or receives a new review of any kind, including a plain
comment (status_events.notify_comment(), called from handle_review_changed() below).

Finally, handle_notification_read() below keeps a "please review" notification from
being silently resolved by NetBox's own generic behavior: clicking through to view the
object marks any Notification read, same as actually dismissing it - fine for most
notification kinds, wrong for this one, since viewing a change request isn't the same
as reviewing it.
"""
from django.contrib.auth import get_user_model
from django.core.exceptions import ObjectDoesNotExist
from django.db.models.signals import m2m_changed, post_delete, post_save
from django.dispatch import receiver

from extras.models import Notification
from netbox.plugins import get_plugin_config

from .choices import ChangeRequestStatusChoices
from .events import CHANGE_REQUEST_SUBMITTED
from .models import ChangeRequest, ChangeRequestReview, ReviewPolicy, ReviewPolicyRule

User = get_user_model()


def _reevaluate(change_request):
    return change_request.evaluate(save=True)


def _reevaluate_without_demoting_approval(change_request):
    """
    Like _reevaluate(), but for triggers that reflect a change elsewhere (a rule's
    requirements, a policy's enabled state, a reviewer's group membership) rather than a
    direct action on this change request or its branch. An already-Approved change
    request is left untouched if the change would otherwise demote it - approval, once
    reached, shouldn't evaporate because something unrelated moved. Promotion (Needs
    review -> Approved) still happens normally.
    """
    if change_request.status == ChangeRequestStatusChoices.STATUS_APPROVED:
        approved, _rejected, _results = change_request.compliance()
        if not approved:
            return False
    return _reevaluate(change_request)


@receiver(post_save, sender=ChangeRequestReview)
@receiver(post_delete, sender=ChangeRequestReview)
def handle_review_changed(instance, signal, **kwargs):
    try:
        change_request = instance.change_request
    except ObjectDoesNotExist:
        return

    # A newly-submitted review always notifies the author of the comment attached to
    # it (see status_events.notify_comment's own docstring for why this is distinct
    # from the approval/rejection status-transition notification below). Only on
    # creation (kwargs['created']), not on a hypothetical future edit - and never on
    # withdrawal (post_delete), which isn't something worth notifying about. Runs
    # before _reevaluate() below: both ultimately write the same (object, user)
    # Notification row (NetBox allows only one per recipient), so if this review also
    # flips the change request's status, the more specific Approved/Rejected/Merged
    # notification - not this one - should be what's left standing.
    if signal is post_save and kwargs.get('created'):
        from .status_events import notify_comment

        notify_comment(instance)

    changed = _reevaluate(change_request)

    # Only a newly-submitted review that tips the request into Approved has a natural
    # actor to attribute the merge to (the reviewer); a review's withdrawal (post_delete)
    # never results in Approved, so this only ever fires on the save path.
    if (
        signal is post_save
        and changed
        and change_request.status == ChangeRequestStatusChoices.STATUS_APPROVED
        and get_plugin_config('change_review', 'auto_merge')
    ):
        from .merge import enqueue_merge

        enqueue_merge(change_request.branch, instance.reviewer)


@receiver(post_save, sender=ReviewPolicyRule)
@receiver(post_delete, sender=ReviewPolicyRule)
def handle_rule_changed(instance, **kwargs):
    for change_request in ChangeRequest.objects.filter(policies=instance.policy).distinct():
        _reevaluate_without_demoting_approval(change_request)


@receiver(post_save, sender=ReviewPolicy)
def handle_policy_changed(instance, **kwargs):
    # Covers, in particular, a policy being enabled/disabled: change requests using it
    # must be reevaluated immediately, not just the next time something else touches them.
    for change_request in instance.change_requests.all():
        _reevaluate_without_demoting_approval(change_request)


@receiver(m2m_changed, sender=User.groups.through)
def handle_group_membership_changed(action, **kwargs):
    if action not in ('post_add', 'post_remove', 'post_clear'):
        return
    for change_request in ChangeRequest.objects.filter(
        policies__rules__isnull=False
    ).distinct():
        _reevaluate_without_demoting_approval(change_request)


@receiver(m2m_changed, sender=ChangeRequest.policies.through)
def handle_policies_changed(instance, action, **kwargs):
    if action not in ('post_add', 'post_remove', 'post_clear'):
        return
    _reevaluate(instance)

    # A policy being assigned (whether at creation or added later) is the point at
    # which its reviewers become eligible to review this change request, so that's
    # when they're notified - never on removal, which drops requirements, not adds one.
    if action == 'post_add':
        from .notifications import notify_reviewers
        notify_reviewers(instance)


def handle_branch_synced(sender, branch, **kwargs):
    """
    New changes merged into a branch from main render existing reviews stale, so the
    associated change request (if any) must be re-evaluated. Connected below to
    netbox_branching's `post_sync` signal.
    """
    try:
        change_request = branch.change_request
    except ObjectDoesNotExist:
        return
    _reevaluate(change_request)


def handle_branch_merged(sender, branch, **kwargs):
    """
    Locks the associated change request (if any) once its branch is actually merged:
    Merged is terminal (see ChangeRequest.evaluate()) - no further review, rule, or
    policy change can move it off that status, and no further review can be submitted
    against it (see ChangeRequestReviewSubmitView). Connected below to
    netbox_branching's `post_merge` signal.
    """
    try:
        change_request = branch.change_request
    except ObjectDoesNotExist:
        return
    if change_request.status != ChangeRequestStatusChoices.STATUS_MERGED:
        change_request.status = ChangeRequestStatusChoices.STATUS_MERGED
        change_request.save()

        from .status_events import notify_status_change

        notify_status_change(change_request, ChangeRequestStatusChoices.STATUS_MERGED, user=kwargs.get('user'))


@receiver(post_save, sender=Notification)
def handle_notification_read(instance, created, **kwargs):
    """
    Resets a "please review" notification back to unread the instant NetBox's own
    NotificationReadView marks it read - which happens the moment its recipient merely
    clicks through to view the change request, not when they've actually reviewed it.
    Left alone (and still a real, deliberate way to clear it) is the explicit "Dismiss"
    button: that deletes the Notification outright rather than saving it with `read`
    set, so it never reaches this handler at all.

    Uses a queryset .update() rather than instance.save(): that bypasses Django's
    signal dispatch entirely, so this can't re-trigger itself.
    """
    if created or instance.read is None or instance.event_type != CHANGE_REQUEST_SUBMITTED:
        return

    change_request = instance.object
    if isinstance(change_request, ChangeRequest) and change_request.is_pending_for(instance.user):
        Notification.objects.filter(pk=instance.pk).update(read=None)


try:
    from netbox_branching.signals import post_merge, post_sync
    post_sync.connect(handle_branch_synced, dispatch_uid='change_review_handle_branch_synced')
    post_merge.connect(handle_branch_merged, dispatch_uid='change_review_handle_branch_merged')
except ImportError:
    # netbox_branching is a required dependency of this plugin; if it isn't installed,
    # merge gating (see merge_gate.py) will already have failed loudly at app load time.
    pass
