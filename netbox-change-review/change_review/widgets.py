from django import forms

__all__ = (
    'ReviewStatusRadioSelect',
)


class ReviewStatusRadioSelect(forms.RadioSelect):
    """
    A RadioSelect widget rendered with Bootstrap 5 "form-check" markup, matching the
    rest of NetBox's UI. Plain `forms.RadioSelect()` renders bare <input>/<label>
    pairs with none of the classes NetBox's stylesheet expects, which left each
    option looking like an empty, unstyled box next to its label.
    """
    template_name = 'change_review/widgets/radio_select.html'
