# QA report: The Staff table fits its card at 1280px

## Methodology

Screenshots were collected into `screenshots/` beside this report. Every image linked below exists there. The run followed `3. frontend_qa.md` against QA Staff Org (slug `qa-staff-org`) in the dev server. Test 5's actions (deactivate, reactivate, role dialog, quick view) were checked by interaction and have no screenshot.

## Diff scoping

Class: **FULL**. Changed files that triggered it:

- `freedom_ls/educator_interface/templates/educator_interface/data-table-cells/staff_role_actions.html`
- `freedom_ls/educator_interface/templates/educator_interface/data-table-cells/staff_roles.html`
- `freedom_ls/educator_interface/tests/playwright/test_staff_table_layout.py`

Nothing was skipped. Everything ran: desktop, tablet and mobile.

## Smoke gate

Pass. Pages loaded: `/` and `/educator/organisations/qa-staff-org/staff`.

## Design check

No design states tested.

## Test results

| Test | Viewport | Result |
|------|----------|--------|
| 1 Table fits | 1280x800 | **Fail** (see B1). Table fits the card, no sideways scroll, action labels whole, scopes clamp to 2 lines, role lines level with buttons. Short names and emails are ellipsised. |
| 2 Table fits | 1920x1080 | Pass. Column widths 398 / 447 / 426 / 327, so Roles does not dominate. `demodev@email.c…` is cut by the person link's own `max-w-56` cap, not by the table. |
| 3 Long name | 1280x800 | Pass. "Bartholomew" is ellipsised, which is allowed. No sideways scroll. |
| 4 Narrow widths | 1024x768, 768x1024, 375x812 | Pass. Cards, no sideways scroll, scopes wrap, buttons sit under their role. |
| 5 Actions | 1280x800 | Pass. Deactivate and Reactivate work. The role dialog names Multi Cohort, Cohort admin and all three cohorts. Cancel changes nothing. Quick view lists all three cohorts. |
| 6 Filter and search | 1280x800 | Pass. Search "multi" gives one row. The role filter (applied through `?staff-role=`, as the styled select can't be clicked directly) gives 3 evenly spaced rows with buttons level. |

## B1: Staff member names and emails are cut off at 1280x800

Manifestations:

- Test 1, desktop-1280x800

![](screenshots/page-2026-12-12T10-15-27-670Z.png)

**Expected:** At 1280x800 every short staff member name and email (Multi Cohort, multi@qa.test, Four Cohorts, four@qa.test, Inactive Member, whole@qa.test) shows in full, as the spec's success criteria require.

**Actual:** The table fits its card, but the Staff member column is squeezed to 193px (about 85px of text beside the avatar and quick-view icon). Every name and email ends in an ellipsis (for example "Multi Co…", "multi@qa…", "Four Coh…", "inactive@…"). Roles takes 280px (`max-w-3xs` on its list), Role actions 274px (two one-line buttons side by side), and Staff member actions 210px. The layout test passes only because it seeds 3-letter names ("Ana Lee", "ana@x.test").

Freeing about 60px for Staff member needs a product decision on which column gives way:

- Narrow Roles further, so long role names like "Organisation staff and roles viewer" truncate. The spec keeps role names on one line, untruncated in practice.
- Stack the role-action buttons. This breaks the shared row height that keeps buttons level with their role.
- Accept truncated names at 1280 and relax the success criterion.

Triage: red lane. It needs a product decision.

## Layout probe

| Test | Viewport | URL | Screenshot | Result |
|------|----------|-----|------------|--------|
| 1 | desktop-1280x800 | /educator/organisations/qa-staff-org/staff | ![](screenshots/page-2026-12-12T10-15-13-601Z.png) | clean (debug toolbar was open; retaken below) |
| 1 | desktop-1280x800 | /educator/organisations/qa-staff-org/staff | ![](screenshots/page-2026-12-12T10-15-27-670Z.png) | clean |
| 2 | desktop-1920x1080 | /educator/organisations/qa-staff-org/staff | ![](screenshots/page-2026-12-12T10-15-40-027Z.png) | clean |
| 4 | tablet-1024x768 | /educator/organisations/qa-staff-org/staff | ![](screenshots/page-2026-12-12T10-16-07-798Z.png) | clean |
| 4 | mobile | /educator/organisations/qa-staff-org/staff | ![](screenshots/page-2026-12-12T10-16-15-845Z.png) | clean |
| 4 | tablet | /educator/organisations/qa-staff-org/staff | ![](screenshots/page-2026-12-12T10-16-28-217Z.png) | clean |
| 6 | desktop-1280x800 | /educator/organisations/qa-staff-org/staff?staff-role=organisation_staff_viewer | ![](screenshots/page-2026-12-12T10-17-48-072Z.png) | clean |

The probe flags no problems, but it did not catch B1. Ellipsised text is not a probe flag.

## Data changes

| What changed | Made by | Files written |
|--------------|---------|---------------|
| `create_demo_data` on an empty DB, then QA Staff Org (slug `qa-staff-org`) with 7 cohorts and 5 staff personas. `demodev` is organisation admin. | `sdd:qa-data-helper` | `freedom_ls/qa_helpers/management/commands/qa_create_staff_table_render_scenario.py`, `.claude/agent-memory/sdd-qa-data-helper/reference_staff_table_render_scenario_command.md`, `.claude/agent-memory/sdd-qa-data-helper/MEMORY.md` |

## Bug status

| Bug | Title | Status |
|-----|-------|--------|
| B1 | Staff member names and emails are cut off at 1280x800 | **FIXED** (commit: 341e7f1df) — role-action buttons stack in the table, shared row height `min-h-22`; decision: stack the buttons — after the fix: ![](screenshots/fixed/page-2026-12-12T10-43-39-482Z.png) ![](screenshots/fixed/page-2026-12-12T10-43-40-649Z.png) ![](screenshots/fixed/page-2026-12-12T10-43-49-105Z.png) |

## General notes

- The first 1280x800 shot had the debug toolbar open, so it was retaken with the toolbar hidden.
- In full-page tablet shots the dev branch badge overlaps the sidebar user footer. This is dev tooling only.
- The batch's Playwright layout test seeds 3-letter names, so it can't catch B1. Whatever B1's decision turns out to be, the test's data should use realistic names.
- Test 5 has no screenshot, since it was checked through interaction.
- An unreferenced screenshot (`page-2026-12-12T10-17-39-309Z.png`) sits in `screenshots/`. No record names it.

status: ok · reason: 1 bug — 1 fixed, 0 unresolved; report rendered, screenshots verified
