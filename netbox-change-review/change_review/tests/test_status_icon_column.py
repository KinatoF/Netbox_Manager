"""
Verifies the per-status icon on the Change Requests list (ChangeRequestTable's
render_status()) - mirrors the icon already shown on a change request's own detail
page (views.ChangeRequestView's hero_icon), applied per row via the already-stored
`status` field rather than a live ChangeRequest.compliance() recomputation.
"""
from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone
from netbox_branching.choices import BranchStatusChoices
from netbox_branching.models import Branch
from netbox_branching.signals import post_merge

from ..choices import ChangeRequestStatusChoices, ReviewStatusChoices
from ..models import ChangeRequest, ChangeRequestReview

User = get_user_model()


class StatusIconColumnTestCase(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_superuser(username='status-icon-superuser', email='', password='x')

    def setUp(self):
        self.client = Client()
        self.client.force_login(self.user)

    def _list_response(self):
        return self.client.get(reverse('plugins:change_review:changerequest_list'))

    def test_needs_review_shows_the_clock_icon(self):
        branch = Branch.objects.create(name='status-icon-needs-review-branch')
        ChangeRequest.objects.create(branch=branch, title='status-icon-needs-review-branch')

        response = self._list_response()

        self.assertContains(response, 'mdi-clock-outline')

    def test_approved_shows_the_check_circle_icon(self):
        branch = Branch.objects.create(name='status-icon-approved-branch')
        change_request = ChangeRequest.objects.create(branch=branch, title='status-icon-approved-branch')
        ChangeRequest.objects.filter(pk=change_request.pk).update(status=ChangeRequestStatusChoices.STATUS_APPROVED)

        response = self._list_response()

        self.assertContains(response, 'mdi-check-circle')

    def test_rejected_shows_the_close_circle_icon(self):
        branch = Branch.objects.create(name='status-icon-rejected-branch')
        change_request = ChangeRequest.objects.create(branch=branch, title='status-icon-rejected-branch')
        ChangeRequestReview.objects.create(
            change_request=change_request, reviewer=self.user, status=ReviewStatusChoices.STATUS_REJECTED,
        )

        response = self._list_response()

        self.assertContains(response, 'mdi-close-circle')

    def test_merged_shows_the_check_decagram_icon(self):
        branch = Branch.objects.create(name='status-icon-merged-branch')
        ChangeRequest.objects.create(branch=branch, title='status-icon-merged-branch')
        branch.merged_time = timezone.now()
        branch.status = BranchStatusChoices.MERGED
        branch.save(update_merge_sync_fields=True)
        post_merge.send(sender=Branch, branch=branch, user=self.user)

        response = self._list_response()

        self.assertContains(response, 'mdi-check-decagram')
