from django.test import TestCase
from netbox_branching.utilities import supports_branching

from change_review.branching import EXEMPT_MODELS, register_branching_exemptions
from change_review.models import ChangeRequest, ChangeRequestReview, ReviewPolicy, ReviewPolicyRule
from core.models import ObjectType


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


class RefreshStoredFeaturesTestCase(TestCase):
    """
    supports_branching() is correct the moment the app loads, but netbox_branching's
    own record_change_diff signal receiver doesn't call it - it checks a *stored*
    'branching' flag on the model's ContentType row instead, which only
    core.signals.update_object_types (a post_migrate receiver) recomputes. An upgrade
    from a version that predated this plugin's exemption left that flag stale (still
    True) on an install that hadn't re-run `manage.py migrate` since. Simulates that
    stale state directly and confirms register_branching_exemptions() (called from this
    plugin's AppConfig.ready(), so on every process start, not just at migrate time)
    cleans it up without needing a migrate run.
    """

    def test_stale_branching_flag_is_cleared_on_register(self):
        for label in EXEMPT_MODELS:
            app_label, model_name = label.split('.')
            object_type = ObjectType.objects.get(app_label=app_label, model=model_name)
            if 'branching' not in object_type.features:
                object_type.features = [*object_type.features, 'branching']
                object_type.save(update_fields=['features'])

        register_branching_exemptions()

        for label in EXEMPT_MODELS:
            app_label, model_name = label.split('.')
            object_type = ObjectType.objects.get(app_label=app_label, model=model_name)
            with self.subTest(label=label):
                self.assertNotIn('branching', object_type.features)
