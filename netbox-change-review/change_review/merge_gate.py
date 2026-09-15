"""
Gates the "merge" action of a netbox_branching Branch on this plugin's own change
request/review workflow, using netbox_branching's public `register_preaction_check`
extension point (netbox_branching.models.Branch.register_preaction_check). No
netbox_branching source is copied or modified: this only calls an API it exposes
for exactly this purpose.
"""
from django.core.exceptions import ObjectDoesNotExist
from django.utils.translation import gettext_lazy as _

from netbox.plugins import get_plugin_config


def _validate_merge(branch):
    from netbox_branching.utilities import BranchActionIndicator

    from .choices import ChangeRequestStatusChoices

    try:
        change_request = branch.change_request
    except ObjectDoesNotExist:
        if not get_plugin_config('change_review', 'require_change_request'):
            return BranchActionIndicator(True)
        return BranchActionIndicator(
            False,
            _(
                'This branch has no associated change request. Create one and obtain '
                'the required approvals before merging.'
            ),
        )

    change_request.evaluate(save=True)

    if change_request.status == ChangeRequestStatusChoices.STATUS_REJECTED:
        return BranchActionIndicator(
            False,
            _('Change request "%(title)s" has changes requested and cannot be merged.') % {
                'title': change_request.title,
            },
        )

    if change_request.status != ChangeRequestStatusChoices.STATUS_APPROVED:
        return BranchActionIndicator(
            False,
            _('Change request "%(title)s" has not been approved yet (current status: %(status)s).') % {
                'title': change_request.title,
                'status': change_request.get_status_display(),
            },
        )

    return BranchActionIndicator(True)


def register_merge_gate():
    from netbox_branching.models import Branch

    Branch.register_preaction_check(_validate_merge, 'merge')
