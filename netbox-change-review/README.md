# netbox-change-review

An original, open-source (Apache-2.0) change review and approval workflow for
[netbox-branching](https://github.com/netboxlabs/netbox-branching), built as a NetBox
plugin.

## Relationship to NetBox Labs' products

This plugin is **not affiliated with, endorsed by, or derived from NetBox Labs**. It does
not use, copy, or reference any NetBox Labs source code. NetBox Labs offers its own
proprietary "NetBox Change Management" add-on for NetBox Cloud/Enterprise; that add-on's
source is not published, so nothing from it could be (or was) reused here. This plugin is
an independent, clean-room implementation of a similar *category* of feature — policy-driven
review and approval of branch merges — built entirely against `netbox-branching`'s public,
documented plugin extension points (`Branch.register_preaction_check()` and its `post_sync`
signal).

## What it does

* Define one or more **Review Policies**, each enabled/disabled independently.
* Each policy holds one or more **rules**: a reviewer group, and the minimum number of
  distinct approvals required from that group.
* Create a **Change Request** for a branch, and assign it one or more policies.
* Reviewers submit **Approve** / **Request Changes** / **Comment** reviews against a change
  request.
* A change request's status (`Needs review` / `Approved` / `Rejected`) is recomputed
  automatically whenever:
  * a review is submitted, edited, or removed;
  * a policy's rules, reviewer groups, or group memberships change;
  * the branch receives new changes synced in from main (which renders prior reviews
    stale, reverting the request to `Needs review`).
* A branch **cannot be merged** until its change request is `Approved`. This is enforced
  via `netbox_branching.models.Branch.register_preaction_check()` — no core NetBox or
  netbox-branching code is modified.
* Optionally, **`main` itself can be protected**: with `require_branch` enabled (off by
  default), creating, changing, or deleting any branch-aware object is blocked unless a
  branch is active, forcing all changes through a branch and a reviewed change request
  before they can reach main. See "Protecting main" below.

## Protecting main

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
- in both the UI and the REST API - against any model `netbox_branching` tracks
(`netbox_branching.utilities.supports_branching()`) whenever no branch is active,
redirecting the user (or, for API requests, returning a 403) with an explanatory message.
It's off by default because it's a significant workflow change that existing deployments
should opt into deliberately.

## Requirements

* NetBox 4.7.x
* [`netbox-branching`](https://github.com/netboxlabs/netbox-branching) 1.2.x, installed
  and enabled *before* this plugin in `PLUGINS` (see its own README for the required
  `DATABASES` / `DATABASE_ROUTERS` setup and database `GRANT CREATE` prerequisite).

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
this repository for the complete setup, including the `netbox_branching` database wiring.

## License

Apache License 2.0 — see [LICENSE](LICENSE). This is original code; see "Relationship to
NetBox Labs' products" above.
