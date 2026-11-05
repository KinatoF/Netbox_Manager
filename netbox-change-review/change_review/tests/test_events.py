"""
Regression test for a real bug: events.py originally built each EventType's `text` with
gettext_lazy, but EventType.__str__ (netbox.events.EventType) returns self.text
unwrapped, and Django's template engine requires __str__ to return a plain str. A lazy
proxy fails that contract the moment any template renders a Notification carrying one of
these event types (`{{ notification.event }}` in htmx/notifications.html and
account/notifications.html): TypeError: __str__ returned non-string (type __proxy__).
That 500s the request from the UI's perspective without visibly failing elsewhere - the
unread-count bell still lights up (a cheap .exists() check that never touches
EventType.__str__), but the notification list itself silently never renders, which is
exactly how this surfaced in practice.
"""
from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse
from netbox_branching.models import Branch

from netbox.events import get_event_type
from users.models import Group

from ..choices import ReviewStatusChoices
from ..events import (
    CHANGE_REQUEST_APPROVED,
    CHANGE_REQUEST_MERGED,
    CHANGE_REQUEST_REJECTED,
    CHANGE_REQUEST_SUBMITTED,
)
from ..models import ChangeRequest, ChangeRequestReview, ReviewPolicy, ReviewPolicyRule

User = get_user_model()


class EventTypeTextIsAPlainStringTestCase(TestCase):
    """
    Would have caught the bug directly: str() on a registered EventType must return an
    actual str, not a lazy translation proxy, since EventType.__str__ doesn't coerce it.
    """

    def test_registered_event_types_stringify_to_plain_str(self):
        for name in (
            CHANGE_REQUEST_SUBMITTED, CHANGE_REQUEST_APPROVED, CHANGE_REQUEST_REJECTED, CHANGE_REQUEST_MERGED,
        ):
            event_type = get_event_type(name)
            self.assertIsNotNone(event_type, f'{name} is not registered')
            self.assertIs(type(str(event_type)), str, f'{name}.text is not a plain str')


class NotificationBellRendersWithoutErrorTestCase(TestCase):
    """
    End-to-end guard against the same bug resurfacing: actually render the notifications
    panel (the real view and template) for a user with a pending notification of each
    kind, rather than only checking the EventType in isolation.
    """

    @classmethod
    def setUpTestData(cls):
        cls.reviewers = Group.objects.create(name='Event-text reviewers')
        cls.alice = User.objects.create_user(username='alice-eventtext')
        cls.alice.groups.add(cls.reviewers)
        cls.author = User.objects.create_user(username='author-eventtext')

        cls.policy = ReviewPolicy.objects.create(name='Event-text policy', slug='event-text-policy', enabled=True)
        ReviewPolicyRule.objects.create(policy=cls.policy, reviewer_group=cls.reviewers, required_approvals=1)

    def _render_notifications_panel_for(self, user):
        client = Client()
        client.force_login(user)
        return client.get(reverse('extras:notifications'))

    def test_submitted_notification_renders(self):
        branch = Branch.objects.create(name='event-text-submitted-branch')
        change_request = ChangeRequest.objects.create(branch=branch, title='Event text submitted change')
        change_request.policies.set([self.policy])

        response = self._render_notifications_panel_for(self.alice)

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Event text submitted change')

    def test_approved_notification_renders(self):
        branch = Branch.objects.create(name='event-text-approved-branch')
        change_request = ChangeRequest.objects.create(
            branch=branch, title='Event text approved change', created_by=self.author,
        )
        change_request.policies.set([self.policy])
        ChangeRequestReview.objects.create(
            change_request=change_request, reviewer=self.alice, status=ReviewStatusChoices.STATUS_APPROVED,
        )

        response = self._render_notifications_panel_for(self.author)

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Event text approved change')
