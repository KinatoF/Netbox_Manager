"""
Notifies reviewers that a change request awaits them: the moment a policy with rules is
assigned to it (see signals.handle_policies_changed), and again whenever it bounces back
into the review queue after being Approved or Rejected - a stale or withdrawn review
(see ChangeRequest.evaluate()).

This creates Notification objects directly rather than going through NetBox's generic
NotificationGroup/EventRule system: that system's recipient groups are fixed and
admin-configured per model type, whereas here the right recipients - members of a
reviewer group on one of the change request's own assigned, enabled policies - are
specific to each change request and only knowable by asking this plugin's own models.
Notification.objects.update_or_create() is idempotent per (object, user), matching the
pattern NotificationGroup.notify() itself uses, so calling this again later (e.g. a
second policy added afterward, or the request returning to the queue) only ever reuses
the same row per reviewer, never duplicates - but always resets `read` back to unread,
since update_or_create's `defaults` only touch the fields named here: without it, a
reviewer who already dismissed the original notification would never see this one
resurface, even though it represents a fresh need for their attention.
"""
from django.contrib.auth import get_user_model
from django.contrib.contenttypes.models import ContentType

from extras.models import Notification

from .events import CHANGE_REQUEST_SUBMITTED

User = get_user_model()

__all__ = (
    'notify_reviewers',
)


def notify_reviewers(change_request):
    from .models import ReviewPolicyRule

    group_ids = ReviewPolicyRule.objects.filter(
        policy__in=change_request.policies.filter(enabled=True)
    ).values_list('reviewer_group_id', flat=True)

    reviewers = User.objects.filter(groups__in=group_ids).distinct()
    if change_request.created_by_id:
        reviewers = reviewers.exclude(pk=change_request.created_by_id)
    if not reviewers:
        return

    object_type = ContentType.objects.get_for_model(change_request)
    for user in reviewers:
        Notification.objects.update_or_create(
            object_type=object_type,
            object_id=change_request.pk,
            user=user,
            defaults={'event_type': CHANGE_REQUEST_SUBMITTED, 'read': None},
        )
