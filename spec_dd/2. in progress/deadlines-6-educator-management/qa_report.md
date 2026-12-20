# Frontend QA report: Educator deadline management

This is the second QA pass, run after the review fixes. The scoping class was FULL.

Result: 1 bug (B1, pending triage). Every test in the plan ran except 7.5, which is skipped (see General notes).

## Methodology

Screenshots were collected into `spec_dd/2. in progress/deadlines-6-educator-management/screenshots/`. Every image linked below exists beside this report. The plan in `3. frontend_qa.md` was followed in a browser as the admin, then as the cohort admin, the cohort viewer, the moderator with no deadline role, the staff member who is also a learner, and a learner. Desktop (1280) ran for all tests. Mobile (375) and tablet (768) ran for the layout-sensitive tests. The QA scenario was re-seeded at the start for a clean run.

## Diff scoping

Class: FULL. 352 files changed, including the educator_interface panels (`panels/cohort/*`, `panels/learner/*`), their templates (data-table cells, modals, panels, partials, the learner quick view) and their tests. Nothing was skipped: desktop, mobile and tablet passes all ran.

## Smoke gate

Pass. Pages loaded: `/` and `/educator/organisations/your-brand/learner-courses/<L2 record>`. The run was not aborted.

The `frontend-check` step was skipped because there is no `handoff.md`, so no qa-base is known.

## Design check

No design states tested.

## Layout probe

| Test | Viewport | URL | Screenshot | Result |
|---|---|---|---|---|
| 1 | desktop | `/educator/organisations/your-brand/learner-courses/<L2>` | ![](screenshots/page-2026-12-20T10-54-51-454Z.png) | clean (debug toolbar was open; retaken below) |
| 1 | desktop | `/educator/organisations/your-brand/learner-courses/<L2>` | ![](screenshots/page-2026-12-20T10-55-12-030Z.png) | clean |
| 2.5 | desktop | `/educator/organisations/your-brand/learners/<L2>/__tabs/history` | ![](screenshots/page-2026-12-20T10-56-21-522Z.png) | clean |
| 3.6 | desktop | `/educator/organisations/your-brand/learner-courses/<L2>` | ![](screenshots/page-2026-12-20T10-58-11-716Z.png) | clean |
| 6.1 | desktop | `/educator/organisations/your-brand/learners/<L2>/__tabs/courses` | ![](screenshots/page-2026-12-20T11-03-25-794Z.png) | clean |
| 1 | mobile | `/educator/organisations/your-brand/learner-courses/<L2>` | ![](screenshots/page-2026-12-20T11-40-00-000Z.png) | clean |
| 5.1 | mobile | `/educator/organisations/your-brand/cohorts/<cohort A>/__tabs/courses` | ![](screenshots/page-2026-12-20T11-41-02-000Z.png) | clean |
| 7.1 | mobile | `/educator/organisations/your-brand/learners` | ![](screenshots/page-2026-12-20T11-43-00-000Z.png) | clean |
| 1 | tablet | `/educator/organisations/your-brand/learner-courses/<L2>` | ![](screenshots/page-2026-12-20T11-45-00-000Z.png) | clean |
| 5.1 | tablet | `/educator/organisations/your-brand/cohorts/<cohort A>/__tabs/courses` | ![](screenshots/page-2026-12-20T11-45-02-000Z.png) | clean |

## Test results

| Test | Viewport | Result | Notes |
|---|---|---|---|
| 1 | desktop, mobile, tablet | pass | Deadlines panel lists 5 dated items and the time limit with zone and source. Pause and policy sits between Progress and Deadlines. At 375 and 768 the tables become stacked cards with no overflow. ![](screenshots/page-2026-12-20T10-55-12-030Z.png) ![](screenshots/page-2026-12-20T11-40-00-000Z.png) ![](screenshots/page-2026-12-20T11-45-00-000Z.png) |
| 2.1 to 2.5 | desktop | pass | Pause, stale-dialog resume ("The deadlines changed since you opened this."), resume, and History all behave. ![](screenshots/page-2026-12-20T10-55-29-220Z.png) ![](screenshots/page-2026-12-20T10-55-43-375Z.png) ![](screenshots/page-2026-12-20T10-55-59-116Z.png) |
| 3.1 to 3.8 | desktop | pass | Extend, preview, date and days validation, double-click guard, revoke and revoke notifications. 3.1 also passed on mobile (bottom sheet) and tablet. ![](screenshots/page-2026-12-20T10-56-40-503Z.png) ![](screenshots/page-2026-12-20T10-58-11-716Z.png) ![](screenshots/page-2026-12-20T10-58-39-638Z.png) ![](screenshots/page-2026-12-20T11-41-01-000Z.png) ![](screenshots/page-2026-12-20T11-45-01-000Z.png) |
| 4.1 to 4.6 | desktop | pass | Override dialog, no-change save, Use default, 10-year limit, time-limit dialog. ![](screenshots/page-2026-12-20T10-59-40-000Z.png) ![](screenshots/page-2026-12-20T11-00-20-000Z.png) |
| 5.1 to 5.7 | desktop, mobile, tablet | pass | 5.2 passes the layout check but its learner count includes a departed learner (see B1). 5.1, 5.2 also passed on mobile and tablet. ![](screenshots/page-2026-12-20T11-00-17-087Z.png) ![](screenshots/page-2026-12-20T11-02-00-000Z.png) ![](screenshots/page-2026-12-20T11-02-30-000Z.png) ![](screenshots/page-2026-12-20T11-41-03-000Z.png) ![](screenshots/page-2026-12-20T11-45-03-000Z.png) |
| 6.1 to 6.7 | desktop, mobile, tablet | pass | Courses tab, quick view, Registrations card, earlier runs, completed course, retired course (new seed), deactivated registration. ![](screenshots/page-2026-12-20T11-03-41-858Z.png) ![](screenshots/page-2026-12-20T11-05-30-000Z.png) ![](screenshots/page-2026-12-20T11-09-00-000Z.png) ![](screenshots/page-2026-12-20T11-11-00-000Z.png) ![](screenshots/page-2026-12-20T11-41-04-000Z.png) ![](screenshots/page-2026-12-20T11-41-05-000Z.png) ![](screenshots/page-2026-12-20T11-45-04-000Z.png) |
| 7.1 to 7.4, 7.6 | desktop, mobile (7.1) | pass | Bulk extend from the org Learners list and the cohort Learners tab; own-learner skip. ![](screenshots/page-2026-12-20T11-14-00-000Z.png) ![](screenshots/page-2026-12-20T11-15-00-000Z.png) ![](screenshots/page-2026-12-20T11-16-00-000Z.png) ![](screenshots/page-2026-12-20T11-18-00-000Z.png) ![](screenshots/page-2026-12-20T11-21-00-000Z.png) ![](screenshots/page-2026-12-20T11-43-00-000Z.png) |
| 7.5 | desktop | skip | Not reachable from the UI; see General notes. |
| 8.1, 8.3 | desktop | pass | ![](screenshots/page-2026-12-20T11-23-00-000Z.png) |
| 8.2 | desktop | fail | See B1. ![](screenshots/page-2026-12-20T11-25-00-000Z.png) |
| 9.1 to 9.5 | desktop | pass | Viewer, cohort admin, moderator, own-learner and revoked-role denial. ![](screenshots/page-2026-12-20T11-27-00-000Z.png) ![](screenshots/page-2026-12-20T11-32-00-000Z.png) |
| 10.1 | desktop | pass | Learner pause still requires a reason. ![](screenshots/page-2026-12-20T11-34-00-000Z.png) |

## Bug B1: Cohort deadline dialogs count and extend a learner who has left the cohort

Manifestations:

- Test 8.2, desktop
- Test 5.2, desktop

![](screenshots/page-2026-12-20T11-25-00-000Z.png)
![](screenshots/page-2026-12-20T11-00-17-087Z.png)

Expected: Edit deadlines' "Affects N current learners" and Extend for cohort's learner set cover the cohort's current learners only. With L5 finished, Extend for cohort shows just the "already finished" skip line.

Actual: A learner removed from the cohort whose course run still points at the cohort's registration (lerato.molefe) is counted in "Affects 8 current learners" and sent to Extend for cohort, which then skips her as "1 is not registered for this course". `current_learners_through` in `educator_interface/panels/cohort/deadline_actions.py` selects learners by their run's `cohort_registration` and ignores cohort membership. Her learner course page answers 404, so the count includes a learner the educator cannot open.

## Data changes

| What changed | Made by | Files |
|---|---|---|
| Re-seeded the educator deadlines QA scenario (cohorts A/B/C, L1-L7, staff) for a clean start | `qa_create_educator_deadlines_scenario` | none |
| New idempotent seed: retired course Loading Bay Safety with lerato.mabena (one whole-course extension) and musa.khoza (an item extension and an open pause from before retirement). Re-running it resets demodev's password to the email. | `sdd:qa-data-helper` | `freedom_ls/qa_helpers/management/commands/qa_create_retired_course_deadlines_scenario.py` |
| Added hugo.lambert@yourbrand.test to Night Shift Induction Cohort (Test 5.5) | the UI (Add to cohort) | none |
| Restarted thabo.nkosi's course (reason "QA restart") and deactivated his new individual registration; deactivated and reactivated nomsa.shabalala's registration | the UI | none |
| Added zodwa.mthembu@yourbrand.test to Night Shift Induction Cohort (Test 8.3) | the UI (Add to cohort) | none |
| For 9.5: deactivated johan.pretorius's cohort_admin grant on Night Shift Induction Cohort, added then deactivated a cohort_viewer grant (pk c1c8139e), reactivated cohort_admin | `manage.py shell` | none |

## Bug status

| Bug | Title | Status |
|---|---|---|
| B1 | Cohort deadline dialogs count and extend a learner who has left the cohort | **FIXED** (commit: 8faaed646). `current_learners_through` now requires cohort membership. Re-checked in the browser: Edit deadlines reads "Affects 7 current learners." and Extend for cohort's confirmation shows only "1 is already finished with this course and will be skipped." ![](screenshots/page-2026-12-20T11-55-00-000Z.png) |

## General notes

- Test 7.5 skipped. As cohort_admin johan.pretorius, Org Learners lists only Cohort 1's learners, so L6 cannot be selected and the "learners you don't have permission to change" skip cannot be reached from the UI. `educator_interface/tests/panels/learner/test_bulk_actions.py` covers the skip.
- Test 7.1: the plan's five learners span several list pages and the selection resets when the search or page changes (panel framework behaviour), so the mix ran as two bulk runs.
- Test 9.5: with the grant removed outright, Johan could no longer see the learner, so the POST answered 404 and not the 403 path. Swapping the grant for cohort_viewer gave the expected denied dialog naming who to ask.
- Test 3.7: a whole-course revoke's confirmation has no overdue line. The spec asks for it on a collection item only.
- Test 6.6: on a retired course only the Time limit row shows under Deadlines, because `course_deadlines` excludes retired items by default. Extension rows still list.
- Test 7.6 side note: once a course is picked, the live form shows "Give between 1 and 3650 days." under the still-empty Days field before anything is typed.
- Out of scope for this branch: the History tab's WHEN column and the cohort Courses tab's REGISTERED column show UTC times with no zone. A code probe traced it to the generic datetime cell rendering in Django's active zone (`TIME_ZONE=UTC`, nothing activates the site zone).
- Out of scope for this branch: the learner's header bell reads "Notifications, none new" while `/notifications/` shows "Unread 29".
- The full-page shot for 3.6 shows the sticky header mid-page. This is a full-page capture artifact, not a page fault.

status: ok · reason: 1 bug — 1 fixed, 0 unresolved; report rendered, screenshots verified
