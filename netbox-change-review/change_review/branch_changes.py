"""
Builds the per-object change list shown on a change request's page, so a reviewer can
see what the branch actually touches without leaving the page - today it only shows a
bare count. Before a merge, this reads netbox_branching's ChangeDiff (one consolidated
row per changed object, with any merge conflict already flagged); after a merge, there's
nothing left to diff, so it falls back to the branch's AppliedChange history instead.
"""
from dataclasses import dataclass

from django.db.models import F

MAX_CHANGES_SHOWN = 15

__all__ = (
    'MAX_CHANGES_SHOWN',
    'ChangeRow',
    'get_branch_changes',
)


@dataclass
class ChangeRow:
    action: str
    action_color: str
    object_type: object
    object_repr: str
    url: str
    conflicts: list


def get_branch_changes(branch, is_merged, limit=MAX_CHANGES_SHOWN):
    """
    Return (rows, total_count) for the branch: up to `limit` ChangeRow instances (most
    relevant first) plus the true total, so the caller can show "+N more".
    """
    if is_merged:
        return _get_merged_changes(branch, limit)
    return _get_unmerged_changes(branch, limit)


def _get_unmerged_changes(branch, limit):
    from netbox_branching.models import ChangeDiff

    queryset = ChangeDiff.objects.filter(branch=branch).select_related('object_type')
    total_count = queryset.count()

    rows = [
        ChangeRow(
            action=diff.action,
            action_color=diff.get_action_color(),
            object_type=diff.object_type,
            object_repr=diff.object_repr,
            url=diff.get_absolute_url(),
            conflicts=diff.conflicts or [],
        )
        # Conflicting objects first - that's what a reviewer most needs to catch.
        # Postgres sorts NULLs first on a plain descending order, which would bury
        # them below the non-conflicting rows instead - nulls_last=True is what
        # actually puts them on top. Grouped by type below that so the same kind
        # of object reads together.
        for diff in queryset.order_by(F('conflicts').desc(nulls_last=True), 'object_type', 'object_repr')[:limit]
    ]
    return rows, total_count


def _get_merged_changes(branch, limit):
    queryset = branch.get_merged_changes().select_related('changed_object_type').order_by('-time')
    total_count = queryset.count()

    rows = [
        ChangeRow(
            action=change.action,
            action_color=change.get_action_color(),
            object_type=change.changed_object_type,
            object_repr=change.object_repr,
            url=change.get_absolute_url(),
            conflicts=[],
        )
        for change in queryset[:limit]
    ]
    return rows, total_count
