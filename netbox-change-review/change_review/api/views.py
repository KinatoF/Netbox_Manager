from django.db.models import Count

from netbox.api.viewsets import NetBoxModelViewSet

from .. import filtersets
from ..models import ChangeRequest, ChangeRequestReview, ReviewPolicy, ReviewPolicyRule
from . import serializers

__all__ = (
    'ChangeRequestReviewViewSet',
    'ChangeRequestViewSet',
    'ReviewPolicyRuleViewSet',
    'ReviewPolicyViewSet',
)


class ReviewPolicyViewSet(NetBoxModelViewSet):
    queryset = ReviewPolicy.objects.annotate(rule_count=Count('rules', distinct=True)).prefetch_related('tags')
    serializer_class = serializers.ReviewPolicySerializer
    filterset_class = filtersets.ReviewPolicyFilterSet


class ReviewPolicyRuleViewSet(NetBoxModelViewSet):
    queryset = ReviewPolicyRule.objects.select_related('policy', 'reviewer_group').prefetch_related('tags')
    serializer_class = serializers.ReviewPolicyRuleSerializer
    filterset_class = filtersets.ReviewPolicyRuleFilterSet


class ChangeRequestViewSet(NetBoxModelViewSet):
    queryset = ChangeRequest.objects.select_related('branch', 'created_by').prefetch_related('policies', 'tags')
    serializer_class = serializers.ChangeRequestSerializer
    filterset_class = filtersets.ChangeRequestFilterSet

    def perform_create(self, serializer):
        instance = serializer.save(created_by=self.request.user)
        if not instance.policies.exists():
            instance.policies.set(ReviewPolicy.objects.filter(enabled=True))
        instance.evaluate(save=True)


class ChangeRequestReviewViewSet(NetBoxModelViewSet):
    queryset = ChangeRequestReview.objects.select_related('change_request', 'reviewer').prefetch_related('tags')
    serializer_class = serializers.ChangeRequestReviewSerializer
    filterset_class = filtersets.ChangeRequestReviewFilterSet

    def perform_create(self, serializer):
        serializer.save(reviewer=self.request.user)
