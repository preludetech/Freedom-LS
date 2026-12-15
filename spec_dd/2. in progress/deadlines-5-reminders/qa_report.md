# Frontend QA report: deadlines-5-reminders

Run date: 15 Dec 2026. Branch: `deadlines-5-reminders`. Dev server: port 8372. Plan: `3. frontend_qa.md`.

This is the second QA run. It re-checks the work after the pull-request review fixes: the educator missed-deadlines link rule and the batched educator recount.

## Methodology

Screenshots were collected into `screenshots/` beside this report. Every image linked below exists there. The smoke gate passed, so no steps were skipped for a gate failure.

## Diff scoping

Class: FULL. Changed files that triggered it: `freedom_ls/deadlines/*`, `freedom_ls/learner_progress/queries.py`, `freedom_ls/educator_interface/notification_urls.py`, `freedom_ls/base/notification_categories.py`, `freedom_ls/deployment/*`, `docs/*`, `claude_plugins/fls-dev/skills/*`, `test_organisation/import_contracts.toml` and the spec files. Non-`.py` files (.md, .png, .toml) changed, so Rule 4 makes it FULL.

Nothing was skipped. Mobile and tablet were covered by T2.8 and T7, as the plan asks.

## Smoke gate

Pass. Pages loaded: `/` and `/admin/freedom_ls_deadlines/coursedeadlineconfig/add/`.

## Design check

No design states tested. The plan has none.

## Test results

All tests passed except T1.5-copy (see B1).

| Test | Viewport | Result | Notes |
|---|---|---|---|
| T1.1-2 | desktop | pass | Add form has an empty "Reminder days before" field. Help text names "7, 1", Empty and "none". |
| T1.3 | desktop | pass | Blank field saves and reopens blank. List column shows "-", not "[]". |
| T1.4 | desktop | pass | "3", "none" and "7, 1" each save and reopen unchanged. |
| T1.5 | desktop | pass | "0", "1, 1", "abc" and "1, 2, 3, 4, 5" re-render the form (200) with "Please correct the errors below" and a field error. The stored value is unchanged. |
| T1.5-copy | desktop | fail | See B1. |
| T1.6 | desktop | pass | Field present and empty on the site, organisation, cohort, cohort course registration and learner course registration add forms. |
| T1.7-8 | desktop | pass | Effective policy reads "7, 1 (course)", then "None (course)", then "7, 1 (settings)" after the course row is deleted. |
| T2.1 | desktop | pass | `fls_run_housekeeping` queued 1 reminder batch. |
| T2.2-3 | desktop | pass | Solo learner has 7 "Missed deadline" entries, one per date. All use the clock icon. None says "due" or "overdue". |
| T2.4 | desktop | pass | The Knowledge Check entry opens the parts course on its first item. |
| T2.5 | desktop | pass | Fresh learner got a "Deadline today" entry for What to Expect. |
| T2.6 | desktop | pass | An override on Going Deeper (fixed 22 Dec) gave "is 22 Dec 2026, in 7 days." |
| T2.7 | desktop | pass | Override moved to 16 Dec gave "is tomorrow, 16 Dec 2026." The 7-day entry stays. |
| T2.8 | mobile | pass | Panel fills the screen. Entries clamp to two lines. No horizontal overflow (scrollWidth 375). |
| T3.1-2 | desktop | pass | Two more housekeeping runs changed nothing. |
| T3.3-4 | desktop | pass | Paused learner got no deadline entries while paused. Learner with no policy got none. |
| T3.5 | desktop | pass | Deactivated registration produced no Summary entry. |
| T3.5-reactivated | desktop | pass | After reactivation, the next run raised the missed reminder for 14 Dec. |
| T4.1-2 | desktop | pass | Extension to 17 Dec raised "Your educator extended ..." and then "Deadline approaching ... in 2 days." |
| T4.3 | desktop | pass | Another run raised nothing new. |
| T5.1 | desktop | pass | Under the default policy, neither educator got a missed-deadlines entry. |
| T5.2 | desktop | pass | Cohort course registration config with Notify educators On saved. |
| T5.3-4 | desktop | pass | Cohort educator got one "Missed deadlines" entry. Clicking it opened the cohort page. |
| T5.5 | desktop | pass | Organisation educator got no cohort entry. |
| T5.6-link | desktop | pass | With the course in exactly the learner's organisation, the organisation educator's entry links to the course page. |
| T5.6-nolink | desktop | pass | Review-fix case. With the course in an organisation that is not the learner's, the entry shows with no link. Clicking its text does nothing and raises no error. The earlier linked entry still links. The no-organisation form was covered in the previous run. |
| T5.7 | desktop | pass | Config set back to Inherit and the extra row deleted. |
| T6.1-3 | desktop | pass | "Announced 1 planned course resume(s)." Learner got "has resumed. Your deadlines moved by 1 day." Also a Key Ideas "Deadline approaching" entry, which spec rule 6 allows. |
| T6.3-again | desktop | pass | Two more runs gave no second "Course resumed" entry. |
| T7-cohort | desktop, mobile, tablet | pass | Educator cohort page: 200, no traceback, no console error, no overflow. Tablet cards and tabs fit. |
| T7-learner | desktop, mobile, tablet | pass | Dashboard, `/notifications/` and the parts course: 200, no overflow, no console error. Outline shows its deadline markers. |

## Per-bug sections

### B1: Reminder days before field errors read awkwardly and suggest no fix

Manifestations:

- T1.5-copy, desktop

![](screenshots/page-2026-12-15T08-52-01-857Z.png)

Expected: each validation error on "Reminder days before" names the problem and suggests the fix in plain language. This follows the brand voice rule for error messages (`.claude/skills/brand-guidelines/voice.md`, "Error messages").

Actual: three of the four errors read oddly and none says what to enter:

- "The days before holds no number twice."
- "The days before holds only whole numbers of at least 1."
- "The days before holds at most 4 numbers."

The "abc" message ('Enter whole numbers separated by commas, such as "7, 1", or "none".') is fine. The messages are built in `freedom_ls/deadlines/models.py`, around lines 264-279.

## Layout probe

| Test | Viewport | URL | Screenshot | Result |
|---|---|---|---|---|
| T1.2 | desktop | `/admin/freedom_ls_deadlines/coursedeadlineconfig/add/` | ![](screenshots/page-2026-12-15T08-51-06-176Z.png) | clean |
| T1.5 | desktop | `/admin/freedom_ls_deadlines/coursedeadlineconfig/<pk>/change/` | ![](screenshots/page-2026-12-15T08-52-01-857Z.png) | clean |
| T1.7 | desktop | `/admin/freedom_ls_learner_progress/courseprogress/<pk>/change/` | ![](screenshots/page-2026-12-15T08-53-21-929Z.png) | clean |
| T2.2 | desktop | `/` (notification panel open) | ![](screenshots/page-2026-12-15T08-54-41-516Z.png) | clean |
| T2.8 | mobile | `/` (notification panel open) | ![](screenshots/page-2026-12-15T08-56-20-679Z.png) | clean |
| T5.4 | desktop | `/notifications/` (cohort educator) | ![](screenshots/page-2026-12-15T08-59-10-330Z.png) | clean |
| T7-cohort | tablet | `/educator/organisations/qa-deadlines-org-2/cohorts/<pk>` | ![](screenshots/page-2026-12-15T09-00-06-725Z.png) | clean |
| T7-learner | desktop | `/courses/functionality-demo-course-parts/1/` | ![](screenshots/page-2026-12-15T09-00-44-589Z.png) | clean |
| T7-learner | mobile | `/notifications/` | ![](screenshots/page-2026-12-15T09-00-37-597Z.png) | clean |
| T5.6 | desktop | `/educator/organisations/qa-deadlines-org-2/courses/<pk>` | ![](screenshots/page-2026-12-15T09-01-37-163Z.png) | clean |
| T5.6-nolink | desktop | `/notifications/` (organisation educator) | ![](screenshots/page-2026-12-15T09-02-49-000Z.png) | clean |

## Data changes

| What changed | Made by | Files written |
|---|---|---|
| Seed: ran `qa_create_deadlines_seed` and `_extras`. Deleted 21 DeadlineReminder rows and 39 `qa_deadline_*` `deadline.*` notifications. Granted `qa_deadline_educator` (cohort_admin, QA Deadlines Cohort) and `qa_deadline_org_educator` (organisation_admin, qa-deadlines-org-2) via `qa_create_single_org_educator`. `content_save` refused (its retire guard objects to the extras course) and changed nothing. | `sdd:qa-data-helper` | none |
| Deleted stale "Your Brand" records from an earlier persona run that would have doubled reminders: CourseProgress 342596f2 (cascaded one DeadlineExtension), 62d667a9, 9e375b6c and registrations b6bd23f2, c5889930, 24f06044. Lerato and the Your Brand org left alone. | `sdd:qa-data-helper` | none |
| LearnerDeadlineOverride 144ff0c6 on the fresh learner (record 9485b885), Going Deeper, fixed 2026-12-22, no time (T2.6). | `sdd:qa-data-helper` | none |
| Override 144ff0c6 moved to 2026-12-16 (T2.7). | `sdd:qa-data-helper` | none |
| Deactivated solo's parts registration 13f0a298 via `learner_actions.deactivate_registration`. Overrides ea82d57f (solo, Summary, fixed 14 Dec) and af111141 (cohort, Summary, fixed 14 Dec). Paused learner's CoursePause 76104040 `planned_resume_on` 20 Dec to 14 Dec (T3.5, T5.3, T6). | `sdd:qa-data-helper` | none |
| Reactivated registration 13f0a298 (`register_for_course`). `extend_deadline` on solo Course Feedback +3 days (DeadlineExtension 965a567e, now due 17 Dec). Override b44093a4 (solo, Going Deeper, fixed 14 Dec). Parts course organisations set from empty to [QA Deadlines Org, qa-deadlines-org-2] (T3.5, T4, T5.6). | `sdd:qa-data-helper` | none |
| Parts course organisations set to [Your Brand, slug qa-deadlines-org], not the learner's organisation. Override b44093a4 moved 14 Dec to 13 Dec (T5.6 review-fix case). | `sdd:qa-data-helper` | none |
| Parts course organisations restored to empty, as before the run. | `sdd:qa-data-helper` | none |

## Bug status

| Bug | Title | Status |
|---|---|---|
| B1 | Reminder days before field errors read awkwardly and suggest no fix | **FIXED** (commit: 14022cea9). Re-checked in the browser: `0` reads "Use whole numbers of 1 or more, such as "7, 1".", `1, 1` reads "Enter each number only once, such as "7, 1".", five numbers reads "Enter at most 4 numbers.", and `7, 1` still saves. |
| — | Test run after the fixes | **FIXED** (commit: 14022cea9). Test run after the fixes: targeted tier, 8181 passed, 0 failed. |

## General notes

- The plan's admin paths `/admin/deadlines/...` are `/admin/freedom_ls_deadlines/...`.
- The admin has no learner registration page, no learner-override page and no extend action. Those steps used the data helper.
- The dev server was stopped by a background time limit midway and restarted on the same port. The branch badge was re-checked after the restart.
- The collect step also swept 30 Playwright snapshot (.yml) and console-log files. They were moved out of `screenshots/` into `.sdd-work/`.
- `page-2026-12-15T08-51-54-967Z.png` is an early T1.5 shot where the field sat under the sticky footer. `page-2026-12-15T08-52-01-857Z.png` supersedes it.
- The notification bell read "none new" in T2.2-3 only because `/notifications/` had been opened first, which marks entries seen. The fresh learner's bell read "8 new" before the list was opened.
- On mobile, the collapsed Django Debug Toolbar tab overlaps a "Mark read" button on `/notifications/`. This is dev tooling only.
- The screenshot capture check found that files land in `qa-screenshots` and no bytes are returned.

status: ok · reason: 1 bug, 1 fixed, 0 unresolved; report rendered, screenshots verified
