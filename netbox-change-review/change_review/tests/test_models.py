from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from netbox_branching.models import Branch

from users.models import Group

from ..choices import ChangeRequestStatusChoices, ReviewStatusChoices
from ..models import ChangeRequest, ChangeRequestReview, ReviewPolicy, ReviewPolicyRule

User = get_user_model()


class ChangeRequestEvaluationTestCase(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.reviewers = Group.objects.create(name='Network Reviewers')
        cls.alice = User.objects.create_user(username='alice')
        cls.bob = User.objects.create_user(username='bob')
        cls.carol = User.objects.create_user(username='carol')  # not a member of the reviewer group
        cls.alice.groups.add(cls.reviewers)
        cls.bob.groups.add(cls.reviewers)

        cls.policy = ReviewPolicy.objects.create(name='Standard', slug='standard', enabled=True)
        cls.rule = ReviewPolicyRule.objects.create(
            policy=cls.policy,
            reviewer_group=cls.reviewers,
            required_approvals=2,
        )

        cls.branch = Branch.objects.create(name='test-branch')

    def _make_change_request(self, **kwargs):
        change_request = ChangeRequest.objects.create(
            branch=self.branch,
            title='Test change',
            **kwargs,
        )
        change_request.policies.set([self.policy])
        return change_request

    def test_defaults_to_needs_review(self):
        change_request = self._make_change_request()
        self.assertEqual(change_request.status, ChangeRequestStatusChoices.STATUS_NEEDS_REVIEW)

    def test_no_policies_never_auto_approves(self):
        change_request = ChangeRequest.objects.create(branch=self.branch, title='No policy')
        ChangeRequestReview.objects.create(
            change_request=change_request, reviewer=self.alice, status=ReviewStatusChoices.STATUS_APPROVED,
        )
        change_request.refresh_from_db()
        self.assertEqual(change_request.status, ChangeRequestStatusChoices.STATUS_NEEDS_REVIEW)

    def test_insufficient_approvals_remain_needs_review(self):
        change_request = self._make_change_request()
        ChangeRequestReview.objects.create(
            change_request=change_request, reviewer=self.alice, status=ReviewStatusChoices.STATUS_APPROVED,
        )
        change_request.refresh_from_db()
        self.assertEqual(change_request.status, ChangeRequestStatusChoices.STATUS_NEEDS_REVIEW)

    def test_sufficient_approvals_from_group_members_approve(self):
        change_request = self._make_change_request()
        ChangeRequestReview.objects.create(
            change_request=change_request, reviewer=self.alice, status=ReviewStatusChoices.STATUS_APPROVED,
        )
        ChangeRequestReview.objects.create(
            change_request=change_request, reviewer=self.bob, status=ReviewStatusChoices.STATUS_APPROVED,
        )
        change_request.refresh_from_db()
        self.assertEqual(change_request.status, ChangeRequestStatusChoices.STATUS_APPROVED)

    def test_compliance_rule_results_list_approving_members(self):
        # Used by the change request page to show who approved each rule (avatars),
        # not just a count - see ChangeRequestView.get_extra_context().
        change_request = self._make_change_request()
        ChangeRequestReview.objects.create(
            change_request=change_request, reviewer=self.alice, status=ReviewStatusChoices.STATUS_APPROVED,
        )
        ChangeRequestReview.objects.create(
            change_request=change_request, reviewer=self.carol, status=ReviewStatusChoices.STATUS_APPROVED,
        )
        _approved, _rejected, rule_results = change_request.compliance()
        self.assertEqual(len(rule_results), 1)
        self.assertEqual(rule_results[0]['approvers'], [self.alice])
        self.assertEqual(rule_results[0]['approved'], 1)

    def test_approval_from_non_member_does_not_count(self):
        change_request = self._make_change_request()
        ChangeRequestReview.objects.create(
            change_request=change_request, reviewer=self.alice, status=ReviewStatusChoices.STATUS_APPROVED,
        )
        ChangeRequestReview.objects.create(
            change_request=change_request, reviewer=self.carol, status=ReviewStatusChoices.STATUS_APPROVED,
        )
        change_request.refresh_from_db()
        self.assertEqual(change_request.status, ChangeRequestStatusChoices.STATUS_NEEDS_REVIEW)

    def test_any_rejection_blocks_approval(self):
        change_request = self._make_change_request()
        ChangeRequestReview.objects.create(
            change_request=change_request, reviewer=self.alice, status=ReviewStatusChoices.STATUS_APPROVED,
        )
        ChangeRequestReview.objects.create(
            change_request=change_request, reviewer=self.bob, status=ReviewStatusChoices.STATUS_REJECTED,
        )
        change_request.refresh_from_db()
        self.assertEqual(change_request.status, ChangeRequestStatusChoices.STATUS_REJECTED)

    def test_new_sync_makes_reviews_stale_and_reverts_status(self):
        change_request = self._make_change_request()
        ChangeRequestReview.objects.create(
            change_request=change_request, reviewer=self.alice, status=ReviewStatusChoices.STATUS_APPROVED,
        )
        ChangeRequestReview.objects.create(
            change_request=change_request, reviewer=self.bob, status=ReviewStatusChoices.STATUS_APPROVED,
        )
        change_request.refresh_from_db()
        self.assertEqual(change_request.status, ChangeRequestStatusChoices.STATUS_APPROVED)

        # Simulate the branch receiving new changes from main after approval. Branch.save()
        # shields lifecycle fields like `last_sync` unless update_merge_sync_fields=True is
        # passed (netbox_branching reserves writing them to its own sync/migrate/merge/revert
        # methods), so that flag is required here to persist the change.
        self.branch.last_sync = timezone.now()
        self.branch.save(update_merge_sync_fields=True)
        # Refresh to drop the cached (pre-sync) `branch` relation before re-evaluating.
        change_request.refresh_from_db()
        change_request.evaluate(save=True)
        change_request.refresh_from_db()
        self.assertEqual(change_request.status, ChangeRequestStatusChoices.STATUS_NEEDS_REVIEW)

    def test_latest_review_per_reviewer_is_authoritative(self):
        change_request = self._make_change_request()
        ChangeRequestReview.objects.create(
            change_request=change_request, reviewer=self.alice, status=ReviewStatusChoices.STATUS_APPROVED,
        )
        ChangeRequestReview.objects.create(
            change_request=change_request, reviewer=self.bob, status=ReviewStatusChoices.STATUS_APPROVED,
        )
        change_request.refresh_from_db()
        self.assertEqual(change_request.status, ChangeRequestStatusChoices.STATUS_APPROVED)

        # Alice changes her mind.
        ChangeRequestReview.objects.create(
            change_request=change_request, reviewer=self.alice, status=ReviewStatusChoices.STATUS_REJECTED,
        )
        change_request.refresh_from_db()
        self.assertEqual(change_request.status, ChangeRequestStatusChoices.STATUS_REJECTED)

    def test_a_later_comment_does_not_withdraw_an_earlier_approval(self):
        change_request = self._make_change_request()
        ChangeRequestReview.objects.create(
            change_request=change_request, reviewer=self.alice, status=ReviewStatusChoices.STATUS_APPROVED,
        )
        ChangeRequestReview.objects.create(
            change_request=change_request, reviewer=self.bob, status=ReviewStatusChoices.STATUS_APPROVED,
        )
        change_request.refresh_from_db()
        self.assertEqual(change_request.status, ChangeRequestStatusChoices.STATUS_APPROVED)

        # Alice leaves a follow-up comment - this must not silently withdraw her
        # earlier approval from compliance()'s point of view.
        ChangeRequestReview.objects.create(
            change_request=change_request, reviewer=self.alice, status=ReviewStatusChoices.STATUS_COMMENTED,
            comment='Looks good, thanks!',
        )
        change_request.refresh_from_db()
        self.assertEqual(change_request.status, ChangeRequestStatusChoices.STATUS_APPROVED)

    def test_a_later_comment_does_not_withdraw_an_earlier_rejection(self):
        change_request = self._make_change_request()
        ChangeRequestReview.objects.create(
            change_request=change_request, reviewer=self.alice, status=ReviewStatusChoices.STATUS_APPROVED,
        )
        ChangeRequestReview.objects.create(
            change_request=change_request, reviewer=self.bob, status=ReviewStatusChoices.STATUS_REJECTED,
        )
        change_request.refresh_from_db()
        self.assertEqual(change_request.status, ChangeRequestStatusChoices.STATUS_REJECTED)

        ChangeRequestReview.objects.create(
            change_request=change_request, reviewer=self.bob, status=ReviewStatusChoices.STATUS_COMMENTED,
            comment='Just following up.',
        )
        change_request.refresh_from_db()
        self.assertEqual(change_request.status, ChangeRequestStatusChoices.STATUS_REJECTED)

    def test_a_new_decision_still_overrides_an_earlier_comment(self):
        change_request = self._make_change_request()
        ChangeRequestReview.objects.create(
            change_request=change_request, reviewer=self.alice, status=ReviewStatusChoices.STATUS_COMMENTED,
            comment='Taking a look.',
        )
        change_request.refresh_from_db()
        self.assertEqual(change_request.status, ChangeRequestStatusChoices.STATUS_NEEDS_REVIEW)

        ChangeRequestReview.objects.create(
            change_request=change_request, reviewer=self.alice, status=ReviewStatusChoices.STATUS_APPROVED,
        )
        ChangeRequestReview.objects.create(
            change_request=change_request, reviewer=self.bob, status=ReviewStatusChoices.STATUS_APPROVED,
        )
        change_request.refresh_from_db()
        self.assertEqual(change_request.status, ChangeRequestStatusChoices.STATUS_APPROVED)


class MergeGateTestCase(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.reviewers = Group.objects.create(name='Approvers')
        cls.alice = User.objects.create_user(username='alice2')
        cls.alice.groups.add(cls.reviewers)

        cls.policy = ReviewPolicy.objects.create(name='Simple', slug='simple', enabled=True)
        ReviewPolicyRule.objects.create(policy=cls.policy, reviewer_group=cls.reviewers, required_approvals=1)

        cls.branch = Branch.objects.create(name='merge-gate-branch')

    def _fresh_branch(self):
        # can_merge is a cached_property on Branch: always evaluate it on a freshly
        # fetched instance so earlier assertions in this class can't poison the cache.
        return Branch.objects.get(pk=self.branch.pk)

    def test_branch_without_change_request_cannot_merge(self):
        self.assertFalse(self._fresh_branch().can_merge)

    def test_branch_with_unapproved_change_request_cannot_merge(self):
        change_request = ChangeRequest.objects.create(branch=self.branch, title='Pending change')
        change_request.policies.set([self.policy])
        self.assertFalse(self._fresh_branch().can_merge)

    def test_branch_with_approved_change_request_can_merge(self):
        change_request = ChangeRequest.objects.create(branch=self.branch, title='Approved change')
        change_request.policies.set([self.policy])
        ChangeRequestReview.objects.create(
            change_request=change_request, reviewer=self.alice, status=ReviewStatusChoices.STATUS_APPROVED,
        )
        self.assertTrue(self._fresh_branch().can_merge)
