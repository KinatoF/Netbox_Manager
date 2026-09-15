from netbox.plugins import PluginTemplateExtension

from .models import ChangeRequest


class BranchChangeRequestPanel(PluginTemplateExtension):
    """
    Displays the associated change request (if any) on a netbox_branching Branch's
    detail view, along with a shortcut to create one.
    """
    models = ['netbox_branching.branch']

    def right_page(self):
        branch = self.context['object']
        try:
            change_request = branch.change_request
        except ChangeRequest.DoesNotExist:
            change_request = None

        return self.render('change_review/inc/branch_panel.html', extra_context={
            'change_request': change_request,
            'branch': branch,
        })


template_extensions = [BranchChangeRequestPanel]
