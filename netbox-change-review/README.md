# netbox-change-review

An original, open-source (Apache-2.0) change review and approval workflow for
[netbox-branching](https://github.com/netboxlabs/netbox-branching), built as a NetBox
plugin. It adds a GitHub-style "open a change request, get it reviewed, then merge"
workflow on top of netbox-branching's branches, without modifying netbox-branching
itself in any way.

## Relationship to NetBox Labs' products

This plugin is **not affiliated with, endorsed by, or derived from NetBox Labs**. It does
not use, copy, or reference any NetBox Labs source code. NetBox Labs offers its own
proprietary "NetBox Change Management" add-on for NetBox Cloud/Enterprise; that add-on's
source is not published, so nothing from it could be (or was) reused here. This plugin is
an independent, clean-room implementation of a similar *category* of feature — policy-driven
review and approval of branch merges — built entirely against netbox-branching's public,
documented plugin extension points:

* `Branch.register_preaction_check()` — gates the `merge` action on this plugin's own
  change request/review status (`merge_gate.py`).
* `register_branching_resolver()` — exempts this plugin's own models (policies, change
  requests, reviews) from netbox-branching's per-branch schema routing, since they're
  governance metadata *about* a branch, not inventory data that should diverge per
  branch (`branching.py`).

Everything else — the UI, notifications, dashboard widget, event types, and the branch
activation/deletion polish described below — is built with ordinary, documented NetBox
plugin APIs (`register_model_view()`, `PluginConfig.middleware`, NetBox's `EventType`/
`Notification` system, `django-tables2`, etc.), the same way any other NetBox plugin
would be.

## What it does

### Review workflow

* Define one or more **Review Policies**, each enabled/disabled independently.
* Each policy holds one or more **rules**: a reviewer group, and the minimum number of
  distinct approvals required from that group.
* Create a **Change Request** for a branch, and assign it one or more policies (leaving
  the field blank assigns all currently-enabled policies by default).
* Reviewers submit **Approve** / **Request Changes** / **Comment** reviews directly from
  the change request's page, which also lists what the branch actually changes — each
  affected object with a Created/Updated/Deleted badge, linked to netbox_branching's own
  diff view, capped at 15 with a "see all" link. An object also independently changed in
  `main` since the branch was created shows a **Conflict** badge and sorts to the top.
* A change request's status (`Needs review` / `Approved` / `Rejected` / `Merged`) is
  recomputed automatically whenever:
  * a review is submitted, edited, or removed;
  * a policy's rules, reviewer groups, or group memberships change (e.g. an LDAP/SSO
    group sync);
  * the branch receives new changes synced in from main (which renders prior reviews
    stale, reverting the request to `Needs review`).
  Approval is sticky: an indirect change (a relaxed rule, a reviewer added to a group)
  can *promote* a request to `Approved`, but never demotes one that's already there —
  only an explicit "Request changes" review or new changes to the branch can do that.
* **Merged** is a fourth, terminal status, set automatically once the branch is actually
  merged. Once there, no review/rule/policy change can move it off that status again, and
  the server rejects any further Approve/Reject review submitted against it (a plain
  comment still goes through, since it never affects status).
* A branch **cannot be merged** until its change request is `Approved`. This is enforced
  via `Branch.register_preaction_check()` — no core NetBox or netbox-branching code is
  modified. A **Merge now** button appears on an approved change request's page (a
  shortcut for netbox-branching's own "Merge" button), and while the merge is running the
  page updates itself automatically every couple of seconds, with no need to keep
  refreshing to find out whether it finished; a failed merge's banner links straight to
  that job's log.
* Optionally, merging can happen **automatically**: set `auto_merge: True` to enqueue the
  merge, attributed to the reviewer, the instant their approval brings a change request to
  `Approved`. Off by default — by default, approval only unblocks the manual button.

### Notifications and dashboard

* Reviewers get a real NetBox **Notification** (bell icon + account **Notifications** tab)
  the moment a policy is assigned to a change request — every member of each rule's
  reviewer group, except the request's own author.
* A change request's author is notified when it reaches **Approved**, **Rejected**, or
  **Merged**, and also whenever it receives a plain comment (naming who left it, e.g.
  "alice commented on Fix VLAN assignment") — no notification if the author comments on
  their own request.
* These four events are also registered NetBox **EventTypes**
  (`change_review.change_request_submitted/approved/rejected/merged/commented`): an admin
  can attach a webhook, script, or notification group to any of them from NetBox's
  ordinary **Event Rules** admin UI, no plugin-specific configuration needed.
* The **My Pending Reviews** dashboard widget (dashboard → Add Widget → Change Review)
  shows, at a glance, the open change requests on which you're an eligible reviewer but
  haven't yet submitted a review.

### Compliance recordkeeping

**Change Review → Requests → Audit Report** lists every change request with its full
review history (every review ever submitted, not just current ones) and, once merged,
when that happened. It's filterable the same way the change requests list is (status,
branch, policy, date range), and its **Export** button produces a CSV of the filtered
rows.

### Smoothing over netbox-branching's own branch lifecycle

A few small UX fixes, layered on top of netbox-branching's own branch pages via
`register_model_view()` and plugin middleware, without touching its code:

* Creating a branch switches you onto it immediately — no separate "switch branch" step
  afterward. If it's still provisioning, a brief "Preparing your branch…" page polls
  automatically and takes you to it the moment it's ready.
* Confirming the deletion of the branch you currently have active deactivates it first,
  automatically — netbox-branching correctly refuses to delete the active branch (it
  would drop the schema your own connection may still be routed to), but previously that
  refusal just bounced you back to the same page with no obvious next step.

### Protecting main (optional)

By default this plugin only gates *merging* a branch. To also require that changes be
made *through* a branch in the first place — closer to a GitHub "protected branch" —
enable `require_branch` in `PLUGINS_CONFIG`:

```python
PLUGINS_CONFIG = {
    'change_review': {
        'require_branch': True,
        # Superusers bypass the restriction by default; set to False for strict
        # enforcement with no exceptions.
        'exempt_superusers': True,
    },
}
```

This is implemented as `change_review.middleware.RequireBranchMiddleware` (installed
automatically via `PluginConfig.middleware`), which blocks create/change/delete requests
— in both the UI and the REST API — against any model netbox_branching tracks
(`netbox_branching.utilities.supports_branching()`) whenever no branch is active,
redirecting the user (or, for API requests, returning a 403) with an explanatory message.
It's off by default because it's a significant workflow change that existing deployments
should opt into deliberately.

## Configuration reference

```python
PLUGINS_CONFIG = {
    'change_review': {
        # Block branches with no change request from merging at all. If False, only
        # branches WITH a change request are gated.
        'require_change_request': True,  # default: True

        # Require a branch to be active before any branch-aware object can be
        # created/changed/deleted - see "Protecting main" above.
        'require_branch': False,  # default: False

        # Superusers bypass require_branch by default.
        'exempt_superusers': True,  # default: True

        # Enqueue a branch's merge automatically, attributed to the reviewer, the
        # moment a submitted review brings its change request to Approved.
        'auto_merge': False,  # default: False
    },
}
```

## Requirements

* NetBox 4.7.x
* [`netbox-branching`](https://github.com/netboxlabs/netbox-branching) 1.2.x, installed
  and enabled *before* this plugin in `PLUGINS` (see its own README for the required
  `DATABASES` / `DATABASE_ROUTERS` setup and database `GRANT CREATE` prerequisite).

See [`COMPATIBILITY.md`](COMPATIBILITY.md) for the exact version matrix and a detailed
changelog of every release.

## Installation

```bash
pip install netboxlabs-netbox-branching==1.2.3
pip install -e /path/to/netbox-change-review
```

In `configuration.py`:

```python
PLUGINS = [
    'netbox_branching',  # must come before change_review
    'change_review',
]
```

Then run migrations:

```bash
./manage.py migrate
```

See [`../docs/change-review-and-branching.md`](../docs/change-review-and-branching.md) in
this repository for the complete setup, including the `netbox_branching` database wiring,
and a full walkthrough of the review workflow.

## Running the tests

```bash
export NETBOX_CONFIGURATION=netbox.configuration_testing_change_review
./manage.py test change_review
```

See [`.github/workflows/change-review-ci.yml`](../.github/workflows/change-review-ci.yml)
for the CI configuration this mirrors (lint + tests against a real PostgreSQL service
container).

## License

Apache License 2.0 — see [LICENSE](LICENSE). This is original code; see "Relationship to
NetBox Labs' products" above.
