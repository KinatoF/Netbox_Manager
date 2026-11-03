"""
Verifies two things about automatic reevaluation (see signals.py):

* An indirect/environmental change elsewhere (a rule's requirements, a policy's enabled
  state, a reviewer's group membership) still promotes a change request from Needs
  review to Approved when it newly satisfies the assigned policies.
* The same kind of indirect change must never demote an already-Approved change request.
  Only a direct action - a new review explicitly requesting changes, or the branch
  itself receiving new changes - can still revert approval.
"""
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from netbox_branching.models import Branch
from netbox_branching.signals import post_sync

from users.models import Group

from ..choices import ChangeRequestStatusChoices, ReviewStatusChoices
from ..models import ChangeRequest, ChangeRequestReview, ReviewPolicy, ReviewPolicyRule

User = get_user_model()


class PromotionTestCase(TestCase):
    """
    A change request not yet Approved can still be promoted by an indirect change that
    newly satisfies its assigned policies (e.g. a stricter rule being relaxed again, or a
    reviewer being added to the right group after the fact).
    """

    @classmethod
    def setUpTestData(cls):
        cls.reviewers = Group.objects.create(name='Promotion reviewers')
        cls.alice = User.objects.create_user(username='alice-promo')
        cls.bob = User.objects.create_user(username='bob-promo')
        cls.alice.groups.add(cls.reviewers)

        cls.policy = ReviewPolicy.objects.create(name='Promotion policy', slug='promotion-policy', enabled=True)
        cls.rule = ReviewPolicyRule.objects.create(
            policy=cls.policy, reviewer_group=cls.reviewers, required_approvals=2,
        )

        cls.branch = Branch.objects.create(name='promotion-branch')
        cls.change_request = ChangeRequest.objects.create(branch=cls.branch, title='Promotion change')
        cls.change_request.policies.set([cls.policy])

        ChangeRequestReview.objects.create(
            change_request=cls.change_request, reviewer=cls.alice, status=ReviewStatusChoices.STATUS_APPROVED,
        )

    def setUp(self):
        self.change_request.refresh_from_db()

    def test_starts_needs_review(self):
        # Only one of the two required approvals is in place.
        self.assertEqual(self.change_request.status, ChangeRequestStatusChoices.STATUS_NEEDS_REVIEW)

    def test_lowering_required_approvals_promotes(self):
        self.rule.required_approvals = 1
        self.rule.save()
        self.change_request.refresh_from_db()
        self.assertEqual(self.change_request.status, ChangeRequestStatusChoices.STATUS_APPROVED)

    def test_adding_second_reviewer_to_group_promotes(self):
        ChangeRequestReview.objects.create(
            change_request=self.change_request, reviewer=self.bob, status=ReviewStatusChoices.STATUS_APPROVED,
        )
        # Bob isn't a group member yet, so this alone shouldn't satisfy the rule.
        self.change_request.refresh_from_db()
        self.assertEqual(self.change_request.status, ChangeRequestStatusChoices.STATUS_NEEDS_REVIEW)

        self.bob.groups.add(self.reviewers)
        self.change_request.refresh_from_db()
        self.assertEqual(self.change_request.status, ChangeRequestStatusChoices.STATUS_APPROVED)


class StickyApprovalTestCase(TestCase):
    """
    Once Approved, an indirect change elsewhere must not retroactively un-approve a
    change request - see signals._reevaluate_without_demoting_approval().
    """

    @classmethod
    def setUpTestData(cls):
        cls.reviewers = Group.objects.create(name='Sticky reviewers')
        cls.alice = User.objects.create_user(username='alice-sticky')
        cls.alice.groups.add(cls.reviewers)

        cls.policy = ReviewPolicy.objects.create(name='Sticky policy', slug='sticky-policy', enabled=True)
        cls.rule = ReviewPolicyRule.objects.create(
            policy=cls.policy, reviewer_group=cls.reviewers, required_approvals=1,
        )

        cls.branch = Branch.objects.create(name='sticky-branch')
        cls.change_request = ChangeRequest.objects.create(branch=cls.branch, title='Sticky change')
        cls.change_request.policies.set([cls.policy])

        ChangeRequestReview.objects.create(
            change_request=cls.change_request, reviewer=cls.alice, status=ReviewStatusChoices.STATUS_APPROVED,
        )

    def setUp(self):
        self.change_request.refresh_from_db()
        self.assertEqual(self.change_request.status, ChangeRequestStatusChoices.STATUS_APPROVED)

    def test_raising_required_approvals_does_not_revert(self):
        self.rule.required_approvals = 2
        self.rule.save()
        self.change_request.refresh_from_db()
        self.assertEqual(self.change_request.status, ChangeRequestStatusChoices.STATUS_APPROVED)

    def test_deleting_rule_does_not_revert(self):
        self.rule.delete()
        self.change_request.refresh_from_db()
        self.assertEqual(self.change_request.status, ChangeRequestStatusChoices.STATUS_APPROVED)

    def test_disabling_policy_does_not_revert(self):
        self.policy.enabled = False
        self.policy.save()
        self.change_request.refresh_from_db()
        self.assertEqual(self.change_request.status, ChangeRequestStatusChoices.STATUS_APPROVED)

    def test_removing_approver_from_group_does_not_revert(self):
        # This is the exact scenario that prompted this behavior: a reviewer losing
        # group membership later (e.g. an LDAP/SSO group sync that doesn't mirror this
        # NetBox-local group) must not silently un-approve an already-decided request.
        self.alice.groups.remove(self.reviewers)
        self.change_request.refresh_from_db()
        self.assertEqual(self.change_request.status, ChangeRequestStatusChoices.STATUS_APPROVED)

    def test_new_rejection_still_reverts(self):
        bob = User.objects.create_user(username='bob-sticky')
        ChangeRequestReview.objects.create(
            change_request=self.change_request, reviewer=bob, status=ReviewStatusChoices.STATUS_REJECTED,
        )
        self.change_request.refresh_from_db()
        self.assertEqual(self.change_request.status, ChangeRequestStatusChoices.STATUS_REJECTED)

    def test_branch_sync_still_reverts(self):
        # Simulates what a real SyncBranchJob does before emitting post_sync: advance
        # last_sync past the approving review's timestamp, rendering it stale.
        self.branch.last_sync = timezone.now()
        self.branch.save(update_merge_sync_fields=True)
        post_sync.send(sender=Branch, branch=self.branch, user=self.alice)

        self.change_request.refresh_from_db()
        self.assertEqual(self.change_request.status, ChangeRequestStatusChoices.STATUS_NEEDS_REVIEW)
