A cohort admin's educator pages cost several times the queries an organisation admin's do, because the shared permission check re-reads the same role grants for every question a page asks.

## What is known

Measured on the QA Render Org dev data on the `user-manual-bugs-render-2026-12-09-manual-render-1-upstream` branch, one warm GET each:

| Page | Cohort admin | Organisation admin |
|---|---|---|
| A learner's History export (CSV) | 45 | 14 |
| A learner's History tab | 55 | 22 |
| A learner's Courses tab | 72 | not measured |
| A cohort's History tab | 62 | not measured |

- The count is fixed: it does not grow with the number of rows. `freedom_ls/educator_interface/tests/panels/audit_log/test_config.py` proves that for the learner History export (3 entries cost the same as 25).
- No panel repeats a lookup. `OrganisationScopedRequest.has_capability` (`freedom_ls/educator_interface/panels/common/request.py`) already answers each `(capability, scope)` pair once per GET.
- The cost sits inside `can()` (`freedom_ls/learner_management/capabilities.py`). A page asks several different questions, one per tab, action and sidebar section. The learner History export asks seven. For a user whose role is on a cohort, each question walks the site grants, then the organisation grants, then the cohort memberships, and finds nothing at the first two levels every time. In the History export, 12 of the 45 queries are the same site-role existence check and 10 are the same organisation-role check.
- An organisation admin's questions stop at the organisation level, so they cost less.

## Proposed direction

1. Answer a user's site and organisation role grants once per request, and let every `can()` call in that request read the answer. A write still re-asks, as `has_capability` does today, because it may have changed a grant.
2. Keep the answers the same: the permission matrix test (`freedom_ls/educator_interface/tests/invariants/test_permission_matrix.py`) passes unchanged.
3. Add query budgets for a cohort admin on a learner's History tab and export, a learner's Courses tab and a cohort's History tab, so the cost cannot creep back.

## Out of scope

- Who may see what. No grant, role or capability changes.
- Queries that grow with rows. None was found.
