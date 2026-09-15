from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db.models import Count
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.translation import gettext_lazy as _
from django.views.generic import View

from netbox.views import generic
from utilities.views import register_model_view

from . import filtersets, forms, tables
from .models import ChangeRequest, ChangeRequestReview, ReviewPolicy, ReviewPolicyRule

#
# Review policies
#


@register_model_view(ReviewPolicy, 'list', path='', detail=False)
class ReviewPolicyListView(generic.ObjectListView):
    queryset = ReviewPolicy.objects.annotate(rule_count=Count('rules', distinct=True))
    filterset = filtersets.ReviewPolicyFilterSet
    filterset_form = forms.ReviewPolicyFilterForm
    table = tables.ReviewPolicyTable


@register_model_view(ReviewPolicy)
class ReviewPolicyView(generic.ObjectView):
    queryset = ReviewPolicy.objects.all()
    template_name = 'change_review/reviewpolicy.html'

    def get_extra_context(self, request, instance):
        return {
            'rules': instance.rules.select_related('reviewer_group').all(),
        }


@register_model_view(ReviewPolicy, 'add', detail=False)
@register_model_view(ReviewPolicy, 'edit')
class ReviewPolicyEditView(generic.ObjectEditView):
    queryset = ReviewPolicy.objects.all()
    form = forms.ReviewPolicyForm


@register_model_view(ReviewPolicy, 'delete')
class ReviewPolicyDeleteView(generic.ObjectDeleteView):
    queryset = ReviewPolicy.objects.all()


@register_model_view(ReviewPolicy, 'bulk_edit', path='edit', detail=False)
class ReviewPolicyBulkEditView(generic.BulkEditView):
    queryset = ReviewPolicy.objects.all()
    filterset = filtersets.ReviewPolicyFilterSet
    table = tables.ReviewPolicyTable
    form = forms.ReviewPolicyForm


@register_model_view(ReviewPolicy, 'bulk_delete', path='delete', detail=False)
class ReviewPolicyBulkDeleteView(generic.BulkDeleteView):
    queryset = ReviewPolicy.objects.all()
    filterset = filtersets.ReviewPolicyFilterSet
    table = tables.ReviewPolicyTable


#
# Review policy rules
#


@register_model_view(ReviewPolicyRule, 'list', path='', detail=False)
class ReviewPolicyRuleListView(generic.ObjectListView):
    queryset = ReviewPolicyRule.objects.all()
    filterset = filtersets.ReviewPolicyRuleFilterSet
    filterset_form = forms.ReviewPolicyRuleFilterForm
    table = tables.ReviewPolicyRuleTable


@register_model_view(ReviewPolicyRule)
class ReviewPolicyRuleView(generic.ObjectView):
    queryset = ReviewPolicyRule.objects.all()


@register_model_view(ReviewPolicyRule, 'add', detail=False)
@register_model_view(ReviewPolicyRule, 'edit')
class ReviewPolicyRuleEditView(generic.ObjectEditView):
    queryset = ReviewPolicyRule.objects.all()
    form = forms.ReviewPolicyRuleForm


@register_model_view(ReviewPolicyRule, 'delete')
class ReviewPolicyRuleDeleteView(generic.ObjectDeleteView):
    queryset = ReviewPolicyRule.objects.all()


@register_model_view(ReviewPolicyRule, 'bulk_delete', path='delete', detail=False)
class ReviewPolicyRuleBulkDeleteView(generic.BulkDeleteView):
    queryset = ReviewPolicyRule.objects.all()
    filterset = filtersets.ReviewPolicyRuleFilterSet
    table = tables.ReviewPolicyRuleTable


#
# Change requests
#


@register_model_view(ChangeRequest, 'list', path='', detail=False)
class ChangeRequestListView(generic.ObjectListView):
    queryset = ChangeRequest.objects.all()
    filterset = filtersets.ChangeRequestFilterSet
    filterset_form = forms.ChangeRequestFilterForm
    table = tables.ChangeRequestTable


@register_model_view(ChangeRequest)
class ChangeRequestView(generic.ObjectView):
    queryset = ChangeRequest.objects.all()
    template_name = 'change_review/changerequest.html'

    def get_extra_context(self, request, instance):
        approved, rejected, rule_results = instance.compliance()
        current_review_ids = {review.pk for review in instance.current_reviews()}
        return {
            'reviews': [
                (review, review.pk in current_review_ids)
                for review in instance.reviews.select_related('reviewer').all()
            ],
            'rule_results': rule_results,
            'is_approved': approved,
            'is_rejected': rejected,
            'review_form': forms.ChangeRequestReviewForm(),
        }


@register_model_view(ChangeRequest, 'add', detail=False)
@register_model_view(ChangeRequest, 'edit')
class ChangeRequestEditView(generic.ObjectEditView):
    queryset = ChangeRequest.objects.all()
    form = forms.ChangeRequestForm

    def alter_object(self, obj, request, url_args, url_kwargs):
        if not obj.pk:
            obj.created_by = request.user
        return obj


@register_model_view(ChangeRequest, 'delete')
class ChangeRequestDeleteView(generic.ObjectDeleteView):
    queryset = ChangeRequest.objects.all()


@register_model_view(ChangeRequest, 'bulk_delete', path='delete', detail=False)
class ChangeRequestBulkDeleteView(generic.BulkDeleteView):
    queryset = ChangeRequest.objects.all()
    filterset = filtersets.ChangeRequestFilterSet
    table = tables.ChangeRequestTable


@register_model_view(ChangeRequest, name='review', path='review')
class ChangeRequestReviewSubmitView(LoginRequiredMixin, View):
    """
    Handles submission of a single review against a change request. Not a generic
    NetBoxModelForm view: a review always belongs to the requesting user and the change
    request identified in the URL, so a minimal dedicated view keeps that invariant.
    """
    queryset = ChangeRequest.objects.all()

    def post(self, request, pk):
        change_request = get_object_or_404(self.queryset, pk=pk)
        if not request.user.has_perm('change_review.add_changerequestreview'):
            messages.error(request, _('You do not have permission to review change requests.'))
            return redirect(change_request.get_absolute_url())

        form = forms.ChangeRequestReviewForm(request.POST)
        if form.is_valid():
            review = form.save(commit=False)
            review.change_request = change_request
            review.reviewer = request.user
            review.save()
            messages.success(request, _('Your review has been recorded.'))
        else:
            messages.error(request, _('Unable to save review: %(errors)s') % {'errors': form.errors.as_text()})

        return redirect(change_request.get_absolute_url())


#
# Change request reviews
#


@register_model_view(ChangeRequestReview, 'list', path='', detail=False)
class ChangeRequestReviewListView(generic.ObjectListView):
    queryset = ChangeRequestReview.objects.all()
    filterset = filtersets.ChangeRequestReviewFilterSet
    table = tables.ChangeRequestReviewTable


@register_model_view(ChangeRequestReview, 'delete')
class ChangeRequestReviewDeleteView(generic.ObjectDeleteView):
    queryset = ChangeRequestReview.objects.all()
