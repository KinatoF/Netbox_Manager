"""
Covers merge.py's enqueue_merge() helper, and its two callers: the "Merge now" view
(ChangeRequestMergeView) and the optional auto_merge setting (signals.py).
"""
from unittest.mock import patch

from django.conf import settings
from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse
from netbox_branching.choices import BranchStatusChoices
from netbox_branching.models import Branch

from users.models import Group

from ..choices import ChangeRequestStatusChoices, ReviewStatusChoices
from ..models import ChangeRequest, ChangeRequestReview, ReviewPolicy, ReviewPolicyRule

User = get_user_model()


def auto_merge(**overrides):
    """Temporarily override change_review plugin settings for a test."""
    values = {'auto_merge': True, **overrides}
    return patch.dict(settings.PLUGINS_CONFIG['change_review'], values)


class EnqueueMergeTestCase(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user(username='merger')
        cls.branch = Branch.objects.create(name='merge-helper-branch')

    def test_returns_false_when_branch_not_ready(self):
        # A freshly-created branch starts out unprovisioned, not READY.
        self.assertNotEqual(self.branch.status, BranchStatusChoices.READY)
        with patch('netbox_branching.jobs.MergeBranchJob.enqueue') as mock_enqueue:
            from ..merge import enqueue_merge
            result = enqueue_merge(self.branch, self.user)
        self.assertFalse(result)
        mock_enqueue.assert_not_called()

    def test_enqueues_job_when_ready_and_mergeable(self):
        self.branch.status = BranchStatusChoices.READY
        self.branch.save(update_merge_sync_fields=True)

        # Satisfy this plugin's own merge gate (see test_returns_false_when_merge_gate_rejects
        # below for the unmergeable case) with a genuinely-Approved change request: the merge
        # gate itself calls evaluate(save=True), which would simply overwrite a status set
        # directly at creation, so this has to go through a real satisfying review.
        reviewers = Group.objects.create(name='Enqueue-merge reviewers')
        approver = User.objects.create_user(username='enqueue-merge-approver')
        approver.groups.add(reviewers)
        policy = ReviewPolicy.objects.create(name='Enqueue-merge policy', slug='enqueue-merge-policy', enabled=True)
        ReviewPolicyRule.objects.create(policy=policy, reviewer_group=reviewers, required_approvals=1)

        change_request = ChangeRequest.objects.create(branch=self.branch, title='Mergeable change')
        change_request.policies.set([policy])
        ChangeRequestReview.objects.create(
            change_request=change_request, reviewer=approver, status=ReviewStatusChoices.STATUS_APPROVED,
        )
        change_request.refresh_from_db()
        self.assertEqual(change_request.status, ChangeRequestStatusChoices.STATUS_APPROVED)

        with patch('netbox_branching.jobs.MergeBranchJob.enqueue') as mock_enqueue:
            from ..merge import enqueue_merge
            result = enqueue_merge(self.branch, self.user)

        self.assertTrue(result)
        mock_enqueue.assert_called_once_with(instance=self.branch, user=self.user, commit=True)

    def test_returns_false_when_merge_gate_rejects(self):
        # require_change_request defaults to True, and this branch has no change
        # request at all, so this plugin's own merge gate should reject it.
        self.branch.status = BranchStatusChoices.READY
        self.branch.save(update_merge_sync_fields=True)

        with patch('netbox_branching.jobs.MergeBranchJob.enqueue') as mock_enqueue:
            from ..merge import enqueue_merge
            result = enqueue_merge(self.branch, self.user)

        self.assertFalse(result)
        mock_enqueue.assert_not_called()


class AutoMergeSignalTestCase(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.reviewers = Group.objects.create(name='Auto-merge reviewers')
        cls.alice = User.objects.create_user(username='alice-automerge')
        cls.alice.groups.add(cls.reviewers)

        cls.policy = ReviewPolicy.objects.create(name='Auto-merge policy', slug='auto-merge-policy', enabled=True)
        ReviewPolicyRule.objects.create(policy=cls.policy, reviewer_group=cls.reviewers, required_approvals=1)

        cls.branch = Branch.objects.create(name='auto-merge-branch')
        cls.branch.status = BranchStatusChoices.READY
        cls.branch.save(update_merge_sync_fields=True)

        cls.change_request = ChangeRequest.objects.create(branch=cls.branch, title='Auto-merge change')
        cls.change_request.policies.set([cls.policy])

    def test_auto_merge_off_by_default_does_not_enqueue(self):
        with patch('netbox_branching.jobs.MergeBranchJob.enqueue') as mock_enqueue:
            ChangeRequestReview.objects.create(
                change_request=self.change_request, reviewer=self.alice,
                status=ReviewStatusChoices.STATUS_APPROVED,
            )
        self.change_request.refresh_from_db()
        self.assertEqual(self.change_request.status, ChangeRequestStatusChoices.STATUS_APPROVED)
        mock_enqueue.assert_not_called()

    def test_auto_merge_enqueues_merge_attributed_to_approving_reviewer(self):
        with auto_merge(), patch('netbox_branching.jobs.MergeBranchJob.enqueue') as mock_enqueue:
            ChangeRequestReview.objects.create(
                change_request=self.change_request, reviewer=self.alice,
                status=ReviewStatusChoices.STATUS_APPROVED,
            )
        self.change_request.refresh_from_db()
        self.assertEqual(self.change_request.status, ChangeRequestStatusChoices.STATUS_APPROVED)
        mock_enqueue.assert_called_once_with(instance=self.branch, user=self.alice, commit=True)

    def test_auto_merge_does_not_fire_on_a_review_that_does_not_approve(self):
        bob = User.objects.create_user(username='bob-automerge')  # not in the reviewer group
        with auto_merge(), patch('netbox_branching.jobs.MergeBranchJob.enqueue') as mock_enqueue:
            ChangeRequestReview.objects.create(
                change_request=self.change_request, reviewer=bob,
                status=ReviewStatusChoices.STATUS_APPROVED,
            )
        self.change_request.refresh_from_db()
        self.assertEqual(self.change_request.status, ChangeRequestStatusChoices.STATUS_NEEDS_REVIEW)
        mock_enqueue.assert_not_called()


class ChangeRequestMergeViewTestCase(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.reviewers = Group.objects.create(name='Merge view reviewers')
        cls.approver = User.objects.create_user(username='approver-mergeview')
        cls.approver.groups.add(cls.reviewers)

        cls.policy = ReviewPolicy.objects.create(name='Merge view policy', slug='merge-view-policy', enabled=True)
        ReviewPolicyRule.objects.create(policy=cls.policy, reviewer_group=cls.reviewers, required_approvals=1)

        cls.branch = Branch.objects.create(name='merge-view-branch')
        cls.branch.status = BranchStatusChoices.READY
        cls.branch.save(update_merge_sync_fields=True)

        cls.change_request = ChangeRequest.objects.create(branch=cls.branch, title='Merge view change')
        cls.change_request.policies.set([cls.policy])

    def setUp(self):
        self.client = Client()

    def _grant_merge_permission(self, user):
        # NetBox's RBAC doesn't use Django's raw auth.Permission/user_permissions at all
        # (see netbox.authentication.ObjectPermissionMixin) - custom actions like Branch's
        # "merge" are granted via an ObjectPermission row instead, exactly as
        # utilities.testing.TestCase.add_permissions() does for 'netbox_branching.merge_branch'.
        from core.models import ObjectType
        from users.models import ObjectPermission

        obj_perm = ObjectPermission.objects.create(name=f'grant-merge-{user.pk}', actions=['merge'])
        obj_perm.users.add(user)
        obj_perm.object_types.add(ObjectType.objects.get_for_model(Branch))

    def test_requires_merge_branch_permission(self):
        user = User.objects.create_user(username='no-perm-merger')
        self.client.force_login(user)
        response = self.client.post(
            reverse('plugins:change_review:changerequest_merge', kwargs={'pk': self.change_request.pk}),
        )
        self.assertRedirects(
            response, self.change_request.get_absolute_url(), fetch_redirect_response=False,
        )
        self.change_request.refresh_from_db()
        self.assertNotEqual(self.change_request.branch.status, BranchStatusChoices.MERGING)

    def test_rejects_when_not_approved(self):
        user = User.objects.create_user(username='perm-merger-unapproved')
        self._grant_merge_permission(user)
        self.client.force_login(user)

        with patch('netbox_branching.jobs.MergeBranchJob.enqueue') as mock_enqueue:
            response = self.client.post(
                reverse('plugins:change_review:changerequest_merge', kwargs={'pk': self.change_request.pk}),
            )
        self.assertRedirects(
            response, self.change_request.get_absolute_url(), fetch_redirect_response=False,
        )
        mock_enqueue.assert_not_called()

    def test_enqueues_merge_when_approved_and_permitted(self):
        user = User.objects.create_user(username='perm-merger-approved')
        self._grant_merge_permission(user)
        self.client.force_login(user)

        ChangeRequestReview.objects.create(
            change_request=self.change_request, reviewer=self.approver,
            status=ReviewStatusChoices.STATUS_APPROVED,
        )
        self.change_request.refresh_from_db()
        self.assertEqual(self.change_request.status, ChangeRequestStatusChoices.STATUS_APPROVED)

        with patch('netbox_branching.jobs.MergeBranchJob.enqueue') as mock_enqueue:
            response = self.client.post(
                reverse('plugins:change_review:changerequest_merge', kwargs={'pk': self.change_request.pk}),
            )
        self.assertRedirects(
            response, self.change_request.get_absolute_url(), fetch_redirect_response=False,
        )
        mock_enqueue.assert_called_once_with(instance=self.branch, user=user, commit=True)
