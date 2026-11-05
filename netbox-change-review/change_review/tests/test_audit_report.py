"""
Verifies the Audit Report page and its CSV export - see views.ChangeRequestAuditReportView
and tables.ChangeRequestAuditTable, backed by ChangeRequest.policy_names(),
reviews_summary(), and merged_time().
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


class ChangeRequestAuditReportTestCase(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.superuser = User.objects.create_superuser(username='audit-superuser', email='', password='x')

        cls.reviewers = Group.objects.create(name='Audit-report reviewers')
        cls.alice = User.objects.create_user(username='alice-audit')
        cls.alice.groups.add(cls.reviewers)

        cls.policy = ReviewPolicy.objects.create(name='Audit-report policy', slug='audit-report-policy', enabled=True)
        ReviewPolicyRule.objects.create(policy=cls.policy, reviewer_group=cls.reviewers, required_approvals=1)

        cls.branch = Branch.objects.create(name='audit-report-branch')
        cls.change_request = ChangeRequest.objects.create(branch=cls.branch, title='Audit report change')
        cls.change_request.policies.set([cls.policy])
        ChangeRequestReview.objects.create(
            change_request=cls.change_request, reviewer=cls.alice, status=ReviewStatusChoices.STATUS_APPROVED,
            comment='Looks fine',
        )

    def setUp(self):
        self.client = Client()
        self.client.force_login(self.superuser)

    def _get(self, **params):
        return self.client.get(reverse('plugins:change_review:changerequest_audit'), params)

    def test_page_renders(self):
        response = self._get()
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Audit Report')
        self.assertContains(response, 'Audit report change')

    def test_page_shows_review_history(self):
        response = self._get()
        self.assertContains(response, 'alice-audit')

    def test_csv_export_includes_review_history(self):
        response = self._get(export='')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get('Content-Type'), 'text/csv; charset=utf-8')
        body = response.content.decode()
        self.assertIn('Audit report change', body)
        self.assertIn('alice-audit', body)
        self.assertIn('Approved', body)

    def test_csv_export_respects_status_filter(self):
        rejected_branch = Branch.objects.create(name='audit-report-rejected-branch')
        rejected_request = ChangeRequest.objects.create(branch=rejected_branch, title='Audit report rejected')
        rejected_request.policies.set([self.policy])
        ChangeRequestReview.objects.create(
            change_request=rejected_request, reviewer=self.alice, status=ReviewStatusChoices.STATUS_REJECTED,
        )
        rejected_request.refresh_from_db()
        self.assertEqual(rejected_request.status, ChangeRequestStatusChoices.STATUS_REJECTED)

        response = self._get(export='', status=ChangeRequestStatusChoices.STATUS_REJECTED)
        body = response.content.decode()
        self.assertIn('Audit report rejected', body)
        self.assertNotIn('Audit report change', body)

    def test_merged_column_blank_until_actually_merged(self):
        self.assertEqual(self.change_request.merged_time(), None)

        self.branch.merged_time = timezone.now()
        self.branch.status = BranchStatusChoices.MERGED
        self.branch.save(update_merge_sync_fields=True)
        post_merge.send(sender=Branch, branch=self.branch, user=self.alice)

        self.change_request.refresh_from_db()
        self.assertEqual(self.change_request.status, ChangeRequestStatusChoices.STATUS_MERGED)
        self.assertEqual(self.change_request.merged_time(), self.branch.merged_time)
