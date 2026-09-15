from netbox.plugins import PluginConfig


class ChangeReviewConfig(PluginConfig):
    name = 'change_review'
    verbose_name = 'Change Review'
    description = (
        'Policy-driven review and approval workflow for branches created with netbox-branching. '
        'Original implementation, not affiliated with or derived from NetBox Labs.'
    )
    version = '0.1.0'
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
    }

    def ready(self):
        super().ready()

        # Import here (rather than at module scope) so that Django's app
        # registry is fully populated before we touch other apps' models.
        from . import signals  # noqa: F401
        from .merge_gate import register_merge_gate

        register_merge_gate()


config = ChangeReviewConfig
