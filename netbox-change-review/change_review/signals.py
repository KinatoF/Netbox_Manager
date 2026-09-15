"""
Keeps ChangeRequest.status in sync with:

* new reviews being submitted, edited, or withdrawn
* review policy rules being added, changed, or removed
* reviewer group membership changes
* the associated branch receiving new changes from main (which renders
  existing reviews stale, per netbox_branching's `post_sync` signal)
"""
from django.contrib.auth import get_user_model
from django.core.exceptions import ObjectDoesNotExist
from django.db.models.signals import m2m_changed, post_delete, post_save
from django.dispatch import receiver

from .models import ChangeRequest, ChangeRequestReview, ReviewPolicy, ReviewPolicyRule

User = get_user_model()


def _reevaluate(change_request):
    change_request.evaluate(save=True)


@receiver(post_save, sender=ChangeRequestReview)
@receiver(post_delete, sender=ChangeRequestReview)
def handle_review_changed(instance, **kwargs):
    try:
        change_request = instance.change_request
    except ObjectDoesNotExist:
        return
    _reevaluate(change_request)


@receiver(post_save, sender=ReviewPolicyRule)
@receiver(post_delete, sender=ReviewPolicyRule)
def handle_rule_changed(instance, **kwargs):
    for change_request in ChangeRequest.objects.filter(policies=instance.policy).distinct():
        _reevaluate(change_request)


@receiver(post_save, sender=ReviewPolicy)
def handle_policy_changed(instance, **kwargs):
    # Covers, in particular, a policy being enabled/disabled: change requests using it
    # must be reevaluated immediately, not just the next time something else touches them.
    for change_request in instance.change_requests.all():
        _reevaluate(change_request)


@receiver(m2m_changed, sender=User.groups.through)
def handle_group_membership_changed(action, **kwargs):
    if action not in ('post_add', 'post_remove', 'post_clear'):
        return
    for change_request in ChangeRequest.objects.filter(
        policies__rules__isnull=False
    ).distinct():
        _reevaluate(change_request)


@receiver(m2m_changed, sender=ChangeRequest.policies.through)
def handle_policies_changed(instance, action, **kwargs):
    if action not in ('post_add', 'post_remove', 'post_clear'):
        return
    _reevaluate(instance)


def handle_branch_synced(sender, branch, **kwargs):
    """
    New changes merged into a branch from main render existing reviews stale, so the
    associated change request (if any) must be re-evaluated. Connected below to
    netbox_branching's `post_sync` signal.
    """
    try:
        change_request = branch.change_request
    except ObjectDoesNotExist:
        return
    _reevaluate(change_request)


try:
    from netbox_branching.signals import post_sync
    post_sync.connect(handle_branch_synced, dispatch_uid='change_review_handle_branch_synced')
except ImportError:
    # netbox_branching is a required dependency of this plugin; if it isn't installed,
    # merge gating (see merge_gate.py) will already have failed loudly at app load time.
    pass
