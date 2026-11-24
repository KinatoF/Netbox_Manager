"""
Verifies the "preparing your branch" interstitial a just-created, not-yet-ready branch
redirects to - see branch_activating.BranchActivatingView.
"""
from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse
from netbox_branching.choices import BranchStatusChoices
from netbox_branching.models import Branch

User = get_user_model()


class BranchActivatingViewTestCase(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_superuser(username='activating-view-superuser', email='', password='x')
        cls.branch = Branch.objects.create(name='activating-view-branch')

    def setUp(self):
        self.client = Client()
        self.client.force_login(self.user)

    def _url(self):
        return reverse('plugins:netbox_branching:branch_activating', kwargs={'pk': self.branch.pk})

    def test_shows_the_polling_interstitial_while_not_ready(self):
        response = self.client.get(self._url())

        self.assertEqual(response.status_code, 200)
        body = response.content.decode()
        self.assertIn('id="branch-activating"', body)
        self.assertIn('hx-trigger="every 1s"', body)

    def test_htmx_poll_keeps_polling_while_not_ready(self):
        response = self.client.get(self._url(), HTTP_HX_REQUEST='true')

        self.assertEqual(response.status_code, 200)
        self.assertNotIn('HX-Redirect', response)

    def test_htmx_poll_redirects_once_ready(self):
        self.branch.status = BranchStatusChoices.READY
        self.branch.save(update_merge_sync_fields=True)

        response = self.client.get(self._url(), HTTP_HX_REQUEST='true')

        self.assertEqual(
            response.get('HX-Redirect'),
            f'{self.branch.get_absolute_url()}?_branch={self.branch.schema_id}',
        )

    def test_plain_navigation_redirects_once_ready(self):
        self.branch.status = BranchStatusChoices.READY
        self.branch.save(update_merge_sync_fields=True)

        response = self.client.get(self._url())

        self.assertEqual(response.status_code, 302)
        self.assertEqual(
            response.get('Location'),
            f'{self.branch.get_absolute_url()}?_branch={self.branch.schema_id}',
        )
