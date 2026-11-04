from django import forms
from django.utils.translation import gettext_lazy as _

from netbox.forms import (
    NetBoxModelFilterSetForm,
    NetBoxModelForm,
    OrganizationalModelFilterSetForm,
    OrganizationalModelForm,
)
from users.models import Group
from utilities.forms.fields import CommentField, DynamicModelChoiceField, DynamicModelMultipleChoiceField
from utilities.forms.rendering import FieldSet

try:
    from netbox_branching.models import Branch
except ImportError:  # pragma: no cover - guarded for import-time tooling only
    Branch = None

from .choices import ReviewStatusChoices
from .models import ChangeRequest, ChangeRequestReview, ReviewPolicy, ReviewPolicyRule
from .widgets import ReviewStatusRadioSelect

__all__ = (
    'ChangeRequestFilterForm',
    'ChangeRequestForm',
    'ChangeRequestReviewForm',
    'ReviewPolicyFilterForm',
    'ReviewPolicyForm',
    'ReviewPolicyRuleFilterForm',
    'ReviewPolicyRuleForm',
)


class ReviewPolicyForm(OrganizationalModelForm):
    fieldsets = (
        FieldSet('name', 'slug', 'enabled', 'description', 'tags', name=_('Review Policy')),
    )

    class Meta:
        model = ReviewPolicy
        fields = ('name', 'slug', 'enabled', 'description', 'tags')


class ReviewPolicyFilterForm(OrganizationalModelFilterSetForm):
    model = ReviewPolicy
    enabled = forms.NullBooleanField(
        required=False,
        widget=forms.Select(choices=[('', '---------'), (True, 'Yes'), (False, 'No')]),
    )


class ReviewPolicyRuleForm(NetBoxModelForm):
    policy = DynamicModelChoiceField(
        queryset=ReviewPolicy.objects.all(),
    )
    reviewer_group = DynamicModelChoiceField(
        queryset=Group.objects.all(),
    )
    fieldsets = (
        FieldSet('policy', 'reviewer_group', 'required_approvals', 'tags', name=_('Review Policy Rule')),
    )

    class Meta:
        model = ReviewPolicyRule
        fields = ('policy', 'reviewer_group', 'required_approvals', 'tags')


class ReviewPolicyRuleFilterForm(NetBoxModelFilterSetForm):
    model = ReviewPolicyRule
    policy_id = DynamicModelMultipleChoiceField(
        queryset=ReviewPolicy.objects.all(),
        required=False,
        label=_('Policy'),
    )
    reviewer_group_id = DynamicModelMultipleChoiceField(
        queryset=Group.objects.all(),
        required=False,
        label=_('Reviewer group'),
    )


class ChangeRequestForm(NetBoxModelForm):
    branch = DynamicModelChoiceField(
        queryset=Branch.objects.all() if Branch else None,
    )
    policies = DynamicModelMultipleChoiceField(
        queryset=ReviewPolicy.objects.filter(enabled=True),
        required=False,
        help_text=_('Policies which must be satisfied before this request is approved. Defaults to all enabled '
                     'policies if none are selected.'),
    )
    description = CommentField(
        label=_('Description'),
    )
    fieldsets = (
        FieldSet('branch', 'title', 'policies', 'tags', name=_('Change Request')),
        FieldSet('description', name=_('Description')),
    )

    class Meta:
        model = ChangeRequest
        fields = ('branch', 'title', 'description', 'policies', 'tags')

    def save(self, commit=True):
        instance = super().save(commit=False)
        is_new = instance.pk is None
        if commit:
            instance.save()
            if is_new and not self.cleaned_data.get('policies'):
                instance.policies.set(ReviewPolicy.objects.filter(enabled=True))
            else:
                self.save_m2m()
            instance.evaluate(save=True)
        return instance


class ChangeRequestFilterForm(NetBoxModelFilterSetForm):
    model = ChangeRequest
    status = forms.MultipleChoiceField(
        choices=[],
        required=False,
    )
    policies_id = DynamicModelMultipleChoiceField(
        queryset=ReviewPolicy.objects.all(),
        required=False,
        label=_('Policy'),
    )

    def __init__(self, *args, **kwargs):
        from .choices import ChangeRequestStatusChoices
        super().__init__(*args, **kwargs)
        self.fields['status'].choices = ChangeRequestStatusChoices


class ChangeRequestReviewForm(forms.ModelForm):
    """
    A minimal form for submitting a single review against a change request. Rendered
    inline on the ChangeRequest detail page rather than as a standalone edit view.
    """
    status = forms.ChoiceField(
        choices=ReviewStatusChoices,
        widget=ReviewStatusRadioSelect(),
    )

    class Meta:
        model = ChangeRequestReview
        fields = ('status', 'comment')
        widgets = {
            'comment': forms.Textarea(attrs={'rows': 3, 'class': 'form-control'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['comment'].required = False
