from netbox.plugins import PluginConfig


class ChangeReviewConfig(PluginConfig):
    name = 'change_review'
    verbose_name = 'Change Review'
    description = (
        'Policy-driven review and approval workflow for branches created with netbox-branching. '
        'Original implementation, not affiliated with or derived from NetBox Labs.'
    )
    version = '0.1.36'
    author = 'Netbox Manager contributors'
    base_url = 'change-review'
    min_version = '4.7.0'
    max_version = '4.7.99'
    required_settings = []
    default_settings = {
        # If True, branches lacking any change request are blocked from merging.
        # If False, only branches WITH a change request are gated (unreviewed
        # branches without any change request may merge freely).
        'require_change_request': True,
        # If True, creating, changing, or deleting a branch-aware object is blocked
        # unless a branch is active - "main" becomes a protected branch, and all
        # changes must be made in a branch and merged via a reviewed change request.
        # Off by default: this is a significant workflow change that existing
        # deployments should opt into deliberately.
        'require_branch': False,
        # If True (the default), superusers may bypass require_branch and edit main
        # directly. Set to False for strict enforcement with no exceptions.
        'exempt_superusers': True,
        # If True, a branch's merge is enqueued automatically, attributed to the
        # reviewer, the moment a submitted review brings its change request to
        # Approved. If False (the default), approval only unblocks the "Merge now"
        # button on the change request page - a human still has to click it (or
        # merge the branch directly, as always).
        'auto_merge': False,
    }
    middleware = [
        'change_review.middleware.RequireBranchMiddleware',
        'change_review.branch_activation.ActivateCreatedBranchMiddleware',
        'change_review.branch_deletion.AutoDeactivateForBranchDeleteMiddleware',
        'change_review.branch_delete_warning.BranchDeleteWarningMiddleware',
        'change_review.branch_syncing.RedirectToSyncingMiddleware',
    ]

    def ready(self):
        super().ready()

        # Import here (rather than at module scope) so that Django's app
        # registry is fully populated before we touch other apps' models.
        from . import (
            branch_activating,  # noqa: F401
            branch_delete_warning,  # noqa: F401
            branch_syncing,  # noqa: F401
            dashboard,  # noqa: F401
            signals,  # noqa: F401
        )
        from .branching import register_branching_exemptions
        from .events import register_events
        from .merge_gate import register_merge_gate

        register_branching_exemptions()
        register_events()
        register_merge_gate()


config = ChangeReviewConfig
