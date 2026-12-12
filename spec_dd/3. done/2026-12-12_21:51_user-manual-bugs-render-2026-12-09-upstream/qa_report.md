# Frontend QA report: The Staff table fits its card at 1280px (run 2)

This is the second QA run, re-checking after the pull request review fixes. Before it, the branch was rebased onto main (21 commits replayed, no conflicts, lost-change check passed, upstream-change review: direction unchanged).

## Methodology

Screenshots were collected into `spec_dd/2. in progress/user-manual-bugs-render-2026-12-09-upstream/screenshots/`, and every image referenced below exists beside this report. The plan is `3. frontend_qa.md` (Tests 1 to 6). The run did not abort, so every step ran.

## Diff scoping

Class: **FULL**. Changed files that triggered it include:

- `freedom_ls/educator_interface/staff.py`
- `freedom_ls/educator_interface/templates/educator_interface/data-table-cells/staff_role_actions.html`
- `freedom_ls/educator_interface/templates/educator_interface/data-table-cells/staff_roles.html`
- `freedom_ls/educator_interface/templates/educator_interface/partials/staff_card.html`
- `freedom_ls/educator_interface/templates/educator_interface/partials/staff_role_buttons.html`
- `freedom_ls/educator_interface/tests/playwright/test_staff_table_layout.py`
- `freedom_ls/educator_interface/tests/test_staff.py`
- `freedom_ls/qa_helpers/management/commands/qa_create_staff_administration_scenario.py`
- `freedom_ls/qa_helpers/management/commands/qa_create_staff_table_render_scenario.py`
- `.claude/agent-memory/sdd-qa-data-helper/*` and spec files

Nothing was skipped: desktop, tablet and mobile passes all ran.

## Smoke gate

Outcome: **pass**. Pages loaded: `/` and `/educator/organisations/qa-staff-org/staff`.

## Design check

No design states tested.

## Bug B1: The admin's own email is cut to 'demodev@email.c…' in the Staff table

Manifestations:

- Test 1, desktop (1280x800)
- Test 2, desktop (1920x1080)

![](screenshots/page-2026-12-12T16-53-47-688Z.png)
![](screenshots/page-2026-12-12T16-54-30-017Z.png)

**Expected:** Test 1 lists the admin's own row among the short names and emails that show in full, without "…".

**Actual:** `demodev@email.com` needs 150px, but its block `truncate` span gets 140px inside the person link's `@min-[58rem]:max-w-56` cap (`staff_member.html`, unchanged by this branch). It is cut at 1280 and at 1920 alike. At 1920 the cell is 451px wide, so the table is not squeezing it. The spec accepts the `max-w-56` cap as given ("names ... fit the person link's max-w-56 cap"), so the spec and the QA plan disagree on this row.

Lane: red. No fixer was spawned. Reason: product decision needed. Either widen or drop the person link's `max-w-56` cap in the Staff table (the column has room at 1280 and 1920), or accept the cut and take the admin's row out of the QA plan's "shows in full" check.

## Test results

| Test | Viewport | Result | Notes |
|---|---|---|---|
| 1 | desktop 1280x800 | fail (B1 only) | Table fits (scrollWidth 958 = clientWidth 958, no document sideways scroll). Every Deactivate/Reactivate staff member label is whole inside the card. Multi Cohort scope shows "RPL Intake February 2027, RPL Intak…" on one line with "+1 more" whole below. Four Cohorts shows "Long Named Evening Cohort Alpha 2…" then "+2 more". Both scope spans carry a title naming every cohort. Each role's li in Roles has the same top as its li in Role actions, on all rows. Cohort admin's Deactivate role and Change cohorts stack vertically. Each role li is 80px, so one-line roles get a blank line under them and rows are evenly spaced (105px). Multi Cohort, Four Cohorts, Whole Org and Inactive Member names and emails show in full. Only failure: the admin's own email (B1). |
| 2 | desktop 1920x1080 | fail (B1 only) | All Test 1 checks hold. Column widths: Staff member 451, Roles 508, Role actions 268, Staff member actions 371, so Roles does not take most of the width. Same B1 cut. |
| 3 | desktop 1280x800 | pass | "Bartholomew Mo…" and "bartholomew.feath…" cut by the person link's cap. The table still fits and every action label shows whole. |
| 4 | desktop 1024x768 | pass | Cards, table hidden. Multi Cohort's roles each have Deactivate role and Change cohorts side by side. No sideways scroll. |
| 4 | mobile 375x812 | pass | Cards. Multi Cohort's scope wraps to two lines. Buttons side by side under the role. No sideways scroll. Hamburger shell beside the Staff title. Touch targets about 32px, as before. |
| 4 | tablet 768x1024 | pass | Cards with hamburger shell. Full names and emails. Buttons side by side. No sideways scroll. |
| 5 | desktop 1280x800 | pass | Whole Org Deactivate then Reactivate worked, with the table fitting at each step. Multi Cohort's Deactivate role dialog named all three RPL cohorts, and Cancel changed nothing. Quick view lists all three cohorts for Cohort admin. With the quick view open, the narrowed content region shows cards, as the container query intends. |
| 6 | desktop 1280x800 | pass | Search "multi" gives one row, the table fits, and "+1 more" sits on line 2. Role filter "Organisation staff viewer" gives Inactive Member, Multi Cohort and Whole Org, with 105px rows and level buttons. |

Screenshots for the passing tests:

![](screenshots/page-2026-12-12T16-54-53-649Z.png)
![](screenshots/page-2026-12-12T16-55-10-267Z.png)
![](screenshots/page-2026-12-12T16-55-53-755Z.png)
![](screenshots/page-2026-12-12T16-56-18-811Z.png)
![](screenshots/page-2026-12-12T16-56-30-320Z.png)
![](screenshots/page-2026-12-12T16-56-35-039Z.png)
![](screenshots/page-2026-12-12T16-56-42-383Z.png)

## Layout probe

| Test | Viewport | URL | Screenshot | Result |
|---|---|---|---|---|
| 1 | desktop | /educator/organisations/qa-staff-org/staff | [page-2026-12-12T16-53-47-688Z.png](screenshots/page-2026-12-12T16-53-47-688Z.png) | clean |
| 2 | desktop | /educator/organisations/qa-staff-org/staff | [page-2026-12-12T16-54-30-017Z.png](screenshots/page-2026-12-12T16-54-30-017Z.png) | clean |
| 5 | desktop | /educator/organisations/qa-staff-org/staff | [page-2026-12-12T16-55-10-267Z.png](screenshots/page-2026-12-12T16-55-10-267Z.png) | clean |
| 6 | desktop | /educator/organisations/qa-staff-org/staff?staff-role=organisation_staff_viewer | [page-2026-12-12T16-55-53-755Z.png](screenshots/page-2026-12-12T16-55-53-755Z.png) | clean |
| 4 | desktop (1024x768) | /educator/organisations/qa-staff-org/staff | [page-2026-12-12T16-56-18-811Z.png](screenshots/page-2026-12-12T16-56-18-811Z.png) | clean |
| 4 | mobile | /educator/organisations/qa-staff-org/staff | [page-2026-12-12T16-56-30-320Z.png](screenshots/page-2026-12-12T16-56-30-320Z.png) | clean |
| 4 | mobile | /educator/organisations/qa-staff-org/staff | [page-2026-12-12T16-56-35-039Z.png](screenshots/page-2026-12-12T16-56-35-039Z.png) | clean |
| 4 | tablet | /educator/organisations/qa-staff-org/staff | [page-2026-12-12T16-56-42-383Z.png](screenshots/page-2026-12-12T16-56-42-383Z.png) | clean |

## Data changes

No data changes. The existing `qa_create_staff_table_render_scenario` command was re-run (idempotent) and created nothing new.

## Bug status

| Bug | Title | Lane | Status |
|---|---|---|---|
| B1 | The admin's own email is cut to 'demodev@email.c…' in the Staff table | red | **FIXED** (commit: f923a2163) — The admin's own email is cut to 'demodev@email.c…' in the Staff table — after the fix: ![](screenshots/fixed/page-2026-12-12T17-19-28-086Z.png) ![](screenshots/fixed/page-2026-12-12T17-19-44-808Z.png) |

## General notes

- The only failing check is the admin's own email in Tests 1 and 2. It comes from the spec and the QA plan disagreeing about the `max-w-56` cap, so it is a product decision rather than a layout regression.
- Test 3 passes with "…" on the long name, as the plan allows.
- Everything else in the plan was tested; nothing was skipped.

status: ok · reason: 1 bug — 1 fixed, 0 unresolved; report rendered, screenshots verified
