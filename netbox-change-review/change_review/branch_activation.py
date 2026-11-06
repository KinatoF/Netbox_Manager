"""
Switches the user onto a branch immediately after creating it, rather than leaving
them on main and requiring a separate "switch branch" step afterward - creating
something should put you on it, not just show it to you.

Implemented as response middleware rather than a signal receiver: only the
HttpResponse can carry the Set-Cookie header netbox_branching's own BranchMiddleware
reads on every later request (see its COOKIE_NAME), and a model signal fired from
inside Branch.save() has no access to that response. Scoped specifically to the
"Add Branch" form (never an edit, bulk import, or the REST API - which has no
browser-cookie concept of an "active branch" to switch at all) by checking the
request path, the same way netbox_branching's own activation logic deliberately
treats API requests and the browser differently.

Setting the cookie this early - before the branch's own asynchronous provisioning job
has necessarily finished - is safe: netbox_branching's get_active_branch() only ever
treats a not-yet-ready branch named by cookie as "no active branch" (silently falling
back to main), never an error, unlike the ?_branch= query-param path it uses for
explicit "Switch branch" links. So the user simply keeps seeing main for the brief
window before the branch is actually ready, then starts seeing it with no further
action once it is - no "branch not ready" error ever surfaces from this.
"""
from django.conf import settings
from django.urls import Resolver404, resolve, reverse_lazy
from netbox_branching.constants import COOKIE_NAME

__all__ = (
    'ActivateCreatedBranchMiddleware',
)

ADD_BRANCH_PATH = reverse_lazy('plugins:netbox_branching:branch_add')
BRANCH_DETAIL_VIEW_NAME = 'plugins:netbox_branching:branch'


class ActivateCreatedBranchMiddleware:

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)

        if request.method != 'POST' or request.path != ADD_BRANCH_PATH:
            return response

        # A plain full-page submission redirects (Location); one submitted via HTMX
        # (e.g. a "quick add" modal) gets an HX-Location header on a 200 instead.
        location = response.get('HX-Location') or (
            response.get('Location') if response.status_code in (301, 302, 303) else None
        )
        if not location:
            return response

        try:
            match = resolve(location.split('?')[0])
        except Resolver404:
            return response

        # Anything other than landing on the new branch's own page - e.g. "Create and
        # add another", which redirects back to this same add form - isn't "landing
        # on the branch you just created", so there's nothing to activate.
        if match.view_name != BRANCH_DETAIL_VIEW_NAME:
            return response

        from netbox_branching.models import Branch

        try:
            branch = Branch.objects.only('schema_id').get(pk=match.kwargs['pk'])
        except Branch.DoesNotExist:
            return response

        response.set_cookie(
            COOKIE_NAME,
            branch.schema_id,
            domain=settings.SESSION_COOKIE_DOMAIN,
            path=settings.SESSION_COOKIE_PATH,
            secure=settings.SESSION_COOKIE_SECURE,
            samesite=settings.SESSION_COOKIE_SAMESITE,
        )
        return response
