"""
Verifies that a change request is locked for good once its branch is actually merged
(netbox_branching's `post_merge` signal) - see signals.handle_branch_merged and
ChangeRequest.evaluate()'s terminal-state guard.
"""
from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone
from netbox_branching.choices import BranchStatusChoices
from netbox_branching.models import Branch
from netbox_branching.signals import post_merge

from users.models import Group

from ..choices import ChangeRequestStatusChoices, ReviewStatusChoices
from ..models import ChangeRequest, ChangeRequestReview, ReviewPolicy, ReviewPolicyRule

User = get_user_model()


class BranchMergedLocksChangeRequestTestCase(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.reviewers = Group.objects.create(name='Merge-lock reviewers')
        cls.alice = User.objects.create_user(username='alice-mergelock')
        cls.alice.groups.add(cls.reviewers)

        cls.policy = ReviewPolicy.objects.create(name='Merge-lock policy', slug='merge-lock-policy', enabled=True)
        cls.rule = ReviewPolicyRule.objects.create(
            policy=cls.policy, reviewer_group=cls.reviewers, required_approvals=1,
        )

        cls.branch = Branch.objects.create(name='merge-lock-branch')
        cls.change_request = ChangeRequest.objects.create(branch=cls.branch, title='Merge-lock change')
        cls.change_request.policies.set([cls.policy])

        ChangeRequestReview.objects.create(
            change_request=cls.change_request, reviewer=cls.alice, status=ReviewStatusChoices.STATUS_APPROVED,
        )

    def setUp(self):
        self.change_request.refresh_from_db()
        self.assertEqual(self.change_request.status, ChangeRequestStatusChoices.STATUS_APPROVED)

    def _simulate_merge(self):
        # Mirrors what Branch.merge() itself does right before sending post_merge,
        # without running the actual (async, schema-provisioning) merge job - out of
        # scope for a unit test, same approach test_signals.py takes for post_sync.
        self.branch.merged_time = timezone.now()
        self.branch.status = BranchStatusChoices.MERGED
        self.branch.save(update_merge_sync_fields=True)
        post_merge.send(sender=Branch, branch=self.branch, user=self.alice)

    def test_post_merge_sets_status_to_merged(self):
        self._simulate_merge()
        self.change_request.refresh_from_db()
        self.assertEqual(self.change_request.status, ChangeRequestStatusChoices.STATUS_MERGED)
        self.assertTrue(self.change_request.is_merged)

    def test_merged_status_is_not_reverted_by_a_new_rejection(self):
        self._simulate_merge()
        bob = User.objects.create_user(username='bob-mergelock')
        ChangeRequestReview.objects.create(
            change_request=self.change_request, reviewer=bob, status=ReviewStatusChoices.STATUS_REJECTED,
        )
        self.change_request.refresh_from_db()
        self.assertEqual(self.change_request.status, ChangeRequestStatusChoices.STATUS_MERGED)

    def test_merged_status_is_not_reverted_by_rule_changes(self):
        self._simulate_merge()
        self.rule.required_approvals = 99
        self.rule.save()
        self.change_request.refresh_from_db()
        self.assertEqual(self.change_request.status, ChangeRequestStatusChoices.STATUS_MERGED)

    def test_evaluate_is_a_no_op_once_merged(self):
        self._simulate_merge()
        self.change_request.refresh_from_db()
        changed = self.change_request.evaluate(save=True)
        self.assertFalse(changed)
        self.assertEqual(self.change_request.status, ChangeRequestStatusChoices.STATUS_MERGED)


class ChangeRequestReviewSubmitViewMergedTestCase(TestCase):

    @classmethod
    def setUpTestData(cls):
        # NetBox's RBAC doesn't use Django's raw auth.Permission/user_permissions at
        # all (see netbox.authentication.ObjectPermissionMixin) - grant via an
        # ObjectPermission row instead, as utilities.testing.TestCase.add_permissions()
        # does for 'change_review.add_changerequestreview'.
        from core.models import ObjectType
        from users.models import ObjectPermission

        cls.branch = Branch.objects.create(name='merge-lock-view-branch')
        cls.change_request = ChangeRequest.objects.create(
            branch=cls.branch, title='Merge-lock view change', status=ChangeRequestStatusChoices.STATUS_MERGED,
        )
        cls.user = User.objects.create_user(username='merge-lock-reviewer')
        obj_perm = ObjectPermission.objects.create(name='grant-add-review', actions=['add'])
        obj_perm.users.add(cls.user)
        obj_perm.object_types.add(ObjectType.objects.get_for_model(ChangeRequestReview))

    def test_rejects_an_approval_on_a_merged_change_request(self):
        client = Client()
        client.force_login(self.user)
        response = client.post(
            reverse('plugins:change_review:changerequest_review', kwargs={'pk': self.change_request.pk}),
            data={'status': ReviewStatusChoices.STATUS_APPROVED, 'comment': ''},
        )
        self.assertRedirects(
            response, self.change_request.get_absolute_url(), fetch_redirect_response=False,
        )
        self.assertEqual(self.change_request.reviews.count(), 0)

    def test_rejects_a_rejection_on_a_merged_change_request(self):
        client = Client()
        client.force_login(self.user)
        response = client.post(
            reverse('plugins:change_review:changerequest_review', kwargs={'pk': self.change_request.pk}),
            data={'status': ReviewStatusChoices.STATUS_REJECTED, 'comment': ''},
        )
        self.assertRedirects(
            response, self.change_request.get_absolute_url(), fetch_redirect_response=False,
        )
        self.assertEqual(self.change_request.reviews.count(), 0)

    def test_allows_a_comment_on_a_merged_change_request(self):
        client = Client()
        client.force_login(self.user)
        response = client.post(
            reverse('plugins:change_review:changerequest_review', kwargs={'pk': self.change_request.pk}),
            data={'status': ReviewStatusChoices.STATUS_COMMENTED, 'comment': 'Nice work.'},
        )
        self.assertRedirects(
            response, self.change_request.get_absolute_url(), fetch_redirect_response=False,
        )
        self.assertEqual(self.change_request.reviews.count(), 1)
        review = self.change_request.reviews.get()
        self.assertEqual(review.status, ReviewStatusChoices.STATUS_COMMENTED)
        self.assertEqual(review.comment, 'Nice work.')
        # Still merged - a comment must never touch the terminal status.
        self.change_request.refresh_from_db()
        self.assertEqual(self.change_request.status, ChangeRequestStatusChoices.STATUS_MERGED)
