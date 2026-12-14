# QA report: Staff table, retired course on the Courses tab and in the cohort report

Second QA run, a re-check after the PR review fixes. Every test in the plan passed. Two failures were found, both pre-existing and outside this branch's changes.

## Methodology

Screenshots were collected into `screenshots/` beside this report, and every image linked here exists there. The run followed `3. frontend_qa.md`: it seeded the Staff Org and retired-content scenarios, signed in as the QA admin, and drove the pages at 1280x800, 1920x1080, 768x1024 and 390x844. The Django debug toolbar was hidden before each screenshot.

This run's re-seed created a fresh, empty QA Retire Cohort run for learner A. The QA data helper then backfilled learner A's work (see Data changes). The cohort report caches progress by design, so it needed its Refresh button before it showed the backfilled figures.

## Diff scoping

Class: **FULL**. Changed files that triggered it:

- `freedom_ls/educator_interface/templates/educator_interface/panels/learner_courses.html`
- `freedom_ls/educator_interface/templates/educator_interface/panels/cohort_report_body_region.html`
- `freedom_ls/reports/templates/reports/partials/course_summary_table.html`
- `freedom_ls/educator_interface/panels/learner/panels.py`
- `freedom_ls/educator_interface/panels/common/registration_actions.py`
- `freedom_ls/reports/gather.py`, `indexes.py`, `report_data.py`, `screen_cache.py`
- `freedom_ls/qa_helpers/management/commands/qa_set_item_completion.py`
- tests, docs, user manual images and spec files

Nothing was skipped. Everything ran.

## Smoke gate

Pass. Pages loaded: `/` and `/educator/organisations/demodev/learners/dd318df6-fe0b-4081-9305-f62a3e373c59/__tabs/courses`.

## Test results

| Test | Viewport | Result | Notes | Screenshot |
|---|---|---|---|---|
| 2.1-2.5 | desktop 1280x800 | pass | Cards render. Learner A (Liam Brennan) holds the retired course twice. Via Intake January 2028 it shows Retired, In progress, 43%, 3 of 7, last Course Feedback Survey 12 Dec 2026. Via QA Retire Cohort it shows Retired, Not started, 0 of 7. Neither retired card has Restart course or a footer. Live courses keep Restart course. The badge sits beside a linked title and drops below a plain-text title, which the plan allows. | ![](screenshots/page-2026-12-14T19-22-51-232Z.png) |
| 2.1-2.5 | desktop 1920x1080 | pass | Table renders with the same figures. Retired rows have empty actions cells. scrollWidth 1920. | ![](screenshots/page-2026-12-14T19-23-03-395Z.png) |
| 2.8 | desktop | pass | Restart course on the live row opens the confirm as before. Cancel closes it. | ![](screenshots/page-2026-12-14T19-23-19-899Z.png) |
| 2.8-cohort-name | desktop | fail (pre-existing) | See bug B1. | ![](screenshots/page-2026-12-14T19-23-19-899Z.png) |
| 2.9 | desktop | pass | A hand-built `restart_course?course=<retired id>` returns 404 for an HTMX GET, a plain GET and a CSRF POST. The same GET for a live course returns 200. No dialog opened. | none |
| 2.10 | desktop | pass | Learner B (Fatima Patel) has an Individual registration on the retired course. It shows Retired, Not started, 0 of 7, keeps its Messaging settings row action and has no Restart course. Deactivate registration is not a Courses-tab row action, as in the last run. | ![](screenshots/page-2026-12-14T19-23-59-031Z.png) |
| 2.6 | tablet 768x1024 | pass | Both retired cards carry the badge and no footer. Live cards keep Restart course. scrollWidth 768. | ![](screenshots/page-2026-12-14T19-24-09-570Z.png) |
| 2.7 | mobile 390x844 | pass | Same as tablet. The badge wraps under the title. scrollWidth 390. | ![](screenshots/page-2026-12-14T19-24-16-667Z.png) |
| 1.1-1.5 | desktop 1280x800 | pass | Scroll region scrollWidth 958 equals clientWidth 958. 6 rows. 20 buttons, none outside the card (card right 1247). Only the deliberately long Bartholomew Montgomery-Featherstonehaugh name and email ellipsise. Four Cohorts' Roles shows two cohorts on one line and "+2 more" below. The tooltip lists all four. | ![](screenshots/page-2026-12-14T19-24-31-003Z.png) |
| 1.6-1.8 | desktop | pass | "Four" gives 1 row, "Multi" gives 1 row, clearing gives 6 rows. 958 equals 958 and no button sits outside the card each time. | ![](screenshots/page-2026-12-14T19-24-47-378Z.png) |
| 1.9 | desktop 1920x1080 | pass | 1598 equals 1598. 6 rows, all buttons inside, document scrollWidth 1920. The long name and cohort list stay ellipsised at the capped cell width even with spare column space. That is the earlier spec's cell rule, unchanged. | ![](screenshots/page-2026-12-14T19-24-58-984Z.png) |
| 1.10 | tablet 768x1024 | pass | Staff list shows as cards. All 11 Add role, Deactivate and Reactivate staff member buttons sit inside their cards. Full names shown. scrollWidth 768. | ![](screenshots/page-2026-12-14T19-25-14-440Z.png) |
| 3.1-3.7 | desktop | pass | After the data fix and Refresh, the retired section keeps its Retired badge with "Progress as of 14 Dec 2026". Liam Brennan: In progress, bar 43, "3 of 7 items", last "Content title 1" (Retired chip), 12 Dec 2026. Fatima Patel: Not started, 0, "0 of 7 items". No "0 of 0 items" anywhere. Live sections have no "as of" line. The retired section shows no quiz footnote. | ![](screenshots/page-2026-12-14T19-29-17-859Z.png) |
| 3.8 | desktop | pass | At a glance: 2 learners, median 56%, 0 not started, 0 completed everything. Attention list reads "No learners currently flagged." Unchanged by the data fix. | none |
| 3.9 | desktop | pass | Learner A's QA Retire Cohort run reads 3 of 7 / 43% in the report row, the Courses tab Items cell and the Learners list bar. | none |
| 3.x | mobile 390x844 | pass | The Retired badge wraps beside the heading. Report tables scroll inside their own regions (existing behaviour). scrollWidth 390. | ![](screenshots/page-2026-12-14T19-29-27-696Z.png) |
| 4.1-4.4 | desktop | pass | PDF page 5: the retired heading carries a Retired chip and "Progress as of 14 Dec 2026". Liam Brennan 43%, 3 of 7, last Content title 1, 12 Dec 2026. Fatima Patel 0%, 0 of 7. Both match the screen report. The Course Parts and shuffled quiz headings have no chip and no "as of" line. | ![](screenshots/pdf-retired-section-5.png) |
| 5.1-5.2 | desktop | pass | The Learners list (search qa.retire) shows the Retired badge on the retired course in both learners' Courses cells (A 43%, B 0%). No error. | ![](screenshots/page-2026-12-14T19-30-11-145Z.png) |
| 5.1-learner-name-squeeze | desktop | fail (pre-existing) | See bug B2. | ![](screenshots/page-2026-12-14T19-30-11-145Z.png) |

## Design check

No design states tested.

## B1: Restart course dialog names a different cohort than the row clicked when two cohorts grant the same course

Manifestations:

- `2.8-cohort-name`, desktop

![](screenshots/page-2026-12-14T19-23-19-899Z.png)

Expected: Restart course on the "Course Parts via Intake January 2028" row opens a confirm for that run, naming Intake January 2028.

Actual: the dialog says "Only Liam Brennan restarts. QA Retire Cohort and its other learners are not changed." The action URL carries only `?course=<id>`. `LearnerRestart._current_run` resolves one registration through `learner_for_course`. So with a learner in two cohorts that both grant the course, both rows open the same dialog for one run, and it can name a cohort other than the row clicked. The code is in `freedom_ls/educator_interface/panels/common/registration_actions.py` (`_current_run`, `get_confirm_context`). This branch did not change it. It only changed `get_row_queryset`. The bug predates the branch.

## B2: Learners list squeezes short learner names to a few characters when the Cohorts cell lists two cohorts

Manifestations:

- `5.1-learner-name-squeeze`, desktop

![](screenshots/page-2026-12-14T19-30-11-145Z.png)

Expected: at 1280x800 the Learner cell shows a short two-word name whole (for example "Liam Brennan"), as the Staff table's member cell does after this spec's bug 1 fix.

Actual: with "Intake January 2028, QA Retire Cohort" in the Cohorts cell, the Cohorts column widens and the Learner column shrinks to about 70px of text. Names show as "Liam Br…" and "Fatima …", and emails as "qa.retire…". The column has its eye button and spare row height but no room for a two-word name. The last QA run, with one cohort each, showed "Retire A" whole. The Learners list template is not changed by this branch. It is the same family as this spec's Staff-table bug 1, on the Learners DataTable.

## Layout probe

| Test id | Viewport | URL | Screenshot | Result |
|---|---|---|---|---|
| 2.1 | desktop | `/educator/organisations/demodev/learners/dd318df6-fe0b-4081-9305-f62a3e373c59/__tabs/courses` | ![](screenshots/page-2026-12-14T19-22-26-463Z.png) | clean |
| 2.1 | desktop | `/educator/organisations/demodev/learners/dd318df6-fe0b-4081-9305-f62a3e373c59/__tabs/courses` | ![](screenshots/page-2026-12-14T19-23-03-395Z.png) | clean |
| 2.10 | desktop | `/educator/organisations/demodev/learners/a6ef0a75-8352-4ee2-bdd8-9b4ca2acf7a4/__tabs/courses` | ![](screenshots/page-2026-12-14T19-23-59-031Z.png) | clean |
| 2.6 | tablet | `/educator/organisations/demodev/learners/dd318df6-fe0b-4081-9305-f62a3e373c59/__tabs/courses` | ![](screenshots/page-2026-12-14T19-24-09-570Z.png) | clean |
| 2.7 | mobile | `/educator/organisations/demodev/learners/dd318df6-fe0b-4081-9305-f62a3e373c59/__tabs/courses` | ![](screenshots/page-2026-12-14T19-24-16-667Z.png) | clean |
| 1.1 | desktop | `/educator/organisations/qa-staff-org/staff` | ![](screenshots/page-2026-12-14T19-24-31-003Z.png) | clean |
| 1.9 | desktop | `/educator/organisations/qa-staff-org/staff` | ![](screenshots/page-2026-12-14T19-24-58-984Z.png) | clean |
| 1.10 | tablet | `/educator/organisations/qa-staff-org/staff` | ![](screenshots/page-2026-12-14T19-25-14-440Z.png) | clean |
| 3.1 | desktop | `/educator/organisations/demodev/cohorts/801abf56-0f50-4530-aff6-d27eaae634ec/__tabs/report` | ![](screenshots/page-2026-12-14T19-29-17-859Z.png) | clean |
| 3.x | mobile | `/educator/organisations/demodev/cohorts/801abf56-0f50-4530-aff6-d27eaae634ec/__tabs/report` | ![](screenshots/page-2026-12-14T19-29-27-696Z.png) | clean |
| 5.1 | desktop | `/educator/organisations/demodev/learners?learners-q=qa.retire` | ![](screenshots/page-2026-12-14T19-30-11-145Z.png) | clean (the layout probe raised no flags; the name squeeze is recorded as B2) |

## Data changes

| What changed | Made by | Files written |
|---|---|---|
| Re-running `qa_create_retired_content_scenario` created a new QA Retire Cohort whose run for learner A was empty (learner A's earlier work sat on their Intake January 2028 run). The helper recorded learner A completing Content title 1, Callouts and Course Feedback Survey (3 of 7, dated 2026-12-12 09:00 UTC) on CourseProgress 43434220 (the QA Retire Cohort run). It briefly cleared and then restored the `retired_at` of the course's 7 children, and re-sent `course_retirement_changed`. The course's `retired_at` was unchanged. Learner B was left with no work. The helper also added a `--course-progress` option to `qa_set_item_completion` (no test added). | `sdd:qa-data-helper` | `freedom_ls/qa_helpers/management/commands/qa_set_item_completion.py`, `.claude/agent-memory/sdd-qa-data-helper/qa_backdate_completions_on_retired_course_script.py`, `.claude/agent-memory/sdd-qa-data-helper/reference_backdated_completion_before_retirement.md`, `.claude/agent-memory/sdd-qa-data-helper/MEMORY.md` |

## Bug status

| Bug | Title | Status |
|---|---|---|
| B1 | Restart course dialog names a different cohort than the row clicked when two cohorts grant the same course | **UNRESOLVED** (red lane). Decision needed: when two cohorts grant a learner the same course, which run Restart course targets, and whether each row should carry its own registration. This is a product decision about restart semantics. |
| B2 | Learners list squeezes short learner names to a few characters when the Cohorts cell lists two cohorts | **UNRESOLVED** (reason: the auto-fix, commit cee5cd27c, gave the learner link a `min-w-72` floor. Its own test passed, but re-verification on this data failed. The names showed whole, but the table grew to 989px in a 958px region. The Last active column was cut off at the card edge, and the Cohorts cell fell to one word per line. Reverted in 020611b42. Which column gives way at 1280 (Learner, Cohorts or Courses) is a layout decision.) Re-verification: ![](screenshots/page-2026-12-14T19-49-11-593Z.png) |

## General notes

- Both failures are pre-existing and outside this branch's changes. Every test in the plan passed.
- The badge sits beside a linked title but drops below a plain-text title, because the template mixes `inline-flex` with a block `<p>`. The plan allows either position.
- The Courses tab shows no Deactivate registration action on any row, as in the last run, so test 2.10's deactivate-action check could not be observed directly. The row keeps Messaging settings and shows no Restart course.
- The cohort report's screen cache holds progress by design, so the report needed its Refresh button after the data helper backfilled learner A.
- The helper's new `--course-progress` option on `qa_set_item_completion` has no test.
- At 1920x1080 the Staff table's long name and cohort list stay ellipsised at the capped cell width even with spare column space. That is the earlier spec's cell rule, unchanged.

status: ok · reason: 2 bugs — 0 fixed, 2 unresolved (both pre-existing); report rendered, screenshots verified
