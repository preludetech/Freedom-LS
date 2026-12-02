# QA report: Course restart

## Methodology

Screenshots were collected into `screenshots/` beside this report. Every image linked below exists there. The run used the plan in `3. frontend_qa.md` against the dev server, with demo content loaded and the scenario built by `qa_create_course_restart_scenario`. The smoke gate passed, so no steps were skipped because of it. Tests 1 to 12 all ran, except 11.1 to 11.3, which were skipped (see General notes).

## Diff scoping

Class: FULL. Changed files that triggered it: templates `learner_courses.html`, `learner_registrations.html`, `restart_course_confirmation.html` and the reports templates. Nothing was skipped: desktop (1920 and 1280), tablet and mobile passes all ran.

## Smoke gate

Outcome: pass. Pages loaded: `/` and `/educator/organisations/demodev/learners/<A>`. The run was not aborted.

## Design check

No design states tested.

## Bug B1: Restart dialog says "is 0% through this course" for an untouched run

Manifestations: 2.8 (desktop), 2.11 (mobile).

![](screenshots/page-2026-12-02T08-04-34-734Z.png)

- Expected: for a run with no progress activity, the first paragraph reads "<learner> has not started this course."
- Actual: "Cleo Restart is 0% through this course." (learner C, untouched) and "Ben Restart is 0% through this course." (B's fresh Run 3). The not-started branch is not reached for a run with a 0% record and no activity.

## Bug B2: An earlier run's quiz attempt cannot be opened (quick view and review page 404)

Manifestations: 3.5 (desktop), 8.3 (desktop). No screenshot was taken.

- Expected: clicking an attempt in an earlier run's section opens the attempt quick view with its answers and completion reason, and the full review page loads.
- Actual: the quick view shows "This is no longer available". `GET /educator/organisations/<org>/quiz-attempts/<earlier-run sitting>/__quick-view` and the attempt page both return 404. A current-run attempt (learner I) returns 200 for both. In 8.3 the admin FormProgress shows `completed_time` at the restart moment with score 1/6, so the data is right but the "Course restarted" completion reason and the saved answer cannot be seen in the UI.

## Bug B3: Courses tab shows an earlier cohort run with 0% and no completed items

Manifestations: 4.2 (desktop).

![](screenshots/page-2026-12-02T07-54-49-952Z.png)

- Expected: D's earlier run via K1 shows the closed record's figures (100%, Complete, 4 of 4) and a Run 1 section with its completed items and attempts.
- Actual: the earlier K1 row reads "Not started ... 0% 0 of 4 Nothing completed yet" and no Run 1 section appears. The K1 CourseProgress record is COMPLETE at 100%.

## Bug B4: On-screen cohort report does not label a restarted learner "Staff restart"

Manifestations: 4.6 (desktop). No screenshot was taken.

- Expected: in K1's Report tab, D's row (current run figures) is labelled "Staff restart".
- Actual: D's row shows the new run's 0% but no "Staff restart" text anywhere on the page. Only the downloadable report templates (`reports/partials/course_summary_table.html`, `learner_detail.html`) render the chip. The educator report panel template does not.

## Bug B5: A cohort joined after a restart shows as a second current run

Manifestations: 4.9 (desktop), 12.3 (desktop).

![](screenshots/page-2026-12-02T07-54-49-952Z.png)

- Expected: after a restarted cohort learner joins another cohort holding the course, the restart registration stays the only current run. The Courses tab shows one current C1 row (one Restart button) and the learner quick view lists C1 once.
- Actual: D's Courses tab adds a "via QA restart K2 Run 1 Registered" row as a current run with its own Restart course button. The learner quick view lists C1 twice (Individual 0%, via QA restart K2 0%). The learner side correctly stays on the restart run. The extra row reappears in 12.5 after D moves K1 to K2.

## Layout probe

| Test id | Viewport | URL | Screenshot | Result |
|---|---|---|---|---|
| 1.1 | desktop | `/educator/organisations/demodev/learners/<I>/__tabs/courses` | ![](screenshots/page-2026-12-02T07-47-41-971Z.png) | clean |
| 1.1 | desktop-1280 | `/educator/organisations/demodev/learners/<A>/__tabs/courses` | ![](screenshots/page-2026-12-02T07-47-20-092Z.png) | clean |
| 2.1 | desktop | `/educator/organisations/demodev/learners/<B>/__tabs/courses` (dialog) | ![](screenshots/page-2026-12-02T07-48-00-365Z.png) | clean |
| 3.3 | desktop | `/educator/organisations/demodev/learners/<B>/__tabs/courses` | ![](screenshots/page-2026-12-02T07-48-46-997Z.png) | clean |
| 3.6 | desktop | `/educator/organisations/demodev/learners/<B>/__tabs/history` | ![](screenshots/page-2026-12-02T07-50-02-196Z.png) | clean |
| 4.2 | desktop | `/educator/organisations/demodev/learners/<D>/__tabs/courses` | ![](screenshots/page-2026-12-02T07-54-49-952Z.png) | clean |
| 1.7 | mobile | `/educator/organisations/demodev/learners/<B>/__tabs/courses` | ![](screenshots/page-2026-12-02T08-04-26-577Z.png) | clean |
| 3.8 | mobile | `/educator/organisations/demodev/learners/<B>/__tabs/courses` | ![](screenshots/page-2026-12-02T08-04-18-010Z.png) | clean |
| 2.11 | mobile | `/educator/organisations/demodev/learners/<B>/__tabs/courses` (dialog) | ![](screenshots/page-2026-12-02T08-04-34-734Z.png) | clean |
| 3.8 | tablet | `/educator/organisations/demodev/learners/<B>/__tabs/courses` | ![](screenshots/page-2026-12-02T08-04-44-062Z.png) | clean |

## Data changes

| What changed | Command | Files written |
|---|---|---|
| Demo content loaded into DemoDev. Learners A to I, cohorts K1 and K2, a cohort-only educator, deadline configs and a webhook endpoint were created. The End course Quiz time limit was set to 5 minutes. | `qa_create_course_restart_scenario` | `freedom_ls/qa_helpers/management/commands/qa_create_course_restart_scenario.py` |

The QA run also changed data through the UI: restarts of learners A, B (twice), C and D, G's quiz sitting, D's cohort memberships, E's cohort move, and a deactivate and reactivate of B's registration. These were not recorded as `data_change` records.

The fix check deactivated learner F's restart registration for C1 (the one following F's K1 run), so the Courses tab's Closed date could be seen for an earlier cohort run whose restart registration is inactive.

## Bug status

- **FIXED** (commit: f8a5a9dc2) — B1: Restart dialog says "is 0% through this course" for an untouched run. Re-verified: an untouched restart run reads "has not started this course."
- **FIXED** (commit: 31a454a3f) — B2: An earlier run's quiz attempt cannot be opened (quick view and review page 404). Earlier-run sittings now open under the Courses tab's own rule (current runs plus earlier runs visible through a cohort the educator can see); a hidden cohort's earlier run still answers 404. — after the fix: ![](screenshots/fixed/page-2026-12-02T18-14-17-097Z.png) ![](screenshots/fixed/page-2026-12-02T18-14-26-890Z.png)
- **FIXED** (commit: e70401a14) — B3: Courses tab shows an earlier cohort run with 0% and no completed items. Re-verified: D's earlier K1 run shows Complete, 100%, 4 of 4, and its Run 1 section.
- **FIXED** (commit: 07d7d18b9) — B4: On-screen cohort report does not label a restarted learner "Staff restart". Re-verified on K1 with a restarted learner (Finn).
- **FIXED** (commit: 12fd023d5) — B5: A cohort joined after a restart shows as a second current run. Re-verified: D's Courses tab has one current C1 row and one Restart button, the quick view lists C1 once, and K2's report labels D "Staff restart".

## General notes

- Skipped: 11.1 to 11.3 (carried deadlines). No C1 deadline date is shown to any learner (B, D, or the not-restarted F) on the dashboard or course page, so the carried deadline cannot be judged in the UI. The admin shows a `LearnerCourseRegistrationDeadlineConfig` for each restart registration (B x2, D from K1). B's 30-day relative deadline lives in a `LearnerDeadlineOverride` on the earlier record. The plan says earlier-run learner overrides are not copied, but QA 11.1 expects the same length on the new run. The plan and the QA plan disagree on this point.
- 3.1: the transient "Restarting…" label was not observable, because the submit returned too fast to sample.
- 8.6: fresh attempt numbering was not exercised, because the quiz stayed locked behind earlier items.
- 2.6: the 422 on an empty reason is logged by the console as a resource load error, which is expected.
- 3.8: the full-page mobile capture shows the sticky header mid-page. This is a capture artifact, and the viewport shot is correct.
- 6.1 to 6.3: the second tab showed "Couldn't load your notifications. Try again" in the bell region (a background-tab notification poll). It is unrelated to the restart.
- 3.14: the admin console shows the Django admin RelatedObjectLookups unload permissions-policy warning. It is unrelated.
- Tests 1.1 to 1.6 and 12.1 at 1920 were recorded as `desktop`. Screenshots exist for only some tests. The rest are recorded as observations in the scratch notes.

status: ok · reason: 5 bugs — 5 fixed, 0 unresolved; report rendered, screenshots verified
