import django_tables2 as tables
from django.utils.translation import gettext_lazy as _

from netbox.tables import NetBoxTable, OrganizationalModelTable, columns

from .models import ChangeRequest, ChangeRequestReview, ReviewPolicy, ReviewPolicyRule

__all__ = (
    'ChangeRequestAuditTable',
    'ChangeRequestReviewTable',
    'ChangeRequestTable',
    'ReviewPolicyRuleTable',
    'ReviewPolicyTable',
)


class ReviewPolicyTable(OrganizationalModelTable):
    name = tables.Column(linkify=True)
    enabled = columns.BooleanColumn()
    rule_count = tables.Column(
        verbose_name=_('Rules'),
    )
    tags = columns.TagColumn(url_name='plugins:change_review:reviewpolicy_list')

    class Meta(OrganizationalModelTable.Meta):
        model = ReviewPolicy
        fields = ('pk', 'id', 'name', 'slug', 'enabled', 'rule_count', 'description', 'tags', 'created',
                   'last_updated')
        default_columns = ('pk', 'name', 'enabled', 'rule_count', 'description')


class ReviewPolicyRuleTable(NetBoxTable):
    policy = tables.Column(linkify=True)
    reviewer_group = tables.Column(linkify=True)
    tags = columns.TagColumn(url_name='plugins:change_review:reviewpolicyrule_list')

    class Meta(NetBoxTable.Meta):
        model = ReviewPolicyRule
        fields = ('pk', 'id', 'policy', 'reviewer_group', 'required_approvals', 'tags', 'created', 'last_updated')
        default_columns = ('pk', 'policy', 'reviewer_group', 'required_approvals')


class ChangeRequestTable(NetBoxTable):
    title = tables.Column(linkify=True)
    branch = tables.Column(linkify=True)
    status = columns.ChoiceFieldColumn()
    created_by = tables.Column(linkify=True)
    tags = columns.TagColumn(url_name='plugins:change_review:changerequest_list')

    class Meta(NetBoxTable.Meta):
        model = ChangeRequest
        fields = ('pk', 'id', 'title', 'branch', 'status', 'created_by', 'tags', 'created', 'last_updated')
        default_columns = ('pk', 'title', 'branch', 'status', 'created_by', 'created')


class ChangeRequestAuditTable(NetBoxTable):
    """
    Read-only audit view of change requests: one row per request, with its full review
    history (not just current, non-stale reviews - see ChangeRequest.reviews_summary())
    and merge time for a compliance record. Backs the Audit Report page and its CSV
    export (NetBoxTable's own `?export` support - see views.ChangeRequestAuditReportView).
    """
    title = tables.Column(linkify=True)
    branch = tables.Column(linkify=True)
    status = columns.ChoiceFieldColumn()
    created_by = tables.Column(linkify=True)
    policy_names = tables.Column(verbose_name=_('Policies'), orderable=False)
    reviews_summary = tables.Column(verbose_name=_('Reviews'), orderable=False)
    merged_time = columns.DateTimeColumn(verbose_name=_('Merged'))

    class Meta(NetBoxTable.Meta):
        model = ChangeRequest
        fields = (
            'id', 'title', 'branch', 'status', 'created_by', 'created', 'policy_names', 'reviews_summary',
            'merged_time',
        )
        default_columns = (
            'title', 'branch', 'status', 'created_by', 'created', 'policy_names', 'reviews_summary', 'merged_time',
        )
        exclude = ('actions',)


class ChangeRequestReviewTable(NetBoxTable):
    change_request = tables.Column(linkify=True)
    reviewer = tables.Column(linkify=True)
    status = columns.ChoiceFieldColumn()
    is_stale = columns.BooleanColumn(verbose_name=_('Stale'))

    class Meta(NetBoxTable.Meta):
        model = ChangeRequestReview
        fields = ('pk', 'id', 'change_request', 'reviewer', 'status', 'comment', 'is_stale', 'created')
        default_columns = ('pk', 'change_request', 'reviewer', 'status', 'is_stale', 'created')
