from utilities.choices import ChoiceSet

__all__ = (
    'ChangeRequestStatusChoices',
    'ReviewStatusChoices',
)


class ChangeRequestStatusChoices(ChoiceSet):
    key = 'ChangeRequest.status'

    STATUS_NEEDS_REVIEW = 'needs_review'
    STATUS_APPROVED = 'approved'
    STATUS_REJECTED = 'rejected'
    STATUS_MERGED = 'merged'

    CHOICES = [
        (STATUS_NEEDS_REVIEW, 'Needs review', 'yellow'),
        (STATUS_APPROVED, 'Approved', 'green'),
        (STATUS_REJECTED, 'Changes requested', 'red'),
        (STATUS_MERGED, 'Merged', 'blue'),
    ]


class ReviewStatusChoices(ChoiceSet):
    key = 'ChangeRequestReview.status'

    STATUS_APPROVED = 'approved'
    STATUS_REJECTED = 'rejected'
    STATUS_COMMENTED = 'commented'

    CHOICES = [
        (STATUS_APPROVED, 'Approved', 'green'),
        (STATUS_REJECTED, 'Changes requested', 'red'),
        (STATUS_COMMENTED, 'Commented', 'cyan'),
    ]
