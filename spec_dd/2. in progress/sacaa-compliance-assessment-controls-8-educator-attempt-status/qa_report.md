# Frontend QA report: educator view of a learner's quiz attempts

Result: every test passed at desktop (1920), tablet (768) and mobile (375) where the plan calls for it. No bugs.

## Methodology

- Pre-step: the branch was rebased onto main (20 commits replayed, no conflicts). The lost-change check passed, 3346 targeted tests passed, pre-commit was clean and the branch was force-pushed. The upstream-change review returned unchanged.
- The dev server ran on port 8688. The test plan is `3. frontend_qa.md`. The data was built by re-running `qa_seed_attempt_status`.
- Screenshots were collected into `screenshots/` beside this report. Every image linked below exists there. Compression ran and found nothing over the size limit.
- A per-run capture check passed: the default-named file landed in the screenshots folder and no image bytes were returned. The first capture had the Django debug toolbar open, so it was retaken after collapsing the toolbar.

## Diff scoping

Class: FULL. Changed files that triggered it:

- `freedom_ls/educator_interface/templates/educator_interface/data-table-cells/learner_courses.html`
- `freedom_ls/educator_interface/templates/educator_interface/partials/attempt_status_lines.html`
- `freedom_ls/educator_interface/templates/educator_interface/partials/learner_course_quiz_attempts.html`
- `freedom_ls/educator_interface/templates/educator_interface/partials/learner_course_quiz_card.html`
- `freedom_ls/educator_interface/panels/...`
- `freedom_ls/reports/...`
- `freedom_ls/learner_progress/attempts.py`

Nothing was skipped. All tests ran, and the layout tests ran at desktop, tablet and mobile.

## Smoke gate

Pass. Pages loaded: `/` and `/educator/organisations/demodev/learners/<asha>/__tabs/courses`. The run did not abort.

## Design check

No design states tested. No test plan has design screenshots, so the design check is not applicable.

## Test results

| Test | Viewport | Result | Screenshot | Notes |
| --- | --- | --- | --- | --- |
| capture-check | desktop | pass | ![](screenshots/page-2026-12-07T14-23-41-869Z.png) | Retaken after the debug toolbar was collapsed. |
| 1 Quiz results table | desktop | pass | ![](screenshots/page-2026-12-07T14-24-06-944Z.png) | Spent: "3 of 3 used" and a red nowrap "No attempts left" chip. Waiting: "1 of 3 used", muted "2 left", muted "Next attempt opens 8 Dec 2026, 00:21" (sitting 14:21 plus 10h). Open: "2 of 3 used", muted "1 left". Passed on last: "1 of 1 used". Wait-only: "1" plus Next attempt opens. Unlimited: "2". No dashes. Spent's Attempt 1-3 child rows have empty Attempts cells. Result still Failed. Best, Latest and Pass mark unchanged. No horizontal scroll (scrollWidth 1920). |
| 1 Quiz results table | mobile | pass | ![](screenshots/page-2026-12-07T14-28-49-834Z.png) | Six cards. "Attempts" label then status, same values as desktop. Spent's badge is on one line inside its card. Expanded child cards have no Attempts line and no dash. No horizontal scroll (375). |
| 1 Quiz results table | tablet | pass | ![](screenshots/page-2026-12-07T14-30-04-716Z.png) | Six cards at 768. Badge on one line inside its card. scrollWidth 768. |
| 2 Flags, figures panel and Courses tab | desktop | pass | ![](screenshots/page-2026-12-07T14-23-49-839Z.png) | Both places show the "No attempts left" badge then "No attempts left at Spent quiz.", with "Failed most recent quiz" alongside. Plain QA course row has no badge. Cara's and Ben's Courses tabs have no badge. |
| 2 Flags, figures panel and Courses tab | mobile | pass | ![](screenshots/page-2026-12-07T14-29-28-816Z.png) | Badge then reason, wrapping inside the card. Plain QA course has none. |
| 3 Attempt review page | desktop | pass | ![](screenshots/page-2026-12-07T14-24-43-461Z.png) | Spent attempt 1: "Attempts (current standing) 3 of 3 used, no attempts left", no Next attempt opens row. Waiting: "1 of 3 used, 2 left" and Next attempt opens 8 Dec 2026, 00:21, the same as the Quiz results table to the minute. Open: "2 of 3 used, 1 left", no next row. Passed on last: "1 of 1 used", no next row. Wait-only: "1" and Next attempt opens. Unlimited: neither row. Rows above unchanged. The paper panel loads. The quick view of Spent attempt 1 shows no standing line: ![](screenshots/page-2026-12-07T14-24-31-320Z.png) |
| 3 Attempt review page | mobile | pass | ![](screenshots/page-2026-12-07T14-29-21-844Z.png) | Waiting attempt: "1 of 3 used, 2 left" and Next attempt opens 8 Dec 2026, 00:21. The two-column definition list fits. |
| 4 Educator learner list | desktop | pass | ![](screenshots/page-2026-12-07T14-25-26-311Z.png) | Asha, under Attempt status QA: "Failed most recent quiz" and "No attempts left", stacked one per line (decided design, flex-col in `learner_courses.html`, ticked code-review todo). No reason sentence. Plain QA course: "No recorded activity" only. Ben: none. Cara: only "Failed most recent quiz". Progress bars sit under the badges. Learners with no courses still show "—". The course filter returns Asha, Ben and Cara for Attempt status QA, and Asha for Plain QA course. The Last active sort reorders. No horizontal scroll. The quick view of Asha opens with status, cohorts and course registrations. |
| 4 Educator learner list | mobile | pass | ![](screenshots/page-2026-12-07T14-29-03-096Z.png) | Badges are inside the card, one per line, with progress bars under them. No chip crosses the card edge. scrollWidth 375. |
| 4 Educator learner list | tablet | pass | ![](screenshots/page-2026-12-07T14-30-11-549Z.png) | Badges inside the card, progress bars under them, no overflow. |
| 5 Cohort Learners tab | desktop | pass | ![](screenshots/page-2026-12-07T14-26-54-232Z.png) | Asha shows "No attempts left" under Attempt status QA. Plain QA course is listed with no badge. Ben and Cara have none. Remove and Move show on every row. |
| 5 Cohort Learners tab | mobile | pass | ![](screenshots/page-2026-12-07T14-29-14-041Z.png) | Badge under Attempt status QA. Remove and Move are visible inside each card (x 33-102). |
| 5 Cohort Learners tab | tablet | pass | ![](screenshots/page-2026-12-07T14-30-19-358Z.png) | Badge under Attempt status QA. Remove and Move are in view on each card. |
| 6 Cohort report and dashboard | desktop | pass | ![](screenshots/page-2026-12-07T14-27-18-482Z.png) | Learners needing attention lists Asha with "No attempts left" and "No attempts left at Spent quiz.". Cara is listed only for "Failed most recent quiz". Ben is not listed. Refresh re-renders with no error and no console errors. The dashboard Needs attention card (page 5 of 5) lists Asha with the same badge and reason: ![](screenshots/page-2026-12-07T14-27-56-094Z.png) |
| 6 Cohort report and dashboard | mobile | pass | ![](screenshots/page-2026-12-07T14-29-42-654Z.png) | Asha's badges wrap inside the row, with the reason below. The summary table scrolls inside its own region. Page scrollWidth is 375. |
| 7.1 Learner flow unchanged | desktop | pass | ![](screenshots/page-2026-12-07T14-32-02-511Z.png) | As learner demodev_s20 on "Functionality Demo - show end with Quiz": the Mid course Quiz (max_attempts 3) showed "Attempts: 0 of 3 used, 3 left." before starting. After answering both pages and submitting, the result page showed "Attempts: 1 of 3 used, 2 left." and "You can try again at 7 Dec 2026, 16:32 (in 59 s)." in the learner's zone. No console errors. |
| 7.2 No attempt limit | desktop | pass | none | Carla Botha on QA Attempt Review Course (no attempt limit): the Attempts column shows plain "1". No "No attempts left" anywhere on her learner course page or Courses tab. |
| 7.3 Out-of-scope educator | desktop | pass | none | Educator Esi Mensah (qa_review_educator@email.com) cannot see the Attempt status QA cohort. Asha's Spent and Waiting attempt review URLs return 404 with no standing shown. Her Cohorts list does not include the cohort. |

## Layout probe

| Test | Viewport | URL | Screenshot | Result |
| --- | --- | --- | --- | --- |
| 2 | desktop | `/educator/organisations/demodev/learners/<asha>/__tabs/courses` | ![](screenshots/page-2026-12-07T14-23-49-839Z.png) | clean |
| 1 | desktop | `/educator/organisations/demodev/learner-courses/<asha-course>` | ![](screenshots/page-2026-12-07T14-24-06-944Z.png) | clean |
| 3 | desktop | `/educator/organisations/demodev/quiz-attempts/<spent-1>` | ![](screenshots/page-2026-12-07T14-24-43-461Z.png) | clean |
| 4 | desktop | `/educator/organisations/demodev/learners` | ![](screenshots/page-2026-12-07T14-25-26-311Z.png) | clean |
| 5 | desktop | `/educator/organisations/demodev/cohorts/<cohort>/__tabs/learners` | ![](screenshots/page-2026-12-07T14-26-54-232Z.png) | clean |
| 6 | desktop | `/educator/organisations/demodev/cohorts/<cohort>/__tabs/report` | ![](screenshots/page-2026-12-07T14-27-18-482Z.png) | clean |
| 6 | desktop | `/educator/organisations/demodev/dashboard` | ![](screenshots/page-2026-12-07T14-27-56-094Z.png) | clean |
| 1 | mobile | `/educator/organisations/demodev/learner-courses/<asha-course>` | ![](screenshots/page-2026-12-07T14-28-49-834Z.png) | clean |
| 4 | mobile | `/educator/organisations/demodev/learners` | ![](screenshots/page-2026-12-07T14-29-03-096Z.png) | clean |
| 5 | mobile | `/educator/organisations/demodev/cohorts/<cohort>/__tabs/learners` | ![](screenshots/page-2026-12-07T14-29-14-041Z.png) | clean |
| 3 | mobile | `/educator/organisations/demodev/quiz-attempts/<waiting>` | ![](screenshots/page-2026-12-07T14-29-21-844Z.png) | clean |
| 2 | mobile | `/educator/organisations/demodev/learners/<asha>/__tabs/courses` | ![](screenshots/page-2026-12-07T14-29-28-816Z.png) | clean |
| 6 | mobile | `/educator/organisations/demodev/cohorts/<cohort>/__tabs/report` | ![](screenshots/page-2026-12-07T14-29-42-654Z.png) | clean |
| 1 | tablet | `/educator/organisations/demodev/learner-courses/<asha-course>` | ![](screenshots/page-2026-12-07T14-30-04-716Z.png) | clean |
| 4 | tablet | `/educator/organisations/demodev/learners` | ![](screenshots/page-2026-12-07T14-30-11-549Z.png) | clean |
| 5 | tablet | `/educator/organisations/demodev/cohorts/<cohort>/__tabs/learners` | ![](screenshots/page-2026-12-07T14-30-19-358Z.png) | clean |
| 7.1 | desktop | `/courses/functionality-demo-show-end-with-quiz/2/complete` | ![](screenshots/page-2026-12-07T14-32-02-511Z.png) | clean |

## Data changes

| What changed | Call or command | Files written |
| --- | --- | --- |
| Re-ran `qa_seed_attempt_status` (idempotent) to build the test plan's Data section. Learner demodev_s20 also sat the demo Mid course Quiz once for Test 7.1. | `qa_seed_attempt_status` (seed) | none |

## Bug status

No bugs recorded. There are no `bug` records, so this table has no rows.

| Bug | Status |
| --- | --- |
| none | n/a |

## General notes

- Not tested: tablet (768) passes for Tests 2, 3 and 6, because the card layout is the same as at 375 and the tests were covered at desktop and mobile. The 7.x checks were desktop only.
- The dashboard Needs attention card is lazy-loaded, so opening `?attention-page=5` directly does not apply the page. The paginator works. This predates this branch and is not a regression.
- Screenshot `page-2026-12-07T14-24-58-129Z.png` exists in `screenshots/` but no scratch record references it.
- Tests 7.2 and 7.3 are checks of absence, so they have no screenshots.

status: ok · reason: report rendered, 0 bugs documented
