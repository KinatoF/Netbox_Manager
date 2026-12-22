# Compatibility Matrix

| Release | Minimum NetBox Version | Maximum NetBox Version | Requires netbox-branching |
|---------|-------------------------|-------------------------|----------------------------|
| 0.1.38  | 4.7.0                   | 4.7.x                   | 1.2.0 - 1.2.x               |
| 0.1.37  | 4.7.0                   | 4.7.x                   | 1.2.0 - 1.2.x               |
| 0.1.36  | 4.7.0                   | 4.7.x                   | 1.2.0 - 1.2.x               |
| 0.1.35  | 4.7.0                   | 4.7.x                   | 1.2.0 - 1.2.x               |
| 0.1.34  | 4.7.0                   | 4.7.x                   | 1.2.0 - 1.2.x               |
| 0.1.33  | 4.7.0                   | 4.7.x                   | 1.2.0 - 1.2.x               |
| 0.1.32  | 4.7.0                   | 4.7.x                   | 1.2.0 - 1.2.x               |
| 0.1.31  | 4.7.0                   | 4.7.x                   | 1.2.0 - 1.2.x               |
| 0.1.30  | 4.7.0                   | 4.7.x                   | 1.2.0 - 1.2.x               |
| 0.1.29  | 4.7.0                   | 4.7.x                   | 1.2.0 - 1.2.x               |
| 0.1.28  | 4.7.0                   | 4.7.x                   | 1.2.0 - 1.2.x               |
| 0.1.27  | 4.7.0                   | 4.7.x                   | 1.2.0 - 1.2.x               |
| 0.1.26  | 4.7.0                   | 4.7.x                   | 1.2.0 - 1.2.x               |
| 0.1.25  | 4.7.0                   | 4.7.x                   | 1.2.0 - 1.2.x               |
| 0.1.24  | 4.7.0                   | 4.7.x                   | 1.2.0 - 1.2.x               |
| 0.1.23  | 4.7.0                   | 4.7.x                   | 1.2.0 - 1.2.x               |
| 0.1.22  | 4.7.0                   | 4.7.x                   | 1.2.0 - 1.2.x               |
| 0.1.21  | 4.7.0                   | 4.7.x                   | 1.2.0 - 1.2.x               |
| 0.1.20  | 4.7.0                   | 4.7.x                   | 1.2.0 - 1.2.x               |
| 0.1.19  | 4.7.0                   | 4.7.x                   | 1.2.0 - 1.2.x               |
| 0.1.18  | 4.7.0                   | 4.7.x                   | 1.2.0 - 1.2.x               |
| 0.1.17  | 4.7.0                   | 4.7.x                   | 1.2.0 - 1.2.x               |
| 0.1.16  | 4.7.0                   | 4.7.x                   | 1.2.0 - 1.2.x               |
| 0.1.15  | 4.7.0                   | 4.7.x                   | 1.2.0 - 1.2.x               |
| 0.1.14  | 4.7.0                   | 4.7.x                   | 1.2.0 - 1.2.x               |
| 0.1.13  | 4.7.0                   | 4.7.x                   | 1.2.0 - 1.2.x               |
| 0.1.12  | 4.7.0                   | 4.7.x                   | 1.2.0 - 1.2.x               |
| 0.1.11  | 4.7.0                   | 4.7.x                   | 1.2.0 - 1.2.x               |
| 0.1.10  | 4.7.0                   | 4.7.x                   | 1.2.0 - 1.2.x               |
| 0.1.9   | 4.7.0                   | 4.7.x                   | 1.2.0 - 1.2.x               |
| 0.1.8   | 4.7.0                   | 4.7.x                   | 1.2.0 - 1.2.x               |
| 0.1.7   | 4.7.0                   | 4.7.x                   | 1.2.0 - 1.2.x               |
| 0.1.6   | 4.7.0                   | 4.7.x                   | 1.2.0 - 1.2.x               |
| 0.1.5   | 4.7.0                   | 4.7.x                   | 1.2.0 - 1.2.x               |
| 0.1.4   | 4.7.0                   | 4.7.x                   | 1.2.0 - 1.2.x               |
| 0.1.3   | 4.7.0                   | 4.7.x                   | 1.2.0 - 1.2.x               |
| 0.1.2   | 4.7.0                   | 4.7.x                   | 1.2.0 - 1.2.x               |
| 0.1.1   | 4.7.0                   | 4.7.x                   | 1.2.0 - 1.2.x               |
| 0.1.0   | 4.7.0                   | 4.7.x                   | 1.2.0 - 1.2.x               |

0.1.0 built wheels/sdists without the plugin's `templates/` directory (setuptools
only auto-discovers `.py` files), which worked fine with `pip install -e .` but
raised `TemplateDoesNotExist` after a real (non-editable) wheel install. Fixed in
0.1.1 - upgrade if you installed 0.1.0 from a built package rather than `-e`.

0.1.1 was missing the `change_review/reviewpolicyrule.html` template - the
`ReviewPolicyRuleView` had no explicit `template_name`, so NetBox fell back to
auto-resolving that path, which didn't exist. Visiting a policy rule's detail
page (`/plugins/change-review/rules/<id>/`) raised `TemplateDoesNotExist`.
Fixed in 0.1.2.

Through 0.1.2, this plugin's own models (`ReviewPolicy`, `ReviewPolicyRule`,
`ChangeRequest`, `ChangeRequestReview`) were unintentionally branch-aware, like
ordinary inventory data tracked by `netbox-branching`. Objects created or
edited while a branch other than main was active were written to that
branch's own schema and vanished from view after switching back to main (or
to any other branch) - and the merge gate itself could silently stop seeing a
branch's change request, since it reads `branch.change_request` from main.
Fixed in 0.1.3, which exempts these models from per-branch schema routing so
they always read/write against main. Note this fix is not retroactive: any
change request, review, policy, or rule created while a branch was active
under 0.1.0-0.1.2 remains stranded in that branch's schema and must be
recreated from main after upgrading.

0.1.4 adds a "Merge now" button to an approved change request's page, and an
optional `auto_merge` plugin setting (off by default) to enqueue the merge
automatically once a review brings a change request to Approved. No
migration or behavior change for existing installs that don't use either.

0.1.5 changes approval to be sticky: through 0.1.4, an Approved change
request could be silently demoted back to Needs review by an indirect
change elsewhere - a rule's required approvals being raised, a policy being
disabled, or (most commonly in practice) a reviewer losing membership in the
configured group, e.g. via a periodic LDAP/SSO group sync that doesn't
mirror a NetBox-local group. As of 0.1.5, that kind of indirect change can
still *promote* a request to Approved, but never demotes one that's already
there - only a new review explicitly requesting changes, or the branch
itself receiving new changes, can still revert approval. No migration
required.

0.1.6 redesigns the change request detail page: a colored status banner
(with a "Locked" badge once sticky-approval applies, and an "Auto-merge
enabled" badge when that setting is on), policy compliance shown as a
progress bar with reviewer avatars per rule instead of a flat table,
reviews shown as a timeline with avatars and an explained "Outdated" badge
on stale ones, an unmerged-changes count for the branch, and a "Copy link"
button. The "Merge now" button now always shows (for users with the
`netbox_branching.merge_branch` permission) and explains why it's disabled
via tooltip, rather than only appearing once already approved. Purely a
template/view change: `ChangeRequest.compliance()` gained an `approvers`
key per rule result; no migration required.

0.1.7 restyles the review form's Approve/Request changes/Comment control:
it now uses Bootstrap's own btn-group/btn-check toggle-button pattern
instead of a hand-rolled CSS component, so it reads as a native NetBox
control and the selected option fills solid with its semantic color
(green/red/cyan) rather than just an outline. Purely a widget template
change; no migration required.

0.1.8 adds a fourth, terminal `ChangeRequestStatusChoices` value - Merged -
set automatically when the associated branch is actually merged
(netbox_branching's `post_merge` signal). It locks for good: no further
review, rule, or policy change can move a change request off Merged (unlike
the Approved lock in 0.1.5, which still yields to a new rejection or a
branch sync), the "Submit a Review" form is replaced with a notice, and the
server rejects a review posted directly against a merged change request
(not just a UI hide). No migration required (a new string choice on an
existing CharField).

0.1.9 notifies reviewers (NetBox's own Notification model - bell icon and
the Notifications account tab) the moment a policy is assigned to a change
request: everyone who's a member of some rule's reviewer group on that
policy, excluding the change request's own creator. Uses a new registered
event type, `change_review.change_request_submitted`. No migration
required.

0.1.10 replaces the bare "N changes in the branch" count with the actual
per-object list: a Created/Updated/Deleted badge, object type, and a link
to netbox_branching's own diff view for each one, capped at 15 with a
"see all" link to the rest. An object also changed in `main` since the
branch was created (via netbox_branching's own conflict detection) shows
a Conflict badge and sorts first. Uses netbox_branching's ChangeDiff
model for an unmerged branch, falling back to its AppliedChange history
once the change request is Merged (ChangeDiff rows don't survive a
merge). No migration required.

0.1.11 fixes two real-world issues:

* Creating a Branch or a ChangeRequest while another branch was active could wrongly
  show up as one of *that other* branch's own changes. Cause: netbox_branching decides
  whether to record a changed object under the active branch by checking a stored flag
  on that model's content type, which `manage.py migrate` refreshes but nothing else
  does - an install upgraded past 0.1.3 (which exempted this plugin's own models from
  branch routing) without a fresh `migrate` run in between kept the old, stale flag.
  `branching._refresh_stored_features()` now clears it on every app start, so this
  self-heals without an extra `migrate` run (running one after an upgrade, as already
  documented, remains the belt-and-braces way to be sure).
* A change request whose branch had already been merged still accepted a new approval
  or rejection, neither of which means anything once the branch is merged and can't be
  un-merged by a review. Both are now rejected server-side; a comment still goes
  through normally, since it never affects status.

No migration required for either fix.

0.1.12 adds two new features:

* A change request's own author is now notified (bell icon and the Notifications
  account tab) the moment it reaches Approved, Rejected, or Merged - three new
  registered EventTypes (`change_review.change_request_approved/rejected/merged`).
  Unlike the existing "submitted for review" notification (whose recipients are only
  knowable by asking this plugin's own models), these three are also fed through
  NetBox's own EventRule pipeline: an admin can attach a webhook, script, or
  notification group to any of them from the ordinary Event Rules admin UI, with no
  plugin-specific configuration. Costs nothing when no EventRule is registered for
  them. No migration required.
* A new "My Pending Reviews" dashboard widget lists the open (non-Merged) change
  requests on which the viewing user is an eligible reviewer - a member of some rule's
  reviewer group on one of the request's own assigned, enabled policies - but hasn't
  yet submitted a current review. Add it from the dashboard's "Add Widget" button,
  under Change Review. No migration required.

0.1.13 adds a Change Request Audit Report (Change Review -> Requests -> Audit Report):
a read-only, filterable page listing every change request with its full review history
(every review ever submitted, not just current/non-stale ones - a compliance record
should show everything that happened) and, once merged, when that happened. Reuses the
existing change request filters (status, branch, policy, date range), and its CSV
export (the same "Export" button every NetBox list view has) produces a CSV of the
same filtered rows for offline recordkeeping. No migration required.

0.1.14 fixes a real bug, present since notifications were first added (0.1.9): every
EventType this plugin registers (the "submitted for review" notification, and the
"Approved/Rejected/Merged" ones added in 0.1.12) built its display text with
`gettext_lazy`, but `EventType.__str__` returns that text unwrapped, and Django's
template engine requires `__str__` to return a plain `str` - a lazy translation proxy
fails that contract the moment any template renders a Notification carrying one of
these event types. That crashed the request from the UI's perspective without visibly
failing elsewhere: the unread-count bell still lit up (a cheap existence check that
never touches `EventType.__str__`), but the notification list itself - the bell
dropdown and the account Notifications page alike - silently never rendered. Switched
to eager `gettext`, matching how NetBox's own core EventTypes (`core/apps.py`) already
do it. No migration required.

0.1.15 notifies a change request's author on a plain comment too, not just an
approval/rejection/merge: every review carries a free-text comment regardless of its
status, so a reviewer leaving feedback via a "Commented" review (no decision either
way) is now its own event type, `change_review.change_request_commented`, with the
same Notification-plus-EventRule treatment as the three existing status-change events.
Skipped when the author comments on their own request. If the same review is also what
tips the request to Approved/Rejected, the more specific status notification wins -
NetBox allows only one notification per (object, recipient), and which one is left
standing matters. No migration required.

0.1.16 adds live merge progress to the change request page: while the branch is
actively merging, the status card polls itself (htmx, every 2 seconds) and shows a
spinner and a disabled "Merging..." button instead of the normal "Merge now" one - no
more manually refreshing to find out whether a merge finished. Polling stops on its own
once the branch leaves the Merging status (merged, or reverted on failure) since the
server response it swaps in no longer carries the polling trigger. If the branch's last
merge job failed, a banner links straight to its job log. No migration required - purely
a view/template change, reading netbox_branching's own `branch.status` and `branch.jobs`.

0.1.17 fixes a real gap in 0.1.16's live merge progress: `branch.status` only flips to
Merging from *inside* netbox_branching's `Branch.merge()`, once a worker actually picks
the job up - but the Job row itself (status=pending) is created synchronously in the
same request that enqueues the merge and redirects back to this page. Relying on
`branch.status` alone left a brief window - the very first page load right after
clicking "Merge now" - where nothing was there yet to poll on; a user who didn't happen
to reload again during the (often sub-second) stretch where `branch.status` actually
said Merging never saw this update live at all, even though the branch's own page
clearly showed it passing through that status. Now also treated as "in progress"
whenever a pending or running "Merge branch" Job exists for the branch, which is true
from the moment the enqueuing request returns. No migration required.

0.1.18 switches the user onto a branch immediately after creating it (new
`ActivateCreatedBranchMiddleware`, registered alongside `RequireBranchMiddleware`):
no more separate "switch branch" step right after clicking "Add" on the branch form.
Scoped specifically to that form - editing an existing branch, "Create and add
another" (which lands back on the add form, not the new branch), bulk import, and the
REST API are all left untouched. Safe to set the activation cookie before the
branch's own asynchronous provisioning job has necessarily finished:
netbox_branching's own `get_active_branch()` treats a not-yet-ready branch named by
cookie as "no active branch" (silently falling back to main) rather than an error, so
the user just keeps seeing main for the brief window before the branch is actually
ready, then starts seeing it with no further action once it is. No migration required.

0.1.19 names the commenter in a change request's "commented on" notification - e.g.
"alice commented on Fix VLAN assignment" instead of just the change request's own
title, which on its own didn't say who. `Notification.save()` always overwrites
`object_repr` with `str(self.object)` whenever it's set, so passing a custom one
through `update_or_create()`'s `defaults` is silently clobbered the instant it saves;
this writes it with a raw queryset `.update()` afterward instead, which bypasses
`save()` entirely. No migration required.

0.1.19 also fixes a real bug in 0.1.18's branch auto-activation: it detected creation
by checking whether the response redirected to the new branch's own page, but
NetBox's own "+ Add" button appends `?return_url=<the list you came from>` to the add
form's link, and `GetReturnURLMixin` prefers that return URL over the branch's own
`get_absolute_url()` - so the standard way of getting to this form (clicking "+ Add"
from the branch list) almost always redirects back to the list, never to the branch,
and the cookie never got set. Now detected via a one-off `post_save` receiver
(cross-checked against `Branch.owner`, set to the requesting user on creation, so a
concurrent request creating a branch in another thread can't have its branch
activated instead) rather than the redirect target, so it works regardless of where
the response ends up. No migration required.

0.1.20 fixes two more real gaps in the same feature:

* It now lands the user on the newly created branch's own page, not wherever
  `return_url` said (almost always the branch list, which is why 0.1.19's activation
  - correct on its own - still didn't look like anything had happened: the cookie was
  set, but the page the user was looking at showed no change until their next
  navigation). "Create and add another" and a "quick add" submission are left
  untouched, since they don't navigate anywhere sensible to activate.
* Switched from setting the activation cookie directly to redirecting with
  netbox_branching's own `?_branch=<schema_id>` activation query parameter instead -
  the same mechanism its "Switch branch" links use. Setting the cookie directly was
  unreliable: netbox_branching's own BranchMiddleware is listed ahead of this
  plugin's (PLUGINS lists netbox_branching first, for unrelated schema-routing
  reasons), making it the *outer* middleware, so its own post-response cookie logic
  runs *after* this plugin's on the way out - and would silently overwrite or delete
  a cookie set directly on the response the instant the incoming request already
  carried a stale or not-yet-ready branch cookie (e.g. creating a second branch
  before the first had finished provisioning). The query-param redirect sidesteps
  that: it's resolved and applied within netbox_branching's own single middleware
  pass over the next request, with nothing else touching the response's cookies.

No migration required for either fix.

0.1.21 closes the real remaining gap: the `?_branch=` redirect from 0.1.20 lands on
the branch's own page, but if the branch's asynchronous provisioning job hasn't
finished yet, netbox_branching's own activation logic for that query parameter shows
its own "not ready" message and leaves the user on main - with nothing to indicate it
will ever change short of a manual reload, which read as "the branch never actually
activates" even though the fix up to that point was otherwise working correctly. A
new `BranchActivatingView` (`change_review/branch_activating.py`, registered onto
netbox_branching's own Branch model via `register_model_view()` - its views aren't
ours to modify) is shown instead whenever the branch isn't ready yet: a small
interstitial that polls (htmx, every second) until it is, then redirects to that same
`?_branch=` URL itself, which succeeds once the branch is actually ready. No migration
required.

0.1.22 fixes deleting the branch you currently have active: netbox_branching's own
`Branch.delete()` deliberately refuses to delete the branch active for the request
(deleting one drops the Postgres schema a request's connection may still be routed to),
and NetBox's generic delete view surfaces that refusal as a flashed error message and
redirects back to the branch's own page - correct behavior, but easy to miss (you land
back on the very page you started from), with no obvious next step short of finding
netbox_branching's own "Deactivate" button and starting the deletion over. A new
`AutoDeactivateForBranchDeleteMiddleware` (`change_review/branch_deletion.py`) now
redirects the delete confirmation's GET through netbox_branching's own `?_branch=`
deactivation query parameter first whenever it's for the currently active branch - the
same one its "Deactivate" button itself links to - so by the time the confirmation
modal/page is shown and "Delete" is clicked, the branch is already deactivated and the
deletion goes through normally, in what still reads as a single click. Mutating the
request's cookie or branch state directly from a later middleware, instead, would have
been too late: both netbox_branching's own `BranchMiddleware` and the request-scoped
active-branch context var resolve from the *original* incoming request before this
plugin's own middleware ever runs - the same class of ordering issue fixed by 0.1.20's
redirect for branch activation. No migration required.

0.1.23 gives a change request's own author two baseline capabilities that previously
depended entirely on admin-configured NetBox permissions, which may not cover an author
who isn't in any policy's reviewer group:

* **Commenting on their own change request.** `ChangeRequestReviewSubmitView` required
  `change_review.add_changerequestreview` for any review at all, including a plain
  comment - an author outside every reviewer group got "You do not have permission to
  review change requests" even just trying to leave a note. The author can now always
  submit a **Comment**; Approve/Request changes still require that permission, since
  those are reviewer decisions, not something authorship alone should grant. The
  "Submit a Review" card now also shows the right form for what the viewer can actually
  do (full review form / comment-only / a plain "no permission" notice) instead of
  always showing the full form and only failing on submit.
* **Deleting their own change request.** `ChangeRequestDeleteView.has_permission()` now
  also allows the request if the user is the change request's own `created_by`, even
  without `change_review.delete_changerequest` generally. This doesn't extend to a
  change request that's already **Merged** - at that point it's a compliance record
  (see the Audit Report), not a request still theirs to withdraw, matching "Merged is
  terminal" for reviews. Since NetBox's standard "Delete" button only checks the plain
  permission (with no notion of this per-object carve-out), the change request page
  also shows its own "Delete" button for exactly this case, so there's actually
  something to click. No migration required.

0.1.24 adds an explicit warning before deleting a branch that still has a change
request attached. netbox_branching's own generic delete confirmation does list the
change request as a "dependent object" that will also be deleted - Django's deletion
collector picks it up correctly, since `ChangeRequest.branch` is a CASCADE-on-delete FK
onto Branch - but that notice sits inside a collapsed accordion item next to the
ordinary "are you sure?" every delete confirmation shows, easy to miss, and this is a
one-way trip that takes the change request's full review history with it (unlike
deleting the change request on its own, which never touches the branch - FK CASCADE
only runs that one direction). A new `BranchDeleteWarningMiddleware`
(`change_review/branch_delete_warning.py`) now intercepts that confirmation whenever
the branch actually has a change request attached, and redirects to
`BranchDeleteWarningView` - a plain-language warning naming that change request by
title, with its own "Yes, delete both" continuing to the real confirmation. A branch
with no change request is completely unaffected. No migration required.

0.1.25 adds a small count badge directly onto the "Change Review" nav menu item for
anyone with open change requests awaiting their review - the same query
(`ChangeRequest.pending_for_reviewer()`) the "My Pending Reviews" dashboard widget
already uses, so reviewers don't have to open the dashboard or the menu itself to
notice there's something to do. `PluginMenuItem` has no notion of a dynamic,
per-request badge - it's a static registry entry built once at import time, with no
access to the current user - so this uses the `head()` `PluginTemplateExtension` hook
instead (the nearest one actually rendered per-request), injecting a small inline
script that finds the nav button by its own configured `aria-label` and appends the
count once the page has loaded. Nothing renders at all when the count is zero. No
migration required.

0.1.26 adds the same "awaiting your review" signal from 0.1.25's nav badge directly
onto the Change Requests list: a small clock icon column
(`ChangeRequestTable.needs_your_review`) on each row the viewing user is an eligible
reviewer for but hasn't yet reviewed - the same `ChangeRequest.pending_for_reviewer()`
query, this time per-row rather than as an aggregate count, so it's obvious at a
glance *which* change requests need you without opening each one or the dashboard
widget. Computed once per table render (a single `pending_for_reviewer()` call feeding
a plain Python set on the table instance), not once per row. Implemented as a
`render_needs_your_review()` method rather than stamping an attribute onto each row's
model instance: django-tables2's own pagination/ordering machinery re-clones the
underlying queryset somewhere between `configure()` and actual rendering (e.g. a
`.all()` on an already-evaluated, cached queryset drops that cache), which was found to
silently lose any attribute set directly on the original instances - a set kept on the
table itself isn't affected by that. No migration required.

0.1.27 refines 0.1.25's nav badge: the "Change Review" dropdown toggle now gets a
plain dot (the same "something's here" indicator NetBox's own notification bell
uses) rather than a count, since that menu covers policies too, not just change
requests; the actual count moves onto the "Change Requests" link inside that
dropdown - the item that specifically represents change requests. Both are found by
matching navigation.py's own configured label/URL, same as before. No migration
required.

0.1.28 fixes the count badge added in 0.1.27 rendering in NetBox's own link color
instead of white: the badge sits inside the nav's own `<a>`, whose link color
otherwise wins over a plain Bootstrap `badge`'s default white text. Added `text-white`
alongside the existing `bg-red`. Template-only change; no migration required.

0.1.29 adds a per-status icon to the Status column on the Change Requests list
(`ChangeRequestTable.render_status()`), mirroring the icon already shown on a change
request's own detail page: a clock for Needs review, a check circle for Approved, a
close circle for Rejected, a check decagram for Merged. Picked from a plain
`status -> icon` mapping against the already-stored `status` field (no extra query per
row), colored via the existing `get_status_color()` model method so the icon always
matches the status badge next to it. No migration required.

0.1.30 fixes a gap reported after shipping 0.1.29: a change request bouncing back from
Approved or Rejected into Needs review - a stale or withdrawn review, or a branch
resync rendering reviews stale (see `ChangeRequest.evaluate()`) - never notified
reviewers again. `notifications.notify_reviewers()` was previously only ever called
once, from the initial policy assignment (`signals.handle_policies_changed()`); the
plugin's own live nav badge and list icon (both computed fresh from
`pending_for_reviewer()` on every page load) already picked this up correctly, but
NetBox's own Notification (the bell) did not, so a reviewer who wasn't actively
browsing had no signal at all that the request needed them again. `evaluate()` now
also calls `notify_reviewers()` whenever a change request lands on Needs review as a
result of an actual change (never at creation, which starts there already with nothing
to notify about yet - that's still handled by the initial policy assignment).
`notify_reviewers()` itself now also resets `read` back to unread on its
`update_or_create()` call: without that, a reviewer who had already dismissed the
original "please review" notification would keep seeing it as read even once it
represents a fresh need for their attention, since `update_or_create()`'s `defaults`
only touch the fields passed to it. Still exactly one notification row per reviewer per
change request - resurfaced, never duplicated. No migration required.

0.1.31 adds quick status-filter buttons above the Change Requests list - All / Needs
review / Approved / Rejected / Merged, each with a count badge, one click to
`?status=<value>` (the same field `ChangeRequestFilterSet`/the Filters tab already
expose - this just surfaces its most common case) and the current one highlighted.
Implemented as a custom `changerequest_list.html` overriding the generic list
template's own `extra_controls` block (the documented extension point for this, used
the same way `changerequest_audit.html` already overrides `title` on the same base
template) plus a `get_extra_context()` on `ChangeRequestListView` computing all four
counts from one grouped query. No new routes, no nav changes, no migration required.

0.1.32 fixes a real gap in the "please review" notification (added in 0.1.9,
re-triggered on a return to Needs review since 0.1.30): NetBox marks any Notification
read the instant its recipient merely clicks through to view the related object
(`NotificationReadView`) - a reasonable default for most notification kinds, but wrong
for this one, since viewing a change request isn't the same as reviewing it. A
reviewer who clicked through just to look, without submitting a review, saw the
notification disappear as if it had been handled. Fixed: as long as the reviewer
hasn't actually submitted a current review on that change request,
`signals.handle_notification_read()` resets it back to unread the moment
`NotificationReadView` marks it read. The explicit "Dismiss" button (which deletes the
Notification outright rather than marking it read) is unaffected and remains a real,
deliberate way to clear it. Notifications for other event types (Approved/Rejected/
Merged/Commented, addressed to the author) are unaffected. No migration required.

0.1.33 moves the "Create/View Change Request" button on a Branch's detail page out of
the right_page() info panel (which sits below "Event History" in the right-hand
column, well out of the way of the page's other actions) and into buttons() - the
page's own top action row, alongside netbox_branching's Activate/Sync/Merge buttons
and NetBox's generic Edit/Delete. The info panel itself stays (title + status when one
exists), just without its own now-redundant button. No migration required.

0.1.34 adds a "Syncing your branch..." interstitial (branch_syncing.py) after
triggering a branch sync, the same kind of live "it's working" page already shown
after creating a branch (branch_activating.py, 0.1.21) - rather than redirecting
straight back to the branch's own page, which gave no indication the sync (a
background job) was still running until a manual reload.
`RedirectToSyncingMiddleware` sends the user there right after netbox_branching's own
BranchSyncView enqueues the job (never touching its view or form - a separate
package); the interstitial polls (htmx, every second) until the sync is no longer in
progress, then redirects back. Detects "in progress" the same way
views.ChangeRequestView's own merge-progress indicator does for merges: branch.status
alone isn't enough, since it only flips to Syncing from *inside* the job's own run()
once a worker picks it up, while the Job row itself (status=pending) already exists
the moment the enqueueing request returns - checking for a pending/running "Sync
branch" Job closes that gap. No migration required.

0.1.35 fixes a real bug (IMPORTANT): the change request page's "The last merge
attempt failed" banner (0.1.17) never actually appeared for a real-world merge
failure. It checked `last_job.status == STATUS_FAILED`, but a genuine merge conflict -
netbox_branching's `MergeBranchJob.run()` catching an `IntegrityError`/
`ValidationError` from `Branch.merge()` and re-raising it as-is - is caught by
NetBox's `JobRunner.handle()` generic `except Exception` fallback, which terminates
the job as **Errored**, not Failed (Failed is reserved for a job explicitly raising
`core.exceptions.JobFailed`, something `MergeBranchJob.run()` never does). The banner
now checks both statuses, so a real merge conflict is finally shown where this plugin
already intended it to be. No migration required.

0.1.36 renames the change request status "Rejected" to "Changes requested"
(`ChangeRequestStatusChoices`), matching the label a review already uses for the same
outcome (`ReviewStatusChoices.STATUS_REJECTED` has said "Changes requested" since the
start) - the two were inconsistent, same underlying decision described two different
ways depending on which status you were looking at. Only the display label changes;
the stored value (`'rejected'`) is untouched, so this needs no migration and no data
change.

0.1.37 fixes a real bug: leaving a follow-up comment on a change request could
silently flip its status. `ChangeRequest.current_reviews()` picked "the most recent
review per reviewer" with no regard for *what kind* of review that was - every review
carries a free-text comment regardless of its own status (approving, requesting
changes, or a plain comment), so leaving a comment after already approving or
requesting changes is routine, not a change of mind. A later comment-only review
would nonetheless silently become that reviewer's "current" entry in
`current_reviews()`, dropping their actual vote from `compliance()`'s view entirely -
an Approved request with a now-missing approval could revert to Needs review (or an
already-Rejected one could lose its rejection) just from someone adding a remark.
`current_reviews()` now only lets a *new decision* (Approved or Changes requested)
replace an existing one; a comment can never supersede a reviewer's standing vote,
though a genuine change of mind (a new decision after an earlier one, with or without
comments in between) still works exactly as before. No migration required.

0.1.38 fixes a real bug: the author's "Approved"/"Changes requested"/"Merged"
notification could silently fail to resurface as unread. NetBox allows only one
Notification per (object, recipient) - the author's single row for a change request
is reused by `update_or_create()` across every event it ever raises for them (a
comment, then later an approval, a rejection, or a merge). `_notify_author()` only
ever updated `event_type` on that row, never `read`, so an author who had already
dismissed an earlier notification for the same change request (most commonly a
comment, which also goes through this same path) would never see the bell light up
again for a materially different, later event - the row just sat there silently
updated but still marked read. Now resets `read` back to unread on every call, the
same fix 0.1.30/0.1.32 already applied to the reviewer-facing "please review"
notification. No migration required.
