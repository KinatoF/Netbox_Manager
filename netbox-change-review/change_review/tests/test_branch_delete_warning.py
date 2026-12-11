"""
Verifies that deleting a branch which still has a change request attached shows an
explicit warning naming that change request, instead of silently taking it down too -
see branch_delete_warning.BranchDeleteWarningMiddleware/BranchDeleteWarningView.
"""
from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse
from netbox_branching.models import Branch

from ..branch_delete_warning import ACK_PARAM
from ..models import ChangeRequest

User = get_user_model()


class BranchDeleteWarningTestCase(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_superuser(username='delete-warning-superuser', email='', password='x')

    def setUp(self):
        self.client = Client()
        self.client.force_login(self.user)

    def _delete_url(self, branch):
        return reverse('plugins:netbox_branching:branch_delete', kwargs={'pk': branch.pk})

    def _warning_url(self, branch):
        return reverse('plugins:netbox_branching:branch_delete_warning', kwargs={'pk': branch.pk})

    def test_delete_redirects_to_the_warning_when_a_change_request_exists(self):
        branch = Branch.objects.create(name='warn-redirect-branch')
        ChangeRequest.objects.create(branch=branch, title='Warn redirect CR')

        response = self.client.get(self._delete_url(branch))

        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.get('Location').startswith(self._warning_url(branch)))

    def test_delete_is_untouched_when_no_change_request_exists(self):
        branch = Branch.objects.create(name='warn-untouched-branch')

        response = self.client.get(self._delete_url(branch))

        self.assertEqual(response.status_code, 200)

    def test_warning_page_names_the_change_request(self):
        branch = Branch.objects.create(name='warn-names-branch')
        ChangeRequest.objects.create(branch=branch, title='Warn-names CR title')

        response = self.client.get(self._warning_url(branch))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Warn-names CR title')

    def test_warning_page_redirects_straight_through_without_a_change_request(self):
        # A stale/bookmarked link to the warning page for a branch that no longer has
        # one (e.g. the change request was separately deleted since).
        branch = Branch.objects.create(name='warn-stale-branch')

        response = self.client.get(self._warning_url(branch))

        self.assertEqual(response.status_code, 302)
        self.assertIn(ACK_PARAM, response.get('Location'))

    def test_acknowledged_url_skips_the_warning(self):
        branch = Branch.objects.create(name='warn-ack-branch')
        ChangeRequest.objects.create(branch=branch, title='Warn-ack CR')

        response = self.client.get(f'{self._delete_url(branch)}?{ACK_PARAM}=1')

        self.assertEqual(response.status_code, 200)

    def test_htmx_delete_redirects_to_the_warning_as_a_modal_fragment(self):
        branch = Branch.objects.create(name='warn-htmx-branch')
        ChangeRequest.objects.create(branch=branch, title='Warn-htmx CR')

        response = self.client.get(self._delete_url(branch), HTTP_HX_REQUEST='true', follow=True)

        self.assertContains(response, 'Warn-htmx CR')
        self.assertContains(response, 'Yes, delete both')

    def test_full_flow_confirming_through_the_warning_deletes_both(self):
        branch = Branch.objects.create(name='warn-full-flow-branch')
        change_request = ChangeRequest.objects.create(branch=branch, title='Warn full-flow CR')

        # 1. Opening "Delete" on the branch lands on the warning.
        opened = self.client.get(self._delete_url(branch))
        self.assertEqual(opened.status_code, 302)

        # 2. The warning's own page is reachable and names the change request.
        warning = self.client.get(opened.get('Location'))
        self.assertContains(warning, 'Warn full-flow CR')

        # 3. "Yes, delete both" leads to the real confirmation (ack param set).
        confirm = self.client.get(f'{self._delete_url(branch)}?{ACK_PARAM}=1')
        self.assertEqual(confirm.status_code, 200)

        # 4. Confirming that form actually deletes the branch (and, as already covered
        # by Django's own FK CASCADE, its change request along with it).
        self.client.post(f'{self._delete_url(branch)}?{ACK_PARAM}=1', data={'confirm': True})

        self.assertFalse(Branch.objects.filter(pk=branch.pk).exists())
        self.assertFalse(ChangeRequest.objects.filter(pk=change_request.pk).exists())
