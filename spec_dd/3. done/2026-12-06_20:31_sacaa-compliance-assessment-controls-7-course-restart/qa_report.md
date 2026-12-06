# Frontend QA report: Course restart

## Methodology

Screenshots were collected into `screenshots/` beside this report, and every image linked below exists
there. The plan is `3. frontend_qa.md`. Viewports:

- Desktop was run at 1920x1080. The plan says 1280px, but at 1280px the Courses panel shows cards.
  The panel-framework switches a table to cards when its own container (about 910px here) is narrower
  than the table's columns (58rem). Tests 1.1-1.3 were therefore judged at 1920px (see test 1.1-1.3
  below).
- Mobile was 375x812 and tablet 768x1024.

Test 8 was run first, because the timed quiz sitting expired 10 minutes after seeding. The data was
seeded with `qa_create_course_restart_scenario --time-limit 10`.

Screenshot compression ran. Nothing was over the size limit.

## Diff scoping

Class: **FULL**. Triggered by changed templates and `.html` files under
`freedom_ls/educator_interface` and `freedom_ls/reports`, and Python changes across
`learner_management`, `learner_progress`, `educator_interface`, `deadlines`, `reports` and
`form_engine`. Nothing was skipped: the desktop, mobile and tablet passes all ran.

## Smoke gate

**Pass.** Pages loaded: `/` and `/educator/organisations/demodev/learners/<A>`. The run was not
aborted.

## Design check

No design states tested. The plan has no `-design` tests, so there are no `design` records.

## Test results summary

All tests in the plan were run except where General notes says otherwise. One test failed (3.4),
documented as bug B1.

| Test | Viewport | Result | Screenshot |
|---|---|---|---|
| 8.1-8.2 | desktop | pass | |
| 8.3 | desktop | pass | ![](screenshots/page-2026-12-06T17-07-26-429Z.png) |
| 8.4 | desktop | pass | ![](screenshots/page-learnerG-after-stale-submit.png) |
| 8.5 | desktop | pass | ![](screenshots/page-2026-12-06T17-07-41-996Z.png) |
| 8.6 | desktop | pass (partly checked, see General notes) | |
| 1.1-1.3 | desktop | pass (judged at 1920px) | ![](screenshots/page-2026-12-06T17-08-27-444Z.png) |
| 1.4-1.6 | desktop | pass | |
| 12.1-12.2 | desktop | pass | |
| 2.1-2.5 | desktop | pass | ![](screenshots/page-2026-12-06T17-08-54-421Z.png) |
| 2.6 | desktop | pass | ![](screenshots/page-2026-12-06T17-09-01-864Z.png) |
| 2.7-2.10 | desktop | pass | |
| 3.1-3.2 | desktop | pass | ![](screenshots/page-restart-submitting.png) |
| 3.3 | desktop | pass | ![](screenshots/page-2026-12-06T17-09-41-714Z.png) |
| 3.4 | desktop | **fail** (B1) | ![](screenshots/page-ben-run1-learner-course.png) |
| 3.5 | desktop | pass | |
| 3.6 | desktop | pass | ![](screenshots/page-ben-history.png) |
| 3.7 | desktop | pass | ![](screenshots/page-2026-12-06T17-10-12-859Z.png) |
| 3.9-3.11 | desktop | pass | ![](screenshots/page-ben-notifications.png) |
| 3.12 | desktop | pass | |
| 3.13 | desktop | pass | |
| 3.14 | desktop | pass | |
| 4.1-4.2 | desktop | pass | |
| 4.3-4.6 | desktop | pass | ![](screenshots/page-k1-report.png) |
| 4.7 | desktop | pass | |
| 4.8-4.9 | desktop | pass | |
| 4.10 | desktop | pass | ![](screenshots/page-k1-deactivate-dialog.png) |
| 5.1-5.4 | desktop | pass | ![](screenshots/page-ben-three-runs.png) |
| 6.1-6.3 | desktop | pass | ![](screenshots/page-stale-dialog-refusal.png) |
| 6.4 | desktop | pass | |
| 7.1-7.3 | desktop | pass | ![](screenshots/page-cohort-educator-eve.png) |
| 7.4-7.5 | desktop | pass | |
| 9.1 | desktop | pass | |
| 9.2-9.3 | desktop | pass | ![](screenshots/page-ben-deactivated.png) |
| 9.4-9.5 | desktop | pass | |
| 10.1-10.2 | desktop | pass | ![](screenshots/page-learners-list.png) |
| 10.3 | desktop | pass | ![](screenshots/page-c1-course.png) |
| 10.4 | desktop | pass | ![](screenshots/page-educator-dashboard.png) |
| 12.3 | desktop | pass | |
| 11.1 | desktop | pass (override not inspected directly) | |
| 11.2 | desktop | pass | |
| 11.3 | desktop | pass | |
| 11.4 | desktop | pass | |
| 11.5 | desktop | pass | |
| 12.4 | desktop | pass | ![](screenshots/page-move-finn-preview.png) |
| 12.5 | desktop | pass | ![](screenshots/page-move-dev-preview.png) |
| 12.6 | desktop | pass | |
| 1.7-1.8 | mobile | pass | ![](screenshots/page-2026-12-06T17-19-42-460Z.png) |
| 3.8 | mobile | pass | ![](screenshots/page-2026-12-06T17-19-42-460Z.png) |
| 2.11 | mobile | pass | ![](screenshots/page-restart-dialog-mobile.png) |
| 3.7 | mobile | pass | ![](screenshots/page-ben-overview-mobile.png) |
| 1.7-1.8, 3.8 | tablet | pass | ![](screenshots/page-2026-12-06T17-20-21-870Z.png) |
| 2.11 | tablet | pass | ![](screenshots/page-restart-dialog-tablet.png) |

Notes on individual results:

- **8.3**: Run 1's End course Quiz attempt 1 is completed (17:05, the restart moment), 1/6. Main moved
  quiz results off the Courses tab, so they are reached through the earlier run's row link to the
  learner course page. The attempt quick view is main's "result at a glance" (result, score, started,
  completed) with no completion reason or answers. The full review page it opens shows Completion
  reason "Course restarted" and the one saved answer. The plan's wording (reason in the quick view)
  predates main's quick view design.
- **8.4**: In Gia's stale quiz tab, two more answers and Next gave a 302 to the course detail page, no
  error page and no restart message (the plan allows a redirect to the course).
- **1.1-1.3**: At 1920px the columns are Course, Status, Progress, Items, Last completed, plus a last
  column with an sr-only "Actions" header. One small secondary "Restart course" button
  (`btn-secondary btn-sm`) with aria-label "Restart Functionality Demo - show end with Quiz".
- **2.6**: The only console error is the browser logging the expected 422.
- **3.3**: The current run shows first, with "Run 2" and "Staff restart" as separate text, "Reason:
  Failed the final exam", Not started, 0%, 0 of 4 and the button. The earlier run below shows "Run 1",
  "Registered", the Earlier run badge, In progress, Started and Closed dates, 50%, 2 of 4 and an empty
  actions cell.
- **3.4**: Failed, see B1.
- **3.13**: One `registration.restarted` at 17:09 with registration_id, previous_registration_id,
  course_progress_id, previous_course_progress_id, reason and actor_id. No `registration.added` or
  `registration.deactivated` for it.
- **11.1**: Ben has three registration deadline configs, one per run, each with Mark overdue On. The
  30-day learner override did not carry to the current run. `LearnerDeadlineOverride` is not in the
  Django admin, so the override's row on the earlier record was not inspected directly.
- **11.2**: Eve's new run shows Course deadline 21 Jan 2027, 01:59 (K1's 45-day relative deadline).
  The restart and the original registration fell on the same day, so "counted from the restart moment"
  cannot be told apart at day resolution.
- **1.7-1.8 (mobile)**: The Restart button sits in the card footer, 111px wide, with no page overflow
  (scrollWidth 375). It looks 32px tall and carries the panel-framework's invisible 44px hit area
  (`::after`). `elementFromPoint` confirms taps 5px above and below land on it, so the 44px touch
  target is met.

## Bug B1: Earlier run's learner course page does not say it is an earlier run or which run

Manifestations:

- test 3.4, desktop
- test 8.3, desktop

![](screenshots/page-ben-run1-learner-course.png)
![](screenshots/page-2026-12-06T17-07-26-429Z.png)

**Expected:** Opening an earlier run from its Courses-tab row (course link or eye icon) shows that
run's completed items and quiz results headed by the course title and "Run <n>", so the educator can
tell it from the current run. The spec says an earlier run's entry is headed by the course title and
"Run <n>", and the Courses tab rows show "Run <n>" and an "Earlier run" badge.

**Actual:** The learner course page for an earlier run (`/learner-courses/<earlier record id>`) is
headed "Functionality Demo - show end with Quiz / Ben Restart · Individual registration" with an "In
progress" status. Nothing says "Run 1" or "Earlier run", so it looks the same as the current run's
page. The page does show Run 1's figures (50%, 2 of 4, two Mid course Quiz attempts) and its completed
items. The same happens on Gia's Run 1 page.

Cause: main moved completed items and quiz tables from the Courses tab to the learner course page, so
there is no longer a "Run 1" section below the table, and the run marker did not move with them.

## Layout probe

All rows are clean.

| Test | Viewport | URL | Screenshot | Result |
|---|---|---|---|---|
| 1.1 | desktop | `/educator/organisations/demodev/learners/<A>/__tabs/courses` | ![](screenshots/page-2026-12-06T17-08-27-444Z.png) | clean |
| 3.3 | desktop | `/educator/organisations/demodev/learners/<B>/__tabs/courses` | ![](screenshots/page-2026-12-06T17-09-41-714Z.png) | clean |
| 1.7 | mobile | `/educator/organisations/demodev/learners/<B>/__tabs/courses` | ![](screenshots/page-2026-12-06T17-19-42-460Z.png) | clean |
| 3.7 | mobile | `/educator/organisations/demodev/learners/<B>/__tabs/overview` | ![](screenshots/page-ben-overview-mobile.png) | clean |
| 3.4 | mobile | `/educator/organisations/demodev/learner-courses/<B run 1>` | ![](screenshots/page-ben-run1-mobile.png) | clean |
| 1.7 | tablet | `/educator/organisations/demodev/learners/<I>/__tabs/courses` | ![](screenshots/page-2026-12-06T17-20-21-870Z.png) | clean |

## Data changes

| What changed | Made by | Files |
|---|---|---|
| Deleted a previous run's course-restart residue (qa-restart-a..i users, qa-cohort-educator, cohorts QA restart K1/K2, their progress, form progress and deadline records) and re-ran `qa_create_course_restart_scenario --time-limit 10`, so every persona is on a single never-restarted C1 run | `sdd:qa-data-helper` | none |
| Set QA restart K1's cohort deadline config Mark overdue to Off; added a learner course registration deadline config for qa-restart-a on C1 | Django admin (test 11 steps) | none |

The restarts, cohort moves, registrations and deactivations done during the tests were made through
the educator interface as the tests required.

## Bug status

- **FIXED** (commit: e2364a1fa) — Earlier run's learner course page does not say it is an earlier run or which run. Re-verified in the browser: Ben's Run 1 page now shows an "Earlier run" badge, "Run 1" and "Registered" in its Progress card ([after fix](screenshots/page-ben-run1-fixed.png)); Ivy's single-run C1 page is unchanged.
- Test run after the fixes (targeted, commits 7589dddc5..HEAD): 2471 passed, 0 failed.

## General notes

- **Plan wording out of date with main.** Main moved completed items and quiz tables from the Courses
  tab to the learner course page. So plan steps 3.4, 3.5 and 8.3 were run through the earlier run's row
  link. The plan's "section below the table headed C1 and Run 1" no longer exists, and the quick view
  shows no completion reason (the full review page does). B1 comes from this move.
- **1280px.** Judged at 1920px instead, because the Courses panel shows cards at 1280px (container
  rule above).
- **8.6 partly checked.** As Gia, C1 opens at 0% and the timed quiz is locked behind earlier items, so a
  fresh attempt numbered 1 was not checked. That needs three items completed first.
- **11.1 partly checked.** The override's row on the earlier record was not inspected directly (not in
  the admin). The current run shows no learner deadline.
- **11.2.** "Counted from the restart moment" can't be told apart at day resolution here.
- **Side notes, no action attached:**
  - The Course progress admin shows Ben's earlier record as NOT STARTED with an empty Started at,
    because the seed wrote progress without a start time. It is not restart behaviour.
  - The mobile card footer wraps the Restart trigger in a second `<c-data-table-actions>` (two nested
    `panel-data-table-actions` divs). It isn't visible.
  - Ben's current run, after reactivation and still at 0%, reads "Ben Restart is 0% through this
    course." in the dialog, while the row's Status badge says "Not started".
  - The only console errors in the run were the expected 422 from the empty-reason validation and the
    Django admin's own "unload" permissions-policy notice.
- Two screenshots in the folder are not referenced above: `page-2026-12-06T17-06-45-568Z.png` and
  `page-k1-overview.png`.

status: ok · reason: 1 bug — 1 fixed, 0 unresolved; report rendered, screenshots verified
