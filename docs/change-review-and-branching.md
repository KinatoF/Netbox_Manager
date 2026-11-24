# Branching and Change Review

This fork ships with two things layered on top of stock NetBox:

1. **[`netbox-branching`](https://github.com/netboxlabs/netbox-branching)** — NetBox Labs'
   official, open-source (source-available) plugin providing git-like branches for NetBox
   data. It is installed as an ordinary pip package, unmodified, exactly as recommended by
   its own documentation.
2. **`change_review`** — an original plugin, developed in this repository
   (`netbox-change-review/`), which adds a policy-driven review/approval workflow on top of
   `netbox-branching`'s branches, and blocks merging a branch until it has been approved.
   `change_review` is *not* NetBox Labs' proprietary "NetBox Change Management" product
   (which is closed-source and only available under NetBox Cloud/Enterprise); it is a
   clean-room implementation built only against `netbox-branching`'s public plugin
   extension points. See [`netbox-change-review/README.md`](../netbox-change-review/README.md)
   for details and the "Relationship to NetBox Labs' products" note.

## Why two separate plugins?

`netbox-branching`'s source is published under the **NetBox Limited Use License 1.0**,
which permits installing and running it as a plugin against your own NetBox instance, but
does **not** permit copying, modifying, or redistributing its source code (e.g. vendoring
it into this fork), nor using it to build a competing product. Installing it unmodified via
`pip`, as documented here, is the license-compliant way to use it. `change_review`, by
contrast, is original code written for this repository and distributed under Apache-2.0.

## 1. Install the plugins

Create (or edit) `local_requirements.txt` in the repository root — this file is
git-ignored by design (NetBox's own convention: see `upgrade.sh`), since its contents are
deployment-specific:

```text
netboxlabs-netbox-branching==1.2.3
-e ./netbox-change-review
```

Then, from your NetBox virtual environment:

```bash
pip install -r local_requirements.txt
```

(If you use `netbox-docker` instead, see
[netbox-branching's own Docker notes](https://github.com/netboxlabs/netbox-branching/blob/main/docs/netbox-docker.md)
for the equivalent `Dockerfile` approach — add both packages there instead.)

## 2. Grant the database user schema-creation rights

`netbox-branching` provisions one PostgreSQL schema per branch, so its database role needs
`CREATE` on the database:

```sql
GRANT CREATE ON DATABASE netbox TO netbox;
```

(Replace `netbox`/`netbox` with your actual database name and role.)

## 3. Configure NetBox

In `netbox/netbox/configuration.py`, enable both plugins — **`netbox_branching` must come
before `change_review`** in the list:

```python
PLUGINS = [
    'netbox_branching',
    'change_review',
]
```

Also in `configuration.py`, define your database connection as `DATABASE` (singular, **not**
`DATABASES` — NetBox refuses to start if both are set):

```python
DATABASE = {
    'ENGINE': 'django.db.backends.postgresql',
    'NAME': 'netbox',
    'USER': 'netbox',
    'PASSWORD': 'netbox',
    'HOST': 'localhost',
    'PORT': '',
    'CONN_MAX_AGE': 300,
}
```

Then create `netbox/netbox/local_settings.py` (also git-ignored) to wrap that connection
with `netbox-branching`'s per-branch schema router:

```python
from netbox_branching.utilities import DynamicSchemaDict

from .configuration import DATABASE

DATABASES = DynamicSchemaDict({
    'default': DATABASE,
})

DATABASE_ROUTERS = [
    'netbox_branching.database.BranchAwareRouter',
]
```

This mirrors the wiring documented directly by `netbox-branching`
(see its [installation guide](https://github.com/netboxlabs/netbox-branching/blob/develop/docs/index.md)).

## 4. Apply migrations

```bash
./manage.py migrate
```

This applies both `netbox_branching`'s and `change_review`'s migrations alongside core
NetBox's. This has been verified end-to-end against a real PostgreSQL 16 database as part
of developing this fork.

## 5. Using it

1. Create a branch as usual (via `netbox_branching`'s **Branches** page).
2. Under **Change Review → Review Policies**, define at least one enabled policy with one
   or more rules (a reviewer group + minimum approval count).
3. Under **Change Review → Change Requests**, create a change request for your branch and
   assign it the relevant policy/policies (leaving the field blank assigns all enabled
   policies by default). As soon as a policy is assigned, everyone eligible to satisfy one
   of its rules - i.e. a member of some rule's reviewer group - gets a NetBox Notification
   (bell icon, and their **Notifications** account tab) pointing at the change request, so
   reviewers don't have to go looking for work to do. The change request's own creator is
   never notified about their own submission, even if they also sit in a reviewer group.
4. Reviewers submit their review directly from the change request's page, which also
   lists what the branch actually changes - each affected object with a Created/Updated/
   Deleted badge, linked to netbox_branching's own diff view for the full before/after,
   capped at 15 with a "see all" link to the rest. Any object also independently changed
   in `main` since the branch was created shows a **Conflict** badge and sorts to the
   top, since that's what most needs a reviewer's attention before approving.
5. Once the required approvals are met, the change request's status flips to **Approved**
   and the branch becomes eligible to merge. Approval is sticky: a change elsewhere (a
   rule's requirements, a policy being disabled, a reviewer losing group membership -
   e.g. via an LDAP/SSO group sync) can still *promote* a request to Approved, but never
   demotes one that's already there. Only a direct action can still revert it - a new
   review explicitly requesting changes, or the branch itself receiving new changes
   (which renders the approving review stale, since it wasn't made against the latest
   diff).
6. Approval does not merge the branch by itself. A user with the
   `netbox_branching.merge_branch` permission can click the **Merge now** button that
   appears on the change request's page once it's approved (a shortcut for
   netbox_branching's own "Merge" button on the branch's page), or merging can happen
   automatically - see `auto_merge` below. While the merge is running, the page updates
   itself automatically every couple of seconds - no need to keep refreshing to find out
   whether it's done. If the branch's last merge attempt failed, a banner links straight
   to that job's log.
7. Once the branch is actually merged, the change request flips to a fourth, terminal
   status - **Merged** - and locks there for good: no further review, rule, or policy
   change can move it off that status. Approving or requesting changes no longer means
   anything at that point, so both are rejected - server-side, not just hidden in the
   UI - but a comment still goes through normally, since it never affects status either
   way and is often useful after the fact (e.g. "deployed cleanly, no issues observed").

8. A change request's own author is notified (bell icon, **Notifications** account tab)
   the moment it reaches Approved, Rejected, or Merged, so they learn the outcome without
   having to watch the page - and also whenever it receives a plain comment (a
   "Commented" review, no decision either way), since every review carries a free-text
   comment worth surfacing on its own; the comment notification names who left it
   (e.g. "alice commented on Fix VLAN assignment"). These four events are also
   registered NetBox
   EventTypes (`change_review.change_request_approved/rejected/merged/commented`):
   unlike the "submitted for review" notification above, an admin can attach a webhook,
   script, or notification group to any of them from the ordinary **Event Rules** admin
   UI (object type: Change Request) - no plugin-specific configuration needed.
9. Add the **My Pending Reviews** dashboard widget (dashboard → **Add Widget** → Change
   Review) to see, at a glance, the open change requests on which you're an eligible
   reviewer but haven't yet submitted a review - the same "am I a member of some rule's
   reviewer group, with no current review yet" check the notifications above are built
   on.

10. For compliance recordkeeping, **Change Review → Requests → Audit Report** lists
    every change request with its full review history (every review ever submitted,
    not just current ones - a compliance record should show everything that happened)
    and, once merged, when that happened. It's filterable the same way the change
    requests list is (status, branch, policy, date range), and its **Export** button
    produces a CSV of the same filtered rows.

A review policy rule only counts approvals from members of its configured reviewer group -
that's the point of assigning a specific group rather than letting anyone's approval count.
If you want any of a set of users to be able to approve, put them all in the group the rule
references (`required_approvals` still applies normally).

By default, approval only unblocks the **Merge now** button - a human still clicks it. Set
`auto_merge: True` in `configuration.py` to enqueue the merge automatically, attributed to
the reviewer, the moment their approval brings a change request to Approved:

```python
PLUGINS_CONFIG = {
    'change_review': {
        'auto_merge': True,
    },
}
```

Auto-merge only fires from a review being submitted (the only point with a natural actor to
attribute the merge to); a change request that becomes Approved some other way - a policy
rule being relaxed, a reviewer being added to a group after the fact - only unblocks the
manual button, it does not self-merge.

Review policies, policy rules, change requests, and reviews always live in `main`,
regardless of which branch is active when you create or view them - `change_review`
exempts its own models from `netbox_branching`'s per-branch schema routing (see
[`branching.py`](../netbox-change-review/change_review/branching.py)). This is
intentional: they are governance/workflow metadata *about* a branch, not data that
should diverge per branch, and the merge gate itself reads `branch.change_request`
from `main` while evaluating whether a branch may be merged. One practical effect: you
can create, edit, and review a change request for a branch without ever activating
that branch yourself.

This exemption is enforced live from the moment the plugin loads, but `netbox_branching`
itself decides whether to record a changed object under the active branch by checking a
*stored* flag on that model's content type, refreshed only by `manage.py migrate`
(`core.signals.update_object_types`). An install upgraded past the version that added
this exemption without a `migrate` run in between would see creating a branch, or a
change request, wrongly show up as one of *another* branch's own changes - the plugin
clears that stale flag itself on every start (`branching._refresh_stored_features()`),
so this self-heals without needing an extra `migrate` run, but running one after an
upgrade (as the install/upgrade instructions already say) remains the belt-and-braces
way to be sure.

Creating a branch (the "Add" form under **Branching → Branches**) switches you onto
it immediately - no separate "switch branch" step afterward. If the branch is still
being provisioned, a brief "Preparing your branch..." page polls automatically and
takes you to it the moment it's ready, rather than silently leaving you on main.
Editing an existing branch, "Create and add another", bulk import, and the REST API
are all left untouched; only creating a new branch activates it.

## 6. Protecting main (optional)

By default, users can still edit data directly without ever creating a branch. To make
branching + review mandatory — a "protected main branch" — enable `require_branch` in
`configuration.py`:

```python
PLUGINS_CONFIG = {
    'change_review': {
        'require_branch': True,
        'exempt_superusers': True,  # set False for zero exceptions
    },
}
```

Once enabled, creating, changing, or deleting any object `netbox_branching` tracks is
blocked - in the UI and the REST API alike - unless a branch is active, with a message
directing the user to create or activate one first. See
[`netbox-change-review/README.md`](../netbox-change-review/README.md#protecting-main)
for how this is implemented.

## Continuous integration

[`.github/workflows/change-review-ci.yml`](../.github/workflows/change-review-ci.yml)
lints (`ruff`) and tests (`manage.py test change_review`, Python 3.12 and 3.13) the plugin
on every push/PR touching `netbox-change-review/`, using a dedicated test settings module,
[`netbox/netbox/configuration_testing_change_review.py`](../netbox/netbox/configuration_testing_change_review.py),
which enables both plugins against a real PostgreSQL service container (the netbox_branching
schema-router wiring is written to `local_settings.py` by the workflow itself, per the
`DATABASE`/`DATABASES` constraint described in step 3 above).

## Limitations

* `netbox-branching`'s own limitations still apply (e.g. branches should be merged/removed
  before a NetBox *minor* version upgrade — see its README).
* `change_review` currently evaluates all of a change request's assigned, *enabled*
  policies as required (i.e. every rule of every assigned policy must be satisfied — there
  is no "any one of these policies" mode).
