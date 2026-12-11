"""
Warns before deleting a branch that still has a change request attached, instead of
letting it go straight through.

netbox_branching's own generic delete confirmation does technically list the change
request as a "dependent object" that will also be deleted - Django's deletion collector
picks it up correctly, since ChangeRequest.branch is a CASCADE-on-delete FK onto Branch
- but that notice sits inside a collapsed accordion item ("1 change request"), easy to
miss next to the ordinary "are you sure?" every delete confirmation shows. Deleting a
change request this way is permanent and takes its full review history with it, unlike
deleting the change request on its own (which never touches the branch - FK CASCADE
only runs that one direction), so this is worth a harder stop than the generic
wording gives it.

BranchDeleteWarningMiddleware intercepts the GET that would otherwise render
netbox_branching's own confirmation (full page or htmx modal) and, only when the
branch actually has a change request attached, redirects to BranchDeleteWarningView
instead - a plain-language warning naming that change request, with its own "Yes,
delete both" continuing to the real confirmation (carrying a query parameter so this
doesn't loop). A branch with no change request is completely unaffected: the
middleware is a no-op and netbox_branching's own confirmation renders exactly as
before.

Registered onto netbox_branching's own Branch model via the public register_model_view()
extension point, the same way branch_activating.BranchActivatingView is - this plugin
can't add templates or views to netbox_branching's own package directly.
"""
from django.contrib.auth.mixins import LoginRequiredMixin, PermissionRequiredMixin
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.generic import View
from netbox_branching.models import Branch
from netbox_branching.views import BranchDeleteView

from utilities.htmx import htmx_partial
from utilities.views import register_model_view

from .models import ChangeRequest

__all__ = (
    'BranchDeleteWarningMiddleware',
    'BranchDeleteWarningView',
)

# Carried on the real delete URL once the warning has been shown (and "Yes, delete
# both" clicked), so this doesn't redirect to the warning a second time.
ACK_PARAM = 'change_request_ack'


@register_model_view(Branch, name='delete_warning', path='delete-warning')
class BranchDeleteWarningView(LoginRequiredMixin, PermissionRequiredMixin, View):
    permission_required = 'netbox_branching.delete_branch'

    def get(self, request, pk):
        branch = get_object_or_404(Branch.objects.all(), pk=pk)
        continue_url = self._continue_url(request, pk)

        try:
            change_request = branch.change_request
        except ChangeRequest.DoesNotExist:
            # Nothing to warn about (reached directly, e.g. a stale link) - go
            # straight to the real confirmation.
            return redirect(continue_url)

        context = {
            'branch': branch,
            'change_request': change_request,
            'continue_url': continue_url,
        }
        if htmx_partial(request):
            return render(request, 'change_review/branch_delete_warning_modal.html', context)
        return render(request, 'change_review/branch_delete_warning.html', context)

    @staticmethod
    def _continue_url(request, pk):
        params = request.GET.copy()
        params[ACK_PARAM] = '1'
        delete_url = reverse('plugins:netbox_branching:branch_delete', kwargs={'pk': pk})
        return f'{delete_url}?{params.urlencode()}'


class BranchDeleteWarningMiddleware:

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        return self.get_response(request)

    def process_view(self, request, view_func, view_args, view_kwargs):
        if request.method != 'GET' or ACK_PARAM in request.GET:
            return None

        if getattr(view_func, 'view_class', None) is not BranchDeleteView:
            return None

        pk = view_kwargs.get('pk')
        if not ChangeRequest.objects.filter(branch_id=pk).exists():
            return None

        params = request.GET.copy()
        warning_url = reverse('plugins:netbox_branching:branch_delete_warning', kwargs={'pk': pk})
        return redirect(f'{warning_url}?{params.urlencode()}')
