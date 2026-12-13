# Frontend QA report: deadline reminders

Run on 13 Dec 2026, branch `deadlines-5-reminders`, dev server on port 8265. Result: every test passed and no bugs were found.

## Methodology

Screenshots were collected into `spec_dd/2. in progress/deadlines-5-reminders/screenshots/`. Every image referenced below exists beside this report. The run followed `3. frontend_qa.md`. The smoke gate passed, so no steps were skipped. Reminders were driven from the command line with `fls_run_housekeeping`.

## Diff scoping

Class: **FULL**. Changed files that triggered it:

- `freedom_ls/deadlines/*`
- `freedom_ls/base/notification_categories.py`
- `freedom_ls/base/webhook_event_types.py`
- `freedom_ls/deployment/housekeeping.py`
- `freedom_ls/educator_interface/notification_urls.py`
- `freedom_ls/learner_progress/queries.py`
- `docs/app_structure.md`
- `test_organisation/import_contracts.toml`

FULL fired on the regenerated `docs/app_structure.md` and `import_contracts.toml`, although no template, static or front-end file changed. Nothing was skipped: all tests ran, at desktop, mobile and tablet where the plan asked.

## Smoke gate

Passed. Pages loaded: `/` and `/admin/freedom_ls_deadlines/coursedeadlineconfig/add/`.

## Design check

No design states tested. The QA plan has no design states.

## Test results

| Test | Viewport | Result | Screenshot | Notes |
|---|---|---|---|---|
| T1.1-2 | desktop | pass | ![](screenshots/page-2026-12-13T12-05-21-087Z.png) | Add form has an empty "Reminder days before" field. Help text names "7, 1", Empty and "none". |
| T1.3 | desktop | pass | ![](screenshots/page-2026-12-13T12-05-54-454Z.png) | Blank saves and reopens blank. List column shows `-`, not `[]`. |
| T1.4 | desktop | pass | none | `3`, `none` and `7, 1` each saved and reopened unchanged. |
| T1.5 | desktop | pass | ![](screenshots/page-2026-12-13T12-06-33-338Z.png) | `0`, `1, 1`, `abc` and five numbers each re-render the form (200) with a field error. The stored `7, 1` is unchanged. |
| T1.6 | desktop | pass | none | Field present and empty on the site, organisation, cohort, cohort registration and learner registration add forms. A blank site layer reopens blank (row deleted afterwards). |
| T1.7 | desktop | pass | ![](screenshots/page-2026-12-13T12-07-50-369Z.png) | Effective deadline policy reads `7, 1 (course)`, `None (course)` and `7, 1 (settings)` as expected. |
| T2.1 | desktop | pass | none | `fls_run_housekeeping` finished: "Queued 1 deadline reminder batch(es)." |
| T2.2-3 | desktop | pass | ![](screenshots/page-2026-12-13T12-08-20-714Z.png) | Solo learner: 9 new, 7 "Missed deadline" entries, one per date, clock icon, no "due" or "overdue". |
| T2.4 | desktop | pass | ![](screenshots/page-2026-12-13T12-08-34-339Z.png) | Clicking an entry opens the course home, which lands on the resume item (Welcome). |
| T2.5 | desktop | pass | none | Fresh learner: "is today, 13 Dec 2026, at 23:59." (Deadline today). |
| T2.6 | desktop | pass | none | Override on Going Deeper, fixed 20 Dec, created in the shell. "Deadline approaching", "in 7 days." |
| T2.7 | desktop | pass | none | Override moved to 14 Dec: "is tomorrow, 14 Dec 2026." The earlier 7-day entry stays. |
| T2.8 | mobile | pass | ![](screenshots/page-2026-12-13T12-09-41-222Z.png) | 375x812: entries wrap, no horizontal overflow. Approaching in the info colour, today and missed in warning. |
| T3.1-2 | desktop | pass | none | Two more runs changed nothing: `deadline.*` counts (solo 7, fresh 5, cohort 5) and 25 `DeadlineReminder` rows unchanged. |
| T3.3-4 | desktop | pass | none | Paused learner and `qa_deadline_none` have no `deadline.*` notifications. |
| T3.5 | desktop | pass | none | While the registration was inactive, no notification or reminder row appeared. After reactivation, the next run raised the missed reminder. |
| T4 | desktop | pass | none | Course Feedback extended 3 days with `extend_deadline`. Got "is 15 Dec 2026, in 2 days." A further run raised nothing. |
| T5.1 | desktop | pass | none | Default policy: no `deadline.learners_missed` notification for any educator. |
| T5.2-4 | desktop | pass | ![](screenshots/page-2026-12-13T12-11-34-538Z.png) | Cohort educator got "1 learner in QA Deadlines Cohort has missed a deadline in Functionality Demo - Course Parts." The click opens the cohort page in the educator interface. |
| T5.5 | desktop | pass | none | Organisation educator got no cohort entry. |
| T5.6 | desktop | pass | ![](screenshots/page-2026-12-13T12-12-15-553Z.png) | Organisation educator got "1 learner has missed a deadline in Functionality Demo - Course Parts." The parts course has no organisation, so the entry has no link. See General notes. |
| T5.7 | desktop | pass | none | Notify educators set back to Inherit on both rows. |
| T6 | desktop | pass | none | Housekeeping printed "Announced 1 planned course resume(s)." The learner got a "Course resumed" entry ("Your deadlines moved by 1 day."). A second run announced nothing. |
| T7 | desktop | pass | none | Dashboard, `/notifications/`, parts course and cohort educator page: 200, no traceback, no console error, no overflow. |
| T7 | mobile | pass | ![](screenshots/page-2026-12-13T12-13-39-273Z.png) | Same four pages at 375x812: 200, no overflow, no console error. |
| T7 | tablet | pass | ![](screenshots/page-2026-12-13T12-13-39-356Z.png) | Same four pages at 768x1024: 200, no overflow, no console error. Deadline entries share the layout of existing entries. |

## Layout probe

| Test | Viewport | URL | Screenshot | Result |
|---|---|---|---|---|
| T1 | desktop | `/admin/freedom_ls_deadlines/coursedeadlineconfig/` | ![](screenshots/page-2026-12-13T12-05-54-454Z.png) | clean |
| T2.8 | mobile | `/` | ![](screenshots/page-2026-12-13T12-09-41-222Z.png) | clean |
| T7 | desktop | `/`, `/notifications/`, `/courses/functionality-demo-course-parts/1/`, educator cohort page | none | clean |
| T7 | mobile | `/notifications/` and three more | ![](screenshots/page-2026-12-13T12-13-39-273Z.png) | clean |
| T7 | tablet | `/notifications/` and three more | ![](screenshots/page-2026-12-13T12-13-39-356Z.png) | clean |

## Data changes

| What changed | Made by | Files written |
|---|---|---|
| `LearnerDeadlineOverride` 5417563e-7606-4d5d-81a5-2b47a97559c0 on the fresh learner's Going Deeper placement (20 Dec, then 14 Dec) | Django shell | none |
| Learner deadline overrides for solo (Going Deeper 12 Dec, Summary 12 Dec) and cohort (Going Deeper 12 Dec); a 3-day `DeadlineExtension` on solo's Course Feedback; two educator users from `qa_create_single_org_educator` | Django shell, `extend_deadline`, `qa_create_single_org_educator` | none |
| Paused learner's open `CoursePause` `planned_resume_on` set to 12 Dec 2026 (announced and resumed by housekeeping) | Django shell, then `fls_run_housekeeping` | none |

## Bug status

No bug records. Nothing to resolve.

## General notes

- The plan's admin paths `/admin/deadlines/...` are `/admin/freedom_ls_deadlines/...` in this project.
- The admin has no learner-deadline-override page and no extend action. Those steps (T2.6, T2.7, T3.5, T4, T5) used the shell and `extend_deadline` instead.
- The notification panel's two-line clamp hides the date, so two approaching entries for one item look alike in the panel. This is existing panel behaviour, not a regression.
- The course link for the individually registered educator rollup (T5.6) was exercised only in its no-organisation form, because the parts course belongs to no organisation. The one-organisation link is covered by unit tests.
- At 375x812 the DjDT tab overlaps a "Mark read" button. This is dev tooling only.
- `page-2026-12-13T12-09-34-843Z.png` is in the screenshots folder but no record references it.

status: ok · reason: report rendered, 0 bugs documented
