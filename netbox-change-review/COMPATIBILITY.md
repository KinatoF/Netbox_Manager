# Compatibility Matrix

| Release | Minimum NetBox Version | Maximum NetBox Version | Requires netbox-branching |
|---------|-------------------------|-------------------------|----------------------------|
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
