from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from rest_framework import serializers

from netbox.api.fields import ChoiceField
from netbox.api.serializers import NetBoxModelSerializer, OrganizationalModelSerializer
from users.api.serializers import GroupSerializer, UserSerializer

try:
    from netbox_branching.api.serializers import BranchSerializer
except ImportError:  # pragma: no cover
    BranchSerializer = None

from ..choices import ChangeRequestStatusChoices, ReviewStatusChoices
from ..models import ChangeRequest, ChangeRequestReview, ReviewPolicy, ReviewPolicyRule

__all__ = (
    'ChangeRequestReviewSerializer',
    'ChangeRequestSerializer',
    'ReviewPolicyRuleSerializer',
    'ReviewPolicySerializer',
)

User = get_user_model()


class ReviewPolicySerializer(OrganizationalModelSerializer):
    class Meta:
        model = ReviewPolicy
        fields = (
            'id', 'url', 'display', 'name', 'slug', 'enabled', 'description', 'tags', 'custom_fields',
            'created', 'last_updated',
        )
        brief_fields = ('id', 'url', 'display', 'name', 'slug', 'enabled')


class ReviewPolicyRuleSerializer(NetBoxModelSerializer):
    policy = ReviewPolicySerializer(nested=True)
    reviewer_group = GroupSerializer(nested=True)

    class Meta:
        model = ReviewPolicyRule
        fields = (
            'id', 'url', 'display', 'policy', 'reviewer_group', 'required_approvals', 'tags', 'custom_fields',
            'created', 'last_updated',
        )
        brief_fields = ('id', 'url', 'display', 'policy', 'reviewer_group', 'required_approvals')


class ChangeRequestSerializer(NetBoxModelSerializer):
    branch = BranchSerializer(nested=True) if BranchSerializer else serializers.PrimaryKeyRelatedField(read_only=True)
    status = ChoiceField(choices=ChangeRequestStatusChoices, read_only=True)
    policies = ReviewPolicySerializer(nested=True, many=True, required=False)
    created_by = UserSerializer(nested=True, required=False, allow_null=True)

    class Meta:
        model = ChangeRequest
        fields = (
            'id', 'url', 'display', 'branch', 'title', 'description', 'status', 'policies', 'created_by', 'tags',
            'custom_fields', 'created', 'last_updated',
        )
        brief_fields = ('id', 'url', 'display', 'title', 'branch', 'status')


class ChangeRequestReviewSerializer(NetBoxModelSerializer):
    change_request = ChangeRequestSerializer(nested=True)
    reviewer = UserSerializer(nested=True)
    status = ChoiceField(choices=ReviewStatusChoices)

    class Meta:
        model = ChangeRequestReview
        fields = (
            'id', 'url', 'display', 'change_request', 'reviewer', 'status', 'comment', 'tags', 'custom_fields',
            'created', 'last_updated',
        )
        brief_fields = ('id', 'url', 'display', 'change_request', 'reviewer', 'status')
