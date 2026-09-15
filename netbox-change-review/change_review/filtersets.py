import django_filters
from django.db.models import Q

from netbox.filtersets import NetBoxModelFilterSet, OrganizationalModelFilterSet
from users.models import Group

from .choices import ChangeRequestStatusChoices
from .models import ChangeRequest, ChangeRequestReview, ReviewPolicy, ReviewPolicyRule

__all__ = (
    'ChangeRequestFilterSet',
    'ChangeRequestReviewFilterSet',
    'ReviewPolicyFilterSet',
    'ReviewPolicyRuleFilterSet',
)


class ReviewPolicyFilterSet(OrganizationalModelFilterSet):
    class Meta:
        model = ReviewPolicy
        fields = ('id', 'name', 'slug', 'enabled', 'description')

    def search(self, queryset, name, value):
        if not value.strip():
            return queryset
        return queryset.filter(Q(name__icontains=value) | Q(description__icontains=value))


class ReviewPolicyRuleFilterSet(NetBoxModelFilterSet):
    policy_id = django_filters.ModelMultipleChoiceFilter(
        queryset=ReviewPolicy.objects.all(),
        label='Policy (ID)',
    )
    reviewer_group_id = django_filters.ModelMultipleChoiceFilter(
        queryset=Group.objects.all(),
        label='Reviewer group (ID)',
    )

    class Meta:
        model = ReviewPolicyRule
        fields = ('id', 'policy_id', 'reviewer_group_id', 'required_approvals')

    def search(self, queryset, name, value):
        if not value.strip():
            return queryset
        return queryset.filter(Q(policy__name__icontains=value) | Q(reviewer_group__name__icontains=value))


class ChangeRequestFilterSet(NetBoxModelFilterSet):
    status = django_filters.MultipleChoiceFilter(
        choices=ChangeRequestStatusChoices,
    )
    policies_id = django_filters.ModelMultipleChoiceFilter(
        field_name='policies',
        queryset=ReviewPolicy.objects.all(),
        label='Policy (ID)',
    )

    class Meta:
        model = ChangeRequest
        fields = ('id', 'branch_id', 'status', 'title')

    def search(self, queryset, name, value):
        if not value.strip():
            return queryset
        return queryset.filter(Q(title__icontains=value) | Q(description__icontains=value))


class ChangeRequestReviewFilterSet(NetBoxModelFilterSet):
    change_request_id = django_filters.ModelMultipleChoiceFilter(
        queryset=ChangeRequest.objects.all(),
        label='Change request (ID)',
    )

    class Meta:
        model = ChangeRequestReview
        fields = ('id', 'change_request_id', 'reviewer_id', 'status')

    def search(self, queryset, name, value):
        if not value.strip():
            return queryset
        return queryset.filter(comment__icontains=value)
