"""
Verifies the quick status-filter buttons on the Change Requests list
(views.ChangeRequestListView.get_extra_context(), templates/change_review/
changerequest_list.html) - one click to ?status=<value>, the same ChangeRequestFilterSet
field the Filters tab itself already exposes, with a count badge per status and the
current one highlighted.
"""
from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone
from netbox_branching.choices import BranchStatusChoices
from netbox_branching.models import Branch
from netbox_branching.signals import post_merge

from ..choices import ChangeRequestStatusChoices, ReviewStatusChoices
from ..models import ChangeRequest, ChangeRequestReview

User = get_user_model()


class StatusQuickFiltersTestCase(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_superuser(username='status-filter-superuser', email='', password='x')

        # Branch names deliberately don't share a prefix with their change request's
        # title: netbox_branching's own nav widget lists recently-created branches
        # unconditionally, so a title that's a substring of its own branch's name
        # would be a false positive for the "only this row" assertions below.
        branch1 = Branch.objects.create(name='sqf-src-branch-1')
        ChangeRequest.objects.create(branch=branch1, title='status-filter-needs-review')

        branch2 = Branch.objects.create(name='sqf-src-branch-2')
        approved = ChangeRequest.objects.create(branch=branch2, title='status-filter-approved')
        ChangeRequest.objects.filter(pk=approved.pk).update(status=ChangeRequestStatusChoices.STATUS_APPROVED)

        branch3 = Branch.objects.create(name='sqf-src-branch-3')
        rejected = ChangeRequest.objects.create(branch=branch3, title='status-filter-rejected')
        ChangeRequestReview.objects.create(
            change_request=rejected, reviewer=cls.user, status=ReviewStatusChoices.STATUS_REJECTED,
        )

        branch4 = Branch.objects.create(name='sqf-src-branch-4')
        ChangeRequest.objects.create(branch=branch4, title='status-filter-merged')
        branch4.merged_time = timezone.now()
        branch4.status = BranchStatusChoices.MERGED
        branch4.save(update_merge_sync_fields=True)
        post_merge.send(sender=Branch, branch=branch4, user=cls.user)

    def setUp(self):
        self.client = Client()
        self.client.force_login(self.user)

    def _list(self, **params):
        return self.client.get(reverse('plugins:change_review:changerequest_list'), params)

    @staticmethod
    def _row_link(title):
        # Scopes a title check to its actual table-row link, rather than a bare
        # substring match that could also hit an unrelated title elsewhere on the
        # page (e.g. netbox_branching's own "recently created branches" nav widget).
        return f'>{title}</a>'

    def test_no_filter_shows_all_buttons_with_counts_and_all_active(self):
        response = self._list()
        html = response.content.decode()

        self.assertContains(response, '>All')
        self.assertIn('badge text-bg-secondary">4', html)
        self.assertContains(response, 'Needs review')
        self.assertContains(response, 'Approved')
        self.assertContains(response, 'Changes requested')
        self.assertContains(response, 'Merged')

        self.assertContains(response, 'status-filter-needs-review')
        self.assertContains(response, 'status-filter-approved')
        self.assertContains(response, 'status-filter-rejected')
        self.assertContains(response, 'status-filter-merged')

    def test_filtering_by_needs_review_only_shows_that_row(self):
        response = self._list(status=ChangeRequestStatusChoices.STATUS_NEEDS_REVIEW)
        html = response.content.decode()

        self.assertIn(self._row_link('status-filter-needs-review'), html)
        self.assertNotIn(self._row_link('status-filter-approved'), html)
        self.assertNotIn(self._row_link('status-filter-rejected'), html)
        self.assertNotIn(self._row_link('status-filter-merged'), html)

    def test_filtering_by_merged_only_shows_that_row(self):
        response = self._list(status=ChangeRequestStatusChoices.STATUS_MERGED)
        html = response.content.decode()

        self.assertIn(self._row_link('status-filter-merged'), html)
        self.assertNotIn(self._row_link('status-filter-needs-review'), html)
        self.assertNotIn(self._row_link('status-filter-approved'), html)
        self.assertNotIn(self._row_link('status-filter-rejected'), html)

    def test_active_button_matches_current_filter(self):
        response = self._list(status=ChangeRequestStatusChoices.STATUS_APPROVED)
        html = response.content.decode()

        approved_link = (
            f'href="?status={ChangeRequestStatusChoices.STATUS_APPROVED}" '
            'class="btn btn-sm btn-outline-green active"'
        )
        self.assertIn(approved_link, html)
