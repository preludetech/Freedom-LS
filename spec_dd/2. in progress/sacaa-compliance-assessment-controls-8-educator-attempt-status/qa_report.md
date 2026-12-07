# Frontend QA report: educator view of a learner's quiz attempts

Run on 2026-12-07 against the dev server on port 8530, branch `sacaa-compliance-assessment-controls-8-educator-attempt-status`. Result: all 7 tests passed at the viewports they were run at. No bugs were found.

## Methodology

Screenshots were collected into `spec_dd/2. in progress/sacaa-compliance-assessment-controls-8-educator-attempt-status/screenshots/`. Every image referenced below exists beside this report (17 files checked). Screenshot compression found nothing over the size limit. Tests ran in the order of the plan in `3. frontend_qa.md`; desktop (1920) first, then mobile (375) and tablet (768) for the layout-sensitive tests (1, 2, 3, 4, 5). Tests 6 and 7 were run at desktop only (see General notes).

## Diff scoping

Class: `FULL`. Nothing was skipped. Changed files that triggered it:

- `freedom_ls/educator_interface/panels/common/attempt_status.py`
- `freedom_ls/educator_interface/panels/learner/data_tables.py`
- `freedom_ls/educator_interface/panels/learner/learner_course.py`
- `freedom_ls/educator_interface/panels/learner/quiz_attempt.py`
- `freedom_ls/educator_interface/templates/educator_interface/data-table-cells/learner_courses.html`
- `freedom_ls/educator_interface/templates/educator_interface/partials/attempt_status_lines.html`
- `freedom_ls/educator_interface/templates/educator_interface/partials/learner_course_quiz_attempts.html`
- `freedom_ls/educator_interface/templates/educator_interface/partials/learner_course_quiz_card.html`
- `freedom_ls/learner_progress/attempts.py`
- `freedom_ls/reports/at_risk.py`, `gather.py`, `report_data.py`, `screen_cache.py`
- tests and spec_dd files

## Smoke gate

Outcome: pass. Pages loaded: `/` and `/educator/organisations/demodev/learners/<asha>`.

## Design check

No design states tested. The plan has no design states.

## Test results

| Test | Viewport | Result | Screenshot |
| --- | --- | --- | --- |
| 1 Quiz results table | desktop | pass | ![](screenshots/page-2026-12-07T08-28-00-166Z.png) |
| 1 Quiz results table | mobile | pass | ![](screenshots/page-2026-12-07T08-32-40-404Z.png) |
| 1 Quiz results table | tablet | pass | ![](screenshots/page-2026-12-07T08-33-29-780Z.png) |
| 2 Flags, Courses tab | desktop | pass | ![](screenshots/page-2026-12-07T08-27-48-640Z.png) |
| 2 Flags, Courses tab | mobile | pass | ![](screenshots/page-2026-12-07T08-33-08-906Z.png) |
| 3 Attempt review page | desktop | pass | ![](screenshots/page-2026-12-07T08-28-28-515Z.png) |
| 3 Attempt review page | mobile | pass | ![](screenshots/page-2026-12-07T08-33-03-610Z.png) |
| 4 Learner list | desktop | pass | ![](screenshots/page-2026-12-07T08-29-05-728Z.png) |
| 4 Learner list | mobile | pass | ![](screenshots/page-2026-12-07T08-32-49-143Z.png) |
| 4 Learner list | tablet | pass | ![](screenshots/page-2026-12-07T08-33-36-342Z.png) |
| 5 Cohort Learners tab | desktop | pass | ![](screenshots/page-2026-12-07T08-29-25-498Z.png) |
| 5 Cohort Learners tab | mobile | pass | ![](screenshots/page-2026-12-07T08-32-57-855Z.png) |
| 5 Cohort Learners tab | tablet | pass | ![](screenshots/page-2026-12-07T08-33-45-268Z.png) |
| 6 Cohort report and dashboard | desktop | pass | ![](screenshots/page-2026-12-07T08-29-42-568Z.png), ![](screenshots/page-2026-12-07T08-30-04-584Z.png) |
| 7 Unchanged behaviour | desktop | pass | none |

Notes per test:

- Test 1 (desktop): Spent quiz reads "3 of 3 used" and a No attempts left badge, with no "left" line. Waiting quiz reads "1 of 3 used", muted "2 left", and muted "Next attempt opens 7 Dec 2026, 18:25" (sitting at 08:25 plus 10 hours). Open quiz reads "2 of 3 used" and "1 left". Passed on last quiz reads "1 of 1 used". Wait-only quiz reads "1" and a Next attempt opens line. Unlimited quiz reads "2". Muted lines are rgb(74,85,104). The three child rows under Spent quiz have empty Attempts cells. Result, Best, Latest and Pass mark are unchanged. No horizontal scroll. On mobile the label "Attempts" precedes the status, the badge is one line (20px) inside the card, and scrollWidth is 375.
- Test 2: the Attempt status QA row shows In progress, Failed most recent quiz, and No attempts left with "No attempts left at Spent quiz." The Plain QA course row has no flag. The learner course page Progress panel shows the same badges and reason. On mobile the badges stack and the reason wraps inside the card.
- Test 3: Spent quiz attempt 1 shows "Attempts (current standing) 3 of 3 used, no attempts left" and no Next attempt opens row; the rows above are unchanged. Waiting shows "1 of 3 used, 2 left" and Next attempt opens 7 Dec 2026, 18:25, the same time as the Quiz results cell. Open shows "2 of 3 used, 1 left". Passed on last shows "1 of 1 used". Wait-only shows "1" and a Next attempt opens row. Unlimited has no standing rows. The quick view is unchanged. The waiting-quiz page at 375 fits. A second desktop layout screenshot for the waiting attempt: ![](screenshots/page-2026-12-07T08-28-45-989Z.png).
- Test 4: Asha's Courses cell shows a badge line "Failed most recent quiz" and "No attempts left" under Attempt status QA, with no reason sentence, above the progress bar. Plain QA course has no such badge. Ben has no badge. Cara had only Failed most recent quiz at desktop. On mobile Asha's badges wrap onto two lines inside the card. On tablet Cara has no badge (see General notes). Sort by Last active returned 200 with the badges. Quick view of Asha opens as before. No horizontal scroll.
- Test 5: Asha shows No attempts left under Attempt status QA, Plain QA course is listed without the badge, and Ben and Cara have none. Remove and Move controls show at all three viewports (at 375 they sit at left 33 to 102px inside the card).
- Test 6: the cohort report rendered with no error after the cache schema bump (figures as of 08:29). Needs attention lists Asha with No attempts left and "No attempts left at Spent quiz."; Cara appears only for Failed most recent quiz; Ben is not listed. On the dashboard, Asha is on page 5 of 5 of the Needs attention card with the same badge and reason, verified via the card's HTMX page fetch. No console errors.
- Test 7: 7a as learner Asha, Spent quiz reads "No attempts left / You have used all 3 attempts.", Waiting quiz reads "Attempts: 1 of 3 used, 2 left. You can try again at ...", Open quiz reads "Attempts: 2 of 3 used, 1 left." As Cara, Spent quiz ("0 of 3 used, 3 left") was started and submitted normally. 7b: plain counts on the Wait-only and Unlimited rows, and the Plain QA course carries no flag.

## Bugs

No bugs were found, so there are no per-bug sections.

## Layout probe

| Test id | Viewport | URL | Screenshot | Result |
| --- | --- | --- | --- | --- |
| 2 | desktop | `/educator/organisations/demodev/learners/<asha>/__tabs/courses` | ![](screenshots/page-2026-12-07T08-27-48-640Z.png) | clean |
| 1 | desktop | `/educator/organisations/demodev/learner-courses/<asha-record>` | ![](screenshots/page-2026-12-07T08-28-00-166Z.png) | clean |
| 3 | desktop | `/educator/organisations/demodev/quiz-attempts/<spent-attempt-1>` | ![](screenshots/page-2026-12-07T08-28-28-515Z.png) | clean |
| 3 | desktop | `/educator/organisations/demodev/quiz-attempts/<waiting-attempt-1>` | ![](screenshots/page-2026-12-07T08-28-45-989Z.png) | clean |
| 4 | desktop | `/educator/organisations/demodev/learners` | ![](screenshots/page-2026-12-07T08-29-05-728Z.png) | clean |
| 5 | desktop | `/educator/organisations/demodev/cohorts/<cohort>/__tabs/learners` | ![](screenshots/page-2026-12-07T08-29-25-498Z.png) | clean |
| 6 | desktop | `/educator/organisations/demodev/cohorts/<cohort>/__tabs/report` | ![](screenshots/page-2026-12-07T08-29-42-568Z.png) | clean |
| 6 | desktop | `/educator/organisations/demodev/dashboard` | ![](screenshots/page-2026-12-07T08-30-04-584Z.png) | clean |
| 1 | mobile | `/educator/organisations/demodev/learner-courses/<asha-record>` | ![](screenshots/page-2026-12-07T08-32-40-404Z.png) | clean |
| 4 | mobile | `/educator/organisations/demodev/learners` | ![](screenshots/page-2026-12-07T08-32-49-143Z.png) | clean |
| 5 | mobile | `/educator/organisations/demodev/cohorts/<cohort>/__tabs/learners` | ![](screenshots/page-2026-12-07T08-32-57-855Z.png) | clean |
| 3 | mobile | `/educator/organisations/demodev/quiz-attempts/<waiting-attempt-1>` | ![](screenshots/page-2026-12-07T08-33-03-610Z.png) | clean |
| 2 | mobile | `/educator/organisations/demodev/learners/<asha>/__tabs/courses` | ![](screenshots/page-2026-12-07T08-33-08-906Z.png) | clean |
| 1 | tablet | `/educator/organisations/demodev/learner-courses/<asha-record>` | ![](screenshots/page-2026-12-07T08-33-29-780Z.png) | clean |
| 4 | tablet | `/educator/organisations/demodev/learners` | ![](screenshots/page-2026-12-07T08-33-36-342Z.png) | clean |
| 5 | tablet | `/educator/organisations/demodev/cohorts/<cohort>/__tabs/learners` | ![](screenshots/page-2026-12-07T08-33-45-268Z.png) | clean |

## Data changes

| What changed | Call or command | Files written |
| --- | --- | --- |
| Created courses Attempt status QA (6 quizzes) and Plain QA course; cohort Attempt status QA cohort; learners Asha Spent, Ben Clear and Cara Waiting (`qa_attempt_*@email.com`, password `testpass123`); 12 completed sittings | `uv run python manage.py qa_seed_attempt_status` (new idempotent `qa_helpers` command) | `freedom_ls/qa_helpers/management/commands/qa_seed_attempt_status.py`, `freedom_ls/qa_helpers/tests/management/commands/test_qa_seed_attempt_status.py` |

## Bug status

No bug records, so there are no rows.

## General notes

- Test 7c (an educator without access to the cohort opening a guessed attempt review URL) was skipped: the dev data has no such educator, since the admin is a superuser. The refusal path was not exercised.
- Test 7 has no screenshot; it was checked by reading page text.
- Tests 6 and 7 were not repeated at 375 and 768. Test 3 was checked at mobile on the Waiting quiz page only, and at no tablet viewport. Test 2 was not run at tablet.
- Cara's "Failed most recent quiz" flag was present at desktop but gone at tablet, because Test 7a had her pass Spent quiz in between. This is a consequence of run order, not a defect.
- Learner pages show times in the browser's zone (20:25 at UTC+2) while educator pages show the site zone (18:25). The learner templates are not changed by this branch, so this is existing behaviour, but it may confuse someone comparing the two.
- The QA seed command and its test are new, untracked files in the worktree.

status: ok · reason: report rendered, 0 bugs documented
