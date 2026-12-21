"""
Verifies the "Syncing your branch..." interstitial shown after triggering a branch
sync - see branch_syncing.BranchSyncingView/RedirectToSyncingMiddleware - the same
kind of live "it's working" page already shown after creating a branch (see
branch_activating.py), instead of redirecting straight back to a branch page that
gives no indication the sync is still running until a manual reload.
"""
import uuid

from django.contrib.auth import get_user_model
from django.contrib.contenttypes.models import ContentType
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone
from netbox_branching.choices import BranchStatusChoices
from netbox_branching.models import Branch

from core.choices import JobStatusChoices
from core.models import Job

User = get_user_model()


class BranchSyncingViewTestCase(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.superuser = User.objects.create_superuser(username='syncing-superuser', email='', password='x')

    def setUp(self):
        self.client = Client()
        self.client.force_login(self.superuser)
        self.branch = Branch.objects.create(name=f'syncing-branch-{self._testMethodName}')

    def _syncing_url(self):
        return reverse('plugins:netbox_branching:branch_syncing', kwargs={'pk': self.branch.pk})

    def test_syncing_status_shows_the_interstitial(self):
        self.branch.status = BranchStatusChoices.SYNCING
        self.branch.save(update_merge_sync_fields=True)

        response = self.client.get(self._syncing_url())

        self.assertEqual(response.status_code, 200)
        body = response.content.decode()
        self.assertIn('Syncing your branch', body)
        self.assertIn('hx-trigger="every 1s"', body)

    def test_pending_sync_job_shows_the_interstitial_before_status_catches_up(self):
        # Regression test: netbox_branching only flips branch.status to Syncing from
        # *inside* the job's own run(), once a worker actually picks it up - but
        # Job.enqueue() creates the Job row (status=pending) synchronously in the same
        # request that redirects here right after "Sync" is submitted. That first page
        # load - while branch.status still reads whatever it was before (e.g. Ready) -
        # must already poll, or a user who doesn't reload again during the brief
        # window where branch.status actually says Syncing never sees this live at all.
        self.assertNotEqual(self.branch.status, BranchStatusChoices.SYNCING)
        Job.objects.create(
            object_type=ContentType.objects.get_for_model(Branch),
            object_id=self.branch.pk,
            name='Sync branch',
            status=JobStatusChoices.STATUS_PENDING,
            user=self.superuser,
            job_id=uuid.uuid4(),
        )

        response = self.client.get(self._syncing_url())

        self.assertEqual(response.status_code, 200)
        self.assertIn('Syncing your branch', response.content.decode())

    def test_not_syncing_redirects_to_the_branch_page(self):
        response = self.client.get(self._syncing_url())

        self.assertRedirects(response, self.branch.get_absolute_url())

    def test_completed_sync_job_does_not_poll(self):
        Job.objects.create(
            object_type=ContentType.objects.get_for_model(Branch),
            object_id=self.branch.pk,
            name='Sync branch',
            status=JobStatusChoices.STATUS_COMPLETED,
            started=timezone.now(),
            completed=timezone.now(),
            user=self.superuser,
            job_id=uuid.uuid4(),
        )

        response = self.client.get(self._syncing_url())

        self.assertRedirects(response, self.branch.get_absolute_url())

    def test_pending_job_of_another_kind_does_not_poll(self):
        Job.objects.create(
            object_type=ContentType.objects.get_for_model(Branch),
            object_id=self.branch.pk,
            name='Provision branch',
            status=JobStatusChoices.STATUS_PENDING,
            user=self.superuser,
            job_id=uuid.uuid4(),
        )

        response = self.client.get(self._syncing_url())

        self.assertRedirects(response, self.branch.get_absolute_url())


class RedirectToSyncingMiddlewareTestCase(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.superuser = User.objects.create_superuser(username='syncing-mw-superuser', email='', password='x')

    def setUp(self):
        self.client = Client()
        self.client.force_login(self.superuser)

    def test_submitting_sync_redirects_to_the_interstitial(self):
        branch = Branch.objects.create(name='syncing-mw-branch', status=BranchStatusChoices.READY)

        response = self.client.post(
            reverse('plugins:netbox_branching:branch_sync', kwargs={'pk': branch.pk}),
        )

        self.assertRedirects(
            response,
            reverse('plugins:netbox_branching:branch_syncing', kwargs={'pk': branch.pk}),
            fetch_redirect_response=False,
        )
        self.assertTrue(branch.jobs.filter(name='Sync branch').exists())

    def test_a_rejected_sync_attempt_is_left_alone(self):
        # Sync is only valid from Ready - submitting it against a branch in the wrong
        # state never enqueues anything, so there's nothing to show an interstitial
        # for; netbox_branching's own form re-render (200, not a redirect) should be
        # left completely untouched.
        branch = Branch.objects.create(name='syncing-mw-rejected-branch', status=BranchStatusChoices.NEW)

        response = self.client.post(
            reverse('plugins:netbox_branching:branch_sync', kwargs={'pk': branch.pk}),
        )

        self.assertEqual(response.status_code, 200)
        self.assertFalse(branch.jobs.filter(name='Sync branch').exists())
