import django_tables2 as tables
from django.utils.html import format_html
from django.utils.translation import gettext_lazy as _

from netbox.tables import NetBoxTable, OrganizationalModelTable, columns

from .choices import ChangeRequestStatusChoices
from .models import ChangeRequest, ChangeRequestReview, ReviewPolicy, ReviewPolicyRule

# Mirrors the hero icon already shown on a change request's own detail page
# (views.ChangeRequestView.get_extra_context()'s hero_icon) - kept here as a plain
# status->icon mapping instead, since the list has to pick an icon straight from the
# stored, already-computed `status` field for every row at once, rather than
# recomputing a live ChangeRequest.compliance() per row (one extra query each).
STATUS_ICONS = {
    ChangeRequestStatusChoices.STATUS_NEEDS_REVIEW: 'clock-outline',
    ChangeRequestStatusChoices.STATUS_APPROVED: 'check-circle',
    ChangeRequestStatusChoices.STATUS_REJECTED: 'close-circle',
    ChangeRequestStatusChoices.STATUS_MERGED: 'check-decagram',
}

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
    needs_your_review = tables.Column(
        accessor=tables.A('pk'),
        orderable=False,
        verbose_name='',
        empty_values=(),
        attrs={'th': {'aria-label': _('Needs your review')}, 'td': {'class': 'w-1'}},
    )
    tags = columns.TagColumn(url_name='plugins:change_review:changerequest_list')

    class Meta(NetBoxTable.Meta):
        model = ChangeRequest
        fields = (
            'pk', 'id', 'title', 'branch', 'status', 'created_by', 'needs_your_review', 'tags', 'created',
            'last_updated',
        )
        default_columns = ('pk', 'needs_your_review', 'title', 'branch', 'status', 'created_by', 'created')

    # Populated once per table render in configure() below, from a single
    # ChangeRequest.pending_for_reviewer() call - not one query per row. A plain
    # Python set kept on the table instance, rather than an attribute stamped onto
    # each row's model instance: the queryset backing the table's rows is re-cloned
    # internally by django-tables2's own pagination/ordering machinery somewhere
    # between configure() and actual rendering (e.g. a `.all()` on an
    # already-evaluated-and-cached queryset drops that cache), which silently loses
    # any attribute set directly on the original instances.
    _pending_pks = frozenset()

    def configure(self, request):
        super().configure(request)

        if request.user.is_authenticated:
            self._pending_pks = frozenset(
                change_request.pk for change_request in ChangeRequest.pending_for_reviewer(request.user)
            )

    def render_needs_your_review(self, record):
        if record.pk in self._pending_pks:
            return format_html(
                '<span class="text-warning" data-bs-toggle="tooltip" title="{}">'
                '<i class="mdi mdi-clock-alert-outline"></i></span>',
                _('Awaiting your review'),
            )
        return ''

    def render_status(self, record):
        icon = STATUS_ICONS.get(record.status, 'help-circle-outline')
        bg_color = record.get_status_color() or 'secondary'
        return format_html(
            '<i class="mdi mdi-{} text-{}"></i> <span class="badge text-bg-{}">{}</span>',
            icon, bg_color, bg_color, record.get_status_display(),
        )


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
