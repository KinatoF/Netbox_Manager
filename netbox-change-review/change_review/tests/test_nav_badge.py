"""
Verifies the "Change Review" nav menu badge - see
template_content.PendingReviewsNavBadge - built on the same
ChangeRequest.pending_for_reviewer() query as the "My Pending Reviews" dashboard
widget (see test_dashboard.py).
"""
from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser
from django.test import RequestFactory, TestCase
from netbox_branching.models import Branch

from users.models import Group

from ..models import ChangeRequest, ReviewPolicy, ReviewPolicyRule
from ..template_content import PendingReviewsNavBadge

User = get_user_model()


class PendingReviewsNavBadgeTestCase(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.reviewers = Group.objects.create(name='Nav-badge reviewers')
        cls.alice = User.objects.create_user(username='alice-navbadge')
        cls.alice.groups.add(cls.reviewers)

        cls.policy = ReviewPolicy.objects.create(name='Nav-badge policy', slug='nav-badge-policy', enabled=True)
        ReviewPolicyRule.objects.create(policy=cls.policy, reviewer_group=cls.reviewers, required_approvals=1)

    def _extension_for(self, user):
        request = RequestFactory().get('/')
        request.user = user
        return PendingReviewsNavBadge({'request': request})

    def test_renders_the_count_when_something_is_pending(self):
        branch = Branch.objects.create(name='nav-badge-branch')
        change_request = ChangeRequest.objects.create(branch=branch, title='Nav badge change')
        change_request.policies.set([self.policy])

        html = self._extension_for(self.alice).head()

        self.assertIn("textContent = '1'", html)
        self.assertIn('Change Review', html)
        self.assertIn('/plugins/change-review/change-requests/', html)

    def test_renders_nothing_when_nothing_is_pending(self):
        html = self._extension_for(self.alice).head()

        self.assertEqual(html, '')

    def test_renders_nothing_for_anonymous_user(self):
        html = self._extension_for(AnonymousUser()).head()

        self.assertEqual(html, '')

    def test_count_reflects_multiple_pending_requests(self):
        for i in range(3):
            branch = Branch.objects.create(name=f'nav-badge-branch-{i}')
            change_request = ChangeRequest.objects.create(branch=branch, title=f'Nav badge change {i}')
            change_request.policies.set([self.policy])

        html = self._extension_for(self.alice).head()

        self.assertIn("textContent = '3'", html)
