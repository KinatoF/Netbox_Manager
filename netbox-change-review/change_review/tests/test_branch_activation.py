"""
Verifies that creating a branch switches the user onto it - see
branch_activation.ActivateCreatedBranchMiddleware.
"""
from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from netbox_branching.choices import BranchStatusChoices
from netbox_branching.models import Branch

User = get_user_model()


class ActivateCreatedBranchMiddlewareTestCase(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_superuser(username='activate-branch-superuser', email='', password='x')

    def setUp(self):
        self.client = Client()
        self.client.force_login(self.user)

    def test_creating_a_branch_redirects_to_the_activating_interstitial(self):
        # A freshly created branch is never ready yet (provisioning is an
        # asynchronous job) - see test_branch_activating.py for what happens there.
        response = self.client.post('/plugins/branching/branches/add/', data={'name': 'activation-test-branch'})

        branch = Branch.objects.get(name='activation-test-branch')
        self.assertEqual(response.status_code, 302)
        self.assertEqual(
            response.get('Location'),
            f'/plugins/branching/branches/{branch.pk}/activating/',
        )

    def test_activates_even_when_the_add_button_s_return_url_redirects_elsewhere(self):
        # Regression test: NetBox's own "+ Add" button (utilities/templates/buttons/
        # add.html) appends ?return_url=<the list you came from> to this form's link,
        # and GetReturnURLMixin prefers that over the new branch's own page - so the
        # standard way of getting here redirects back to the branch list by default.
        # Detecting creation via a signal rather than the redirect target, and
        # overriding that redirect, is what makes this still work.
        response = self.client.post(
            '/plugins/branching/branches/add/?return_url=/plugins/branching/branches/',
            data={'name': 'activation-test-returnurl-branch', 'return_url': '/plugins/branching/branches/'},
        )

        branch = Branch.objects.get(name='activation-test-returnurl-branch')
        self.assertEqual(response.status_code, 302)
        self.assertEqual(
            response.get('Location'),
            f'/plugins/branching/branches/{branch.pk}/activating/',
        )

    def test_following_the_redirect_actually_activates_the_branch_once_ready(self):
        # End-to-end: the activation query param is only half the story - it has to
        # survive netbox_branching's own BranchMiddleware, which runs *after* this
        # plugin's (PLUGINS lists netbox_branching first) and would otherwise be free
        # to overwrite a cookie set directly on the response from stale pre-request
        # state. Using netbox_branching's own ?_branch= activation mechanism sidesteps
        # that entirely, since it resolves and applies within that one middleware pass.
        response = self.client.post('/plugins/branching/branches/add/', data={'name': 'activation-test-e2e-branch'})
        branch = Branch.objects.get(name='activation-test-e2e-branch')
        branch.status = BranchStatusChoices.READY
        branch.save(update_merge_sync_fields=True)

        # Follow the interstitial's own htmx poll through to the final activation URL.
        interstitial = self.client.get(response.get('Location'), HTTP_HX_REQUEST='true')
        follow_up = self.client.get(interstitial.get('HX-Redirect'))

        self.assertEqual(follow_up.cookies['active_branch'].value, branch.schema_id)

    def test_editing_a_branch_does_not_activate_it(self):
        branch = Branch.objects.create(name='activation-test-edit-branch')

        response = self.client.post(
            f'/plugins/branching/branches/{branch.pk}/edit/',
            data={'name': 'activation-test-edit-branch', 'description': 'edited'},
        )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.get('Location'), branch.get_absolute_url())

    def test_create_and_add_another_is_untouched(self):
        response = self.client.post(
            '/plugins/branching/branches/add/',
            data={'name': 'activation-test-addanother-branch', '_addanother': '1'},
        )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.get('Location'), '/plugins/branching/branches/add/')

    def test_failed_submission_does_not_activate_anything(self):
        response = self.client.post('/plugins/branching/branches/add/', data={})

        self.assertEqual(response.status_code, 200)

    def test_get_request_is_untouched(self):
        response = self.client.get('/plugins/branching/branches/add/')

        self.assertEqual(response.status_code, 200)
