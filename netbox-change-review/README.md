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

## Requirements

* NetBox 4.7.x
* [`netbox-branching`](https://github.com/netboxlabs/netbox-branching) 1.2.x, installed
  and enabled *before* this plugin in `PLUGINS` (see its own README for the required
  `DATABASES` / `DATABASE_ROUTERS` setup and database `GRANT CREATE` prerequisite).

## Installation

```bash
pip install netboxlabs-netbox-branching==1.2.1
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
