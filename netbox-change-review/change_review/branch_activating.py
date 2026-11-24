"""
A lightweight interstitial shown right after creating a branch (see
branch_activation.ActivateCreatedBranchMiddleware), registered onto netbox_branching's
own Branch model via the public register_model_view() extension point - this plugin
can't modify netbox_branching's own templates or views directly (separate package).

Without this, a user redirected straight to a still-Provisioning branch's own page
with netbox_branching's `?_branch=` activation query parameter sees it fail silently
(an explicit "not ready" message, falling back to main - see that module's own
docstring for why), with no indication that anything will change without a manual
reload once provisioning actually finishes. This polls (htmx, every second) until the
branch becomes ready, then redirects to that same `?_branch=` URL - which succeeds
this time, since the branch is actually ready by then.
"""
from django.contrib.auth.mixins import LoginRequiredMixin, PermissionRequiredMixin
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.generic import View
from netbox_branching.constants import QUERY_PARAM
from netbox_branching.models import Branch

from utilities.views import register_model_view

__all__ = (
    'BranchActivatingView',
)


@register_model_view(Branch, name='activating', path='activating')
class BranchActivatingView(LoginRequiredMixin, PermissionRequiredMixin, View):
    permission_required = 'netbox_branching.view_branch'

    def get(self, request, pk):
        branch = get_object_or_404(Branch.objects.all(), pk=pk)
        target_url = f'{branch.get_absolute_url()}?{QUERY_PARAM}={branch.schema_id}'

        if branch.ready:
            if request.htmx:
                return HttpResponse(headers={'HX-Redirect': target_url})
            return redirect(target_url)

        return render(request, 'change_review/branch_activating.html', {
            'branch': branch,
        })
