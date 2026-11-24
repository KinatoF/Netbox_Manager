"""
Lets deleting the branch you're currently on succeed in one confirmation, instead of
silently requiring netbox_branching's own "Deactivate" button first.

netbox_branching's Branch.delete() deliberately refuses to delete the branch active for
the request (`active_branch.get() == self` -> AbortRequest) - deleting a branch drops the
Postgres schema a request's own connection may still be routed to, so this is correct,
not a bug. NetBox's generic ObjectDeleteView catches that refusal, flashes it as an error
message, and redirects back to the branch's own page - which does work, but is easy to
miss (the page you land on is the same one you started from), and leaves the user with
no obvious next step short of finding netbox_branching's own "Deactivate" button and
starting over.

Both netbox_branching's own BranchMiddleware and the request-scoped `active_branch`
context var (opened even earlier, by a netbox_branching-contributed NetBox "request
processor" that wraps the entire request) resolve their branch strictly from the
*original* incoming request's cookie and `?_branch=` query parameter, before this
middleware - or the view itself - ever runs. Mutating request.GET, the active_branch
context var, or the branch cookie from here, after the fact, would be too late to affect
either of them, and would leave netbox_branching's own middleware re-applying a
Set-Cookie for a schema about to be dropped on the way out - the same class of bug hit
(and avoided via the query-param redirect below) while building branch_activation.py.

So instead, when a user opens the delete confirmation for the branch they currently have
active, this middleware redirects that GET to the exact same URL with `?_branch=`
(netbox_branching's own public deactivation query parameter - the same one its own
"Deactivate" button links to) appended. Because it's a genuine fresh request,
netbox_branching's middleware/request processor deactivates the branch while handling
it, exactly as if the user had clicked "Deactivate" themselves, and correctly clears the
branch cookie on its response. By the time the now-deactivated confirmation modal/page is
shown and the user clicks the real "Delete" button, the browser no longer has the branch
cookie, so the subsequent POST is no longer "for the active branch" and the deletion
succeeds normally - all without an extra click from the user.

A GET that already carries `?_branch=` (the redirected request itself, or a direct link)
is left alone, so there's no redirect loop.
"""
from django.shortcuts import redirect
from netbox_branching.constants import QUERY_PARAM
from netbox_branching.views import BranchDeleteView

__all__ = (
    'AutoDeactivateForBranchDeleteMiddleware',
)


class AutoDeactivateForBranchDeleteMiddleware:

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        return self.get_response(request)

    def process_view(self, request, view_func, view_args, view_kwargs):
        if request.method != 'GET' or QUERY_PARAM in request.GET:
            return None

        active_branch = getattr(request, 'active_branch', None)
        if active_branch is None:
            return None

        if getattr(view_func, 'view_class', None) is not BranchDeleteView:
            return None

        if str(view_kwargs.get('pk')) != str(active_branch.pk):
            return None

        params = request.GET.copy()
        params[QUERY_PARAM] = ''
        return redirect(f'{request.path}?{params.urlencode()}')
