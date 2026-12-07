# QA report: test disturbance (frontend)

## Methodology

Run against the dev server on port 8312 with the branch badge confirmed. Desktop (1920x1080), mobile (375x812) and tablet (768x1024) were all run. Screenshots were collected into `spec_dd/2. in progress/sacaa-compliance-assessment-controls-5-test-disturbance/screenshots/`. Every image linked below was checked against a directory listing and exists beside this report. Results: every test record passed and there are no bug records.

Deviations from the plan:

- Sequential unlock has no switch (the data helper reported it impossible). Earlier quizzes were sat in the browser to unlock later ones, as plan section 0 allows.
- The `content_save` re-load was skipped. The earlier data-helper course "QA disturbance quizzes" has no source path, so saving would retire it. The demo Disturbance quiz was already loaded.
- Test 8.3 waited out the 5-minute retry wait. It did not use a data-helper shift of `completed_time`.
- Test 10.3 relied on the plan's ageing script moving the timed quiz's `start_time` back.
- Test 12 ran on scratch git copies outside `demo_content`. They were deleted afterwards.
- The Test 9.6 attempts table exists only in the generated PDF. The on-screen report tab has no per-learner table.

## Diff scoping

Class: FULL. Changed files: 304, including the learner_interface templates (`course_form*.html`, `partials/disturbance_note.html`), the educator_interface `quiz_attempt_paper_region.html`, the reports `learner_detail.html`, the form_engine models and migrations, `validate.py` and `housekeeping.py`. Nothing was skipped. Everything ran, including the mobile and tablet passes.

## Smoke gate

Pass. Pages loaded: `/` and `/courses/functionality-demo-presence-rule/4/`.

## Design check

No design states tested. The plan has no design-comparison tests.

## Layout probe

| Test | Viewport | URL | Screenshot | Result |
|---|---|---|---|---|
| 1.4 | desktop | /courses/functionality-demo-presence-rule/4/ | ![](screenshots/page-2026-12-07T09-24-43-440Z.png) | clean |
| 1.5 | desktop | /courses/functionality-demo-timed-quiz/2/ | ![](screenshots/page-2026-12-07T09-24-58-530Z.png) | clean |
| 1.1 | desktop | /courses/functionality-demo-presence-rule/5/ | ![](screenshots/page-2026-12-07T09-29-46-638Z.png) | clean |
| 1.6 | mobile | /courses/functionality-demo-presence-rule/5/ | ![](screenshots/page-2026-12-07T09-30-01-996Z.png) | clean |
| 1.6 | tablet | /courses/functionality-demo-presence-rule/5/ | ![](screenshots/page-2026-12-07T09-30-06-255Z.png) | clean |
| 2 | desktop | /courses/functionality-demo-presence-rule/5/complete | ![](screenshots/page-2026-12-07T09-30-48-077Z.png) | clean |
| 1.2 | desktop | /courses/qa-disturbance-quizzes/1/ | ![](screenshots/page-2026-12-07T09-30-23-347Z.png) | clean |
| 3 | desktop | /courses/qa-disturbance-quizzes/1/complete | ![](screenshots/page-2026-12-07T09-32-00-986Z.png) | clean |
| 4.9 | desktop | /courses/qa-disturbance-quizzes/2/fill_form/1 | ![](screenshots/page-2026-12-07T09-32-43-980Z.png) | clean |
| 8.1 | desktop | /courses/qa-disturbance-quizzes/3/complete | ![](screenshots/page-2026-12-07T09-34-20-622Z.png) | clean |
| 4.2 | desktop | /courses/functionality-demo-presence-rule/5/fill_form/2 | ![](screenshots/page-2026-12-07T09-35-12-366Z.png) | clean |
| 4.10 | mobile | /courses/functionality-demo-presence-rule/5/fill_form/2 | ![](screenshots/page-2026-12-07T09-35-15-271Z.png) | clean |
| 4.6 | desktop | /courses/functionality-demo-presence-rule/5/complete | ![](screenshots/page-2026-12-07T09-35-45-795Z.png) | clean |
| 8.3 | desktop | /courses/qa-disturbance-quizzes/3/complete | ![](screenshots/page-2026-12-07T09-38-46-821Z.png) | clean |
| 5.3 | desktop | / | ![](screenshots/page-2026-12-07T09-42-48-013Z.png) | clean |
| 9.1 | desktop | /educator/organisations/demodev/courses/3b91c2cc-.../__tabs/content | ![](screenshots/page-2026-12-07T09-51-44-364Z.png) | clean |
| 9.2 | desktop | /educator/organisations/demodev/quiz-attempts/01169a8d-... | ![](screenshots/page-2026-12-07T09-52-34-353Z.png) | clean |
| 9.8 | tablet | /educator/organisations/demodev/quiz-attempts/01169a8d-... | ![](screenshots/page-2026-12-07T09-52-39-852Z.png) | clean |
| results-note | mobile | /courses/qa-disturbance-quizzes/3/complete | ![](screenshots/page-2026-12-07T09-55-03-264Z.png) | clean |
| results-note | tablet | /courses/qa-disturbance-quizzes/3/complete | ![](screenshots/page-2026-12-07T09-55-08-815Z.png) | clean |
| 4.2 | tablet | /courses/functionality-demo-presence-rule/5/fill_form/1 | ![](screenshots/page-2026-12-07T09-55-17-888Z.png) | clean |

Other captured images: ![](screenshots/page-2026-12-07T09-29-52-188Z.png) (Test 1.6 mobile full page, with the dev branch badge over the buttons; retaken scrolled) and ![](screenshots/page-2026-12-07T09-55-00-000Z-report-pdf-p6.png) (Tests 9.6 and 9.7, report PDF page 6).

## Data changes

| What changed | Made by | Files |
|---|---|---|
| Cleared demodev sittings on the Disturbance, Auto-mark, Alias, Limited auto-fail and Presence quizzes so the run starts fresh. `content_save` re-load skipped (see Methodology). | `qa_clear_form_sittings` | none |
| Cleared demodev sittings on Mid course Quiz (2 of 3 attempts used) and Course Feedback Survey, for Tests 10.1 and 10.2. | `qa_clear_form_sittings` (plan section 0) | none |
| Sequential unlock has no switch (impossible), so no DB change. Earlier items were completed in the browser instead. Cohort "QA disturbance cohort" already existed with demodev on the presence-rule course. | `sdd:qa-data-helper` | none |
| Paused demodev on functionality-demo-presence-rule. CoursePause 11ebd8a8-eac6-4107-87eb-a9cc7cdfad46, plus a `course.paused` audit entry and a notification. | `sdd:qa-data-helper`, `deadlines.actions.pause_course` | none |
| Ended CoursePause 11ebd8a8, with a `course.resumed` audit entry and a notification. | `sdd:qa-data-helper` resume script, `deadlines.actions.resume_course` | none |

## Bug status

No bugs found.

## General notes

All tests passed: 1.1 to 1.6, 2, 3, 4.1 to 4.10, 5.1 to 5.6, 6, 7, 8.1 to 8.3, 9.1 to 9.8 (including 9.7a), 10.1 to 10.5, 11, 12.1 to 12.4, and the results-note checks on mobile and tablet. Nothing was left untested apart from the plan deviations listed in Methodology.

Observations (not bugs):

- Test 9.7a evidence is weak. The disturbed sittings' only miss was an unanswered question, so the quiz-confusions analysis had no incorrect answers to show.
- Educator pages and the PDF show times in the server zone (UTC). Learner pages show the learner's own zone (Africa/Johannesburg, UTC+2). This matches the decided design.
- The PDF attempts table is a fixed 130mm wide by design, from main (`print.css` comment). It is not caused by this branch.
- The fixed dev branch badge draws over content in some full-page captures. It is dev tooling only.
- Test 12.3 stopped at the course-retire guard only because the scratch repo holds one course. No DB write happened.

status: ok · reason: report rendered, 0 bugs documented
