from unittest.mock import patch

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.messages.storage.fallback import FallbackStorage
from django.contrib.sessions.backends.db import SessionStore
from django.http import JsonResponse
from django.test import Client, RequestFactory, TestCase

from dcim.models import Site
from dcim.views import SiteEditView

from ..middleware import RequireBranchMiddleware

User = get_user_model()


def require_branch(**overrides):
    """Temporarily override change_review plugin settings for a test."""
    values = {'require_branch': True, 'exempt_superusers': True, **overrides}
    return patch.dict(settings.PLUGINS_CONFIG['change_review'], values)


class RequireBranchMiddlewareTestCase(TestCase):
    """
    Exercises RequireBranchMiddleware.process_view() directly against a constructed
    request, rather than through a real Branch (whose schema provisioning is an async
    background job outside the scope of this unit test).
    """

    @classmethod
    def setUpTestData(cls):
        cls.factory = RequestFactory()
        cls.user = User.objects.create_user(username='regular')
        cls.superuser = User.objects.create_superuser(username='root', email='', password='x')

    def setUp(self):
        self.middleware = RequireBranchMiddleware(get_response=lambda request: None)

    def _view_func(self, view_class):
        func = lambda *a, **kw: None  # noqa: E731
        func.view_class = view_class
        return func

    def _request(self, user, active_branch=None):
        request = self.factory.post('/dcim/sites/add/')
        request.user = user
        request.active_branch = active_branch
        request.session = SessionStore()
        request._messages = FallbackStorage(request)
        return request

    def test_disabled_by_default(self):
        # require_branch defaults to False - the middleware should be a no-op.
        request = self._request(self.user)
        result = self.middleware.process_view(request, self._view_func(SiteEditView), [], {})
        self.assertIsNone(result)

    def test_blocks_mutating_view_with_no_active_branch(self):
        with require_branch():
            request = self._request(self.user)
            result = self.middleware.process_view(request, self._view_func(SiteEditView), [], {})
        self.assertIsNotNone(result)
        self.assertEqual(result.status_code, 302)

    def test_allows_mutating_view_with_active_branch(self):
        with require_branch():
            request = self._request(self.user, active_branch=object())
            result = self.middleware.process_view(request, self._view_func(SiteEditView), [], {})
        self.assertIsNone(result)

    def test_ignores_read_only_views(self):
        from dcim.views import SiteView
        with require_branch():
            request = self._request(self.user)
            result = self.middleware.process_view(request, self._view_func(SiteView), [], {})
        self.assertIsNone(result)

    def test_superuser_exempt_by_default(self):
        with require_branch():
            request = self._request(self.superuser)
            result = self.middleware.process_view(request, self._view_func(SiteEditView), [], {})
        self.assertIsNone(result)

    def test_superuser_blocked_when_not_exempt(self):
        with require_branch(exempt_superusers=False):
            request = self._request(self.superuser)
            result = self.middleware.process_view(request, self._view_func(SiteEditView), [], {})
        self.assertIsNotNone(result)

    def test_api_request_blocked_with_json_response(self):
        with require_branch():
            request = self.factory.post('/api/dcim/sites/')
            request.user = self.user
            request.active_branch = None
            func = lambda *a, **kw: None  # noqa: E731
            func.cls = type('FakeViewSet', (), {'queryset': Site.objects.all()})
            result = self.middleware.process_view(request, func, [], {})
        self.assertIsInstance(result, JsonResponse)
        self.assertEqual(result.status_code, 403)

    def test_unrelated_model_not_gated(self):
        # A model for which netbox_branching doesn't track changes (e.g. its own
        # Branch model) should never be gated by this middleware.
        from netbox_branching.views import BranchEditView
        with require_branch():
            request = self._request(self.user)
            result = self.middleware.process_view(request, self._view_func(BranchEditView), [], {})
        self.assertIsNone(result)


class RequireBranchMiddlewareIntegrationTestCase(TestCase):
    """
    A lighter end-to-end smoke test confirming the middleware is actually wired up and
    reachable through a real request, without needing a provisioned Branch.
    """

    @classmethod
    def setUpTestData(cls):
        cls.superuser = User.objects.create_superuser(username='root2', email='', password='x')

    def test_direct_site_creation_blocked_end_to_end(self):
        client = Client()
        client.force_login(self.superuser)
        with require_branch(exempt_superusers=False):
            response = client.post('/dcim/sites/add/', data={
                'name': 'Blocked Site', 'slug': 'blocked-site', 'status': 'active',
            })
        self.assertEqual(response.status_code, 302)
        self.assertFalse(Site.objects.filter(slug='blocked-site').exists())
