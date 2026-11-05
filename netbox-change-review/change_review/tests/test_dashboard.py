"""
Verifies ChangeRequest.pending_for_reviewer() - which change requests are awaiting a
given user's review - and the "My Pending Reviews" dashboard widget built on it (see
dashboard.PendingReviewsWidget).
"""
from django.contrib.auth import get_user_model
from django.test import RequestFactory, TestCase
from django.utils import timezone
from netbox_branching.models import Branch

from users.models import Group

from ..choices import ChangeRequestStatusChoices, ReviewStatusChoices
from ..dashboard import PendingReviewsWidget
from ..models import ChangeRequest, ChangeRequestReview, ReviewPolicy, ReviewPolicyRule

User = get_user_model()


class PendingForReviewerTestCase(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.reviewers = Group.objects.create(name='Pending-reviews reviewers')
        cls.other_group = Group.objects.create(name='Pending-reviews unrelated group')
        cls.alice = User.objects.create_user(username='alice-pending')
        cls.alice.groups.add(cls.reviewers)
        cls.outsider = User.objects.create_user(username='outsider-pending')
        cls.outsider.groups.add(cls.other_group)

        cls.policy = ReviewPolicy.objects.create(
            name='Pending-reviews policy', slug='pending-reviews-policy', enabled=True,
        )
        ReviewPolicyRule.objects.create(policy=cls.policy, reviewer_group=cls.reviewers, required_approvals=1)

        cls.disabled_policy = ReviewPolicy.objects.create(
            name='Pending-reviews disabled policy', slug='pending-reviews-disabled-policy', enabled=False,
        )
        ReviewPolicyRule.objects.create(policy=cls.disabled_policy, reviewer_group=cls.reviewers, required_approvals=1)

    def _make_change_request(self, branch_name, policy=None):
        branch = Branch.objects.create(name=branch_name)
        change_request = ChangeRequest.objects.create(branch=branch, title=branch_name)
        change_request.policies.set([policy or self.policy])
        return change_request

    def test_eligible_unreviewed_request_is_pending(self):
        change_request = self._make_change_request('pending-basic')

        self.assertIn(change_request, ChangeRequest.pending_for_reviewer(self.alice))

    def test_outsider_has_nothing_pending(self):
        self._make_change_request('pending-outsider')

        self.assertEqual(ChangeRequest.pending_for_reviewer(self.outsider), [])

    def test_already_reviewed_request_is_not_pending(self):
        change_request = self._make_change_request('pending-reviewed')
        ChangeRequestReview.objects.create(
            change_request=change_request, reviewer=self.alice, status=ReviewStatusChoices.STATUS_APPROVED,
        )

        self.assertNotIn(change_request, ChangeRequest.pending_for_reviewer(self.alice))

    def test_stale_review_is_pending_again(self):
        change_request = self._make_change_request('pending-stale')
        ChangeRequestReview.objects.create(
            change_request=change_request, reviewer=self.alice, status=ReviewStatusChoices.STATUS_APPROVED,
        )

        # A later sync renders the existing review stale.
        branch = change_request.branch
        branch.last_sync = timezone.now()
        branch.save(update_merge_sync_fields=True)

        self.assertIn(change_request, ChangeRequest.pending_for_reviewer(self.alice))

    def test_merged_request_is_not_pending(self):
        change_request = self._make_change_request('pending-merged')
        change_request.status = ChangeRequestStatusChoices.STATUS_MERGED
        change_request.save()

        self.assertNotIn(change_request, ChangeRequest.pending_for_reviewer(self.alice))

    def test_disabled_policy_does_not_make_a_request_pending(self):
        change_request = self._make_change_request('pending-disabled-policy', policy=self.disabled_policy)

        self.assertNotIn(change_request, ChangeRequest.pending_for_reviewer(self.alice))


class PendingReviewsWidgetTestCase(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.reviewers = Group.objects.create(name='Pending-widget reviewers')
        cls.alice = User.objects.create_user(username='alice-pendingwidget')
        cls.alice.groups.add(cls.reviewers)

        cls.policy = ReviewPolicy.objects.create(
            name='Pending-widget policy', slug='pending-widget-policy', enabled=True,
        )
        ReviewPolicyRule.objects.create(policy=cls.policy, reviewer_group=cls.reviewers, required_approvals=1)

    def _request_for(self, user):
        request = RequestFactory().get('/')
        request.user = user
        return request

    def test_renders_pending_change_request(self):
        branch = Branch.objects.create(name='pending-widget-branch')
        change_request = ChangeRequest.objects.create(branch=branch, title='Pending widget change')
        change_request.policies.set([self.policy])

        html = PendingReviewsWidget().render(self._request_for(self.alice))

        self.assertIn('Pending widget change', html)

    def test_renders_empty_state_when_nothing_pending(self):
        html = PendingReviewsWidget().render(self._request_for(self.alice))

        self.assertIn('No change requests are awaiting your review', html)

    def test_renders_empty_state_for_anonymous_user(self):
        from django.contrib.auth.models import AnonymousUser

        html = PendingReviewsWidget().render(self._request_for(AnonymousUser()))

        self.assertIn('No change requests are awaiting your review', html)
