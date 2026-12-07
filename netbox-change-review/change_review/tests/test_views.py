"""
Verifies that a change request's own author can always at least comment on it
(ChangeRequestReviewSubmitView) and can always delete their own, unmerged change
request (ChangeRequestDeleteView), even without the change_review.add_changerequestreview
/ change_review.delete_changerequest permission generally.
"""
from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse
from netbox_branching.models import Branch

from core.models import ObjectType
from users.models import ObjectPermission

from ..choices import ChangeRequestStatusChoices, ReviewStatusChoices
from ..models import ChangeRequest, ChangeRequestReview

User = get_user_model()


def _grant(user, model, *actions):
    obj_perm = ObjectPermission.objects.create(name=f'grant-{"-".join(actions)}-{user.pk}', actions=list(actions))
    obj_perm.users.add(user)
    obj_perm.object_types.add(ObjectType.objects.get_for_model(model))
    return obj_perm


class ChangeRequestReviewSubmitViewAuthorTestCase(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.author = User.objects.create_user(username='cr-review-author')
        cls.stranger = User.objects.create_user(username='cr-review-stranger')

    def setUp(self):
        self.branch = Branch.objects.create(name=f'review-author-branch-{self._testMethodName}')
        self.change_request = ChangeRequest.objects.create(
            branch=self.branch, title='Author comment test', created_by=self.author,
        )

    def _post(self, user, status, comment='a comment'):
        client = Client()
        client.force_login(user)
        return client.post(
            reverse('plugins:change_review:changerequest_review', kwargs={'pk': self.change_request.pk}),
            data={'status': status, 'comment': comment},
        )

    def test_author_without_review_permission_can_comment(self):
        response = self._post(self.author, ReviewStatusChoices.STATUS_COMMENTED)

        self.assertRedirects(response, self.change_request.get_absolute_url(), fetch_redirect_response=False)
        self.assertEqual(
            ChangeRequestReview.objects.filter(
                change_request=self.change_request, reviewer=self.author, status=ReviewStatusChoices.STATUS_COMMENTED,
            ).count(),
            1,
        )

    def test_author_without_review_permission_cannot_approve(self):
        self._post(self.author, ReviewStatusChoices.STATUS_APPROVED)

        self.assertFalse(ChangeRequestReview.objects.filter(change_request=self.change_request).exists())

    def test_author_without_review_permission_cannot_reject(self):
        self._post(self.author, ReviewStatusChoices.STATUS_REJECTED)

        self.assertFalse(ChangeRequestReview.objects.filter(change_request=self.change_request).exists())

    def test_non_author_without_review_permission_still_cannot_comment(self):
        self._post(self.stranger, ReviewStatusChoices.STATUS_COMMENTED)

        self.assertFalse(ChangeRequestReview.objects.filter(change_request=self.change_request).exists())

    def test_user_with_review_permission_can_still_approve_as_before(self):
        _grant(self.stranger, ChangeRequestReview, 'add')

        response = self._post(self.stranger, ReviewStatusChoices.STATUS_APPROVED)

        self.assertRedirects(response, self.change_request.get_absolute_url(), fetch_redirect_response=False)
        self.assertEqual(
            ChangeRequestReview.objects.filter(
                change_request=self.change_request, reviewer=self.stranger, status=ReviewStatusChoices.STATUS_APPROVED,
            ).count(),
            1,
        )


class ChangeRequestDeleteViewAuthorTestCase(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.author = User.objects.create_user(username='cr-delete-author')
        cls.stranger = User.objects.create_user(username='cr-delete-stranger')
        cls.admin = User.objects.create_user(username='cr-delete-admin')
        _grant(cls.admin, ChangeRequest, 'delete')

    def setUp(self):
        self.branch = Branch.objects.create(name=f'delete-author-branch-{self._testMethodName}')
        self.change_request = ChangeRequest.objects.create(
            branch=self.branch, title='Author delete test', created_by=self.author,
        )

    def _delete(self, user):
        client = Client()
        client.force_login(user)
        return client.post(
            reverse('plugins:change_review:changerequest_delete', kwargs={'pk': self.change_request.pk}),
            data={'confirm': True},
        )

    def test_author_without_delete_permission_can_delete_their_own(self):
        response = self._delete(self.author)

        self.assertEqual(response.status_code, 302)
        self.assertFalse(ChangeRequest.objects.filter(pk=self.change_request.pk).exists())

    def test_non_author_without_delete_permission_cannot_delete_it(self):
        response = self._delete(self.stranger)

        self.assertIn(response.status_code, (403, 404))
        self.assertTrue(ChangeRequest.objects.filter(pk=self.change_request.pk).exists())

    def test_author_cannot_delete_once_merged(self):
        self.change_request.status = ChangeRequestStatusChoices.STATUS_MERGED
        self.change_request.save()

        response = self._delete(self.author)

        self.assertIn(response.status_code, (403, 404))
        self.assertTrue(ChangeRequest.objects.filter(pk=self.change_request.pk).exists())

    def test_user_with_delete_permission_can_still_delete_as_before(self):
        response = self._delete(self.admin)

        self.assertEqual(response.status_code, 302)
        self.assertFalse(ChangeRequest.objects.filter(pk=self.change_request.pk).exists())

    def test_user_with_delete_permission_can_still_delete_a_merged_one(self):
        # Pre-existing behavior, unrelated to the author carve-out above: this plugin
        # doesn't (currently) stop an admin-permission holder from deleting a merged
        # change request, only the new author-only bypass.
        self.change_request.status = ChangeRequestStatusChoices.STATUS_MERGED
        self.change_request.save()

        response = self._delete(self.admin)

        self.assertEqual(response.status_code, 302)
        self.assertFalse(ChangeRequest.objects.filter(pk=self.change_request.pk).exists())


class ChangeRequestViewAuthorDeleteButtonTestCase(TestCase):
    """
    Confirms the context flag driving the extra "Delete" button shown directly on the
    change request page for an author who has no standing delete_changerequest
    permission - NetBox's own generic action-button machinery only checks that
    permission model-wide, with no notion of the per-object author carve-out above, so
    without this the button simply wouldn't be there to click.
    """

    @classmethod
    def setUpTestData(cls):
        cls.author = User.objects.create_user(username='cr-button-author')
        cls.admin = User.objects.create_user(username='cr-button-admin')
        _grant(cls.author, ChangeRequest, 'view')
        _grant(cls.admin, ChangeRequest, 'view', 'delete')

    def setUp(self):
        self.branch = Branch.objects.create(name=f'button-author-branch-{self._testMethodName}')
        self.change_request = ChangeRequest.objects.create(
            branch=self.branch, title='Author delete button test', created_by=self.author,
        )

    def _get(self, user):
        client = Client()
        client.force_login(user)
        return client.get(self.change_request.get_absolute_url())

    def test_shown_to_the_author_without_delete_permission(self):
        response = self._get(self.author)

        self.assertTrue(response.context['show_author_delete'])

    def test_not_shown_to_a_user_who_already_has_delete_permission(self):
        self.change_request.created_by = self.admin
        self.change_request.save()

        response = self._get(self.admin)

        self.assertFalse(response.context['show_author_delete'])

    def test_not_shown_once_merged(self):
        self.change_request.status = ChangeRequestStatusChoices.STATUS_MERGED
        self.change_request.save()

        response = self._get(self.author)

        self.assertFalse(response.context['show_author_delete'])
