"""
Verifies the "needs your review" icon column on the Change Requests list
(ChangeRequestTable.needs_your_review) - the same per-row signal as the nav badge
(template_content.PendingReviewsNavBadge) and the "My Pending Reviews" dashboard
widget, but shown directly on each change request that's actually awaiting the
viewing user's review, rather than only as an aggregate count elsewhere.
"""
from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse
from netbox_branching.models import Branch

from users.models import Group

from ..choices import ReviewStatusChoices
from ..models import ChangeRequest, ChangeRequestReview, ReviewPolicy, ReviewPolicyRule

User = get_user_model()


class NeedsYourReviewColumnTestCase(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.reviewers = Group.objects.create(name='Needs-review-column reviewers')
        cls.alice = User.objects.create_superuser(username='alice-needsreview', email='', password='x')
        cls.alice.groups.add(cls.reviewers)

        cls.policy = ReviewPolicy.objects.create(
            name='Needs-review-column policy', slug='needs-review-column-policy', enabled=True,
        )
        ReviewPolicyRule.objects.create(policy=cls.policy, reviewer_group=cls.reviewers, required_approvals=1)

    def setUp(self):
        self.client = Client()
        self.client.force_login(self.alice)

    def _make_change_request(self, branch_name, policy=None):
        branch = Branch.objects.create(name=branch_name)
        change_request = ChangeRequest.objects.create(branch=branch, title=branch_name)
        change_request.policies.set([policy or self.policy])
        return change_request

    def test_pending_request_shows_the_icon(self):
        self._make_change_request('needs-review-pending')

        response = self.client.get(reverse('plugins:change_review:changerequest_list'))

        self.assertContains(response, 'Awaiting your review')

    def test_already_reviewed_request_does_not_show_the_icon(self):
        change_request = self._make_change_request('needs-review-reviewed')
        ChangeRequestReview.objects.create(
            change_request=change_request, reviewer=self.alice, status=ReviewStatusChoices.STATUS_APPROVED,
        )

        response = self.client.get(reverse('plugins:change_review:changerequest_list'))

        self.assertNotContains(response, 'Awaiting your review')

    def test_outsider_sees_no_icon_anywhere(self):
        from core.models import ObjectType
        from users.models import ObjectPermission

        self._make_change_request('needs-review-outsider')
        outsider = User.objects.create_user(username='outsider-needsreview')
        perm = ObjectPermission.objects.create(name='needs-review-outsider-view', actions=['view'])
        perm.users.add(outsider)
        perm.object_types.add(ObjectType.objects.get_for_model(ChangeRequest))

        client = Client()
        client.force_login(outsider)

        response = client.get(reverse('plugins:change_review:changerequest_list'))

        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, 'Awaiting your review')
