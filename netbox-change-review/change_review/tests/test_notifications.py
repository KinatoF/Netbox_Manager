"""
Verifies that reviewers are notified (extras.models.Notification) when a policy is
assigned to a change request - see notifications.notify_reviewers(), triggered from
signals.handle_policies_changed() - and again whenever the request bounces back into
the review queue after being Approved or Rejected - see ChangeRequest.evaluate().
"""
from django.contrib.auth import get_user_model
from django.contrib.contenttypes.models import ContentType
from django.test import TestCase
from django.utils import timezone
from netbox_branching.models import Branch
from netbox_branching.signals import post_sync

from extras.models import Notification
from users.models import Group

from ..choices import ChangeRequestStatusChoices, ReviewStatusChoices
from ..events import CHANGE_REQUEST_SUBMITTED
from ..models import ChangeRequest, ChangeRequestReview, ReviewPolicy, ReviewPolicyRule

User = get_user_model()


class NotifyReviewersTestCase(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.sec_team = Group.objects.create(name='Notify security team')
        cls.platform_leads = Group.objects.create(name='Notify platform leads')

        cls.alice = User.objects.create_user(username='alice-notify')
        cls.bob = User.objects.create_user(username='bob-notify')
        cls.author = User.objects.create_user(username='author-notify')
        cls.alice.groups.add(cls.sec_team)
        cls.bob.groups.add(cls.platform_leads)
        # The author happens to also sit on a reviewer group; they shouldn't get a
        # "please review" notification on their own submission.
        cls.author.groups.add(cls.sec_team)

        cls.policy = ReviewPolicy.objects.create(name='Notify policy', slug='notify-policy', enabled=True)
        ReviewPolicyRule.objects.create(policy=cls.policy, reviewer_group=cls.sec_team, required_approvals=1)
        ReviewPolicyRule.objects.create(policy=cls.policy, reviewer_group=cls.platform_leads, required_approvals=1)

        cls.disabled_policy = ReviewPolicy.objects.create(
            name='Notify disabled policy', slug='notify-disabled-policy', enabled=False,
        )
        cls.carol = User.objects.create_user(username='carol-notify')
        disabled_group = Group.objects.create(name='Notify disabled group')
        cls.carol.groups.add(disabled_group)
        ReviewPolicyRule.objects.create(policy=cls.disabled_policy, reviewer_group=disabled_group, required_approvals=1)

        cls.branch = Branch.objects.create(name='notify-branch')

    def _notifications_for(self, change_request):
        ct = ContentType.objects.get_for_model(ChangeRequest)
        return Notification.objects.filter(object_type=ct, object_id=change_request.pk)

    def test_assigning_a_policy_notifies_its_reviewer_groups(self):
        change_request = ChangeRequest.objects.create(
            branch=self.branch, title='Notify change', created_by=self.author,
        )
        change_request.policies.set([self.policy])

        notified_users = set(self._notifications_for(change_request).values_list('user', flat=True))
        self.assertEqual(notified_users, {self.alice.pk, self.bob.pk})

    def test_notification_event_type_is_set(self):
        change_request = ChangeRequest.objects.create(branch=self.branch, title='Notify change event type')
        change_request.policies.set([self.policy])

        notification = self._notifications_for(change_request).get(user=self.alice)
        self.assertEqual(notification.event_type, CHANGE_REQUEST_SUBMITTED)

    def test_author_is_not_notified_about_their_own_submission(self):
        change_request = ChangeRequest.objects.create(
            branch=self.branch, title='Notify change author exclusion', created_by=self.author,
        )
        change_request.policies.set([self.policy])

        notified_users = set(self._notifications_for(change_request).values_list('user', flat=True))
        self.assertNotIn(self.author.pk, notified_users)

    def test_disabled_policy_does_not_notify_its_reviewers(self):
        change_request = ChangeRequest.objects.create(branch=self.branch, title='Notify disabled policy change')
        change_request.policies.set([self.disabled_policy])

        self.assertFalse(self._notifications_for(change_request).exists())

    def test_removing_a_policy_does_not_create_notifications(self):
        change_request = ChangeRequest.objects.create(branch=self.branch, title='Notify removal change')
        change_request.policies.set([self.policy])
        self._notifications_for(change_request).delete()

        change_request.policies.remove(self.policy)

        self.assertFalse(self._notifications_for(change_request).exists())

    def test_calling_twice_does_not_duplicate_notifications(self):
        change_request = ChangeRequest.objects.create(branch=self.branch, title='Notify idempotent change')
        change_request.policies.set([self.policy])

        from ..notifications import notify_reviewers
        notify_reviewers(change_request)

        self.assertEqual(self._notifications_for(change_request).filter(user=self.alice).count(), 1)

    def test_bouncing_back_to_needs_review_renotifies_reviewers(self):
        # Both rules (one per group) require a single approval, so both alice and bob
        # must approve before this is satisfied.
        change_request = ChangeRequest.objects.create(branch=self.branch, title='Notify bounce-back change')
        change_request.policies.set([self.policy])

        self._notifications_for(change_request).update(read=timezone.now())

        alice_review = ChangeRequestReview.objects.create(
            change_request=change_request, reviewer=self.alice, status=ReviewStatusChoices.STATUS_APPROVED,
        )
        ChangeRequestReview.objects.create(
            change_request=change_request, reviewer=self.bob, status=ReviewStatusChoices.STATUS_APPROVED,
        )
        change_request.refresh_from_db()
        self.assertEqual(change_request.status, ChangeRequestStatusChoices.STATUS_APPROVED)

        # A resync renders both approvals stale, bouncing the request back to Needs
        # review - both reviewers should be notified again, not left marked read from
        # their earlier (now-stale) approval.
        self.branch.last_sync = timezone.now()
        self.branch.save(update_merge_sync_fields=True)
        post_sync.send(sender=Branch, branch=self.branch, user=self.alice)

        change_request.refresh_from_db()
        self.assertEqual(change_request.status, ChangeRequestStatusChoices.STATUS_NEEDS_REVIEW)

        notifications = self._notifications_for(change_request)
        self.assertIsNone(notifications.get(user=self.alice).read)
        self.assertIsNone(notifications.get(user=self.bob).read)
        # Still exactly one notification row per reviewer - resurfaced, not duplicated.
        self.assertEqual(notifications.filter(user=self.alice).count(), 1)
        self.assertEqual(notifications.filter(user=self.bob).count(), 1)
        alice_review.refresh_from_db()
        self.assertTrue(alice_review.is_stale)

    def test_withdrawing_a_rejection_renotifies_reviewers(self):
        change_request = ChangeRequest.objects.create(branch=self.branch, title='Notify withdrawal change')
        change_request.policies.set([self.policy])

        self._notifications_for(change_request).update(read=timezone.now())

        rejection = ChangeRequestReview.objects.create(
            change_request=change_request, reviewer=self.bob, status=ReviewStatusChoices.STATUS_REJECTED,
        )
        change_request.refresh_from_db()
        self.assertEqual(change_request.status, ChangeRequestStatusChoices.STATUS_REJECTED)

        rejection.delete()

        change_request.refresh_from_db()
        self.assertEqual(change_request.status, ChangeRequestStatusChoices.STATUS_NEEDS_REVIEW)
        self.assertIsNone(self._notifications_for(change_request).get(user=self.bob).read)


class NotificationStaysUnreadTestCase(TestCase):
    """
    Verifies signals.handle_notification_read(): NetBox's own NotificationReadView marks
    a Notification read the instant its recipient merely clicks through to view the
    object - fine for most notification kinds, wrong for a "please review" one, since
    viewing the change request isn't the same as reviewing it.
    """

    @classmethod
    def setUpTestData(cls):
        cls.reviewers = Group.objects.create(name='Stays-unread reviewers')
        cls.alice = User.objects.create_user(username='alice-stays-unread')
        cls.author = User.objects.create_user(username='author-stays-unread')
        cls.alice.groups.add(cls.reviewers)

        cls.policy = ReviewPolicy.objects.create(name='Stays-unread policy', slug='stays-unread-policy', enabled=True)
        ReviewPolicyRule.objects.create(policy=cls.policy, reviewer_group=cls.reviewers, required_approvals=1)

        cls.branch = Branch.objects.create(name='stays-unread-branch')

    def _mark_read_like_the_real_view_does(self, notification):
        # Mirrors extras.views.NotificationReadView.get() exactly: it just sets `read`
        # and saves, which is all it takes to trigger our handler too.
        notification.read = timezone.now()
        notification.save()
        notification.refresh_from_db()
        return notification

    def test_viewing_does_not_clear_it_while_still_pending(self):
        change_request = ChangeRequest.objects.create(branch=self.branch, title='Stays unread change')
        change_request.policies.set([self.policy])

        notification = Notification.objects.get(
            object_type=ContentType.objects.get_for_model(ChangeRequest),
            object_id=change_request.pk,
            user=self.alice,
        )
        notification = self._mark_read_like_the_real_view_does(notification)

        self.assertIsNone(notification.read)

    def test_viewing_clears_it_once_actually_reviewed(self):
        change_request = ChangeRequest.objects.create(branch=self.branch, title='Stays unread reviewed change')
        change_request.policies.set([self.policy])

        ChangeRequestReview.objects.create(
            change_request=change_request, reviewer=self.alice, status=ReviewStatusChoices.STATUS_APPROVED,
        )

        notification = Notification.objects.get(
            object_type=ContentType.objects.get_for_model(ChangeRequest),
            object_id=change_request.pk,
            user=self.alice,
        )
        notification = self._mark_read_like_the_real_view_does(notification)

        self.assertIsNotNone(notification.read)

    def test_explicit_dismiss_still_removes_it(self):
        change_request = ChangeRequest.objects.create(branch=self.branch, title='Stays unread dismissed change')
        change_request.policies.set([self.policy])

        notification = Notification.objects.get(
            object_type=ContentType.objects.get_for_model(ChangeRequest),
            object_id=change_request.pk,
            user=self.alice,
        )
        notification.delete()

        self.assertFalse(
            Notification.objects.filter(
                object_type=ContentType.objects.get_for_model(ChangeRequest),
                object_id=change_request.pk,
                user=self.alice,
            ).exists()
        )

    def test_other_notification_kinds_are_unaffected(self):
        change_request = ChangeRequest.objects.create(
            branch=self.branch, title='Stays unread author change', created_by=self.author,
        )
        change_request.policies.set([self.policy])
        ChangeRequestReview.objects.create(
            change_request=change_request, reviewer=self.alice, status=ReviewStatusChoices.STATUS_APPROVED,
        )
        change_request.refresh_from_db()
        self.assertEqual(change_request.status, ChangeRequestStatusChoices.STATUS_APPROVED)

        notification = Notification.objects.get(
            object_type=ContentType.objects.get_for_model(ChangeRequest),
            object_id=change_request.pk,
            user=self.author,
        )
        notification = self._mark_read_like_the_real_view_does(notification)

        self.assertIsNotNone(notification.read)
