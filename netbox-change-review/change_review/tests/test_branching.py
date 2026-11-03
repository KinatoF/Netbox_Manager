from django.test import TestCase
from netbox_branching.utilities import supports_branching

from change_review.models import ChangeRequest, ChangeRequestReview, ReviewPolicy, ReviewPolicyRule


class BranchingExemptionTestCase(TestCase):
    """
    This plugin's own models must never be branch-aware: they are governance/workflow
    metadata (policies, rules, and requests/reviews *about* a branch), not data that
    should diverge per branch. See branching.py for the full rationale - notably, the
    merge gate reads `branch.change_request` from main while evaluating a merge, which
    would never find the request if it were written to the branch's own schema instead.
    """

    def test_change_review_models_are_branch_exempt(self):
        for model in (ChangeRequest, ChangeRequestReview, ReviewPolicy, ReviewPolicyRule):
            with self.subTest(model=model):
                self.assertFalse(supports_branching(model))
