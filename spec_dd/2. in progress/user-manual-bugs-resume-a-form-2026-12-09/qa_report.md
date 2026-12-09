# Frontend QA report: user-manual-bugs-resume-a-form-2026-12-09

## Methodology

Screenshots were collected into `spec_dd/2. in progress/user-manual-bugs-resume-a-form-2026-12-09/screenshots/`, and every image referenced below exists beside this report. The plan is `3. frontend_qa.md`. All tests ran in the browser as the demo developer learner (`demodev@email.com`), with test 8 also run signed out. Tests 1 to 3 and 5 to 9 ran at the desktop viewport. Test 4 ran at desktop, mobile (375x812) and tablet (768x1024).

Result: tests 1 to 9 all passed. No bugs were found.

## Diff scoping

Class: **FULL**. Nothing was skipped. The changed files that triggered it include:

- `config/settings_base.py`
- `freedom_ls/accounts/models.py` and migration `0007_alter_user_email.py`
- `freedom_ls/learner_interface/views.py` and `urls.py`
- `freedom_ls/learner_interface/templates/learner_interface/course_form_page.html`
- `freedom_ls/learner_interface/static/learner_interface/js/alpine-components.js`
- the matching test files under `accounts`, `learner_interface` and `content_engine`

## Smoke gate

Outcome: **pass**. Pages loaded: `/` and `/courses/functionality-demo-shuffled-quiz/2/`.

## Design check

No design states tested.

## Per-bug sections

No bugs this run.

## Layout probe

| Test id | Viewport | URL | Screenshot | Result |
|---|---|---|---|---|
| 1.1 | desktop | /courses/functionality-demo-shuffled-quiz/2/ | [screenshot](screenshots/page-2026-12-09T18-07-45-533Z.png) | clean |
| 1.4 | desktop | /courses/functionality-demo-shuffled-quiz/2/fill_form/1 | [screenshot](screenshots/page-2026-12-09T18-09-17-257Z.png) | clean |
| 1.6 | desktop | /courses/functionality-demo-shuffled-quiz/2/fill_form/1 | [screenshot](screenshots/page-2026-12-09T18-10-06-294Z.png) | clean |
| 4.3 | desktop | /courses/qa-save-on-exit-form/1/ | [screenshot](screenshots/page-2026-12-09T18-13-43-270Z.png) | clean |
| 5.4 | desktop | /courses/functionality-demo-timed-quiz/2/fill_form/2 | [screenshot](screenshots/page-2026-12-09T18-14-23-673Z.png) | clean |
| 6.5 | desktop | /courses/qa-disturbance-quizzes/1/complete | [screenshot](screenshots/page-2026-12-09T18-17-42-070Z.png) | clean |
| 9.1 | desktop | /admin/freedom_ls_accounts/user/9/change/ | [screenshot](screenshots/page-2026-12-09T18-20-12-470Z.png) | clean |
| 9.2 | desktop | /educator/organisations/demodev/learners/&lt;id&gt;/__tabs/settings | [screenshot](screenshots/page-2026-12-09T18-20-46-391Z.png) | clean |
| 4.3 | mobile | /courses/qa-save-on-exit-form/1/fill_form/2 | [screenshot](screenshots/page-2026-12-09T18-21-08-068Z.png) | clean |
| 4.3 | mobile | /courses/qa-save-on-exit-form/1/ | [screenshot](screenshots/page-2026-12-09T18-22-00-000Z.png) | clean |
| 4.3 | tablet | /courses/qa-save-on-exit-form/1/fill_form/2 | [screenshot](screenshots/page-2026-12-09T18-23-00-000Z.png) | clean |
| 4.3 | tablet | /courses/qa-save-on-exit-form/1/ | [screenshot](screenshots/page-2026-12-09T18-23-05-000Z.png) | clean |

## Test results

| Test | Viewport | Result | Summary |
|---|---|---|---|
| 1 | desktop | pass | Exit dialog says progress is saved. Leave and save raised no browser dialog and landed on the start page with Continue Form and no unsaved-answers message. Continue Form resumed on page 2 with Jupiter selected and 3 of 9 answered. Previous showed page 1's answers. |
| 2 | desktop | pass | Leave and save from a blank required page left at once, with no validation bubble. Page 1 answers were kept. |
| 3 | desktop | pass | An answer given without pressing Next was kept. A changed answer replaced the old one. Browser Back after a leave showed the page with no error. |
| 4 | desktop | pass | A rejected number answer ("banana") produced an info toast on the start page: "Some answers on the page you left weren't saved. Enter them again when you continue." The text answer was kept and the number field was empty. The message did not reappear on reload. |
| 4 | mobile | pass | The dialog fits 375 wide with stacked full-width buttons and no horizontal overflow. The toast reads in full on three lines. |
| 4 | tablet | pass | The dialog is centred with the buttons side by side. The toast is fully readable. |
| 5 | desktop | pass | On the timed quiz the dialog says the time limit keeps running. After Continue Form the countdown continued (9:50) and did not restart. |
| 6 | desktop | pass | The auto-mark quiz resumed within the window. After 160s idle the attempt ended and was marked with the saved answers (2/2), landing on `/complete`. |
| 7 | desktop | pass | The submit-on-exit quiz shows Keep going and Leave and submit, with no Leave and save, and lands on the results page. |
| 8 | desktop | pass | The signup email label reads "Email". Signup reaches Verify Your Email Address. Changing the password works with no errors, and the original password signs in again. |
| 9 | desktop | pass | The admin email label is "Email address". The educator learner settings row reads "Email", as the tests assert. |

## Data changes

| What changed | Made by | Files written |
|---|---|---|
| Registered demodev@email.com on the shuffled quiz, timed quiz and QA disturbance quiz courses. Created the course "QA save-on-exit form" (one save-on-exit form, two pages; page 2 has a short text and a number question). | `sdd:qa-data-helper` | `freedom_ls/qa_helpers/management/commands/qa_create_save_on_exit_form.py` |

## Bug status

No bug records, so there are no rows.

## General notes

- The info toast in test 4 auto-dismisses after a few seconds, like every info toast. The first desktop screenshot missed it and the second caught it.
- The dev-only branch badge overlaps the toast's bottom-left corner at mobile width. It renders only in development.
- The admin change page logs the known vendored "unload is not allowed" console error from `admin/js/admin/RelatedObjectLookups.js`. It is not related to this change.
- A first attempt at `/admin/accounts/user/` returned 404 because that is not the app's admin path (`/admin/freedom_ls_accounts/user/`). The QA plan names no URL. This is not a bug.
- Tests 2, 3, 7 and 8 produced no screenshots and are described by their notes only.

status: ok · reason: report rendered, 0 bugs documented
