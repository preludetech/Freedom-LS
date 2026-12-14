# QA report: person cells keep their width, In progress after any activity, cohort admins read learner History

## Methodology

Frontend QA run against `3. frontend_qa.md`, driven in the browser. Screenshots were collected into `screenshots/` beside this report, and every image referenced below exists there. Tests 5.3 to 5.6 were checked by response status and file content, so they have no screenshot. One extra screenshot (`page-2026-12-14T20-33-19-987Z.png`) was taken but no record references it.

## Diff scoping

Class: **FULL**. Changed files that triggered it: `freedom_ls/educator_interface/...` templates and panels, `freedom_ls/reports/...`, `pyproject.toml`, `uv.lock`. Skipped: nothing. All desktop, tablet and mobile passes ran.

## Smoke gate

**pass**. Pages loaded: `/` and `/educator/organisations/qa-render-org/learners`. The run was not aborted.

## Design check

No design states tested.

## Bug B1: Learner tables overflow their card at 1280px

Manifestations:
- test 1, desktop (Learners page, 1280x800)
- test 2, desktop (QA North Cohort Learners tab, 1280x800)

![](screenshots/page-2026-12-14T20-30-58-545Z.png)
![](screenshots/page-2026-12-14T20-31-51-825Z.png)

**Expected:** At 1280x800 an ordinary ~30-character email shows whole in the Learner column, and a cohort's Learners tab shows each row's Remove control inside the card.

**Actual:** The table is 53px (Learners page) and 106px (cohort Learners tab) wider than its card. The Courses cell (`learner_courses.html`, `max-w-xs`) takes 352px while the person link sits at its 312px floor (19.5rem), leaving 228px for the email. `nomsa.khumalo@example-mail.test` (236px) and `johan.pretorius@example-mail.test` (231px) are cut. The cohort tab's Remove column sits past the card's right edge for all 20 controls. The Cohorts column is squeezed to 85px, one word per line. Column widths on the cohort tab: Learner 344, Status 82, Cohorts 85, Courses 352, Last active 101, actions 101.

## Bug B2: Ordinary emails are cut on phone-width learner cards

Manifestations:
- test 1, mobile (Learners page, 375x812)

![](screenshots/page-2026-12-14T20-31-22-327Z.png)

**Expected:** The plan says that at 375x812 each learner's name and email are readable.

**Actual:** Names show whole and nothing scrolls sideways. Every ~30-character email is cut to 157px with an ellipsis (`ayesha.patel@exampl...`), because the card puts the checkbox, avatar and quick-view trigger on the email's line. The spec asks only for 1024 and 1280, and the package floor does not apply to cards.

## Bug B3: History scope line is 8px left of the card's inner edge

Manifestations:
- test 5.2-scope-line-alignment, desktop (Sipho Move's History as North Admin)
- same misalignment on Quiet Learner's History (test 7 screenshot)

![](screenshots/page-2026-12-14T20-34-50-712Z.png)
![](screenshots/page-2026-12-14T20-35-41-108Z.png)

**Expected:** The line "Showing entries about the cohorts you administer." shares a left edge with the card's "History" heading and the Add filter control, matching the card's existing inner padding.

**Actual:** The line starts at x=305 while the heading and the filter start at x=313. `history.html` gives the line `px-4`; the card's header content uses a wider inset.

## Layout probe

| Test id | Viewport | URL | Screenshot | Result |
|---|---|---|---|---|
| 1 | desktop | /educator/organisations/qa-render-org/learners | ![](screenshots/page-2026-12-14T20-30-58-545Z.png) | clean |
| 1 | desktop | /educator/organisations/qa-render-org/learners | ![](screenshots/page-2026-12-14T20-31-12-024Z.png) | clean |
| 1 | mobile | /educator/organisations/qa-render-org/learners | ![](screenshots/page-2026-12-14T20-31-22-327Z.png) | clean |
| 2 | desktop | /educator/organisations/qa-render-org/cohorts/329290c6-c740-466a-a6f5-58290f4ac7f3/__tabs/learners | ![](screenshots/page-2026-12-14T20-31-51-825Z.png) | clean |
| 2 | desktop | /educator/organisations/qa-render-org/courses/937afc2f-49a9-4da8-816c-f5562b2f51d2 | ![](screenshots/page-2026-12-14T20-32-04-720Z.png) | clean |
| 3 | desktop | /educator/organisations/qa-render-org/staff | ![](screenshots/page-2026-12-14T20-32-21-089Z.png) | clean |
| 3 | mobile | /educator/organisations/qa-render-org/staff | ![](screenshots/page-2026-12-14T20-32-30-482Z.png) | clean |
| 4.2 | desktop | /educator/organisations/qa-render-org/dashboard | ![](screenshots/page-2026-12-14T20-32-52-725Z.png) | clean |
| 4.4 | desktop | /educator/organisations/qa-render-org/cohorts/329290c6-c740-466a-a6f5-58290f4ac7f3/__tabs/report | ![](screenshots/page-2026-12-14T20-33-10-481Z.png) | clean |
| 4.5 | desktop | /educator/organisations/qa-render-org/learners/1fde2f93-7614-4101-a51c-159177a79978/__tabs/courses | ![](screenshots/page-2026-12-14T20-33-36-815Z.png) | clean |
| 4.5 | desktop | /educator/organisations/qa-render-org/learner-courses/793feb4c-8411-465f-94cf-b676b4404de3 | ![](screenshots/page-2026-12-14T20-33-44-903Z.png) | clean |
| 4.6 | desktop | /educator/organisations/qa-render-org/learners/e41cf27d-60fb-45e6-969b-1b2d054ec8fd/__tabs/courses | ![](screenshots/page-2026-12-14T20-33-51-159Z.png) | clean |
| 5.2 | desktop | /educator/organisations/qa-render-org/learners/52516dcc-3230-4806-8238-ee788ff7d3cc/__tabs/history | ![](screenshots/page-2026-12-14T20-34-50-712Z.png) | clean |
| 5.7 | desktop | /educator/organisations/qa-render-org/cohorts/329290c6-c740-466a-a6f5-58290f4ac7f3/__tabs/history | ![](screenshots/page-2026-12-14T20-35-28-425Z.png) | clean |
| 6.1 | desktop | /educator/organisations/qa-render-org/learners/52516dcc-3230-4806-8238-ee788ff7d3cc/__tabs/history | ![](screenshots/page-2026-12-14T20-36-05-405Z.png) | clean |
| 6.2 | mobile | /educator/organisations/qa-render-org/learners/52516dcc-3230-4806-8238-ee788ff7d3cc/__tabs/history | ![](screenshots/page-2026-12-14T20-36-10-507Z.png) | clean |
| 7 | desktop | /educator/organisations/qa-render-org/learners/0abe2536-db5d-4458-92c7-08cf81e34a95/__tabs/history | ![](screenshots/page-2026-12-14T20-35-41-108Z.png) | clean |
| 1 | tablet | /educator/organisations/qa-render-org/learners | ![](screenshots/page-2026-12-14T20-36-25-545Z.png) | clean |
| 6 | tablet | /educator/organisations/qa-render-org/learners/52516dcc-3230-4806-8238-ee788ff7d3cc/__tabs/history | ![](screenshots/page-2026-12-14T20-36-32-381Z.png) | clean |

The probe reports no flags on any row. It does not measure the findings in B1 to B3, which came from the manual checks.

## Data changes

| What changed | Made by | Files written |
|---|---|---|
| QA Render Org scenario: four cohorts, QA Progress Course, six ordinary learners and Long Email Learner, Failed Only, Opened Only, No Records, Halfway, Sipho Move with History, Quiet Learner, North Admin, East Admin, Unrelated Admin, North Viewer | `sdd:qa-data-helper` | `freedom_ls/qa_helpers/management/commands/qa_create_manual_render_scenario.py` |

## Bug status

- **UNRESOLVED** — B1: Learner tables overflow their card at 1280px (reason: a fixer made it pass by adding `min-w-96` to the FLS learner column and capping Courses at `max-w-32`; reverted in the commit after bf8a0c95d, because the plan has the Learners table take the package floor with no FLS classes, and the cap cut titles to "QA Progress Cour…" and left a wide gap in the Learner cell. Which column gives up width at 1280 is a layout decision.)
- **UNRESOLVED** — B2: Ordinary emails are cut on phone-width learner cards (reason: fitting a ~30-character email on a 375px card needs a card layout change; the spec asks only for 1024 and 1280.)
- **FIXED** (commit: e10a0c386) — B3: History scope line is 8px left of the card's inner edge
- **FIXED** (commit: e10a0c386) — test run after the fixes: targeted run over the fix commits, 3868 passed, 0 failed

## General notes

Test results besides the bugs:
- Test 1 at 1024x800 and 768x1024 shows cards, with every name and email whole, including the 68-character email, and no sideways scroll.
- Test 2: the course registrations page at 1280x800 is fine (Learner column 476px, actions inside).
- Test 3: Staff passes at 1280 and 1920 (table, "You" badge under the name) and at 375 (cards).
- Test 4 (4.2 to 4.7) all pass. Failed Only and Opened Only read In progress, No Records reads Not started, the cohort's not-started figure is 10 of 13, and the Learners Status column still reads Active.
- Test 5.2 to 5.8 pass apart from B3. North Admin sees the add and the "Changed shift" move, and the CSV holds exactly those three rows. East Admin sees only the "Relocated" move. Unrelated Admin gets 404 on the page, the tab and the export. North Viewer has no History tab, and the tab URL answers 404. The cohort History tab shows 18 rows with no scope line, and the audit log URL answers 404.
- Test 6 and Test 7 pass.

Not exercised:
- Paging on the filtered History. Only 3 entries exist, so there is nothing to page. Sort and the What filter were exercised and keep the scope line.
- A first mobile probe of Sipho's History, right after the resize, flagged a header/sidebar overlap while the drawer was still closing. A re-run was clean, so it is treated as a transient and not logged as a bug.

Note on the Learners page at 1280x800: the table scrolls 53px inside its card with the Last active column off the right edge. That is the "scrolls inside the card only" allowance in the plan, so it is not a failure in itself. The unexplained part is that the Learner cell is held at its floor while the Courses cell keeps 352px, which is B1.

status: ok · reason: 3 bugs — 1 fixed, 2 unresolved; report rendered, screenshots verified
