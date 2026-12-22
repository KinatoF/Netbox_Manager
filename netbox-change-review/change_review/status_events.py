"""
Notifies a change request's author (and NetBox's own EventRule pipeline) whenever it
transitions to Approved, Rejected, or Merged, or receives a new comment.

Unlike notifications.notify_reviewers() - whose recipients (a specific policy's
reviewer groups) are only knowable by asking this plugin's own models, and so can't be
expressed as an admin-configured NotificationGroup - the right audience for "something
happened to this request" is just its own author, a plain Notification recipient. So
this also feeds NetBox's generic EventRule pipeline (extras.events.process_event_rules),
the same mechanism core object create/update/delete events and job lifecycle events use:
an admin can attach a webhook, script, or notification group to
CHANGE_REQUEST_APPROVED/REJECTED/MERGED/COMMENTED from the ordinary Event Rules admin
UI, no plugin-specific configuration needed. Skipped entirely when no EventRule is
registered for the relevant event type, so this costs nothing on installs that don't
use it.

_notify_author() resets `read` back to unread on every call, the same reason
notifications.notify_reviewers() does: NetBox allows only one Notification per
(object, recipient), so update_or_create() reuses the same row across every event this
change request ever raises for its author - a comment, then later an approval, a
rejection, or a merge. Without resetting `read`, an author who already dismissed an
earlier notification for this exact change request (e.g. a comment) would never see
the bell light up again for a materially different, later event (e.g. the approval
that followed it) - the row would just sit there silently updated but still marked
read.
"""
from core.models import ObjectType
from extras.events import EventContext, process_event_rules
from extras.models import EventRule, Notification

from .choices import ChangeRequestStatusChoices
from .events import (
    CHANGE_REQUEST_APPROVED,
    CHANGE_REQUEST_COMMENTED,
    CHANGE_REQUEST_MERGED,
    CHANGE_REQUEST_REJECTED,
)

__all__ = (
    'notify_comment',
    'notify_status_change',
)

_EVENT_TYPE_BY_STATUS = {
    ChangeRequestStatusChoices.STATUS_APPROVED: CHANGE_REQUEST_APPROVED,
    ChangeRequestStatusChoices.STATUS_REJECTED: CHANGE_REQUEST_REJECTED,
    ChangeRequestStatusChoices.STATUS_MERGED: CHANGE_REQUEST_MERGED,
}


def _notify_author(change_request, event_type, actor=None, object_repr=None):
    object_type = ObjectType.objects.get_for_model(change_request)

    if change_request.created_by_id:
        notification, _created = Notification.objects.update_or_create(
            object_type=object_type,
            object_id=change_request.pk,
            user_id=change_request.created_by_id,
            defaults={'event_type': event_type, 'read': None},
        )
        if object_repr:
            # Notification.save() always overwrites object_repr with str(self.object)
            # when self.object resolves - passing it through `defaults` above would be
            # silently clobbered the instant update_or_create() calls save(). A raw
            # queryset update, bypassing save() entirely, is the only way it sticks.
            Notification.objects.filter(pk=notification.pk).update(object_repr=object_repr[:200])

    event_rules = EventRule.objects.filter(
        event_types__contains=[event_type],
        enabled=True,
        object_types=object_type,
    )
    if not event_rules:
        return

    event = EventContext(
        event_type=event_type,
        object_type=object_type,
        object=change_request,
        user=actor,
    )
    process_event_rules(event_rules, object_type, event)


def notify_status_change(change_request, status, user=None):
    event_type = _EVENT_TYPE_BY_STATUS.get(status)
    if event_type is None:
        return
    _notify_author(change_request, event_type, actor=user)


def notify_comment(review):
    """
    Notifies a change request's author when someone else leaves a review - approving,
    rejecting, or commented-only alike, since every review kind carries a free-text
    comment field (see ChangeRequestReview.comment) that's worth surfacing on its own,
    distinct from any status-transition notification notify_status_change() already
    sends for an approval/rejection. Skipped when the reviewer is the request's own
    author - commenting on your own change request doesn't need to notify yourself.
    """
    change_request = review.change_request
    if not change_request.created_by_id or change_request.created_by_id == review.reviewer_id:
        return
    reviewer_name = review.reviewer.get_full_name() or review.reviewer.username
    _notify_author(
        change_request, CHANGE_REQUEST_COMMENTED, actor=review.reviewer,
        object_repr=f'{reviewer_name} commented on {change_request}',
    )
