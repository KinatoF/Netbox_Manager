from django.urls import reverse

from netbox.plugins import PluginTemplateExtension

from .models import ChangeRequest


class BranchChangeRequestPanel(PluginTemplateExtension):
    """
    Displays the associated change request (if any) on a netbox_branching Branch's
    detail view, and a button to create or view it.

    The button lives in buttons() - rendered into the page's own top action row,
    alongside Activate/Sync/Merge/Edit/Delete (netbox_branching's own buttons, plus
    NetBox's generic ones) - rather than inside the right_page() panel itself: that
    panel sits below "Event History" in the right-hand column, well out of the way of
    where this page's other actions actually are, which made the "Create Change
    Request" button easy to miss entirely.
    """
    models = ['netbox_branching.branch']

    def _change_request_for(self, branch):
        try:
            return branch.change_request
        except ChangeRequest.DoesNotExist:
            return None

    def buttons(self):
        branch = self.context['object']
        return self.render('change_review/inc/branch_buttons.html', extra_context={
            'change_request': self._change_request_for(branch),
            'branch': branch,
        })

    def right_page(self):
        branch = self.context['object']
        return self.render('change_review/inc/branch_panel.html', extra_context={
            'change_request': self._change_request_for(branch),
            'branch': branch,
        })


class PendingReviewsNavBadge(PluginTemplateExtension):
    """
    Adds a small count badge onto the "Change Review" nav menu item itself whenever
    the viewing user has open change requests awaiting their review - see
    models.ChangeRequest.pending_for_reviewer(), the same query the "My Pending
    Reviews" dashboard widget (dashboard.py) already uses.

    PluginMenuItem has no notion of a dynamic, per-request badge - it's a plain,
    static registry entry built once at import time (navigation.py), with no access
    to the current user. head() is the nearest official extension point that *is*
    rendered per-request (global - `models = None` - since this isn't about any one
    model's page), so this renders a tiny inline script there instead. It targets two
    elements, both found by matching navigation.py's own configured label/URL rather
    than guessing at NetBox's own nav markup:
    * the "Change Review" dropdown toggle itself (by its aria-label, which mirrors
      that menu's configured label) gets a plain dot - the same "something's here"
      indicator NetBox's own notification bell uses (inc/notification_bell.html),
      not a count, since this covers the whole section (policies included), not
      specifically change requests;
    * the "Change Requests" link inside that dropdown (by its href, which mirrors
      that item's configured link) - the one that actually represents change
      requests - gets the real count.
    Nothing is rendered at all when the count is zero, so an eligible reviewer with
    nothing pending sees no change at all.
    """
    models = None

    def head(self):
        request = self.context['request']
        if not request.user.is_authenticated:
            return ''

        count = len(ChangeRequest.pending_for_reviewer(request.user))
        if not count:
            return ''

        return self.render('change_review/inc/nav_badge.html', extra_context={
            'count': count,
            'changerequest_list_url': reverse('plugins:change_review:changerequest_list'),
        })


template_extensions = [BranchChangeRequestPanel, PendingReviewsNavBadge]
