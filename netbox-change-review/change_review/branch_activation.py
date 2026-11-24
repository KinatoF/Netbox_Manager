"""
Switches the user onto a branch immediately after creating it, rather than leaving
them on main and requiring a separate "switch branch" step afterward - creating
something should put you on it, not just show it to you.

Scoped specifically to the "Add Branch" form (never an edit, bulk import, or the REST
API - which has no browser-cookie concept of an "active branch" to switch at all) by
checking the request path, the same way netbox_branching's own activation logic
deliberately treats API requests and the browser differently.

Detects the actual creation via a one-off post_save receiver rather than inspecting
the response's redirect target: NetBox's own "+ Add" button (utilities/templates/
buttons/add.html) appends `?return_url=<the list you came from>` to this form's link,
and GetReturnURLMixin.get_return_url() prefers that over the new object's own
get_absolute_url() - so the standard way of getting here almost always redirects back
to the branch list, never to the branch itself.

Activates the branch by redirecting to its own page with netbox_branching's own
`?_branch=<schema_id>` query parameter - the same mechanism its "Switch branch" links
use - rather than setting the activation cookie here directly. That's not just for
consistency: netbox_branching's own BranchMiddleware is listed ahead of this plugin's
middleware (PLUGINS lists netbox_branching first, for unrelated schema-routing
reasons - see branching.py), which makes it the *outer* middleware here, so its own
post-response cookie logic runs *after* ours on the way out and would silently
overwrite or delete a cookie set directly on the response the instant the incoming
request already carried a stale or not-yet-ready branch cookie (e.g. "Create and add
another" twice in a row before the first branch finishes provisioning). Query-param
activation avoids that entirely: it's resolved and applied within that single
middleware's own pass over the *next* request, with nothing else touching the
response's cookies.

Left alone for "Create and add another" (the user explicitly asked to keep creating,
not be swept away to the one they just made) and for a "quick add" submission (no
page navigation happens there at all - it's an inline AJAX creation from within
another form, and redirecting the whole page away would break that flow). Neither
activates the branch - a corner case outside what was asked for, and not worth the
same cookie-ordering risk the query-param redirect exists to avoid.

If the branch isn't ready yet by the time this redirect would land (its own
asynchronous provisioning job hasn't necessarily finished), going straight to the
`?_branch=` URL would hit netbox_branching's own "not ready" message and leave the
user on main with no indication anything would ever change short of a manual reload -
so this instead sends them to branch_activating.BranchActivatingView, a small
interstitial (registered onto netbox_branching's own Branch model, since its own
views aren't ours to modify) that polls until the branch is ready and then redirects
to that same `?_branch=` URL itself, which succeeds by then.
"""
from django.db.models.signals import post_save
from django.shortcuts import redirect
from django.urls import reverse
from netbox_branching.constants import QUERY_PARAM

__all__ = (
    'ActivateCreatedBranchMiddleware',
)


class ActivateCreatedBranchMiddleware:

    def __init__(self, get_response):
        self.get_response = get_response
        # Resolved lazily (on first request, not at import time) so the URL
        # configuration is guaranteed to be fully loaded.
        self._add_branch_path = None

    def __call__(self, request):
        if self._add_branch_path is None:
            self._add_branch_path = reverse('plugins:netbox_branching:branch_add')

        if request.method != 'POST' or request.path != self._add_branch_path:
            return self.get_response(request)

        from netbox_branching.models import Branch

        captured = {}

        def _capture(sender, instance, created, **kwargs):
            # A signal receiver connected here sees every Branch creation
            # process-wide while connected, including ones from other requests
            # running concurrently in another thread - cross-check the owner
            # (BranchEditView.alter_object() sets it to the requesting user) so a
            # race with someone else's simultaneous "Add Branch" submission can't
            # activate the wrong branch for this request.
            if created and instance.owner_id == request.user.pk:
                captured['branch'] = instance

        post_save.connect(_capture, sender=Branch, weak=False)
        try:
            response = self.get_response(request)
        finally:
            post_save.disconnect(_capture, sender=Branch)

        branch = captured.get('branch')
        if branch is None:
            return response

        if (
            '_addanother' not in request.POST
            and '_quickadd' not in request.POST
            and response.status_code in (301, 302, 303)
        ):
            if branch.ready:
                return redirect(f'{branch.get_absolute_url()}?{QUERY_PARAM}={branch.schema_id}')
            return redirect(reverse('plugins:netbox_branching:branch_activating', kwargs={'pk': branch.pk}))

        return response
