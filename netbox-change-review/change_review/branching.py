"""
Exempts this plugin's own models from netbox_branching's per-branch schema routing,
using its public `register_branching_resolver` extension point (no netbox_branching
source is copied or modified).

By default netbox_branching treats any NetBoxModel-derived model as branch-aware,
meaning rows written while a given branch is active live only in that branch's own
schema until the branch is merged. That is the right behavior for ordinary inventory
data, but wrong for this plugin's models: a ReviewPolicy/ReviewPolicyRule is governance
configuration that must read the same from every branch, and a ChangeRequest/
ChangeRequestReview is metadata *about* a branch (whether it may be merged), which the
merge gate in merge_gate.py reads via `branch.change_request` while evaluating a merge
from main. If these models were branch-aware, a change request created while its own
branch was active would only exist in that branch's schema - invisible from main, and
invisible to the merge gate itself, which would then always treat the branch as having
no change request at all.
"""
EXEMPT_MODELS = frozenset((
    'change_review.changerequest',
    'change_review.changerequestreview',
    'change_review.reviewpolicy',
    'change_review.reviewpolicyrule',
))


def _resolve_branching(model):
    label = f'{model._meta.app_label}.{model._meta.model_name}'
    if label in EXEMPT_MODELS:
        return False
    return None


def register_branching_exemptions():
    from netbox_branching.utilities import register_branching_resolver

    register_branching_resolver(_resolve_branching)
