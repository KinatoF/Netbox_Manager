"""
Verifies that a change request's author is notified (extras.models.Notification) when it
transitions to Approved, Rejected, or Merged, and that NetBox's own EventRule pipeline is
fed the same three transitions - see status_events.notify_status_change(), called from
ChangeRequest.evaluate() and from signals.handle_branch_merged(). Also verifies the same
for a plain comment - see status_events.notify_comment(), called from
signals.handle_review_changed().
"""
from django.contrib.auth import get_user_model
from django.contrib.contenttypes.models import ContentType
from django.test import TestCase
from django.utils import timezone
from netbox_branching.choices import BranchStatusChoices
from netbox_branching.models import Branch
from netbox_branching.signals import post_merge

from extras.choices import EventRuleActionChoices
from extras.models import EventRule, Notification, NotificationGroup
from users.models import Group

from ..choices import ChangeRequestStatusChoices, ReviewStatusChoices
from ..events import (
    CHANGE_REQUEST_APPROVED,
    CHANGE_REQUEST_COMMENTED,
    CHANGE_REQUEST_MERGED,
    CHANGE_REQUEST_REJECTED,
)
from ..models import ChangeRequest, ChangeRequestReview, ReviewPolicy, ReviewPolicyRule

User = get_user_model()


class NotifyStatusChangeTestCase(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.reviewers = Group.objects.create(name='Status-event reviewers')
        cls.alice = User.objects.create_user(username='alice-statusevent')
        cls.alice.groups.add(cls.reviewers)
        cls.author = User.objects.create_user(username='author-statusevent')

        cls.policy = ReviewPolicy.objects.create(name='Status-event policy', slug='status-event-policy', enabled=True)
        cls.rule = ReviewPolicyRule.objects.create(
            policy=cls.policy, reviewer_group=cls.reviewers, required_approvals=1,
        )

    def _notifications_for(self, change_request, user):
        ct = ContentType.objects.get_for_model(ChangeRequest)
        return Notification.objects.filter(object_type=ct, object_id=change_request.pk, user=user)

    def _make_change_request(self, branch_name):
        branch = Branch.objects.create(name=branch_name)
        change_request = ChangeRequest.objects.create(branch=branch, title=branch_name, created_by=self.author)
        change_request.policies.set([self.policy])
        return change_request

    def test_approval_notifies_the_author(self):
        change_request = self._make_change_request('status-event-approve')

        ChangeRequestReview.objects.create(
            change_request=change_request, reviewer=self.alice, status=ReviewStatusChoices.STATUS_APPROVED,
        )

        change_request.refresh_from_db()
        self.assertEqual(change_request.status, ChangeRequestStatusChoices.STATUS_APPROVED)
        notification = self._notifications_for(change_request, self.author).get()
        self.assertEqual(notification.event_type, CHANGE_REQUEST_APPROVED)

    def test_rejection_notifies_the_author(self):
        change_request = self._make_change_request('status-event-reject')

        ChangeRequestReview.objects.create(
            change_request=change_request, reviewer=self.alice, status=ReviewStatusChoices.STATUS_REJECTED,
        )

        change_request.refresh_from_db()
        self.assertEqual(change_request.status, ChangeRequestStatusChoices.STATUS_REJECTED)
        notification = self._notifications_for(change_request, self.author).get()
        self.assertEqual(notification.event_type, CHANGE_REQUEST_REJECTED)

    def test_merge_notifies_the_author(self):
        change_request = self._make_change_request('status-event-merge')
        ChangeRequestReview.objects.create(
            change_request=change_request, reviewer=self.alice, status=ReviewStatusChoices.STATUS_APPROVED,
        )

        branch = change_request.branch
        branch.merged_time = timezone.now()
        branch.status = BranchStatusChoices.MERGED
        branch.save(update_merge_sync_fields=True)
        post_merge.send(sender=Branch, branch=branch, user=self.alice)

        change_request.refresh_from_db()
        self.assertEqual(change_request.status, ChangeRequestStatusChoices.STATUS_MERGED)
        notification = self._notifications_for(change_request, self.author).get()
        self.assertEqual(notification.event_type, CHANGE_REQUEST_MERGED)

    def test_transition_to_needs_review_does_not_notify(self):
        # Creating the change request and assigning an unsatisfied policy only ever
        # reaches Needs review - no event type is mapped to it, so no notification.
        change_request = self._make_change_request('status-event-needsreview')

        self.assertFalse(self._notifications_for(change_request, self.author).exists())

    def test_no_author_does_not_raise(self):
        branch = Branch.objects.create(name='status-event-no-author')
        change_request = ChangeRequest.objects.create(branch=branch, title='status-event-no-author')
        change_request.policies.set([self.policy])

        # Does not raise despite created_by being unset.
        ChangeRequestReview.objects.create(
            change_request=change_request, reviewer=self.alice, status=ReviewStatusChoices.STATUS_APPROVED,
        )
        change_request.refresh_from_db()
        self.assertEqual(change_request.status, ChangeRequestStatusChoices.STATUS_APPROVED)

    def test_event_rule_fires_on_approval(self):
        notification_group = NotificationGroup.objects.create(name='Status-event notification group')
        notification_group.users.add(self.alice)

        event_rule = EventRule.objects.create(
            name='Notify on change request approval',
            event_types=[CHANGE_REQUEST_APPROVED],
            action_type=EventRuleActionChoices.NOTIFICATION,
            action_object=notification_group,
        )
        event_rule.object_types.set([ContentType.objects.get_for_model(ChangeRequest)])

        change_request = self._make_change_request('status-event-rule')
        ChangeRequestReview.objects.create(
            change_request=change_request, reviewer=self.alice, status=ReviewStatusChoices.STATUS_APPROVED,
        )

        # alice is both the approving reviewer and (via the EventRule above) a
        # recipient of the approval notification - distinct from the author's.
        self.assertTrue(self._notifications_for(change_request, self.alice).exists())

    def test_approval_resurfaces_a_notification_already_read_from_an_earlier_comment(self):
        # NetBox allows only one Notification per (object, recipient) - the author's
        # row for this change request is reused across every event it ever raises for
        # them. If the author already read an earlier comment notification, a later
        # approval must not silently update that same row while leaving it marked
        # read - they'd never see the bell light up for the approval at all.
        change_request = self._make_change_request('status-event-resurface')
        bob = User.objects.create_user(username='bob-statusevent')
        ChangeRequestReview.objects.create(
            change_request=change_request, reviewer=bob, status=ReviewStatusChoices.STATUS_COMMENTED,
            comment='Taking a look, will review properly soon',
        )
        self._notifications_for(change_request, self.author).update(read=timezone.now())

        ChangeRequestReview.objects.create(
            change_request=change_request, reviewer=self.alice, status=ReviewStatusChoices.STATUS_APPROVED,
        )

        notification = self._notifications_for(change_request, self.author).get()
        self.assertEqual(notification.event_type, CHANGE_REQUEST_APPROVED)
        self.assertIsNone(notification.read)

    def test_no_matching_event_rule_is_a_no_op(self):
        event_rule = EventRule.objects.create(
            name='Notify on change request rejection only',
            event_types=[CHANGE_REQUEST_REJECTED],
            action_type=EventRuleActionChoices.NOTIFICATION,
            action_object=NotificationGroup.objects.create(name='Status-event unrelated group'),
        )
        event_rule.object_types.set([ContentType.objects.get_for_model(ChangeRequest)])

        # Approving (rather than rejecting) must not raise just because an EventRule
        # exists for a different event type on this object type.
        change_request = self._make_change_request('status-event-no-match')
        ChangeRequestReview.objects.create(
            change_request=change_request, reviewer=self.alice, status=ReviewStatusChoices.STATUS_APPROVED,
        )
        change_request.refresh_from_db()
        self.assertEqual(change_request.status, ChangeRequestStatusChoices.STATUS_APPROVED)


class NotifyCommentTestCase(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.reviewers = Group.objects.create(name='Comment-event reviewers')
        cls.alice = User.objects.create_user(username='alice-commentevent')
        cls.alice.groups.add(cls.reviewers)
        cls.author = User.objects.create_user(username='author-commentevent')

        cls.policy = ReviewPolicy.objects.create(name='Comment-event policy', slug='comment-event-policy', enabled=True)
        ReviewPolicyRule.objects.create(policy=cls.policy, reviewer_group=cls.reviewers, required_approvals=1)

    def _notifications_for(self, change_request, user):
        ct = ContentType.objects.get_for_model(ChangeRequest)
        return Notification.objects.filter(object_type=ct, object_id=change_request.pk, user=user)

    def _make_change_request(self, branch_name):
        branch = Branch.objects.create(name=branch_name)
        change_request = ChangeRequest.objects.create(branch=branch, title=branch_name, created_by=self.author)
        change_request.policies.set([self.policy])
        return change_request

    def test_comment_notifies_the_author(self):
        change_request = self._make_change_request('comment-event-basic')

        ChangeRequestReview.objects.create(
            change_request=change_request, reviewer=self.alice, status=ReviewStatusChoices.STATUS_COMMENTED,
            comment='Looks mostly fine, one question',
        )

        notification = self._notifications_for(change_request, self.author).get()
        self.assertEqual(notification.event_type, CHANGE_REQUEST_COMMENTED)

    def test_comment_notification_names_the_commenter(self):
        change_request = self._make_change_request('comment-event-reviewer-name')

        ChangeRequestReview.objects.create(
            change_request=change_request, reviewer=self.alice, status=ReviewStatusChoices.STATUS_COMMENTED,
        )

        notification = self._notifications_for(change_request, self.author).get()
        self.assertIn('alice-commentevent', notification.object_repr)
        self.assertIn('comment-event-reviewer-name', notification.object_repr)

    def test_author_commenting_on_their_own_request_does_not_notify(self):
        change_request = self._make_change_request('comment-event-self')

        ChangeRequestReview.objects.create(
            change_request=change_request, reviewer=self.author, status=ReviewStatusChoices.STATUS_COMMENTED,
        )

        self.assertFalse(self._notifications_for(change_request, self.author).exists())

    def test_no_author_does_not_raise(self):
        branch = Branch.objects.create(name='comment-event-no-author')
        change_request = ChangeRequest.objects.create(branch=branch, title='comment-event-no-author')
        change_request.policies.set([self.policy])

        ChangeRequestReview.objects.create(
            change_request=change_request, reviewer=self.alice, status=ReviewStatusChoices.STATUS_COMMENTED,
        )

    def test_approval_notification_is_not_overwritten_by_its_own_comment(self):
        # A review is both a status decision and (per the model) a comment - the more
        # specific Approved notification must be what's left standing, not Commented.
        change_request = self._make_change_request('comment-event-approval-wins')

        ChangeRequestReview.objects.create(
            change_request=change_request, reviewer=self.alice, status=ReviewStatusChoices.STATUS_APPROVED,
            comment='Approving, looks good',
        )

        notification = self._notifications_for(change_request, self.author).get()
        self.assertEqual(notification.event_type, CHANGE_REQUEST_APPROVED)

    def test_editing_an_existing_review_does_not_renotify(self):
        change_request = self._make_change_request('comment-event-no-reedit')
        review = ChangeRequestReview.objects.create(
            change_request=change_request, reviewer=self.alice, status=ReviewStatusChoices.STATUS_COMMENTED,
        )
        self._notifications_for(change_request, self.author).delete()

        review.comment = 'edited'
        review.save()

        self.assertFalse(self._notifications_for(change_request, self.author).exists())

    def test_event_rule_fires_on_comment(self):
        notification_group = NotificationGroup.objects.create(name='Comment-event notification group')
        notification_group.users.add(self.alice)

        event_rule = EventRule.objects.create(
            name='Notify on change request comment',
            event_types=[CHANGE_REQUEST_COMMENTED],
            action_type=EventRuleActionChoices.NOTIFICATION,
            action_object=notification_group,
        )
        event_rule.object_types.set([ContentType.objects.get_for_model(ChangeRequest)])

        change_request = self._make_change_request('comment-event-rule')
        other_reviewer = User.objects.create_user(username='bob-commentevent')
        ChangeRequestReview.objects.create(
            change_request=change_request, reviewer=other_reviewer, status=ReviewStatusChoices.STATUS_COMMENTED,
        )

        # alice isn't the commenter nor the author - she's only notified via the
        # EventRule above, distinct from the author's own direct notification.
        self.assertTrue(self._notifications_for(change_request, self.alice).exists())
