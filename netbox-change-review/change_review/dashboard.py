"""
A "My Pending Reviews" dashboard widget: lists the open change requests on which the
viewing user is an eligible reviewer but hasn't yet submitted a review - see
models.ChangeRequest.pending_for_reviewer().
"""
from django import forms
from django.utils.translation import gettext_lazy as _

from extras.dashboard.utils import register_widget
from extras.dashboard.widgets import DashboardWidget, WidgetConfigForm

__all__ = (
    'PendingReviewsWidget',
)


@register_widget
class PendingReviewsWidget(DashboardWidget):
    default_title = _('My Pending Reviews')
    description = _('Change requests awaiting your review.')
    template_name = 'change_review/dashboard/widgets/pending_reviews.html'
    width = 6
    height = 4
    default_config = {
        'max_items': 10,
    }

    class ConfigForm(WidgetConfigForm):
        max_items = forms.IntegerField(
            min_value=1,
            required=False,
            help_text=_('The maximum number of change requests to display'),
        )

    def render(self, request):
        from django.template.loader import render_to_string

        from .models import ChangeRequest

        if request.user.is_anonymous:
            change_requests = []
        else:
            change_requests = ChangeRequest.pending_for_reviewer(request.user)
            if max_items := self.config.get('max_items'):
                change_requests = change_requests[:max_items]

        return render_to_string(self.template_name, {
            'change_requests': change_requests,
        })
