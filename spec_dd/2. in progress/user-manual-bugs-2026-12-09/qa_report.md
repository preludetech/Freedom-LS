# QA report: user manual bugs (2026-12-09)

Result: 9 of 10 test records pass, 1 is PARTIAL (test 8), 0 fail. No bugs found.

## Methodology

Frontend QA was run in the browser against the dev server, following `3. frontend_qa.md`. Screenshots were collected into `screenshots/` beside this report, and every image referenced here exists in that folder. One further screenshot (`page-2026-12-09T11-26-56-022Z.png`) is in the folder but no record references it.

Before the run the dev database had no `DemoDev` site. It was dropped, re-created, migrated and seeded with `create_demo_data --yes`. Then `content_save ./demo_content DemoDev` ran, followed by the four seed commands from plan section 0.

## Diff scoping

Class: FULL. Changed files that triggered it: `freedom_ls/learner_interface/templates/...`, `freedom_ls/educator_interface/...`, `freedom_ls/deadlines/admin.py`, `freedom_ls/reports/...`, `freedom_ls/base/...`. Nothing was skipped, so every pass the plan describes was run (desktop and mobile where the plan asks for both).

## Smoke gate

Passed. Pages loaded: `/` and `/courses/functionality-demo-show-end-with-topic/detail/`.

## Test results

| Test | Viewport | Result | Screenshot | Notes |
|---|---|---|---|---|
| 1 | desktop | pass | ![](screenshots/page-2026-12-09T11-22-03-503Z.png) | `demodev_s1` opening locked item 5 landed on item 3 (in progress). The warning callout "YouTube Videos is locked." / "Finish the items before it first. You're on Course Feedback Survey." sits above the title and below the breadcrumbs. No toast. Reload shows no callout. Outline current is unchanged. Dashboard Next up names the reached item. |
| 1 | mobile | pass | ![](screenshots/page-2026-12-09T11-22-16-434Z.png) | At 375px the callout wraps with no horizontal scroll. Titles are correct (Markdown Tables locked, on Pictures). |
| 4.1-4.3 | desktop | pass | ![](screenshots/page-2026-12-09T11-21-56-150Z.png) | In-progress learner: Continue opens `/3/` (the in-progress item). No acquisition copy. |
| 4.4 | desktop | pass | none | Registered with no progress: Start course opens `/1/`. No acquisition copy. |
| 4.5 | desktop | pass | none | Ada (finished): Review course opens `/1/`. |
| 4.6 (logged-in unregistered) | mobile | pass | ![](screenshots/page-2026-12-09T11-22-31-251Z.png) | Shows "Free · open to everyone", "One click. No credit card." and Enrol for free. |
| 4.6 (anonymous) | mobile | pass | none | Acquisition heading and subtext show, with Enrol for free. |
| 4.7 | mobile | pass | ![](screenshots/page-2026-12-09T11-22-53-784Z.png) | The application-gated course shows its own "Application required" copy and Apply now. No coming-soon course exists in the demo data, so that half was not checked. |
| 2 | desktop | pass | ![](screenshots/page-2026-12-09T11-23-23-599Z.png) | Failed the gating quiz (75%). Opening item 3 lands on the quiz start page, with a callout naming item 3 locked and the quiz as current. Dashboard Next up names the quiz and links `/2/`. Retry opens the quiz with no callout. |
| 3 | desktop | pass | ![](screenshots/page-2026-12-09T11-23-47-093Z.png) | Cleo: GET `/4/start_form` for the locked End course Quiz redirects to item 1 (the reached item) with the callout. No sitting started. Console errors came only from the YouTube embed. |
| 5 | desktop | pass | ![](screenshots/page-2026-12-09T11-24-54-349Z.png) | Restarted Gia from the learner Courses tab. Run 1 (whose open End course Quiz sitting the restart closed) shows no "Failed most recent quiz" badge on the Courses tab or its run page. The dashboard attention list has no Gia or Ben entry. Ben (failed then passed) has no flag. A positive control, a quiz learner with a real failed latest sitting, still shows the flag. Gia is individually registered, so there was no cohort report row to check. |
| 6.1-6.3 | desktop | pass | ![](screenshots/page-2026-12-09T11-26-03-705Z.png) | Part with a total row (Part chip, 2 minutes 10 seconds = First 50s + Last 1m20s, minimum 2 minutes) sits just before First/Last. Part ending in a quiz (10s, minimum 7 seconds) sits before Read. Header reads "Item", footer reads "7 items". |
| 6.5 | mobile | pass | ![](screenshots/page-2026-12-09T11-26-09-954Z.png) | Card layout at 375px. The part row shows its Part chip. No horizontal scroll. |
| 6.4 | desktop | pass | none | On `functionality-demo-show-end-with-topic` (no part minimums, recorded time on one topic) the Learning time panel is not shown at all, as before this change. No part rows appear. Topic-only rows are covered by the panel tests. |
| 7 | desktop | pass | ![](screenshots/page-2026-12-09T11-27-08-017Z.png) | Add forms list organisation, course, cohort and cohort_registration first, then mark_overdue and the rest. No site field. Site and learner-registration forms unchanged. Organisation keeps admin-autocomplete. The cohort registration picker renders. A new course deadline config saved. The change form keeps course first. |
| 8 | desktop | PARTIAL (skip) | none | The quiz start page stays locked until the course and part time minimums are met, so the page was not opened. The saved quiz body reads: can start once four minutes are spent in the course, the part's total has to be met first, and the start page says how long is left. It has no "You can submit it only once". |

## Design check

No design states tested. The plan has no `-design` tests.

## Bugs

None. No test failed, so there are no per-bug sections.

## Layout probe

The layout probe did not run. No layout probe was run beyond the horizontal-scroll checks noted in the test records (test 1 and test 6.5 at 375px, both with no horizontal scroll), so there are no `layout` records.

## Data changes

| What changed | Agent call or command | Files written |
|---|---|---|
| Dev database had no `DemoDev` site: dropped, re-created, migrated and seeded (`create_demo_data --yes`, `content_save ./demo_content DemoDev`, the four seed commands from plan section 0) | Management commands run during setup (no `data_change` record) | none |
| Set `learning_seconds` on `demodev@email.com`'s topic progress in `qa-minimum-learning-time` (Explicit 30, Estimated 40, First 50, Last 80, Read 10; rows created) and on `demodev_s1`'s Callouts topic (45), so the Learning time panel has recorded time | Recorded as a `data_change` in the scratch file | none |
| Created a course deadline config for "Content Widgets - Demo Reference" through the admin while testing save | Recorded as a `data_change` in the scratch file | none |

Test runs also changed learner state as a side effect of the steps: the Gia restart (test 5), a failed gating quiz attempt for `demodev_quizqa` (test 2), and the retry.

## Bug status

No `bug` records, so there are no rows. Nothing is UNRESOLVED.

## General notes

- Test 8 is PARTIAL. The quiz start page is locked behind the time minimums, so the rendered text could not be seen. The saved quiz body was checked and matches the expected wording. Reaching the page needs the learner to spend the required time first.
- Test 4.7: no coming-soon course exists in the demo data, so only the application-gated half was checked.
- Test 5: Gia is individually registered, so there was no cohort report row to check.
- Test 6.4: the course used has no part minimums and its Learning time panel is hidden entirely. Topic-only rows are covered by the panel tests, not by this run.
- Console errors seen in test 3 came only from the YouTube embed and are unrelated to the changes.
- Several passing tests (4.4, 4.5, 4.6 anonymous, 6.4) have no screenshot; the result rests on the notes.

status: ok · reason: report rendered, 0 bugs documented
