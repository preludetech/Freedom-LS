# QA report: immutable question versions, pinned per sitting

Result: all 7 tests passed. No bugs.

## Methodology

Tests followed `3. frontend_qa.md` on this branch's server. Screenshots were collected into `screenshots/` beside this report, and every image linked below exists there. Test 7 is a terminal test and has no screenshot. Desktop was run for every test; mobile (375) and tablet (768) were run for the pages that changed (Tests 1, 4 and 5).

## Diff scoping

Class: FULL. Triggering changes: templates under `course_applications`, `educator_interface` and `form_engine`; `form_engine` models, served paper and views; `content_save`; `danger_content_delete`; `qa_helpers`. Nothing was skipped.

## Smoke gate

Pass. Pages loaded: `/` and `/courses/qa-versioned-course/1/complete`.

## Test results

| Test | Viewport | Result | Notes |
|---|---|---|---|
| 1 Results page shows answered version (S1) | desktop, mobile, tablet | pass | 50%, 1/2, no outdated-score notice. The incorrect list shows only Q1 with v1 wording; learner answer 45 minutes, correct answer 30 minutes. No console errors. |
| 2 New sitting served new version | desktop | pass | Run as `versions-learner-3@email.com` (see Data changes). Q1 showed v2 wording. After answering 45 minutes and Red, the result was 2/2, 100%. |
| 3 Sitting in flight keeps pinned version (S2) | desktop | pass | Q1 stayed on v1 wording on first load and on 3 reloads. After answering 30 minutes and Red, the result was 2/2, marked on v1. Back after submit showed the bfcache copy of the quiz intro. A reload showed the completed attempt, and `fill_form/1` redirects to the intro. No error page and still 1 sitting. |
| 4 Educator attempt review | desktop, mobile, tablet | pass | S1 shows v1 wording, with 30 minutes as the correct answer and 45 minutes as the learner's answer, marked incorrect. The "current wording" caveat is gone. There is no options-added list and no outdated notice. The Test 2 attempt shows v2 wording. L1 Quiz C still shows "This quiz has changed since the attempt was marked". |
| 5 Admin answer views | desktop, mobile | pass | See below. |
| 6 Application check-your-answers, export | desktop | pass | Check-your-answers showed v1 wording. Edit opened v2 wording, and after saving it showed v2. Submitted; the dashboard shows "Waiting for review". CSV: the column "Your pilot licence number" is followed by "Your pilot licence number (version)" = 2. A second, unversioned application exports blank version cells, and its answer columns are unchanged. |
| 7 content_save output | terminal | pass | See below. |

### Test 5 detail

- The survey sitting admin page shows "How did you hear about us?" (v1) = Friend.
- The Question answers list shows the survey row with v1 wording and Friend.
- A new survey sitting reads v2 "How did you first hear about us?". It was run as `versions-learner-2@email.com` (see Data changes). At 375 the options were full width and the Next bar fit.
- Two plan checks do not apply: the S1 Answers section on the form progress admin page, and the S1 Q1 row in the Question answers list. Answers to quizzes are not shown in the admin, by an earlier product decision (`docs/product/admin-interface.md`). S1's admin page says "Answers to quizzes are not shown in the admin." and the list omits quiz rows. This is the documented design, not a failure. The plan's Test 5 wording is out of date and should be updated to cover only the survey checks.
- Admin console errors were Django admin's RelatedObjectLookups unload policy warning and a favicon 404. Neither relates to this branch.

### Test 7 detail

Run in a scratch copy of `demo_content` in its own git repo.

- Run 1 printed `Question versions: 4 new, 0 revised, 73 unchanged`.
- Run 2 printed `0 new, 0 revised, 77 unchanged`.
- After rewording "Which planet is the largest?" in `functionality_demo_shuffled_quiz` and committing, the next run printed `0 new, 1 revised, 76 unchanged` and the line `functionality_demo_shuffled_quiz/2. quiz/1. the solar system.yaml: v1 → v2 (question)`. There is no `(<slug>)` because that question has no slug. The spec prints the slug only when there is one.
- Every run needed `--allow-course-retire`. The existing retire guard refused because the QA-seeded courses are not in `demo_content`, which is expected.
- `danger_content_delete --yes` succeeded (85 question versions, 429 forms and 104 courses deleted). Afterwards there were 0 courses, forms, questions and versions.
- Re-running `content_save ./demo_content DemoDev` gave 77 new, 0 revised, 0 unchanged.

## Design check

No design records and no design states tested.

## Layout probe

All probes were clean (no flags).

| Test | Viewport | URL | Screenshot | Result |
|---|---|---|---|---|
| 1 | desktop | /courses/qa-versioned-course/1/complete | ![](screenshots/page-2026-12-01T10-41-56-895Z.png) | clean |
| 2 | desktop | /courses/qa-versioned-course/1/fill_form/1 | ![](screenshots/page-2026-12-01T10-42-23-532Z.png) | clean |
| 2 | desktop | /courses/qa-versioned-course/1/complete | ![](screenshots/page-2026-12-01T10-43-06-300Z.png) | clean |
| 3 | desktop | /courses/qa-versioned-course/1/complete | ![](screenshots/page-2026-12-01T10-43-37-612Z.png) | clean |
| 4 | desktop | /educator/organisations/demodev/quiz-attempts/a3ce5c94-48f7-4dfb-902c-8e9f638103c9 | ![](screenshots/page-2026-12-01T10-44-43-079Z.png) | clean |
| 5 | desktop | /admin/freedom_ls_form_engine/formprogress/45a0d89d-5588-44de-b4b5-7d93fb95ec7e/change/ | ![](screenshots/page-2026-12-01T10-45-44-543Z.png) | clean |
| 6 | desktop | /applications/application/<pk>/check-your-answers/ | ![](screenshots/page-2026-12-01T10-46-22-387Z.png) | clean |
| 1 | mobile | /courses/qa-versioned-course/1/complete | ![](screenshots/page-2026-12-01T10-47-39-519Z.png) | clean |
| 5 | mobile | /courses/qa-versioned-course/2/fill_form/1 | ![](screenshots/page-2026-12-01T10-47-52-726Z.png) | clean |
| 4 | mobile | /educator/organisations/demodev/quiz-attempts/a3ce5c94-48f7-4dfb-902c-8e9f638103c9 | ![](screenshots/page-2026-12-01T10-48-06-090Z.png) | clean |
| 4 | tablet | /educator/organisations/demodev/quiz-attempts/a3ce5c94-48f7-4dfb-902c-8e9f638103c9 | ![](screenshots/page-2026-12-01T10-48-24-431Z.png) | clean |
| 1 | tablet | /courses/qa-versioned-course/1/complete | ![](screenshots/page-2026-12-01T10-48-34-764Z.png) | clean |

Other screenshots referenced: Test 3 in-flight quiz page ![](screenshots/page-2026-12-01T10-43-26-395Z.png); Test 4 L1 Quiz C notice ![](screenshots/page-2026-12-01T10-45-17-361Z.png); Test 6 edit page with v2 wording ![](screenshots/page-2026-12-01T10-46-31-250Z.png); Test 1 capture-check shot, superseded ![](screenshots/page-2026-12-01T10-41-49-192Z.png).

## Data changes

| What changed | Made by | Files written |
|---|---|---|
| Test 2 run as `versions-learner-3@email.com` (seeded by `qa_create_question_versions_scenario` for this purpose), because `versions-learner@email.com` passed S1 and the quiz offers no retake after a pass. Product behaviour, not a bug. | QA run | none |
| Started a survey sitting for `versions-learner-2@email.com`, left open and unanswered, to check a new sitting is served v2. The survey allows no retake after completion for `versions-learner`. | QA run | none |
| Submitted `versions-applicant`'s application (Test 6). Ran `qa_create_application_review_accounts` and `qa_create_second_application_form_course` to get an application with unversioned questions for the blank-version export check. | management commands | none |
| Test 7 wiped all content with `danger_content_delete --yes` (every site), then reloaded `demo_content` into DemoDev and re-ran `qa_create_attempt_review_scenario` and `qa_create_question_versions_scenario`, so the QA scenarios exist again with fresh pks. Courses held by other sites before the wipe (not from `demo_content`/DemoDev) are gone. The dev database is disposable and rebuilds from the setup script. | management commands | none |

## Bug status

No bug records. No bugs found.

## General notes

- The plan's Test 5 wording was out of date (see Test 5 detail). This run corrected `3. frontend_qa.md`: Test 5 now checks the documented "not shown in the admin" behaviour, and Tests 2 and 5 name the learners who can still start a sitting.
- Test 3: one reload after selecting answers triggered the player's unsaved-answers beforeunload guard. It was dismissed and the page kept v1.
- The fixed-position dev branch badge sits over content in full-page mobile captures. It is dev tooling only.
- The monospace question id under each question on the educator review is the documented educator-interface design.
