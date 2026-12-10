# Frontend QA report: Leave and save keeps the page's answers; the password message names the email address

## Methodology

Screenshots were collected into `screenshots/` beside this report. Every image linked below exists there. Tests ran at desktop (1920x1080) and, for tests 1 and 4, also at mobile (375x812) and tablet (768x1024). The console was watched on every page.

## Diff scoping

Class: FULL. Changed files that triggered it include `freedom_ls/learner_interface/views.py`, `urls.py`, `course_form_page.html`, `alpine-components.js`, `freedom_ls/accounts/models.py` and its migration `0007_alter_user_email.py`, `config/settings_base.py`, the QA seed command `qa_create_save_on_exit_form.py`, many learner_interface and accounts tests, and several user manual pages under `docs/user_manual/`.

Nothing was skipped: all tests and all three viewports for the tests that needed them ran.

## Smoke gate

Pass. Pages loaded: `/` and `/courses/functionality-demo-shuffled-quiz/2/`. Layout screenshot: ![](screenshots/page-2026-12-10T03-26-48-636Z.png)

## Test results

| Test | Title | Viewports | Result |
|---|---|---|---|
| 1 | Leave and save keeps the open page | desktop, mobile | pass |
| 2 | Leave and save with nothing answered on the open page | desktop | pass |
| 3 | Leave and save from page 1, then change an answer and leave again | desktop | pass |
| 4 | A rejected answer is dropped and reported | desktop, mobile, tablet | pass |
| 5 | Timed quiz: Leave and save keeps the open page and the clock | desktop | pass |
| 6 | Disturbance rule: the away clock still starts after Leave and save | desktop | pass |
| 7 | Leave and submit is unchanged | desktop | pass |
| 8 | The password message names the email address | desktop | pass |
| 9 | Educator and admin labels | desktop | pass |

Notes per test:

- 1: Page 1 answered (3 of 9), Next, page 2 one answer (4 of 9). Leave and save raised no beforeunload prompt and landed on the start page with Continue Form and no unsaved message. Continue Form returned to page 2 with Blue selected; Previous kept page 1. On mobile the answer (Jupiter) was kept, 1 of 9 answered, no overflow. ![](screenshots/page-2026-12-10T03-29-27-486Z.png) ![](screenshots/page-2026-12-10T03-39-16-239Z.png)
- 2: Page 2 left blank (12 required inputs). Leave and save left at once, with no "Please fill in" bubble. Continue Form landed on page 2 and page 1 kept Earth, Mars, Venus. The shuffled page order means the URL page number differs from the displayed "Page n of 3". ![](screenshots/page-2026-12-10T03-31-42-689Z.png)
- 3: Earth saved, then changed to Mars and saved. Continue Form showed Mars. Browser Back returned the runner page with no error, and Mars was still saved. ![](screenshots/page-2026-12-10T03-32-18-212Z.png)
- 4: `kim` and `banana` entered (the number field was switched to type text to accept letters). Leave and save showed the info toast "Some answers on the page you left weren't saved. Enter them again when you continue." Continue Form showed `kim` and an empty number field. Reload cleared the message. Mobile: toast readable, no horizontal overflow (scrollWidth 375). Tablet: dialog fits, buttons side by side, toast shown, no overflow (scrollWidth 768). ![](screenshots/page-2026-12-10T03-32-39-085Z.png) ![](screenshots/page-2026-12-10T03-38-59-590Z.png) ![](screenshots/page-2026-12-10T03-39-41-558Z.png)
- 5: Started at 9:58, left at 9:52. After about 5 seconds Continue Form showed page 2 with Lightning selected and the clock at 9:40, so the clock kept running. ![](screenshots/page-2026-12-10T03-33-07-545Z.png)
- 6: Returning within about 3 seconds kept the page 2 answer and the open sitting. After leaving again and waiting 160 seconds, opening the quiz landed on its results: ended after no activity for 2 minutes 30 seconds, marked with the saved answers, 2/2. ![](screenshots/page-2026-12-10T03-36-36-091Z.png)
- 7: The Alias quiz dialog offered Leave and submit only. Leave and submit went to the results page, unanswered questions marked wrong. ![](screenshots/page-2026-12-10T03-37-13-379Z.png)
- 8: Signup email label still "Email:". A fresh signup landed on "Verify Your Email Address", as before. Password change and change back both succeeded with the user staying signed in, and a fresh login worked. No screenshot was taken. The new-wording message cannot show on the dev server (`AUTH_PASSWORD_VALIDATORS = []`); automated tests cover it.
- 9: Django admin user change page labels the field "Email address*". The educator learner Settings tab shows the row label "Email" with the value and no raw field name or "None". Only console error: the known vendored `RelatedObjectLookups.js` unload violation. ![](screenshots/page-2026-12-10T03-38-07-042Z.png) ![](screenshots/page-2026-12-10T03-38-31-323Z.png)

## Design check

No design states tested.

## Layout probe

| Test | Viewport | URL | Screenshot | Result |
|---|---|---|---|---|
| smoke | desktop | `/courses/functionality-demo-shuffled-quiz/2/` | ![](screenshots/page-2026-12-10T03-26-48-636Z.png) | clean |
| 1 | desktop | `/courses/functionality-demo-shuffled-quiz/2/fill_form/2` | ![](screenshots/page-2026-12-10T03-29-09-297Z.png) | clean |
| 1 | desktop | `/courses/functionality-demo-shuffled-quiz/2/fill_form/2` | ![](screenshots/page-2026-12-10T03-29-27-486Z.png) | clean |
| 2 | desktop | `/courses/functionality-demo-shuffled-quiz/2/fill_form/3` | ![](screenshots/page-2026-12-10T03-31-42-689Z.png) | clean |
| 3 | desktop | `/courses/functionality-demo-shuffled-quiz/2/fill_form/3` | ![](screenshots/page-2026-12-10T03-32-18-212Z.png) | clean |
| 4 | desktop | `/courses/qa-save-on-exit-form/1/` | ![](screenshots/page-2026-12-10T03-32-39-085Z.png) | clean |
| 5 | desktop | `/courses/functionality-demo-timed-quiz/2/fill_form/2` | ![](screenshots/page-2026-12-10T03-33-07-545Z.png) | clean |
| 6 | desktop | `/courses/qa-disturbance-quizzes/1/complete` | ![](screenshots/page-2026-12-10T03-36-36-091Z.png) | clean |
| 9 | desktop | `/admin/freedom_ls_accounts/user/9/change/` | ![](screenshots/page-2026-12-10T03-38-07-042Z.png) | clean |
| 9 | desktop | `/educator/organisations/demodev/learners/f6906163-1c12-4bb2-8b1a-6ceb479fe30e/__tabs/settings` | ![](screenshots/page-2026-12-10T03-38-31-323Z.png) | clean |
| 4 | mobile | `/courses/qa-save-on-exit-form/1/fill_form/2` | ![](screenshots/page-2026-12-10T03-38-58-754Z.png) | clean |
| 4 | mobile | `/courses/qa-save-on-exit-form/1/` | ![](screenshots/page-2026-12-10T03-38-59-590Z.png) | clean |
| 1 | mobile | `/courses/functionality-demo-shuffled-quiz/2/fill_form/3` | ![](screenshots/page-2026-12-10T03-39-16-239Z.png) | clean |
| 4 | tablet | `/courses/qa-save-on-exit-form/1/fill_form/2` | ![](screenshots/page-2026-12-10T03-39-41-558Z.png) | clean |
| 4 | tablet | `/courses/qa-save-on-exit-form/1/` | ![](screenshots/page-2026-12-10T03-39-44-244Z.png) | clean |

## Data changes

| What changed | Made by | Files written |
|---|---|---|
| Reloaded the demo content after the rebase; `content_save` retired the two DB-only QA courses (QA disturbance quizzes, QA save-on-exit form) | Content reset (`content_save demo_content DemoDev --allow-course-retire`) | none |
| Deleted the two retired QA courses and their forms, pages, questions, part, collection items and demodev's registrations, progress and notifications on them; reran `qa_create_disturbance_quizzes` and `qa_create_save_on_exit_form`; cleared demodev's sittings on the shuffled and timed quizzes | `sdd:qa-data-helper` | none |

## Bug status

No bugs.

## General notes

- `page-2026-12-10T03-26-41-495Z.png` is the per-run capture-check shot taken before the Django debug toolbar was collapsed (the prep check missed it); it was retaken as `page-2026-12-10T03-26-48-636Z.png`. Pre-step rebase onto main ran first: one conflict in `learner_interface/views.py` (`_fill_gate` now passes request to `_blocked_item_redirect`), targeted tests 20513 passed / 0 failed, pre-commit clean, branch force-pushed; upstream-change review: unchanged. The rebase's front-end check pages are the same pages this QA run visited at all three viewports.
- Test 8's new password message cannot show on the dev server (no password validators); automated tests cover it.
- On mobile, the dev-only branch badge clips the bottom edge of the toast and the DjDT tab sits next to the dialog close button. This is dev tooling only.
- Test 4's `banana` was forced into the number field by switching its type to text, so the browser logged a warning from that QA setup. Test 8 showed only verbose Chromium DOM hints in the console.
- The screenshots directory also holds older `.yml` and `.log` capture files from earlier runs; they are not referenced here.

status: ok · reason: report rendered, 0 bugs documented
