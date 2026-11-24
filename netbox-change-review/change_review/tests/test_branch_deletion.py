"""
Verifies that deleting the branch you're currently on succeeds in one confirmation - see
branch_deletion.AutoDeactivateForBranchDeleteMiddleware.
"""
from types import SimpleNamespace

from django.contrib.auth import get_user_model
from django.contrib.messages.storage.fallback import FallbackStorage
from django.contrib.sessions.backends.db import SessionStore
from django.test import Client, RequestFactory, TestCase
from netbox_branching.choices import BranchStatusChoices
from netbox_branching.models import Branch
from netbox_branching.views import BranchDeleteView

from ..branch_deletion import AutoDeactivateForBranchDeleteMiddleware

User = get_user_model()


class AutoDeactivateForBranchDeleteMiddlewareTestCase(TestCase):
    """
    Exercises process_view() directly against a constructed request, rather than through
    a real Branch (whose schema provisioning is an async background job outside the
    scope of this unit test).
    """

    @classmethod
    def setUpTestData(cls):
        cls.factory = RequestFactory()
        cls.user = User.objects.create_user(username='delete-branch-user')

    def setUp(self):
        self.middleware = AutoDeactivateForBranchDeleteMiddleware(get_response=lambda request: None)

    def _view_func(self, view_class):
        func = lambda *a, **kw: None  # noqa: E731
        func.view_class = view_class
        return func

    def _request(self, path, method='get', active_branch=None):
        request = getattr(self.factory, method)(path)
        request.user = self.user
        request.active_branch = active_branch
        request.session = SessionStore()
        request._messages = FallbackStorage(request)
        return request

    def test_redirects_get_for_the_active_branch_with_deactivation_param(self):
        branch = SimpleNamespace(pk=1)
        request = self._request('/plugins/branching/branches/1/delete/', active_branch=branch)

        result = self.middleware.process_view(request, self._view_func(BranchDeleteView), [], {'pk': 1})

        self.assertIsNotNone(result)
        self.assertEqual(result.status_code, 302)
        self.assertEqual(result.get('Location'), '/plugins/branching/branches/1/delete/?_branch=')

    def test_preserves_other_query_params(self):
        branch = SimpleNamespace(pk=1)
        request = self._request(
            '/plugins/branching/branches/1/delete/?return_url=/plugins/branching/branches/', active_branch=branch,
        )

        result = self.middleware.process_view(request, self._view_func(BranchDeleteView), [], {'pk': 1})

        self.assertIn('return_url=', result.get('Location'))
        self.assertIn('_branch=', result.get('Location'))

    def test_leaves_alone_when_branch_already_being_deactivated(self):
        branch = SimpleNamespace(pk=1)
        request = self._request('/plugins/branching/branches/1/delete/?_branch=', active_branch=branch)

        result = self.middleware.process_view(request, self._view_func(BranchDeleteView), [], {'pk': 1})

        self.assertIsNone(result)

    def test_leaves_alone_when_no_branch_is_active(self):
        request = self._request('/plugins/branching/branches/1/delete/', active_branch=None)

        result = self.middleware.process_view(request, self._view_func(BranchDeleteView), [], {'pk': 1})

        self.assertIsNone(result)

    def test_leaves_alone_when_deleting_a_different_branch(self):
        active_branch = SimpleNamespace(pk=2)
        request = self._request('/plugins/branching/branches/1/delete/', active_branch=active_branch)

        result = self.middleware.process_view(request, self._view_func(BranchDeleteView), [], {'pk': 1})

        self.assertIsNone(result)

    def test_leaves_alone_unrelated_delete_views(self):
        from dcim.views import SiteDeleteView
        branch = SimpleNamespace(pk=1)
        request = self._request('/dcim/sites/1/delete/', active_branch=branch)

        result = self.middleware.process_view(request, self._view_func(SiteDeleteView), [], {'pk': 1})

        self.assertIsNone(result)

    def test_leaves_alone_post_requests(self):
        branch = SimpleNamespace(pk=1)
        request = self._request('/plugins/branching/branches/1/delete/', method='post', active_branch=branch)

        result = self.middleware.process_view(request, self._view_func(BranchDeleteView), [], {'pk': 1})

        self.assertIsNone(result)


class AutoDeactivateForBranchDeleteIntegrationTestCase(TestCase):
    """
    End-to-end: confirms that deleting the active branch actually succeeds, rather than
    hitting netbox_branching's own "The active branch cannot be deleted" guard.
    """

    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_superuser(username='delete-branch-superuser', email='', password='x')

    def setUp(self):
        self.client = Client()
        self.client.force_login(self.user)

    def _activate(self, branch):
        response = self.client.get(f'{branch.get_absolute_url()}?_branch={branch.schema_id}')
        self.assertEqual(response.cookies['active_branch'].value, branch.schema_id)

    def test_opening_delete_for_the_active_branch_deactivates_it_first(self):
        branch = Branch.objects.create(name='deletion-test-branch')
        branch.status = BranchStatusChoices.READY
        branch.save(update_merge_sync_fields=True)
        self._activate(branch)

        response = self.client.get(f'/plugins/branching/branches/{branch.pk}/delete/')

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.get('Location'), f'/plugins/branching/branches/{branch.pk}/delete/?_branch=')

        # Following that redirect is what actually clears the cookie, same as clicking
        # netbox_branching's own "Deactivate" button would.
        follow_up = self.client.get(response.get('Location'))
        self.assertEqual(follow_up.status_code, 200)
        self.assertEqual(self.client.cookies['active_branch'].value, '')

    def test_deletion_succeeds_end_to_end(self):
        branch = Branch.objects.create(name='deletion-test-e2e-branch')
        branch.status = BranchStatusChoices.READY
        branch.save(update_merge_sync_fields=True)
        self._activate(branch)

        # Open the confirmation (deactivates), then confirm the deletion - exactly the
        # two requests a browser makes for one click on "Delete".
        confirm = self.client.get(f'/plugins/branching/branches/{branch.pk}/delete/')
        self.client.get(confirm.get('Location'))
        response = self.client.post(f'/plugins/branching/branches/{branch.pk}/delete/', data={'confirm': True})

        # A refused deletion (the bug being fixed here) redirects back to the branch's
        # own (still-existing) page; a real deletion redirects to the branch list.
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.get('Location'), '/plugins/branching/branches/')
        self.assertFalse(Branch.objects.filter(pk=branch.pk).exists())

    def test_deleting_a_different_branch_is_unaffected(self):
        active_branch = Branch.objects.create(name='deletion-test-active-branch')
        active_branch.status = BranchStatusChoices.READY
        active_branch.save(update_merge_sync_fields=True)
        self._activate(active_branch)

        other_branch = Branch.objects.create(name='deletion-test-other-branch')

        response = self.client.get(f'/plugins/branching/branches/{other_branch.pk}/delete/')

        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.client.cookies['active_branch'].value, active_branch.schema_id)
