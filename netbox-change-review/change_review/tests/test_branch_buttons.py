"""
Verifies the "Create/View Change Request" button on a netbox_branching Branch's detail
page - template_content.BranchChangeRequestPanel.buttons() - lives in the page's own top
action row (alongside Activate/Sync/Merge/Edit/Delete), not just inside the right_page()
info panel, which it used to be the only place to find it.
"""
from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse
from netbox_branching.models import Branch

from ..models import ChangeRequest

User = get_user_model()


class BranchButtonsTestCase(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_superuser(username='branch-buttons-superuser', email='', password='x')

    def setUp(self):
        self.client = Client()
        self.client.force_login(self.user)

    def _branch_url(self, branch):
        return reverse('plugins:netbox_branching:branch', kwargs={'pk': branch.pk})

    def test_shows_create_button_when_no_change_request_exists(self):
        branch = Branch.objects.create(name='branch-buttons-none')

        response = self.client.get(self._branch_url(branch))

        self.assertContains(response, 'Create Change Request')
        self.assertContains(
            response,
            f'{reverse("plugins:change_review:changerequest_add")}?branch={branch.pk}',
        )
        self.assertNotContains(response, 'View Change Request')

    def test_shows_view_button_when_a_change_request_exists(self):
        branch = Branch.objects.create(name='branch-buttons-exists')
        change_request = ChangeRequest.objects.create(branch=branch, title='branch-buttons-exists')

        response = self.client.get(self._branch_url(branch))

        self.assertContains(response, 'View Change Request')
        self.assertContains(response, change_request.get_absolute_url())
        self.assertNotContains(response, 'Create Change Request')

    def test_button_appears_in_the_top_controls_not_only_the_side_panel(self):
        branch = Branch.objects.create(name='branch-buttons-position')

        response = self.client.get(self._branch_url(branch))
        html = response.content.decode()

        controls_start = html.index('btn-list justify-content-end')
        panel_start = html.index('Change Request</h5>')

        self.assertLess(controls_start, panel_start)
        self.assertIn('Create Change Request', html[:panel_start])
