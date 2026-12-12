# Frontend QA report: panel-framework-shell-adoption

Branch `panel-framework-shell-adoption`, dev server on port 8140. Plan: `3. frontend_qa.md` (Tests 1 to 8).

Result: 8 tests run. 7 pass. Test 6 passes on layout but fails one checklist line (bug B1, UNRESOLVED).

## Methodology

Screenshots were collected into `screenshots/` beside this report. Every image linked below exists there. The run covered phone (375), tablet (768) and desktop (1920) as the plan asks. One extra shot, `page-2026-12-12T06-14-56-215Z.png`, is in the folder but not referenced by any record, so it is not linked.

## Diff scoping

Class: **FULL**. Changed files: templates and static files under `freedom_ls/` (see `git diff main...HEAD`). Nothing was skipped; every viewport and every test ran.

## Smoke gate

**Pass.** Pages loaded: `/` and `/educator/organisations/demodev/cohorts`. The run was not aborted.

## Design check

No design states tested.

## Bug B1: Scripted controls outside the shell navigation stay visible and inert with JavaScript off

Manifestations:

- Test 6, mobile (375)

![](screenshots/page-2026-12-12T06-18-05-592Z.png)

Expected: with scripting off, no visible toggle button does nothing (Test 6 checklist).

Actual: the shell's own navigation toggles are hidden correctly. The site header's messages, notifications and user-menu buttons, the organisation switcher, the table's Sort button and the close (X) button of the table's mobile Filter sheet stay visible and do nothing. The Filter sheet close button is shown on purpose by `panel_framework/partials/table_sheet.html` under `(scripting: none)`. None of this markup changed on this branch; main behaves the same.

Triage: red lane, UNRESOLVED. It is a product decision.

## Layout probe

| Test | Viewport | URL | Screenshot | Result |
|---|---|---|---|---|
| 7 | desktop | /accounts/login/ | [shot](screenshots/page-2026-12-12T06-09-14-047Z.png) | clean |
| 1 | desktop | /educator/organisations/demodev/cohorts | [shot](screenshots/page-2026-12-12T06-09-50-843Z.png) | clean |
| 1 | desktop | /educator/organisations/demodev/cohorts/529c75ce-1e66-4ca0-ba4c-ee5c322089fe | [shot](screenshots/page-2026-12-12T06-10-24-127Z.png) | clean |
| 1 | mobile | /educator/organisations/demodev/cohorts | [shot](screenshots/page-2026-12-12T06-10-48-119Z.png) | clean |
| 2 | mobile | /educator/organisations/demodev/cohorts | [shot](screenshots/page-2026-12-12T06-10-58-475Z.png) | clean (probe flagged header/sidebar overlap: the open modal sheet is drawn over content by design) |
| 2 | tablet | /educator/organisations/demodev/cohorts | [shot](screenshots/page-2026-12-12T06-11-31-666Z.png) | clean (overlap flag is the open modal sheet, by design) |
| 3 | desktop | /accounts/profile/personal-details | [shot](screenshots/page-2026-12-12T06-11-56-644Z.png) | clean |
| 3 | desktop | /accounts/logout/ | [shot](screenshots/page-2026-12-12T06-12-26-271Z.png) | clean |
| 3 | mobile | /accounts/logout/ | [shot](screenshots/page-2026-12-12T06-12-41-807Z.png) | clean |
| 3 | mobile | /accounts/profile/personal-details | [shot](screenshots/page-2026-12-12T06-12-49-318Z.png) | clean |
| 3 | tablet | /accounts/profile/personal-details | [shot](screenshots/page-2026-12-12T06-12-56-751Z.png) | clean |
| 4 | desktop | /courses/deadline-outline-course/2/ | [shot](screenshots/page-2026-12-12T06-13-23-458Z.png) | clean |
| 4 | mobile | /courses/deadline-outline-course/2/ | [shot](screenshots/page-2026-12-12T06-14-25-977Z.png) | clean |
| 4 | mobile | /courses/deadline-outline-course/3/ | [shot](screenshots/page-2026-12-12T06-14-48-965Z.png) | clean (stacked/overlap flag is the open modal sheet, by design) |
| 4 | tablet | /courses/deadline-outline-course/3/ | [shot](screenshots/page-2026-12-12T06-15-10-160Z.png) | clean |
| 8 | desktop | /educator/organisations/demodev/learners/5ff0ab27-a8e9-4544-8d36-a6926e979139/__tabs/settings | [shot](screenshots/page-2026-12-12T06-17-50-120Z.png) | clean |
| 6 | desktop | /courses/deadline-outline-course/3/ (scripting off) | [shot](screenshots/page-2026-12-12T06-18-04-946Z.png) | clean (measured by bounding boxes; the probe init script does not run with scripting off) |
| 5 | desktop | /courses/qa-ended-access-course/1/complete | [shot](screenshots/page-2026-12-12T06-19-38-211Z.png) | clean |
| 5 | tablet | /courses/qa-ended-access-course/1/complete | [shot](screenshots/page-2026-12-12T06-19-23-218Z.png) | clean |
| 5 | mobile | /courses/qa-ended-access-course/1/complete | [shot](screenshots/page-2026-12-12T06-19-24-904Z.png) | clean |
| 7 | mobile | /accounts/login/ | [shot](screenshots/page-2026-12-12T06-19-48-706Z.png) | clean |
| 6 | mobile | educator list and course topic (scripting off) | [shot](screenshots/page-2026-12-12T06-18-05-592Z.png) | no layout record; layout fine, see B1 for the failed checklist line |

## Data changes

| What changed | Command | Files written |
|---|---|---|
| Seeded the empty dev database: demo data, demo content on site DemoDev, deadline outline scenario, dev org baseline, and a learner whose course access has ended (`qa.ended@email.com`) | `create_demo_data --yes`; `content_save demo_content DemoDev`; `qa_create_deadline_outline_scenario DemoDev`; `qa_create_dev_org_baseline --site-name DemoDev`; new `qa_create_ended_access_learner` | `freedom_ls/qa_helpers/management/commands/qa_create_ended_access_learner.py`; `.claude/agent-memory/sdd-qa-data-helper/reference_ended_access_learner_command.md`; `.claude/agent-memory/sdd-qa-data-helper/MEMORY.md` |

QA also deactivated and then reactivated learner Aaron Abrahams in Test 8, so the data was restored.

## Bug status

| Bug | Status |
|---|---|
| B1 | **UNRESOLVED** — Scripted controls outside the shell navigation stay visible and inert with JavaScript off (reason: product decision on whether every scripted control must hide or degrade without JavaScript; the filter-sheet part lives in the extracted django-panel-framework package) |

## General notes

Test results in brief:

- Test 1 (educator, 375 and 1920): pass. One header, one compact footer, one toast region, sidebar flush left with a 1px rule, content starts at 256 with no gap, user chip pinned to the bottom, back link once and aligned with the h1, toggle at the left of the heading row at 375.
- Test 2 (bottom sheet at 375 and 768): pass. Escape and backdrop tap close it. The phone sheet starts closed after reload (open state is not persisted below lg). The educator, account and course layouts use separate storage keys (`sidebar-educator`, `sidebar-account`, `sidebar-course-toc`).
- Test 3 (account and manage): pass. `/accounts/3rdparty/` and `/accounts/sessions/` return 404 on this dev config (those allauth apps are not installed), so the Sign Out page `/accounts/logout/` stood in as the manage-layout page. The profile picture removal dialog was not exercised because the admin has no picture (conditional item).
- Test 4 (learner course): pass. At 1920 the outline is 320 wide with a 48px gap and 32px outer padding. Next and Previous swapped only the content, and the header and outline nodes survived. Item 2 showed no deadline line because the earlier Next click had completed it; item 3 (missed deadline) showed the "Missed deadline" and "Closes" lines.
- Test 5 (outline hidden): pass at all three viewports.
- Test 6 (scriptless): the layout passes at 1920 and 375. The checklist line "no toggle buttons that do nothing" fails: see B1.
- Test 7 (short and entrance pages): pass. On the short Sign Out page at 1920 the compact footer starts at the fold. Wrong password shows the error on the login page. Correct login lands on the dashboard with the toast shown once.
- Test 8 (overlays): pass. Quick view opens as a right-hand sheet and Escape closes it cleanly. The deactivate confirm modal opens, Cancel closes it, and Confirm runs the action. The "Name saved" toast appears once in `#toast-region-polite`. Deactivate and Reactivate re-render the page by design and raise no toast, so the Name panel's Save was used for the toast check.

Observations with no action attached:

- On the cohorts list at 1920 the compact footer sits just below the fold (top=1080), because the wrapper's min-height is 100dvh minus the header. This is the same rule as on main and was not changed by this branch.
- The dev branch badge overlaps the sidebar user chip. It is dev tooling only.
- The Alpine "second cdn.min.js" on the page is `@alpinejs/collapse`, not a duplicate Alpine core.
- The first 1920 shot for Test 5 (`page-2026-12-12T06-19-21-470Z.png`) had the debug toolbar open and was retaken. A tablet shot taken during the sheet's close transition was also retaken.
- The git status at the start showed the QA helper files and the screenshots folder as uncommitted.

status: ok · reason: report rendered, 1 bug documented
