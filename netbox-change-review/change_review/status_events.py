"""
Notifies a change request's author (and NetBox's own EventRule pipeline) whenever it
transitions to Approved, Rejected, or Merged.

Unlike notifications.notify_reviewers() - whose recipients (a specific policy's
reviewer groups) are only knowable by asking this plugin's own models, and so can't be
expressed as an admin-configured NotificationGroup - the right audience for "this
request's outcome changed" is just its own author, a plain Notification recipient. So
this also feeds NetBox's generic EventRule pipeline (extras.events.process_event_rules),
the same mechanism core object create/update/delete events and job lifecycle events use:
an admin can attach a webhook, script, or notification group to
CHANGE_REQUEST_APPROVED/REJECTED/MERGED from the ordinary Event Rules admin UI, no
plugin-specific configuration needed. Skipped entirely when no EventRule is registered
for the relevant event type, so this costs nothing on installs that don't use it.
"""
from core.models import ObjectType
from extras.events import EventContext, process_event_rules
from extras.models import EventRule, Notification

from .choices import ChangeRequestStatusChoices
from .events import CHANGE_REQUEST_APPROVED, CHANGE_REQUEST_MERGED, CHANGE_REQUEST_REJECTED

__all__ = (
    'notify_status_change',
)

_EVENT_TYPE_BY_STATUS = {
    ChangeRequestStatusChoices.STATUS_APPROVED: CHANGE_REQUEST_APPROVED,
    ChangeRequestStatusChoices.STATUS_REJECTED: CHANGE_REQUEST_REJECTED,
    ChangeRequestStatusChoices.STATUS_MERGED: CHANGE_REQUEST_MERGED,
}


def notify_status_change(change_request, status, user=None):
    event_type = _EVENT_TYPE_BY_STATUS.get(status)
    if event_type is None:
        return

    object_type = ObjectType.objects.get_for_model(change_request)

    if change_request.created_by_id:
        Notification.objects.update_or_create(
            object_type=object_type,
            object_id=change_request.pk,
            user_id=change_request.created_by_id,
            defaults={'event_type': event_type},
        )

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
        user=user,
    )
    process_event_rules(event_rules, object_type, event)
