"""
Verifies get_branch_changes() (see branch_changes.py), which drives the per-object
change list shown on the change request page in place of a bare count.
"""
from django.test import TestCase
from netbox_branching.choices import BranchStatusChoices
from netbox_branching.models import Branch, ChangeDiff

from core.choices import ObjectChangeActionChoices
from core.models import ObjectType
from dcim.models import Site

from ..branch_changes import get_branch_changes


class GetBranchChangesUnmergedTestCase(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.branch = Branch.objects.create(name='branch-changes-branch')
        cls.site_ct = ObjectType.objects.get_for_model(Site)

    def _make_diff(self, object_id, action, **kwargs):
        return ChangeDiff.objects.create(
            branch=self.branch, object_type=self.site_ct, object_id=object_id, action=action, **kwargs,
        )

    def test_no_changes(self):
        rows, total = get_branch_changes(self.branch, is_merged=False)
        self.assertEqual(rows, [])
        self.assertEqual(total, 0)

    def test_lists_each_change(self):
        self._make_diff(1, ObjectChangeActionChoices.ACTION_CREATE, object_repr='Site A')
        self._make_diff(2, ObjectChangeActionChoices.ACTION_DELETE, object_repr='Site B')

        rows, total = get_branch_changes(self.branch, is_merged=False)
        self.assertEqual(total, 2)
        self.assertEqual({row.object_repr for row in rows}, {'Site A', 'Site B'})
        self.assertEqual({row.action for row in rows}, {
            ObjectChangeActionChoices.ACTION_CREATE, ObjectChangeActionChoices.ACTION_DELETE,
        })

    def test_conflicting_rows_sort_first(self):
        self._make_diff(1, ObjectChangeActionChoices.ACTION_UPDATE, object_repr='No conflict')
        conflicting = self._make_diff(
            2, ObjectChangeActionChoices.ACTION_UPDATE, object_repr='Conflicting',
            original={'name': 'a'}, modified={'name': 'b'}, current={'name': 'c'},
        )
        conflicting.refresh_from_db()
        self.assertEqual(conflicting.conflicts, ['name'])

        rows, _total = get_branch_changes(self.branch, is_merged=False)
        self.assertEqual(rows[0].object_repr, 'Conflicting')
        self.assertEqual(rows[0].conflicts, ['name'])
        self.assertEqual(rows[1].conflicts, [])

    def test_respects_limit_and_reports_true_total(self):
        for i in range(5):
            self._make_diff(i, ObjectChangeActionChoices.ACTION_CREATE, object_repr=f'Site {i}')

        rows, total = get_branch_changes(self.branch, is_merged=False, limit=3)
        self.assertEqual(len(rows), 3)
        self.assertEqual(total, 5)


class GetBranchChangesMergedTestCase(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.branch = Branch.objects.create(name='branch-changes-merged-branch', status=BranchStatusChoices.MERGED)

    def test_no_merged_changes_is_empty(self):
        # get_merged_changes() returns an empty queryset without any AppliedChange rows
        # to back it - verifying this doesn't error is the point here, not the data.
        rows, total = get_branch_changes(self.branch, is_merged=True)
        self.assertEqual(rows, [])
        self.assertEqual(total, 0)
