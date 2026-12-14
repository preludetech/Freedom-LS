# QA report: Staff table, retired course on the Courses tab and in the cohort report

Result: all tests in `3. frontend_qa.md` passed. No bugs were found.

## Methodology

Screenshots were collected into `<spec-dir>/screenshots/`. Every image referenced below exists beside this report. The run followed `3. frontend_qa.md` in a browser on the dev server. It used the seeded demo data plus the two QA scenarios (`qa_create_staff_table_render_scenario` and `qa_create_retired_content_scenario`). The smoke gate passed, so no steps were skipped.

## Diff scoping

Class: `FULL`. Nothing was skipped, so desktop, tablet and mobile passes all ran where the plan names them.

Changed files that triggered it:
- `freedom_ls/educator_interface/panels/common/registration_actions.py`
- `freedom_ls/educator_interface/panels/learner/panels.py`
- `freedom_ls/educator_interface/templates/educator_interface/panels/cohort_report_body_region.html`
- `freedom_ls/educator_interface/templates/educator_interface/panels/learner_courses.html`
- `freedom_ls/reports/gather.py`
- `freedom_ls/reports/indexes.py`
- `freedom_ls/reports/report_data.py`
- `freedom_ls/reports/screen_cache.py`
- `freedom_ls/reports/templates/reports/partials/course_summary_table.html`
- plus tests and spec docs

## Smoke gate

Outcome: pass. Pages loaded: `/` and `/educator/organisations/qa-staff-org/staff`.

## Design check

No design states tested.

## Test results

| Test | Viewport | Result | Notes |
|---|---|---|---|
| 1.1-1.5 | desktop 1280x800 | pass | The table's `scrollWidth` (958) equals the region's `clientWidth` (958). There are 6 rows. All 10 buttons end at x<=1227, inside the card edge at 1248. Only the deliberately 39-character "Bartholomew Montgomery-Featherstonehaugh" name and its email are ellipsised. Four Cohorts' Roles cell shows two cohorts, with "+2 more" on the line below and all four in the tooltip. |
| 1.6-1.8 | desktop | pass | Searching "Four" gave 1 row, "Multi" gave 1 row, and clearing the search gave 6 rows. The table fit and the buttons stayed inside the card each time. |
| 1.9 | desktop 1920x1080 | pass | The table fits, there are 6 rows, 10 buttons sit inside the card, and the document `scrollWidth` is 1920. |
| 1.10 | tablet 768x1024 | pass | The Staff list renders as cards, the buttons are inside their cards, and the document `scrollWidth` is 768. |
| 2.1-2.5 | desktop | pass | The retired row has a Retired badge, Status In progress, 43%, Items "3 of 7", last completed "Course Feedback Survey, 12 Dec 2026", an empty actions cell and no flag badge. Live rows have no badge and keep Restart course. At 1280x800 the panel renders cards, and at 1920x1080 it renders the table. |
| 2.6 | tablet | pass | The retired card has the badge and no Restart course or footer. Live cards keep Restart course. |
| 2.7 | mobile 390x844 | pass | Same as tablet. The badge wraps under the title and the document `scrollWidth` is 390. |
| 2.8 | desktop | pass | Restart course on a live course opens the confirm as before, and Cancel closes it. |
| 2.9 | desktop | pass | A hand-built restart URL for the retired course returns 404 for an HTMX GET, a plain GET and a CSRF POST. No restart is recorded. The same GET for a live course returns 200 with the dialog. |
| 2.10 | desktop | pass | Learner B's individual registration on the retired course shows the Retired badge, "Individual" and 0 of 7. It keeps the contributed "Messaging settings" row action and has no Restart course. Deactivate registration is not a Courses-tab row action on this branch or on main. |
| 3.1-3.7 | desktop | pass | The Retired heading keeps its badge with "Progress as of 14 Dec 2026" under it. Retire A shows In progress, 43% and "3 of 7 items". Retire B shows Not started, 0% and "0 of 7 items". No row reads "0 of 0 items". Live sections have no "as of" line. |
| 3.8 | desktop | pass | Cohort at a glance shows 2 learners and a median of 40%. It shows 0 not started and 0 completed everything. Learners needing attention is empty. These figures still leave retired items out. |
| 3.9 | desktop | pass | Learner A's retired-course counts agree across the report, the Courses tab and the Learners list: "3 of 7 items", 43%. |
| 3.x | mobile | pass | The report tables scroll inside their own regions, which is existing behaviour. The Retired badge wraps under the title and the document `scrollWidth` is 390. |
| 4.1-4.4 | desktop | pass | On PDF page 5 the retired heading carries a Retired chip and "Progress as of 14 Dec 2026". Retire A shows 43% and 3 of 7. Retire B shows 0% and 0 of 7. Both match the screen report. Live headings have no chip and no "as of" line. |
| 5.1-5.2 | desktop | pass | In the Learners list, the Courses cell shows the Retired badge at 43% for Retire A and 0% for Retire B. Nothing errors. |

Screenshots:

- Test 1 (1280x800): ![](screenshots/page-2026-12-14T06-28-11-242Z.png)
- Test 1.10 (768x1024): ![](screenshots/page-2026-12-14T06-28-40-233Z.png)
- Test 5: ![](screenshots/page-2026-12-14T06-29-04-327Z.png)
- Test 2, first Courses-tab capture: ![](screenshots/page-2026-12-14T06-29-19-463Z.png)
- Test 2, second Courses-tab capture: ![](screenshots/page-2026-12-14T06-29-32-431Z.png)
- Test 2.7 (390x844): ![](screenshots/page-2026-12-14T06-29-45-633Z.png)
- Test 2.8: ![](screenshots/page-2026-12-14T06-30-32-271Z.png)
- Test 2.10: ![](screenshots/page-2026-12-14T06-32-04-662Z.png)
- Test 3: ![](screenshots/page-2026-12-14T06-32-38-554Z.png)
- Test 3.x (390x844): ![](screenshots/page-2026-12-14T06-32-47-526Z.png)
- Test 4 (PDF page 5): ![](screenshots/pdf-retired-section-5.png)

## Layout probe

| Test id | Viewport | URL | Screenshot | Result |
|---|---|---|---|---|
| 1.1 | desktop | `/educator/organisations/qa-staff-org/staff` | [screenshot](screenshots/page-2026-12-14T06-28-11-242Z.png) | clean |
| 1.10 | tablet | `/educator/organisations/qa-staff-org/staff` | [screenshot](screenshots/page-2026-12-14T06-28-40-233Z.png) | clean |
| 5.1 | desktop | `/educator/organisations/demodev/learners` | [screenshot](screenshots/page-2026-12-14T06-29-04-327Z.png) | clean |
| 2.1 | desktop | `/educator/organisations/demodev/learners/dd318df6-fe0b-4081-9305-f62a3e373c59/__tabs/courses` | [screenshot](screenshots/page-2026-12-14T06-29-19-463Z.png) | clean |
| 2.1 | desktop | `/educator/organisations/demodev/learners/dd318df6-fe0b-4081-9305-f62a3e373c59/__tabs/courses` | [screenshot](screenshots/page-2026-12-14T06-29-32-431Z.png) | clean |
| 2.7 | mobile | `/educator/organisations/demodev/learners/dd318df6-fe0b-4081-9305-f62a3e373c59/__tabs/courses` | [screenshot](screenshots/page-2026-12-14T06-29-45-633Z.png) | clean |
| 3.1 | desktop | `/educator/organisations/demodev/cohorts/fa870b42-e8f1-4de2-941f-cbcd4eee7a58/__tabs/report` | [screenshot](screenshots/page-2026-12-14T06-32-38-554Z.png) | clean |
| 3.x | mobile | `/educator/organisations/demodev/cohorts/fa870b42-e8f1-4de2-941f-cbcd4eee7a58/__tabs/report` | [screenshot](screenshots/page-2026-12-14T06-32-47-526Z.png) | clean |

## Data changes

| What changed | Agent call or command | Files written |
|---|---|---|
| The empty dev DB was seeded with `create_demo_data --yes`, `content_save demo_content DemoDev`, `qa_create_staff_table_render_scenario` and `qa_create_retired_content_scenario`. "Functionality Demo - show end with Topic" was not retired after seeding, so the QA data helper set its `retired_at` to 2026-12-14 06:26:11 UTC (course row only). It also recorded learner A's completion of 3 of its 7 items (Content title 1, Callouts, Course Feedback Survey), dated 2026-12-12. Learner B was untouched. Later, for test 2.10, the helper gave learner B an active individual registration on the retired course. | `sdd-qa-data-helper` agent | `freedom_ls/qa_helpers/management/commands/qa_set_item_completion.py`, `.claude/agent-memory/sdd-qa-data-helper/reference_backdated_completion_before_retirement.md`, `.claude/agent-memory/sdd-qa-data-helper/MEMORY.md` |

## Bug status

No bugs. No `bug` records exist and no tests failed.

## General notes

- At 1280x800 the learner Courses panel renders as cards, because its container is narrow beside the sidebar. The table form only shows at 1920x1080. Both forms were checked.
- Test 2.10 asks for a retained "deactivate" action on an individual registration. Deactivate registration is not a Courses-tab row action on this branch or on main, since it lives on the Registrations tab. The check was met through the contributed "Messaging settings" registration action. Whoever owns the plan may want to reword step 10.
- The 2.7 Courses-tab figures were also confirmed at 768x1024 (test 2.6) with no screenshot saved.
- The data helper's change to `qa_set_item_completion.py` is an uncommitted edit in the worktree, along with its agent-memory notes.

status: ok · reason: report rendered, 0 bugs documented
