# Frontend QA report: Score moderation

## Methodology

Screenshots were collected into `spec_dd/2. in progress/sacaa-compliance-assessment-controls-1-score-moderation/screenshots/`, and every image referenced below exists beside this report. The run was driven in a browser against the dev server, seeded with `qa_create_mark_moderation_scenario`. Test names follow `3. frontend_qa.md`. The seed differs from the plan: Q4 (not Q3) is the incorrect question, and Q1 stood in where the plan asked for a second incorrect question.

## Diff scoping

Class: FULL. 95 non-spec paths changed, including educator_interface, learner_interface and reports templates. Nothing was skipped: desktop, tablet and mobile passes all ran.

## Smoke gate

Outcome: pass. Pages loaded: `/` and `/educator/organisations/demodev/quiz-attempts/6384b8bd-cc34-4b14-9d77-774df25426a1`.

## Design check

No design states tested.

## Test results

| Test | Viewport | Status | Screenshot | Notes |
| --- | --- | --- | --- | --- |
| 1 | desktop | pass | ![](screenshots/page-2026-12-07T14-27-20-967Z.png) | Header 3/5, 60%, Failed. No System score and no Moderated badge. Quick view buttons are named correctly on Q1-Q4. Q5 reads "Not marked" with no button. Reached directly by URL as a user holding only mark_moderator. |
| 2 | desktop | pass | ![](screenshots/page-2026-12-07T14-28-09-597Z.png) ![](screenshots/page-2026-12-07T14-28-24-143Z.png) | The quick view and the dialog match the plan, with Q4 standing in for Q3. Dialog rows lay out in a two-column grid. |
| 3 | desktop | pass | none | An empty reason gives 422 and the dialog stays open. The 501-character case cannot be typed because the input has maxlength=500, so the confirm succeeded with a 500-'x' reason. The server-side cap is covered by unit tests. |
| 4 | desktop | pass | ![](screenshots/page-2026-12-07T14-29-36-277Z.png) | Moderated badge, 4/5, 80%, Passed, System score 3/5 and System result Failed. Q4 shows "Marked correct" with the Moderated badge. History is complete. The reason was 500 'x' rather than the plan's text. |
| 4-reason-wrap | desktop | fail | ![](screenshots/page-2026-12-07T14-29-27-576Z.png) | See bug B1. |
| 4-history-tab | desktop | pass | ![](screenshots/page-2026-12-07T14-35-39-340Z.png) | The learner History tab has "Quiz mark moderated" rows with Description and Reason, and the long reason wraps there. The mark moderator cannot see the History tab (no permission). |
| 5 | desktop | pass | none | Remove dialog rows are correct. A spaces-only reason gives 422. After removal the header is Failed with the badge and System score kept. History is newest first. Q4 was then awarded again. |
| 6 | desktop | pass | none | Q1 was used. The second session's confirm returned 422 with "Mark not changed — This mark was changed since you opened it." Q1 was restored by the admin. The admin's moderator label reads `demodev@email.com` because that user has no display name. |
| 7.1 | desktop | pass | ![](screenshots/page-2026-12-07T14-40-00-000Z.png) | Question viewer sees the header, buttons only on moderated Q1 and Q4, and the full History. No Award or Remove button. |
| 7.2 | desktop | pass | none | A hand-built POST returned 403 and History was unchanged. |
| 7.3 | desktop | pass | none | Sam Self (moderator and learner) is offered no buttons on their own attempt. A hand-built POST is refused with 422. |
| 7.4 | desktop | pass | none | Nora (no view_course_questions) sees the effective header, and the paper shows the hidden-detail note. The quick-view GET returns only that note. |
| 8 | desktop | pass | ![](screenshots/page-2026-12-07T14-32-25-440Z.png) ![](screenshots/page-2026-12-07T14-32-38-137Z.png) ![](screenshots/page-2026-12-07T14-32-53-247Z.png) | One rolled-up notification, with no moderator, question or reason. The results page shows "Quiz passed!", 80%, 4/5 and the Moderated badge, with no Retry button. The previous-attempts list shows "Moderated 80% (4/5)". The next topic is unlocked. |
| 9 | desktop | pass | ![](screenshots/page-2026-12-07T14-33-33-961Z.png) | Pass to fail works: dialog, header, notification, "Quiz not passed", Retry quiz, and the next item Locked. See the note on the incorrect-answers list under General notes. |
| 10.1 | desktop | pass | ![](screenshots/page-2026-12-07T14-34-28-124Z.png) | Quiz results rows and the attempt quick view show the effective score, the Moderated badge and the system score. The Courses tab is unchanged. |
| 10.2 | desktop | pass | ![](screenshots/page-2026-12-07T14-36-09-055Z.png) | The cohort report screen is correct and the most-missed counts exclude moderated marks. See the badge colour note under General notes. |
| 10.3 | desktop | pass | none | The 9-page PDF has a Moderation record section and the explanatory line. The cohort PDF without moderation has no such section. |
| 11 | desktop | pass | none | Mark moderator is offered with its description. The confirm step shows scope and roles. Nora then sees organisation-wide learners and the Award mark trigger. |
| 12 | mobile | pass (B1 recurs) | ![](screenshots/page-2026-12-07T14-38-33-963Z.png) ![](screenshots/page-2026-12-07T14-38-47-608Z.png) ![](screenshots/page-2026-12-07T14-38-58-086Z.png) ![](screenshots/page-2026-12-07T14-39-11-992Z.png) | Verdict lines, the bottom sheet rows, the dialog and the results page all fit at 375px. The sheet body overflows only because of B1. |
| 13 | desktop | partial | none | Unmoderated attempts and the UNSCORED survey render as before. No CATEGORY_VALUE_SUM result was run, because the dev DB has no completed sitting for that strategy. The reader guard unit test covers it. |

## Bug B1: An unbroken mark moderation reason overflows the question quick view's History

Manifestations:

- `4-reason-wrap` (desktop)
- `12` (mobile)

![](screenshots/page-2026-12-07T14-29-27-576Z.png)
![](screenshots/page-2026-12-07T14-38-47-608Z.png)

Expected: a reason of up to 500 characters with no spaces wraps inside the quick view's History entry, as it does in the learner History tab. The quick view body never scrolls sideways. The PDF Moderation record's Reason cell wraps the same way.

Actual: the 500-'x' reason runs off the quick view's right edge. `#quick-view-body` has scrollWidth 3703 against clientWidth 431 at desktop, and 3703 against 325 in the 375px bottom sheet. The reason paragraph needs `break-words` or `overflow-wrap:anywhere`. The same text will likely overflow the narrow Reason column in the PDF Moderation record, but that was not verified.

## Layout probe

| Test | Viewport | URL | Screenshot | Result |
| --- | --- | --- | --- | --- |
| 1 | desktop | /educator/organisations/demodev/quiz-attempts/6384b8bd-cc34-4b14-9d77-774df25426a1 | ![](screenshots/page-2026-12-07T14-27-20-967Z.png) | clean |
| 2 | desktop | /educator/organisations/demodev/quiz-attempts/6384b8bd-cc34-4b14-9d77-774df25426a1 | ![](screenshots/page-2026-12-07T14-28-24-143Z.png) | clean |
| 8 | desktop | /courses/qa-mark-moderation-course/2/complete | ![](screenshots/page-2026-12-07T14-32-38-137Z.png) | clean |
| 8 | desktop | /courses/qa-mark-moderation-course/2/ | ![](screenshots/page-2026-12-07T14-32-53-247Z.png) | clean |
| 10.1 | desktop | /educator/organisations/demodev/learner-courses/160902b2-189d-4dbc-8d3f-5a73cc8ba305 | ![](screenshots/page-2026-12-07T14-34-28-124Z.png) | clean |
| 12 | mobile | /educator/organisations/demodev/quiz-attempts/6384b8bd-cc34-4b14-9d77-774df25426a1 | ![](screenshots/page-2026-12-07T14-38-33-963Z.png) | clean |
| 12 | mobile | /courses/qa-mark-moderation-course/2/complete | ![](screenshots/page-2026-12-07T14-39-11-992Z.png) | clean |
| tablet | tablet | /educator/organisations/demodev/quiz-attempts/6384b8bd-cc34-4b14-9d77-774df25426a1 | ![](screenshots/page-2026-12-07T14-39-29-982Z.png) | clean |

The probe's "clean" does not cover the quick view overflow in B1, which the probe did not flag. It was found by measuring `#quick-view-body`.

## Data changes

| What changed | Made by | Files written |
| --- | --- | --- |
| `create_demo_data`, `content_save demo_content`, `qa_create_mark_moderation_scenario` and `qa_create_attempt_review_scenario` on an empty dev DB | `sdd:qa-data-helper` | none |
| Added Sam Self (`qa-mm-self@example.com`: mark_moderator on demodev, and a learner in QA MM Cohort with a completed 3/5 Quiz M sitting). Added Nora NoQuestions (`qa-no-questions@example.com`: cohort_viewer on QA MM Cohort, no view_course_questions). Both were added to the mark moderation scenario command. | `sdd:qa-data-helper` | `freedom_ls/qa_helpers/management/commands/qa_create_mark_moderation_scenario.py` |

## Bug status

| Bug | Title | Status |
| --- | --- | --- |
| B1 | An unbroken mark moderation reason overflows the question quick view's History | **FIXED** (commit: c3ac4ced4) |

**FIXED** (commit: c3ac4ced4) — test run after the fixes: targeted run over educator_interface and qa_helpers, 2537 passed; the mark moderation seeder's dev_tooling tests, 9 passed. Re-driven in the browser: the quick view body no longer scrolls sideways (431/431 at desktop, 325/325 at 375px).

## General notes
- The cohort report's "Moderated" marker is plain text in the report's own neutral style (shared with the PDF), as the plan's report cell describes, so it is grey where the educator and learner pages use the blue info badge.
- After a mark is removed on a correctly answered question, the learner's incorrect-answers list shows that question as "Marked wrong" with their answer equal to the correct answer and no explanation (the learner never sees the reason, by design). Filed as a decision in todo.md.
- The PDF quiz cell wraps "Moderated 4/5 (system 3/5)" over five lines in the narrow quiz column.

- The plan's 501-character test cannot be run in the browser, because the input has maxlength=500. The server-side cap relies on unit tests.
- Test 3 therefore awarded Q4's mark with a 500-'x' reason, and that reason later triggered B1.
- Test 9, for review: the learner's incorrect-answers list shows Q1 "Marked wrong" with "Your answer: Altimeter" and "Correct answer: Altimeter". The removed mark joins the list as designed, but the learner sees their answer equal to the correct answer and marked wrong, with no explanation.
- Test 10.2: the "Moderated" badge on the cohort report screen is grey (neutral), where every other surface uses the blue info badge.
- Test 10.3: the quiz cell wraps to five lines in the narrow QMMQ column.
- Test 10.3: a moderation that sets the mark back to the system mark (Mara Q1, Correct to Correct) is still listed in the Moderation record.
- Test 13: the UUID line under each question on the attempt review is on main already (commit 6d019e2ad, deliberate), not a regression.
- The admin user has no display name, so the moderator label reads `demodev@email.com`.

status: ok · reason: 1 bug — 1 fixed, 0 unresolved; report rendered, screenshots verified
