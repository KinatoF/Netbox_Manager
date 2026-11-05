"""
Registers this plugin's own event types (netbox.events.EventType).

CHANGE_REQUEST_SUBMITTED is purely a label used by notifications.notify_reviewers() -
not any dispatch logic (that's notify_reviewers() itself, called directly rather than
through an EventRule - see that module's docstring for why).

CHANGE_REQUEST_APPROVED/REJECTED/MERGED/COMMENTED are real NetBox EventRule event
types: besides labelling the Notification status_events.notify_status_change() and
notify_comment() send to the change request's author, they're dispatched through
NetBox's own EventRule pipeline (see that module), so an admin can wire a webhook,
script, or notification group to any of these from the ordinary Event Rules admin UI -
no plugin-specific configuration needed.

Uses eager gettext, like core's own EventType registrations (core/apps.py) - EventType's
own __str__ returns self.text unwrapped, and Django's template engine requires __str__ to
return a plain str. A lazy gettext_lazy proxy fails that contract the moment any template
renders a Notification whose event_type is one of these (`{{ notification.event }}` in
htmx/notifications.html and account/notifications.html): TypeError: __str__ returned
non-string (type __proxy__). That 500s the request silently from the UI's perspective -
the notification exists and the unread-count bell still lights up (a cheap .exists() check
that never touches EventType.__str__), but the notification list itself never renders.
"""
from django.utils.translation import gettext as _  # not gettext_lazy - see EventType.__str__ below

from netbox.events import EVENT_TYPE_KIND_DANGER, EVENT_TYPE_KIND_SUCCESS, EventType

CHANGE_REQUEST_SUBMITTED = 'change_review.change_request_submitted'
CHANGE_REQUEST_APPROVED = 'change_review.change_request_approved'
CHANGE_REQUEST_REJECTED = 'change_review.change_request_rejected'
CHANGE_REQUEST_MERGED = 'change_review.change_request_merged'
CHANGE_REQUEST_COMMENTED = 'change_review.change_request_commented'

__all__ = (
    'CHANGE_REQUEST_APPROVED',
    'CHANGE_REQUEST_COMMENTED',
    'CHANGE_REQUEST_MERGED',
    'CHANGE_REQUEST_REJECTED',
    'CHANGE_REQUEST_SUBMITTED',
)


def register_events():
    EventType(CHANGE_REQUEST_SUBMITTED, _('Change request submitted for review')).register()
    EventType(CHANGE_REQUEST_APPROVED, _('Change request approved'), kind=EVENT_TYPE_KIND_SUCCESS).register()
    EventType(CHANGE_REQUEST_REJECTED, _('Change request rejected'), kind=EVENT_TYPE_KIND_DANGER).register()
    EventType(CHANGE_REQUEST_MERGED, _('Change request merged'), kind=EVENT_TYPE_KIND_SUCCESS).register()
    EventType(CHANGE_REQUEST_COMMENTED, _('Change request commented on')).register()
