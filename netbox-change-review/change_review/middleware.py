"""
Enforces that branch-aware models can only be created, changed, or deleted while a
netbox_branching Branch is active ("main" is protected), forcing changes through a
Branch and, in turn, a reviewed ChangeRequest before they can be merged back.

This complements netbox_branching's own BranchMiddleware (which populates
request.active_branch) and merge()'s can_merge gate (see merge_gate.py): together they
implement something close to a GitHub-style "protected branch" workflow for NetBox data.
"""
from django.contrib import messages
from django.http import HttpResponseRedirect, JsonResponse
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.utils.translation import gettext as _
from netbox_branching.utilities import is_api_request, supports_branching

from netbox.plugins import get_plugin_config
from netbox.views import generic

__all__ = (
    'RequireBranchMiddleware',
)

# The set of generic views through which NetBox data can be created, changed, or
# deleted. Read-only views (ObjectView, ObjectListView, ObjectChildrenView) are
# deliberately excluded, as are feature views (changelog, journal) which don't
# mutate the object itself.
MUTATING_VIEW_CLASSES = (
    generic.ObjectEditView,
    generic.ObjectDeleteView,
    generic.BulkImportView,
    generic.BulkEditView,
    generic.BulkRenameView,
    generic.BulkDeleteView,
)

PROTECTED_API_METHODS = ('POST', 'PUT', 'PATCH', 'DELETE')


class RequireBranchMiddleware:

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        return self.get_response(request)

    def process_view(self, request, view_func, view_args, view_kwargs):
        if not get_plugin_config('change_review', 'require_branch'):
            return None
        if getattr(request, 'active_branch', None):
            return None

        user = getattr(request, 'user', None)
        if user is None or not user.is_authenticated:
            return None
        if get_plugin_config('change_review', 'exempt_superusers') and user.is_superuser:
            return None

        api_request = is_api_request(request)
        model = self._get_target_model(view_func, api_request, request.method)
        if model is None or not supports_branching(model):
            return None

        message = _(
            'Direct changes to main are disabled for this object type. Create or '
            'activate a branch to make changes, then submit a change request for '
            'review before merging.'
        )

        if api_request:
            return JsonResponse({'detail': str(message)}, status=403)

        messages.error(request, message)
        referer = request.META.get('HTTP_REFERER')
        if referer and url_has_allowed_host_and_scheme(
            referer, allowed_hosts={request.get_host()}, require_https=request.is_secure()
        ):
            return HttpResponseRedirect(referer)
        return HttpResponseRedirect(reverse('plugins:netbox_branching:branch_list'))

    @staticmethod
    def _get_target_model(view_func, api_request, method):
        if api_request:
            if method not in PROTECTED_API_METHODS:
                return None
            view_class = getattr(view_func, 'cls', None)
        else:
            view_class = getattr(view_func, 'view_class', None)
            if view_class is None or not issubclass(view_class, MUTATING_VIEW_CLASSES):
                return None

        queryset = getattr(view_class, 'queryset', None)
        return queryset.model if queryset is not None else None
