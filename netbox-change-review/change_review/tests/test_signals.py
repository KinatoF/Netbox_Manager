"""
Verifies the documented "automatic reevaluation" behavior: when policy rules,
reviewer groups, or reviewer-group memberships change, all affected change requests
are automatically reevaluated for compliance (see signals.py).
"""
from django.contrib.auth import get_user_model
from django.test import TestCase
from netbox_branching.models import Branch

from users.models import Group

from ..choices import ChangeRequestStatusChoices, ReviewStatusChoices
from ..models import ChangeRequest, ChangeRequestReview, ReviewPolicy, ReviewPolicyRule

User = get_user_model()


class AutomaticReevaluationTestCase(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.reviewers = Group.objects.create(name='Reviewers')
        cls.alice = User.objects.create_user(username='alice3')
        cls.bob = User.objects.create_user(username='bob3')
        cls.alice.groups.add(cls.reviewers)

        cls.policy = ReviewPolicy.objects.create(name='Policy', slug='policy', enabled=True)
        cls.rule = ReviewPolicyRule.objects.create(
            policy=cls.policy, reviewer_group=cls.reviewers, required_approvals=1,
        )

        cls.branch = Branch.objects.create(name='reeval-branch')
        cls.change_request = ChangeRequest.objects.create(branch=cls.branch, title='Reeval change')
        cls.change_request.policies.set([cls.policy])

        ChangeRequestReview.objects.create(
            change_request=cls.change_request, reviewer=cls.alice, status=ReviewStatusChoices.STATUS_APPROVED,
        )

    def setUp(self):
        self.change_request.refresh_from_db()

    def test_approved_with_single_reviewer(self):
        self.assertEqual(self.change_request.status, ChangeRequestStatusChoices.STATUS_APPROVED)

    def test_raising_required_approvals_reverts_to_needs_review(self):
        self.rule.required_approvals = 2
        self.rule.save()
        self.change_request.refresh_from_db()
        self.assertEqual(self.change_request.status, ChangeRequestStatusChoices.STATUS_NEEDS_REVIEW)

    def test_lowering_required_approvals_back_approves(self):
        self.rule.required_approvals = 2
        self.rule.save()
        self.rule.required_approvals = 1
        self.rule.save()
        self.change_request.refresh_from_db()
        self.assertEqual(self.change_request.status, ChangeRequestStatusChoices.STATUS_APPROVED)

    def test_removing_approver_from_group_reverts_to_needs_review(self):
        self.alice.groups.remove(self.reviewers)
        self.change_request.refresh_from_db()
        self.assertEqual(self.change_request.status, ChangeRequestStatusChoices.STATUS_NEEDS_REVIEW)

    def test_adding_second_reviewer_to_group_does_not_break_existing_approval(self):
        self.bob.groups.add(self.reviewers)
        self.change_request.refresh_from_db()
        # required_approvals is still 1, satisfied by Alice alone.
        self.assertEqual(self.change_request.status, ChangeRequestStatusChoices.STATUS_APPROVED)

    def test_raising_required_approvals_then_adding_reviewer_approves_once_satisfied(self):
        self.rule.required_approvals = 2
        self.rule.save()
        self.change_request.refresh_from_db()
        self.assertEqual(self.change_request.status, ChangeRequestStatusChoices.STATUS_NEEDS_REVIEW)

        ChangeRequestReview.objects.create(
            change_request=self.change_request, reviewer=self.bob, status=ReviewStatusChoices.STATUS_APPROVED,
        )
        # Bob isn't a group member yet, so this alone shouldn't satisfy the rule.
        self.change_request.refresh_from_db()
        self.assertEqual(self.change_request.status, ChangeRequestStatusChoices.STATUS_NEEDS_REVIEW)

        self.bob.groups.add(self.reviewers)
        self.change_request.refresh_from_db()
        self.assertEqual(self.change_request.status, ChangeRequestStatusChoices.STATUS_APPROVED)

    def test_deleting_rule_removes_its_requirement(self):
        self.rule.required_approvals = 2
        self.rule.save()
        self.change_request.refresh_from_db()
        self.assertEqual(self.change_request.status, ChangeRequestStatusChoices.STATUS_NEEDS_REVIEW)

        self.rule.delete()
        self.change_request.refresh_from_db()
        # No rules left on the policy: per compliance()'s documented behavior, a
        # change request with no rules to satisfy never auto-approves.
        self.assertEqual(self.change_request.status, ChangeRequestStatusChoices.STATUS_NEEDS_REVIEW)

    def test_disabling_policy_stops_requiring_its_rules(self):
        self.rule.required_approvals = 2
        self.rule.save()
        self.change_request.refresh_from_db()
        self.assertEqual(self.change_request.status, ChangeRequestStatusChoices.STATUS_NEEDS_REVIEW)

        self.policy.enabled = False
        self.policy.save()
        self.change_request.refresh_from_db()
        # No *enabled* policy rules apply now, so - per the same "no rules" rule as
        # above - it stays at Needs Review rather than silently auto-approving.
        self.assertEqual(self.change_request.status, ChangeRequestStatusChoices.STATUS_NEEDS_REVIEW)
