"""
Registers this plugin's own event type (netbox.events.EventType), used to label the
Notification objects notifications.notify_reviewers() creates. Purely a label: it drives
the icon/color and text shown in a reviewer's notifications bell/list, not any dispatch
logic (that's notify_reviewers() itself, called directly rather than through an
EventRule - see that module's docstring for why).
"""
from django.utils.translation import gettext_lazy as _

from netbox.events import EventType

CHANGE_REQUEST_SUBMITTED = 'change_review.change_request_submitted'

__all__ = (
    'CHANGE_REQUEST_SUBMITTED',
)


def register_events():
    EventType(CHANGE_REQUEST_SUBMITTED, _('Change request submitted for review')).register()
