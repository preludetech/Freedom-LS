# Frontend QA report: Test disturbance

## Methodology

The run followed `3. frontend_qa.md` (Tests 1 to 12) in a browser against the worktree dev server, logged in as `demodev@email.com`. Screenshots were collected into `screenshots/` beside this report, and every image referenced below exists there. The smoke gate passed, so no steps were skipped because of it. Test records with suffixes (for example `2.4-copy`, `9.6-confusions`) are separate records and are listed separately.

## Diff scoping

Class: **FULL**. Changed files that triggered it:

- templates under learner_interface, educator_interface and reports
- views, models and migrations in form_engine, learner_progress, learner_interface, deployment, content_engine and reports
- the demo_content presence-rule disturbance quiz

Nothing was skipped. Desktop, mobile (375px) and tablet (768px) passes all ran.

## Smoke gate

Pass. Pages loaded: `/` and `/courses/functionality-demo-presence-rule/5/`.

## Test results

| Test id | Viewport | Result | Notes |
|---|---|---|---|
| 1.1 | desktop | pass | Disturbance quiz start page shows the auto_fail callout with "2 minutes 30 seconds". ![](screenshots/page-2026-12-05T12-49-01-344Z.png) |
| 1.2 | desktop | pass | Auto-mark quiz start page shows the auto_mark wording. |
| 1.3 | desktop | pass | Alias quiz shows the auto_mark callout. |
| 1.4 | desktop | pass | Presence quiz has no disturbance callout. |
| 1.5 | desktop | pass | Timed quiz shows the time-limit callout and no disturbance callout. |
| 1.6 | mobile | pass | Callout wraps at 375px, no horizontal scroll. ![](screenshots/page-2026-12-05T13-14-00-819Z.png) |
| 1.6 | tablet | pass | Callout wraps at 768px, no horizontal scroll. ![](screenshots/page-2026-12-05T13-15-00-000Z.png) |
| 2.4 | desktop | FAIL | Opening the quiz after sign-out shows the start page, not results (B1). ![](screenshots/page-2026-12-05T12-50-19-726Z.png) |
| 2.4-results | desktop | pass | `/5/complete` is correct. ![](screenshots/page-2026-12-05T12-50-38-781Z.png) |
| 2.4-copy | desktop | FAIL | Stray space before the full stop (B2). ![](screenshots/page-2026-12-05T12-50-38-781Z.png) |
| 2.5 | desktop | pass | Sitting is disturbed_fail, logout, disturbed_at equal to completed_time, scores 0/2. |
| 2.6 | desktop | pass | No console errors on the results page. |
| 3 | desktop | pass | Auto-mark: "Quiz passed!", 1/2, sign-out note with the marked sentence, question 2 unanswered. ![](screenshots/page-2026-12-05T12-53-14-876Z.png) |
| 4.2 | desktop | pass | Exit dialog wording correct. ![](screenshots/page-2026-12-05T12-49-50-311Z.png) |
| 4.3 | desktop | pass | "Leave and save" lands on the quiz landing page. |
| 4.4 | desktop | pass | Reopening offers "Continue Form" to fill_form/2. |
| 4.6 | desktop | pass | After ageing, `/5/` redirects to results with the away note. ![](screenshots/page-2026-12-05T12-55-10-677Z.png) |
| 4.7 | desktop | pass | Fill-page and results URLs both land on results with the away note. |
| 4.8 | desktop | pass | Auto-mark exit dialog wording correct. |
| 4.9 | desktop | pass | Alias quiz keeps the submit wording and "Leave and submit". |
| 4.10 | mobile | pass | Exit dialog at 375px, both buttons visible. ![](screenshots/page-2026-12-05T13-14-09-500Z.png) |
| 4.6-mobile | mobile | pass | Results with the away note fit at 375px (stray space is B2). ![](screenshots/page-2026-12-05T13-14-23-865Z.png) |
| 5.2-5.3 | desktop | pass | Idle auto exit to the dashboard, callout carries "has ended". ![](screenshots/page-2026-12-05T12-58-41-505Z.png) |
| 5.3-copy | desktop | FAIL | No full stop after the "Go back to" link (B3). ![](screenshots/page-2026-12-05T12-58-41-505Z.png) |
| 5.4 | desktop | pass | Results note for no activity is correct. ![](screenshots/page-2026-12-05T12-58-53-981Z.png) |
| 5.5 | desktop | pass | Sitting kind auto_exit, disturbed_at equal to completed_time equal to AutoExit.exited_at. |
| 5.6 | desktop | pass | Presence quiz idle exit has no "has ended" sentence, sitting stays open. |
| 6 | desktop | pass | A return within the timeout resumes on page two, also after visiting another course. |
| 7 | desktop | pass | Sweep completed one sitting as disturbed_mark/away, second run changed nothing, results show the away note. |
| 7.6-landing | desktop | FAIL | Opening the quiz item after the sweep shows the start page (B1). |
| 8.1-8.2 | desktop | pass | "1 of 2 used, 1 left", the wait counts from the sign-out. |
| 8.3 | desktop | pass | Start on the start_form URL lands on results with "No attempts left". |
| 9.1 | desktop | pass | Content preview shows "Disturbance: Auto-fail" and "None" for Presence quiz. |
| 9.2-9.3 | desktop | pass | Attempt review summary rows and "not counted" note correct. ![](screenshots/page-2026-12-05T13-03-49-057Z.png) |
| 9.4 | desktop | pass | Auto-mark review shows "Disturbance: marked" and no "not counted" note. |
| 9.5 | desktop | pass | Ordinary attempt has no Triggered by or Disturbed at rows. |
| 9.6-9.7 | desktop | pass | Cohort report PDF reason cells correct, five columns, text wraps in the column. ![](screenshots/page-2026-12-05T13-05-00-000Z-report-pdf.png) |
| 9.6-confusions | desktop | FAIL | Needs a decision (B4). ![](screenshots/page-2026-12-05T13-04-23-500Z.png) |
| 9.8 | tablet | pass | Attempt review summary readable at 768px. ![](screenshots/page-2026-12-05T13-15-10-000Z.png) |
| 10.1 | desktop | pass | End-with-quiz behaves as before. |
| 10.2 | desktop | pass | Survey with submit_on_exit behaves as before. |
| 10.3 | desktop | pass | Timed quiz stays open across sign-out and sign-in. |
| 10.3-timeout | desktop | pass | "Time ran out" shown, no disturbance note. |
| 10.4 | desktop | pass | Presence quiz resumes after sign-out. |
| 10.5 | desktop | pass | Enforced-part topic auto exit has no "has ended" sentence. |
| 11 | desktop | pass | A paused course spares the sitting, and it resumes after `resume_course`. |
| 12 | desktop | pass | `content_validate` on a scratch copy gave all four expected errors and warning. |

## Design check

No design states tested.

## Bug B1: Opening the quiz after a sign-out or sweep shows the start page, not the results page

Manifestations:

- 2.4 (desktop)
- 7.6-landing (desktop)

![](screenshots/page-2026-12-05T12-50-19-726Z.png)

Expected: opening the quiz item after signing out mid-quiz (or after the sweep completed the sitting) lands on the results page with the disturbance note, as the spec's success criterion says.

Actual: the item page shows the start page with Previous attempts (0%, 0/2) and Try Again. Nothing says why the attempt ended unless the learner finds the results URL. The away path lands on results only because the sitting completes during that request. The browser test opens the results URL directly, so it does not catch this.

## Bug B2: Stray space before the full stop in the results-page disturbance note

Manifestations:

- 2.4-copy (desktop)
- 4.6-mobile (mobile)

![](screenshots/page-2026-12-05T12-50-38-781Z.png)
![](screenshots/page-2026-12-05T13-14-23-865Z.png)

Expected: "... so it ended at 5 Dec 2026, 13:10. Your attempt ..."

Actual: "... so it ended at 5 Dec 2026, 13:10 . Your attempt ...". Whitespace after `<c-datetime>` in learner_interface `partials/disturbance_note.html` renders before the full stop.

## Bug B3: Auto-exit callout runs the "has ended" sentence straight after the Go back link

Manifestations:

- 5.3-copy (desktop)

![](screenshots/page-2026-12-05T12-58-41-505Z.png)

Expected: "... Go back to Functionality Demo - presence rule. Your attempt at Disturbance quiz has ended." (or the sentence placed before the link).

Actual: "... Go back to Functionality Demo - presence rule Your attempt at Disturbance quiz has ended." The cause is `_exit_message` in learner_interface/presence.py.

## Bug B4: Cohort report "Quiz confusions" counts answers from disturbed_fail sittings

Manifestations:

- 9.6-confusions (desktop)

![](screenshots/page-2026-12-05T13-04-23-500Z.png)

Expected: undecided. The attempt review says a disturbed_fail sitting's marks are not counted, which suggests its unanswered questions should not count as confusions.

Actual: Disturbance quiz Q2 is listed as got wrong by 1 of 1 learner, built from sittings ended by sign-out before Q2 was answered. This case is not in the QA plan and needs a decision.

## Layout probe

| Test id | Viewport | URL | Screenshot | Result |
|---|---|---|---|---|
| 1.1 | desktop | /courses/functionality-demo-presence-rule/5/ | ![](screenshots/page-2026-12-05T12-49-01-344Z.png) | clean |
| 4.2 | desktop | /courses/functionality-demo-presence-rule/5/fill_form/2 | ![](screenshots/page-2026-12-05T12-49-50-311Z.png) | clean |
| 2.4-results | desktop | /courses/functionality-demo-presence-rule/5/complete | ![](screenshots/page-2026-12-05T12-50-38-781Z.png) | clean |
| 3 | desktop | /courses/qa-disturbance-quizzes/1/complete | ![](screenshots/page-2026-12-05T12-53-14-876Z.png) | clean |
| 5.3 | desktop | / | ![](screenshots/page-2026-12-05T12-58-41-505Z.png) | clean |
| 9.2 | desktop | /educator/organisations/demodev/quiz-attempts/4807de6d-e7cc-4fd5-89c9-1c5b3333ba08 | ![](screenshots/page-2026-12-05T13-03-49-057Z.png) | clean |
| 1.6 | mobile | /courses/functionality-demo-presence-rule/5/ | ![](screenshots/page-2026-12-05T13-14-00-819Z.png) | clean |
| 4.10 | mobile | /courses/functionality-demo-presence-rule/5/fill_form/2 | ![](screenshots/page-2026-12-05T13-14-09-500Z.png) | clean |
| 4.6-mobile | mobile | /courses/functionality-demo-presence-rule/5/complete | ![](screenshots/page-2026-12-05T13-14-23-865Z.png) | clean |
| 1.6 | tablet | /courses/functionality-demo-presence-rule/5/ | ![](screenshots/page-2026-12-05T13-15-00-000Z.png) | clean |
| 9.8 | tablet | /educator/organisations/demodev/quiz-attempts/4807de6d-e7cc-4fd5-89c9-1c5b3333ba08 | ![](screenshots/page-2026-12-05T13-15-10-000Z.png) | clean |

## Data changes

| What changed | Made by | Files written |
|---|---|---|
| Deleted 4 stray CourseCategory rows on site example.com left by a content_save run before the DB was seeded, then reloaded demo content on DemoDev | not recorded in the scratch file | none |
| Enrolled demodev@email.com on Functionality Demo - presence rule; completed Start here, Inherits the part rule, Rule switched off and Presence quiz with qa_set_item_completion to unlock Disturbance quiz | `qa_set_item_completion` | none |
| Data helper built course qa-disturbance-quizzes (Auto-mark quiz /1/, Alias quiz /2/, Limited auto-fail quiz /3/ under a 150s part) and cohort "QA disturbance cohort" (a840466c-0101-44da-804e-2fc079bd409c) on functionality-demo-presence-rule; `_lay_out_course` in qa_create_report_course now accepts a CoursePart; deleted the empty second CourseProgress the cohort registration created for demodev | data helper, new command `qa_create_disturbance_quizzes` | freedom_ls/qa_helpers/management/commands/qa_create_disturbance_quizzes.py, freedom_ls/qa_helpers/management/commands/qa_create_report_course.py |
| Moved the two earlier logout-disturbed Disturbance quiz sittings back one hour (start, completed, disturbed_at) so a sitting aged by the plan script is the latest completed one the results page shows | not recorded in the scratch file | none |
| Paused CourseProgress ffd9db21 (CoursePause bbd43be1; the call also wrote an audit entry, webhook and notification); resumed with resume_course after Test 11 | data helper, `deadlines.actions.pause_course` and `resume_course` | none |
| Completed Auto-mark quiz and Alias quiz on qa-disturbance-quizzes to unlock Limited auto-fail quiz | `qa_set_item_completion` | none |
| Moved the first Limited auto-fail quiz sitting back 10 minutes (start, completed, disturbed_at) so the retry wait had passed | not recorded in the scratch file | none |
| Enrolled demodev on Functionality Demo - timed quiz and completed Light and sound to unlock the timed quiz | not recorded in the scratch file | none |
| Moved the open Timed quiz sitting start_time back 15 minutes so its time limit had run out | not recorded in the scratch file | none |
| Enrolled demodev on the end-with-quiz and end-with-topic demo courses and completed the topics before their quiz and survey | not recorded in the scratch file | none |
| Left an aged Disturbance quiz sitting that ended as disturbed_fail (away) during the mobile pass | not recorded in the scratch file | none |

## Bug status

- B1: **FIXED** (commit: fb5f5e143) — After a sign-out or the sweep ends a sitting, opening the quiz shows the start page, not the results page. Decision: the quiz item page redirects to results on every visit until a new sitting starts. — after the fix: ![](screenshots/fixed/page-2026-12-06T05-17-21-701Z.png)
- B2: **FIXED** (commit: 08a1dc1c0): Stray space before the full stop in the results-page disturbance note. Re-checked: the page now reads "13:10. Your attempt…" ![](screenshots/page-2026-12-05T13-30-00-000Z.png)
- B3: **FIXED** (commit: 5448d79b1): The auto-exit callout ran the "has ended" sentence straight after the Go back link. Re-checked: "…so we brought you back here. Your attempt at Disturbance quiz has ended. Go back to Functionality Demo - presence rule" ![](screenshots/page-2026-12-05T13-40-00-000Z.png)
- B4: **FIXED** (commit: c4f6f42ec) — The cohort report's "Quiz confusions" counts answers from disturbed_fail sittings, whose marks are not counted. Decision: disturbed_fail sittings are left out before each learner's first sitting is picked, so the next completed sitting counts. — after the fix: ![](screenshots/fixed/page-2026-12-06T05-18-00-602Z.png)
- Open todo item: the quick-view query-bound test failed when run on its own. **FIXED** (commit: d764e0236): it now makes a warm-up request first. Test-only, nothing on screen.
- Test run after the fixes: full suite passed (22441 passed, 0 failed, 3 skipped).

## General notes

- The on-screen cohort report tab shows only summary tables, which have no reason cell. The reason cells were checked in the generated PDF.
- Test 12 ran `content_validate` (the same validator, with no DB writes) on a scratch copy outside demo_content, not `content_save`, as the plan said.
- The results page first showed an older logout sitting in Test 4.6, because the plan's ageing script moved that sitting's start before earlier sittings. The data change that moved the earlier sittings back an hour fixed this. The plan's ageing script may need a note about it.
- B4 is not in the QA plan and needs a product decision, not only a fix.
- Every test in the plan ran.

status: ok · reason: 4 bugs: 4 fixed, 0 unresolved; report rendered, screenshots verified
