"""
Shows the same kind of live "it's working" interstitial after triggering a branch sync
as after creating a branch (see branch_activating.py), instead of redirecting straight
back to a branch page that gives no indication the sync (a background job) is still
running until a manual reload.

Registered onto netbox_branching's own Branch model via the public
register_model_view() extension point - this plugin can't modify netbox_branching's
own views or templates directly (separate package).

branch.status only flips to Syncing from *inside* the job's own run() - once a worker
actually picks it up - but netbox_branching's own BranchSyncView enqueues the job and
redirects back to the branch's own page in the same request, before any worker has
necessarily touched it. Relying on branch.status alone would leave a gap - however
brief - where the very first page load has nothing to poll on yet: the same race
views.ChangeRequestView's own merge-progress detection was built to close for merges
(see that module's docstring) - checking for a pending/running Job applies here too,
just a "Sync branch" Job instead of a "Merge branch" one.
"""
from django.contrib.auth.mixins import LoginRequiredMixin, PermissionRequiredMixin
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.generic import View
from netbox_branching.choices import BranchStatusChoices
from netbox_branching.models import Branch
from netbox_branching.views import BranchSyncView

from core.choices import JobStatusChoices
from utilities.views import register_model_view

__all__ = (
    'BranchSyncingView',
    'RedirectToSyncingMiddleware',
)


def _sync_in_progress(branch):
    if branch.status == BranchStatusChoices.SYNCING:
        return True

    last_job = branch.jobs.order_by('created').last()
    return (
        last_job is not None
        and last_job.name == 'Sync branch'
        and last_job.status in JobStatusChoices.ENQUEUED_STATE_CHOICES
    )


@register_model_view(Branch, name='syncing', path='syncing')
class BranchSyncingView(LoginRequiredMixin, PermissionRequiredMixin, View):
    permission_required = 'netbox_branching.view_branch'

    def get(self, request, pk):
        branch = get_object_or_404(Branch.objects.all(), pk=pk)
        target_url = branch.get_absolute_url()

        if not _sync_in_progress(branch):
            if request.htmx:
                return HttpResponse(headers={'HX-Redirect': target_url})
            return redirect(target_url)

        return render(request, 'change_review/branch_syncing.html', {
            'branch': branch,
        })


class RedirectToSyncingMiddleware:
    """
    Sends the user to BranchSyncingView right after "Sync" is submitted, instead of
    straight to the branch's own (momentarily stale-looking) page.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)

        pk = getattr(request, '_change_review_sync_branch_pk', None)
        if pk is not None and response.status_code in (301, 302, 303):
            return redirect(reverse('plugins:netbox_branching:branch_syncing', kwargs={'pk': pk}))

        return response

    def process_view(self, request, view_func, view_args, view_kwargs):
        if request.method == 'POST' and getattr(view_func, 'view_class', None) is BranchSyncView:
            request._change_review_sync_branch_pk = view_kwargs.get('pk')
