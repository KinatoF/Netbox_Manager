import django_tables2 as tables
from django.utils.translation import gettext_lazy as _

from netbox.tables import NetBoxTable, OrganizationalModelTable, columns

from .models import ChangeRequest, ChangeRequestReview, ReviewPolicy, ReviewPolicyRule

__all__ = (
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


class ChangeRequestReviewTable(NetBoxTable):
    change_request = tables.Column(linkify=True)
    reviewer = tables.Column(linkify=True)
    status = columns.ChoiceFieldColumn()
    is_stale = columns.BooleanColumn(verbose_name=_('Stale'))

    class Meta(NetBoxTable.Meta):
        model = ChangeRequestReview
        fields = ('pk', 'id', 'change_request', 'reviewer', 'status', 'comment', 'is_stale', 'created')
        default_columns = ('pk', 'change_request', 'reviewer', 'status', 'is_stale', 'created')
