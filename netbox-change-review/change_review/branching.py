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
    _refresh_stored_features()


def _refresh_stored_features():
    """
    Strip the stale 'branching' feature flag directly off this plugin's own ContentType
    rows, for installs upgrading from a version that predates the exemption above.

    Routing (supports_branching(), used by BranchAwareRouter) is correct the moment this
    module loads - it's a live function call. But netbox_branching's own
    record_change_diff signal receiver doesn't call that function at all: it checks a
    *stored* 'branching' flag on the model's ContentType row instead, which NetBox only
    (re)computes in a post_migrate signal receiver (core.signals.update_object_types).
    That flag was stored as True back when these models were still branch-aware, and
    nothing recomputes it just because this plugin's code changed - only an explicit
    `manage.py migrate` does (post_migrate fires on every migrate run, including a
    no-op one). Until that happens, record_change_diff still created a ChangeDiff for
    one of these objects' creation under whatever branch happened to be active, so e.g.
    creating a Branch or a ChangeRequest while another branch was active wrongly showed
    up as one of *that* branch's changes. Fixing it here removes the dependency on the
    admin remembering to migrate after every upgrade.

    Runs a handful of indexed primary-key lookups on every process start (web worker, RQ
    worker, every management command) - Django's own system checks discourage DB access
    in AppConfig.ready() for good reason (the DB may not be configured or reachable yet,
    e.g. the very first `migrate` on a brand new install, or a command that never touches
    it), so this is deliberately defensive: any failure here is swallowed rather than
    blocking NetBox from starting, since the worst case is simply that the stale flag
    survives until the next `manage.py migrate` - exactly today's (buggy) behavior, not a
    regression.
    """
    try:
        from core.models import ObjectType

        for label in EXEMPT_MODELS:
            app_label, model_name = label.split('.')
            try:
                object_type = ObjectType.objects.get(app_label=app_label, model=model_name)
            except ObjectType.DoesNotExist:
                continue
            if 'branching' in object_type.features:
                object_type.features = [f for f in object_type.features if f != 'branching']
                object_type.save(update_fields=['features'])
    except Exception:
        pass
