"""
Shared helper for actually enqueueing a branch's merge, used by both the manual
"Merge now" action (views.py) and the optional auto_merge setting (signals.py). Uses
netbox_branching's public MergeBranchJob - the same background job its own "Merge"
button on the branch page enqueues - so a triggered merge behaves identically to one a
user starts by hand (merge gate included; see merge_gate.py).
"""


def enqueue_merge(branch, user):
    """
    Enqueue a MergeBranchJob for `branch`, attributed to `user`. Returns True if the job
    was enqueued, or False if the branch isn't currently mergeable (not ready, already
    merging/merged, or rejected by a registered merge gate - including this plugin's
    own). Safe to call speculatively: it never raises for an unmergeable branch.
    """
    from netbox_branching.jobs import MergeBranchJob

    if not branch.ready or not branch.can_merge:
        return False

    MergeBranchJob.enqueue(instance=branch, user=user, commit=True)
    return True
