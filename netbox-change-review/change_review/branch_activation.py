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

Detects the actual creation via a one-off post_save receiver rather than inspecting
the response's redirect target: NetBox's own "+ Add" button (utilities/templates/
buttons/add.html) appends `?return_url=<the list you came from>` to this form's link,
and GetReturnURLMixin.get_return_url() prefers that over the new object's own
get_absolute_url() - so the standard way of getting here almost always redirects back
to the branch list, never to the branch itself. Relying on "did the response redirect
to the branch's own page" would silently never fire for that - the overwhelmingly
common path to this form.

Setting the cookie this early - before the branch's own asynchronous provisioning job
has necessarily finished - is safe: netbox_branching's get_active_branch() only ever
treats a not-yet-ready branch named by cookie as "no active branch" (silently falling
back to main), never an error, unlike the ?_branch= query-param path it uses for
explicit "Switch branch" links. So the user simply keeps seeing main for the brief
window before the branch is actually ready, then starts seeing it with no further
action once it is - no "branch not ready" error ever surfaces from this.
"""
from django.conf import settings
from django.db.models.signals import post_save
from django.urls import reverse
from netbox_branching.constants import COOKIE_NAME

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

        response.set_cookie(
            COOKIE_NAME,
            branch.schema_id,
            domain=settings.SESSION_COOKIE_DOMAIN,
            path=settings.SESSION_COOKIE_PATH,
            secure=settings.SESSION_COOKIE_SECURE,
            samesite=settings.SESSION_COOKIE_SAMESITE,
        )
        return response
