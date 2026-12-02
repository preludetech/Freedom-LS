# Frontend QA report: sacaa-compliance-assessment-controls-2-attempt-limits

## Methodology

Server ran on port 8042; the branch badge matched the branch under test. Logged in as the QA admin user. Viewports: desktop 1920x1080, mobile 375x812, tablet 768x1024. Screenshots were collected into `spec_dd/2. in progress/sacaa-compliance-assessment-controls-2-attempt-limits/screenshots/` and every image referenced below exists beside this report (checked). Screenshot compression ran: no PNG was over the size limit, so nothing was compressed. The run did not abort at the smoke gate, so every step ran.

Test plan: `3. frontend_qa.md`.

## Diff scoping

Class: FULL. Triggering changed files include `learner_interface/templates/learner_interface/course_form.html`, `course_form_complete.html`, `partials/attempt_decision.html`, `learner_interface/static/learner_interface/js/alpine-components.js`, `learner_interface/views.py`, `learner_progress/attempts.py`, `form_engine/models.py`, `educator_interface/panels/course/content_preview.py`, `base/templatetags/time_tags.py`, and 55 more (docs, specs, tests, migrations, demo content). Nothing was skipped: desktop, mobile and tablet passes all ran.

## Smoke gate

Pass. Pages loaded: `/` and `/courses/functionality-demo-show-end-with-quiz/2/`.

## Design check

No design states tested.

## Test results

| Test | Viewport | Status | Screenshot | Notes |
|---|---|---|---|---|
| 1 | desktop | pass | ![](screenshots/page-2026-12-02T04-48-07-749Z.png) | Mid course Quiz preview: Attempts allowed 3, Waits after a failed attempt "1, 2 minutes". Shuffled quiz preview: "No limit" and "None". |
| 1 | mobile | pass | ![](screenshots/page-2026-12-02T05-01-34-983Z.png) | Educator preview opens as a bottom sheet within the viewport; both facts readable in the two-column grid; Previous/Next visible. |
| 2 | desktop | pass | ![](screenshots/page-2026-12-02T04-48-26-860Z.png) | Start page: "Attempts: 0 of 3 used, 3 left." above the footer, Start Form link, no callout, no wait line. |
| 2.4 | mobile | pass | ![](screenshots/page-2026-12-02T05-00-24-396Z.png) | Count line fits, scrollWidth 375. |
| 3 | desktop | pass | ![](screenshots/page-2026-12-02T04-48-54-791Z.png) | Banner "You need 80% to pass..."; "1 of 3 used, 2 left"; wait line in browser time zone (Africa/Johannesburg); Retry quiz is a disabled button with aria-describedby. Countdown sampled 6x at 1 s: 50 to 45; only the countdown span mutated. No console errors. |
| 3 | mobile | fail | ![](screenshots/page-2026-12-02T05-00-34-833Z.png) | No horizontal scroll; wait line wraps "(in 59" / "s).". See B1. Footer shot: ![](screenshots/page-2026-12-02T05-00-42-000Z.png) (disabled Retry quiz 32px tall, same as Previous). |
| 3 | tablet | pass | ![](screenshots/page-2026-12-02T05-00-48-090Z.png) | Wait line on one line, disabled Retry quiz, no horizontal scroll. |
| 4 | desktop | pass | ![](screenshots/page-2026-12-02T04-49-27-841Z.png) | Wait shortened to 8 s; line became "You can try again now." (role=status) and Retry quiz enabled with no interaction; focus unchanged. Retry opened a sitting with 0 of 6 answered; Exit test and Leave and submit counted the sitting (2 of 3 used). |
| 5 | desktop | pass | ![](screenshots/page-2026-12-02T04-50-02-895Z.png) | Disabled Try Again during wait; typed start_form redirected to start page, count still 1 of 3. Tab switch for 6.4 s: countdown 49 s to 42 s (correct). After ending the wait: enabled link, count unchanged. |
| 5.6 | mobile | fail | ![](screenshots/page-2026-12-02T04-50-25-065Z.png) | No horizontal scroll, no overlap; wait line wraps "(in 34" / "s).". See B1. |
| 5.6 | tablet | pass | ![](screenshots/page-2026-12-02T04-50-36-707Z.png) | One-line wait, no overlap, no horizontal scroll. |
| 6 | desktop | pass | ![](screenshots/page-2026-12-02T04-52-08-498Z.png) | Second failure: "2 of 3 used, 1 left", wait "in 2 min 0 s" ticking to "1 min 51 s". Third failure: banner "You needed 80% to pass.", warning callout "No attempts left / You have used all 3 attempts.", no count or wait line, footer only Previous + Return to course. Start page: same callout, no Try Again/Start Form; typed start_form redirected back; 3 previous attempts listed. Finish page still lists "Retry quiz" (see General notes). |
| 6 | mobile | pass | ![](screenshots/page-2026-12-02T05-01-18-953Z.png) | Banner and callout fit, no horizontal scroll. |
| 6 | tablet | pass | ![](screenshots/page-2026-12-02T05-01-25-424Z.png) | Start page with no attempts left: three previous attempts, callout, footer only Previous; no overlap. |
| 7 | desktop | pass | ![](screenshots/page-2026-12-02T04-52-55-873Z.png) | "Quiz passed!", Continue link, no count/wait/callout. Start page: "You passed this quiz, so it can't be retaken."; typed start_form redirected back. Shuffled quiz (no settings): after a pass, typed start_form opened a new sitting, as before. |
| 8 | desktop | pass | ![](screenshots/page-2026-12-02T04-55-36-227Z.png) | max_attempts 0 + retry_wait_minutes [135]: no count line; "(in 2 h 15 min)". Shortened to 845 s: "(in 14 min 1 s)". JavaScript disabled: plain-text wait line with zone label (documented local_time fallback) and a disabled Retry quiz button; after ending the wait, an enabled link. Demo file restored and content reloaded. JS-disabled shot: ![](screenshots/page-nojs-wait.png) |
| 9 | desktop | pass | ![](screenshots/page-2026-12-02T04-56-32-329Z.png) | Quiz with its own declaration, max_attempts 1: after one passed sitting, typed start_form and typed declaration URL both redirected to the start page; declaration page never shown. File restored and content reloaded. |
| 10 | desktop | pass | ![](screenshots/page-2026-12-02T04-57-25-736Z.png) | submit_on_exit false; two failed sittings, third left open: start page shows "Continue Form" and "2 of 3 used, 1 left"; Continue resumed at fill_form/2 with 3 of 6 answered. File restored and content reloaded. |
| 11 | desktop | pass | ![](screenshots/page-2026-12-02T04-58-48-215Z.png) | Paused course: start page redirects to course detail ("Your educator paused this course..."); results page has no wait line, countdown or Retry quiz (count line still shown). After resume_course both pages show the wait line and a disabled button again. |
| 12.1 | desktop | pass | ![](screenshots/page-2026-12-02T04-59-33-587Z.png) | Shuffled quiz start page: no count line, callout, wait line or can't-be-retaken sentence; after a failed sitting an enabled Try Again at once. |
| 12.2 | desktop | pass | ![](screenshots/page-2026-12-02T04-59-29-829Z.png) | Shuffled quiz results after a fail: "You need 50% to pass..."; enabled Retry quiz. |
| 12.3 | desktop | pass | ![](screenshots/page-2026-12-02T04-59-51-314Z.png) | Course Feedback Survey: start and completion pages have no count line, callout or wait line. Start page shot: ![](screenshots/page-2026-12-02T04-59-48-027Z.png) |
| 12.4 | desktop | pass | ![](screenshots/page-2026-12-02T05-00-01-611Z.png) | Timed quiz start page still shows the "10 minutes" chip and notice. Runner countdown 9:58 to 9:55 over 2.5 s; no console errors. Runner shot: ![](screenshots/page-2026-12-02T05-00-09-025Z.png) |

## B1: Wait countdown can wrap between a number and its unit

Manifestations:
- 5.6, mobile (start page)
- 3, mobile (results page)

![](screenshots/page-2026-12-02T04-50-25-065Z.png)
![](screenshots/page-2026-12-02T05-00-34-833Z.png)

Expected: each number in the wait duration stays on the same line as its unit (e.g. "34 s", "1 min 5 s").

Actual: at 375px the wait line breaks as "(in 34" / "s)." on the start page and "(in 59" / "s)." on the results page. Both the server filter `wait_duration` (`freedom_ls/base/templatetags/time_tags.py`) and the `attemptCountdown` Alpine component join number and unit with an ordinary space.

## Layout probe

| Test | Viewport | URL | Screenshot | Result |
|---|---|---|---|---|
| 1 | desktop | /educator/organisations/demodev/courses/812a4ab3-0833-4923-be2f-c4412fecd99b/__tabs/content | ![](screenshots/page-2026-12-02T04-48-07-749Z.png) | clean |
| 2 | desktop | /courses/functionality-demo-show-end-with-quiz/2/ | ![](screenshots/page-2026-12-02T04-48-26-860Z.png) | clean |
| 3 | desktop | /courses/functionality-demo-show-end-with-quiz/2/complete | ![](screenshots/page-2026-12-02T04-48-54-791Z.png) | clean |
| 5 | desktop | /courses/functionality-demo-show-end-with-quiz/2/ | ![](screenshots/page-2026-12-02T04-50-02-895Z.png) | clean |
| 5.6 | mobile | /courses/functionality-demo-show-end-with-quiz/2/ | ![](screenshots/page-2026-12-02T04-50-25-065Z.png) | clean |
| 5.6 | tablet | /courses/functionality-demo-show-end-with-quiz/2/ | ![](screenshots/page-2026-12-02T04-50-36-707Z.png) | clean |
| 6 | desktop | /courses/functionality-demo-show-end-with-quiz/2/complete | ![](screenshots/page-2026-12-02T04-52-08-498Z.png) | clean |
| 7 | desktop | /courses/functionality-demo-show-end-with-quiz/2/ | ![](screenshots/page-2026-12-02T04-52-55-873Z.png) | clean |
| 8 | desktop | /courses/functionality-demo-show-end-with-quiz/2/complete | ![](screenshots/page-2026-12-02T04-55-36-227Z.png) | clean |
| 12.1 | desktop | /courses/functionality-demo-shuffled-quiz/2/ | ![](screenshots/page-2026-12-02T04-59-33-587Z.png) | clean |
| 12.2 | desktop | /courses/functionality-demo-shuffled-quiz/2/complete | ![](screenshots/page-2026-12-02T04-59-29-829Z.png) | clean |
| 2.4 | mobile | /courses/functionality-demo-show-end-with-quiz/2/ | ![](screenshots/page-2026-12-02T05-00-24-396Z.png) | clean |
| 3 | mobile | /courses/functionality-demo-show-end-with-quiz/2/complete | ![](screenshots/page-2026-12-02T05-00-34-833Z.png) | clean |
| 3 | tablet | /courses/functionality-demo-show-end-with-quiz/2/complete | ![](screenshots/page-2026-12-02T05-00-48-090Z.png) | clean |
| 6 | mobile | /courses/functionality-demo-show-end-with-quiz/2/complete | ![](screenshots/page-2026-12-02T05-01-18-953Z.png) | clean |
| 6 | tablet | /courses/functionality-demo-show-end-with-quiz/2/ | ![](screenshots/page-2026-12-02T05-01-25-424Z.png) | clean |
| 1 | mobile | /educator/organisations/demodev/courses/812a4ab3-0833-4923-be2f-c4412fecd99b/__tabs/content | ![](screenshots/page-2026-12-02T05-01-34-983Z.png) | clean |

The probe's flags were empty for the B1 pages: the wrapping is a text-wrap defect inside a line, not overflow or overlap, so it was found by reading the screenshot.

## Data changes

| What changed | Made by | Files written |
|---|---|---|
| Paused then resumed demodev@email.com on functionality-demo-show-end-with-quiz (one closed CoursePause row, audit entries and notifications) for Test 11; cleared Mid course Quiz, Shuffled quiz and declaration-quiz sittings with `qa_clear_form_sittings` several times. | `deadlines.actions.pause_course` / `resume_course`; `qa_clear_form_sittings` | none |

Tests 8, 9 and 10 also edited demo content files temporarily; the records say each was restored and the content reloaded.

## Bug status

| Bug | Title | Status |
|---|---|---|
| B1 | Wait countdown can wrap between a number and its unit | **FIXED** (commit: 7efd905dd) — `wait_duration` and `attemptCountdown` join number and unit with a no-break space. Re-verified at 375px on the results and start pages: the line now breaks as "(in" / "56 s)." ![](screenshots/page-2026-12-02T05-07-00-439Z.png) Spot-checked the timed-quiz runner countdown and the shuffled quiz start page: no console errors. |
| — | Test run after the fixes | Targeted run over `adaec8774..HEAD`: 17649 passed, 0 failed. |

## General notes

- Observation (not a product bug): the course finish page still lists "Retry quiz" (and the outline says "Needs retry") for a quiz with no attempts left. Pressing it lands safely on the start page with the callout, as Test 6 step 8 allows.
- Observation on the test plan (not a product bug): the plan's "Ending or shortening a wait" helper moves only the latest sitting's completed_time back. Ending a 2-minute wait can therefore put that sitting before an earlier one, which then counts as the latest (in Test 6 the results page briefly showed "in 1 s" for sitting 1). From Test 10 on, the run used a variant that shifts every completed sitting by the same amount. The plan's helper now does the same (corrected in `3. frontend_qa.md` this run).
- Screenshots in the folder not linked from a row above: `page-2026-12-02T04-51-06-621Z.png`, `page-2026-12-02T04-52-14-386Z.png`, `page-2026-12-02T04-59-55-742Z.png` (extra captures with no scratch record).
- No design states exist for this spec, so the Design check is empty.

status: ok · reason: 1 bug — 1 fixed, 0 unresolved; report rendered, screenshots verified
