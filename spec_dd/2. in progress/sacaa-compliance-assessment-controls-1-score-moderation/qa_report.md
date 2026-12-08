# Frontend QA report: Score moderation

## Methodology

Screenshots were collected into `spec_dd/2. in progress/sacaa-compliance-assessment-controls-1-score-moderation/screenshots/`. Every image referenced below is expected to sit beside this report in that folder. Screenshot compression found nothing over 1 MB. Tests followed `3. frontend_qa.md`.

Before QA the branch was rebased onto main (4 upstream commits, a retired-badge hotfix). The lost-change check was clean, 4715 targeted tests passed, pre-commit was clean and the branch was force-pushed. The upstream-change review verdict was `unchanged`.

## Diff scoping

Class: **FULL**. Changed files: 273 files, including 17 templates and static paths (for example `freedom_ls/educator_interface/templates/educator_interface/panels/cohort_report_body_region.html`). Nothing was skipped. Desktop, mobile and tablet passes all ran.

## Smoke gate

Outcome: **pass**. Pages loaded: `/` and `/educator/organisations/demodev/quiz-attempts/6384b8bd-cc34-4b14-9d77-774df25426a1`.

## Test results

All tests passed. No test failed, so there are no bugs.

| Test | Viewport | Result | Screenshot | Notes |
| --- | --- | --- | --- | --- |
| rebase-frontend-check | desktop+mobile+tablet | pass | ![](screenshots/page-2026-12-08T04-04-41-899Z.png) | Cohorts list, QA MM Cohort overview and report tab load 200 at 1920/375/768 with no traceback, console errors or horizontal overflow. The first shot has the debug toolbar open; it was hidden for later shots. |
| 1 | desktop | pass | ![](screenshots/page-2026-12-08T04-07-56-944Z.png) | Header 3/5, 60%, Failed. No System score, Moderated badge or System result row. Q1-Q4 verdict lines with named quick view buttons. Q5 long text reads "Not marked" with no button. No Award or Remove on the paper. |
| 2 | desktop | pass | ![](screenshots/page-2026-12-08T04-08-37-099Z.png) ![](screenshots/page-2026-12-08T04-08-28-522Z.png) | Quick view for Q4 shows one MARK row, an "Award the mark for question 4" button and no History. "Open full page" anchors to the question. The dialog has the expected rows, notify line, required reason field, Cancel and Award mark. |
| 3 | desktop | pass | ![](screenshots/page-2026-12-08T04-08-57-237Z.png) | Empty, 501-character and spaces-only reasons each re-render with a 422 and a field error. Typed text is kept. The header stayed Failed. |
| 4 | desktop | pass | ![](screenshots/page-2026-12-08T04-09-12-880Z.png) ![](screenshots/page-2026-12-08T04-09-22-138Z.png) | After the award: Moderated badge, 4/5, 80%, Passed, System score 3/5, System result Failed. Q4 shows Marked correct and Moderated. The quick view shows both marks, Remove mark and History. |
| 4-history | desktop | pass | ![](screenshots/page-2026-12-08T04-12-30-000Z.png) | As admin, the learner History tab lists "Quiz mark moderated" with the system mark and the reason. |
| 5 | desktop | pass | ![](screenshots/page-2026-12-08T04-10-23-284Z.png) | The Remove dialog has the expected title and rows. After removal the header is Failed, System score and Moderated badge remain, and History shows the entries. Awarding again passes and History lists all three entries newest first. |
| 6 | desktop | pass | ![](screenshots/page-2026-12-08T04-11-04-062Z.png) | Concurrent change refused with a "Mark not changed" dialog. Only the admin's entry is in History. |
| 7.1 | desktop | pass | ![](screenshots/page-2026-12-08T04-13-25-644Z.png) | Question viewer sees the header, the quick view buttons on moderated questions only, and no Award or Remove. |
| 7.2 | desktop | pass | none | A hand-built POST by the question viewer returned 403, and a GET returned 403. History is unchanged. |
| 7.3 | desktop | pass | none | A self-moderating learner has no buttons. A hand-built POST returned 404 and wrote nothing. A GET of the action URL returns the dialog (200), which is the panel framework's design. |
| 8 | desktop | pass | ![](screenshots/page-2026-12-08T04-15-53-020Z.png) ![](screenshots/page-2026-12-08T04-15-38-747Z.png) | One rolled-up unread notification that names no moderator, question or reason. The results page shows "Quiz passed!", 80%, 4/5 and Moderated, with no Retry. The previous attempts list is correct and item 3 is reachable. |
| 9 | desktop | pass | ![](screenshots/page-2026-12-08T04-16-39-705Z.png) | Pass to fail: the dialog shows Failed and the notify line. The header shows Moderated, 3/5, Failed and System score 4/5. The learner sees the notification, "Quiz not passed", Retry quiz and the changed-on-review note on Q1 only. Item 3 is Locked. |
| 7.4 | desktop | pass | ![](screenshots/page-2026-12-08T04-17-10-346Z.png) | A cohort viewer without `view_course_questions` sees the effective header and the hidden-detail note. The quick view returns only the note. |
| 10 | desktop | pass | ![](screenshots/page-2026-12-08T04-18-30-000Z.png) ![](screenshots/page-2026-12-08T04-17-40-000Z.png) | The course page, attempt quick view, cohort report screen and PDF show effective results with system values and a Moderation record section. The clean cohort PDF has none. |
| 11 | desktop | pass | ![](screenshots/page-2026-12-08T04-20-00-000Z.png) | "Mark moderator" is offered with its description. After assignment the user reaches the review and sees the Remove trigger. |
| 13 | desktop | pass | ![](screenshots/page-2026-12-08T04-22-55-291Z.png) | The unmoderated attempt is unchanged. The survey and CATEGORY_VALUE_SUM page render as before. |
| 12 | mobile | pass | ![](screenshots/page-2026-12-08T04-23-15-097Z.png) ![](screenshots/page-2026-12-08T04-23-27-357Z.png) ![](screenshots/page-2026-12-08T04-23-37-418Z.png) ![](screenshots/page-2026-12-08T04-23-50-417Z.png) | At 375px the verdict lines stay on one row. The quick view and dialog are bottom sheets that fit. The results page has no overflow. |
| 12-tablet | tablet | pass | ![](screenshots/page-2026-12-08T04-24-09-271Z.png) ![](screenshots/page-2026-12-08T04-24-30-440Z.png) ![](screenshots/page-2026-12-08T04-24-20-798Z.png) | At 768px the nav collapses, the quick view is a 480px side panel and the dialog is centred. No overflow. |
| 10-mobile | mobile | pass | ![](screenshots/page-2026-12-08T04-25-00-000Z.png) | The Quiz results table becomes stacked cards with no overflow at 375 or 768. |

## Design check

No design states tested.

## Layout probe

| Test | Viewport | URL | Screenshot | Result |
| --- | --- | --- | --- | --- |
| 1 | desktop | `/educator/organisations/demodev/quiz-attempts/6384b8bd-cc34-4b14-9d77-774df25426a1` | [shot](screenshots/page-2026-12-08T04-07-56-944Z.png) | clean |
| rebase-frontend-check | desktop | `/educator/organisations/demodev/cohorts` | [shot](screenshots/page-2026-12-08T04-04-41-899Z.png) | clean |
| 2 | desktop | `/educator/organisations/demodev/quiz-attempts/6384b8bd-cc34-4b14-9d77-774df25426a1` (quick view) | [shot](screenshots/page-2026-12-08T04-08-28-522Z.png) | clean |
| 12 | mobile | `/educator/organisations/demodev/quiz-attempts/6384b8bd-cc34-4b14-9d77-774df25426a1` | [shot](screenshots/page-2026-12-08T04-23-15-097Z.png) | clean |
| 12 | mobile | `/courses/qa-mark-moderation-course/2/complete` | [shot](screenshots/page-2026-12-08T04-23-50-417Z.png) | clean |
| 12-tablet | tablet | `/educator/organisations/demodev/quiz-attempts/6384b8bd-cc34-4b14-9d77-774df25426a1` | [shot](screenshots/page-2026-12-08T04-24-09-271Z.png) | clean |

## Data changes

| What changed | Made by | Files written |
| --- | --- | --- |
| Reset the mark-moderation scenario left by an earlier QA run. Deleted 6 MarkModeration rows, 6 mark.moderated audit entries and 2 mark.moderated notifications for qa-mm-learner and qa-mm-passer. Cleared FormProgress.moderated_scores and recalculated course progress. Sitting pks are unchanged. | sdd:qa-data-helper | none |
| Deactivated a stray organisation-level mark_moderator grant (ObjectRoleAssignment ad44ef2c) for qa-no-questions@example.com left by an earlier run. She keeps only cohort_viewer on QA MM Cohort. | sdd:qa-data-helper | none |
| Test 11 assigned and then deactivated mark_moderator for qa_review_educator@email.com. Net effect is an inactive ObjectRoleAssignment row and two role audit entries. | app UI (Staff page) | none |
| Test 13: qa-mm-learner was enrolled in Functionality Demo - show end with Topic, completed items 1-2 and submitted the Course Feedback Survey. | app UI (learner flow) | none |

## Bug status

No bugs: no test failed, so there are no `bug` records and no rows.

## General notes

- Plan deviations that are data, not bugs. The paper loads without a "Load the paper" button. The seeded incorrect question is Q4 (Q1-Q3 correct), so Q4 stands in for the plan's "question 3". The seed has only one incorrect question, so Test 6 used Q2 with Remove mark instead of Award. Test 11 used "Add role" on an existing staff member rather than adding a member.
- The monospace question id under each question title comes from main (commit 6d019e2ad), not this branch.
- The mark moderator has no learner History tab because the role lacks audit-log view, per the role_based_permissions README. The audit entry was checked as admin.
- Test 7.3: a GET of the action URL for a permitted-but-not-offered action returns the dialog (200). The panel framework's `is_offered` docstring says the submit is refused, so this is the framework's design.
- Test 10: "Got it wrong for Q4" counts 2 of 4 learners (Mara not counted), while the Mayday x3 distractor count still includes Mara's choice, which the spec says stays. Fiona Fresh carries a moderation from an earlier run.
- Test 10 observation: in the PDF summary the one-quiz column is narrow, so "Moderated 4/5 (system 3/5) x1" wraps to six lines. It is readable and was not filed.
- Test 10-mobile: the green branch badge in the full-page shot is dev tooling.
- Screenshots 04-12-30-000Z, 04-17-40-000Z, 04-18-30-000Z, 04-20-00-000Z and 04-25-00-000Z carry rounded timestamps in the records; they are linked as recorded.

status: ok · reason: report rendered, 0 bugs documented
