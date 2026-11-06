"""
Verifies the change request page's live merge-progress indicator - see
views.ChangeRequestView.get_extra_context()'s merge_in_progress/merge_failed/
last_merge_job, and the self-polling #cr-hero card in templates/change_review/
changerequest.html (hx-get/hx-trigger="every 2s"/hx-select, dropped once the branch
leaves the Merging status so polling stops on its own).
"""
import uuid

from django.contrib.auth import get_user_model
from django.contrib.contenttypes.models import ContentType
from django.test import Client, TestCase
from django.utils import timezone
from netbox_branching.choices import BranchStatusChoices
from netbox_branching.models import Branch

from core.choices import JobStatusChoices
from core.models import Job

from ..choices import ChangeRequestStatusChoices
from ..models import ChangeRequest

User = get_user_model()


class MergeProgressTestCase(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.superuser = User.objects.create_superuser(username='merge-progress-superuser', email='', password='x')
        cls.branch = Branch.objects.create(name='merge-progress-branch')
        cls.change_request = ChangeRequest.objects.create(branch=cls.branch, title='Merge progress change')

    def setUp(self):
        self.client = Client()
        self.client.force_login(self.superuser)

    def _get(self):
        return self.client.get(self.change_request.get_absolute_url())

    def test_normal_state_does_not_poll(self):
        response = self._get()
        body = response.content.decode()
        self.assertIn('id="cr-hero"', body)
        self.assertNotIn('hx-trigger', body)
        self.assertNotIn('Merging...', body)

    def test_merging_state_polls_and_shows_progress(self):
        self.branch.status = BranchStatusChoices.MERGING
        self.branch.save(update_merge_sync_fields=True)

        response = self._get()
        body = response.content.decode()
        self.assertIn('hx-trigger="every 2s"', body)
        self.assertIn('hx-select="#cr-hero"', body)
        self.assertIn('Merging...', body)

    def test_merge_failed_banner_shown(self):
        job = Job.objects.create(
            object_type=ContentType.objects.get_for_model(Branch),
            object_id=self.branch.pk,
            name='Merge branch',
            status=JobStatusChoices.STATUS_FAILED,
            started=timezone.now(),
            completed=timezone.now(),
            user=self.superuser,
            job_id=uuid.uuid4(),
        )

        response = self._get()
        body = response.content.decode()
        self.assertIn('The last merge attempt failed', body)
        self.assertIn(job.get_absolute_url(), body)

    def test_merge_failed_banner_not_shown_for_other_job_names(self):
        Job.objects.create(
            object_type=ContentType.objects.get_for_model(Branch),
            object_id=self.branch.pk,
            name='Provision branch',
            status=JobStatusChoices.STATUS_FAILED,
            started=timezone.now(),
            completed=timezone.now(),
            user=self.superuser,
            job_id=uuid.uuid4(),
        )

        response = self._get()
        self.assertNotIn('The last merge attempt failed', response.content.decode())

    def test_merge_failed_banner_not_shown_once_merged(self):
        Job.objects.create(
            object_type=ContentType.objects.get_for_model(Branch),
            object_id=self.branch.pk,
            name='Merge branch',
            status=JobStatusChoices.STATUS_FAILED,
            started=timezone.now(),
            completed=timezone.now(),
            user=self.superuser,
            job_id=uuid.uuid4(),
        )
        self.change_request.status = ChangeRequestStatusChoices.STATUS_MERGED
        self.change_request.save()

        response = self._get()
        self.assertNotIn('The last merge attempt failed', response.content.decode())
