# QA report: quiz attempt limits and waits

Result: every test passed. No bugs, design misses or layout flags were recorded.

## Methodology

The run followed `3. frontend_qa.md` in a browser against the dev database's demo content. Screenshots were collected into `screenshots/` beside this report, and every image referenced below exists there. Tests 8, 9 and 10 edited demo-content front matter. Each edit was restored with `git checkout` and the content reloaded, so no files changed.

## Diff scoping

Class: **FULL**. The changed files that triggered it:

- learner_interface templates, JS and views
- educator_interface content preview
- form_engine schema, models and migrations
- learner_progress attempts
- base time_tags
- demo_content end_with_quiz quiz

Nothing was skipped. Desktop, mobile and tablet passes all ran.

## Smoke gate

Outcome: **pass**. Pages loaded: `/` and `/courses/functionality-demo-show-end-with-quiz/2/`.

## Test results

| Test | Viewport | Result | Notes | Screenshot |
|---|---|---|---|---|
| 1 | desktop | pass | Mid course Quiz preview lists "Attempts allowed: 3" and "Waits after a failed attempt: 1, 2 minutes". The shuffled quiz reads "No limit" and "None". | ![](screenshots/page-2026-12-01T14-41-08-967Z.png) |
| 2 | desktop | pass | Start page shows "Attempts: 0 of 3 used, 3 left.", the Start Form link, no callout and no wait line. The intro text says nothing about attempts. Step 4 (375px count line) is covered by the 5.6 mobile shot. | ![](screenshots/page-2026-12-01T14-28-28-933Z.png) |
| 3 | desktop | pass | Banner and count correct. The wait line counts down. Retry quiz is a disabled `<button>` with `aria-describedby`. No console errors. | ![](screenshots/page-2026-12-01T14-29-27-189Z.png) |
| 3 | mobile | pass | At 375px the banner, count and two-line wait line fit. The disabled Retry quiz sits in the footer. `scrollWidth` is 375. | ![](screenshots/page-2026-12-01T14-45-10-549Z.png), ![](screenshots/page-2026-12-01T14-45-15-691Z.png) |
| 3 | tablet | pass | At 768px the footer Previous and the disabled Retry quiz fit with no horizontal scroll. | ![](screenshots/page-2026-12-01T14-45-21-460Z.png) |
| 4 | desktop | pass | The wait ended on the open page. The line became "You can try again now." and the button enabled. The status region held the same text and focus stayed put. Retry opened a new sitting. | ![](screenshots/page-2026-12-01T14-29-48-695Z.png) |
| 5 | desktop | pass | Count, wait line, disabled Try Again and one previous attempt shown. The typed start URL redirected to the start page. The countdown was correct after another tab was in front. Ending the wait gave an enabled Try Again link. | ![](screenshots/page-2026-12-01T14-34-23-069Z.png) |
| 5.6 | mobile | pass | At 375px the count, two-line wait line and disabled Try Again fit with no overlap or horizontal scroll. | ![](screenshots/page-2026-12-01T14-34-50-048Z.png) |
| 5.6 | tablet | pass | At 768px the wait line and disabled Try Again fit. | ![](screenshots/page-2026-12-01T14-34-55-246Z.png) |
| 6 | desktop | pass | The second failure showed "2 of 3 used, 1 left" and a wait of "in 1 min 57 s". The third showed the "No attempts left" callout, no count or wait line, and only "Return to course" in the footer. The start page and typed URL both showed the callout and three previous attempts. Step 8 found no finish-page or outline Retry link to press. | ![](screenshots/page-2026-12-01T14-32-26-974Z.png) |
| 6.6 | desktop | pass | With no attempts left the start page shows the callout under Previous attempts and only Previous in the footer. | ![](screenshots/page-2026-12-01T14-32-39-328Z.png) |
| 7 | desktop | pass | The results page shows "Quiz passed!" and Continue. The start page reads "You passed this quiz, so it can't be retaken." and the typed URL redirected back. The shuffled quiz still started a new sitting from its typed URL. | ![](screenshots/page-2026-12-01T14-35-53-395Z.png) |
| 8 | desktop | pass | With no cap and a 135-minute wait there is no count line. The wait line read "in 2 h 14 min", then "in 14 min 2 s" at 845 s left. With JavaScript off it was plain text with a disabled button. After the wait the retry link was enabled. | none |
| 9 | desktop | pass | With `max_attempts: 1` on the declaration quiz, the start page showed "0 of 1 used, 1 left". After a pass, the typed start and declaration URLs both redirected to the start page. The declaration form was never rendered. | none |
| 10 | desktop | pass | With `submit_on_exit: false` the start page showed "Continue Form" and "2 of 3 used, 1 left". Continue Form returned to the open sitting at fill_form/2. | none |
| 11 | desktop | pass | For a paused learner the start page redirects to the course detail page. The results page shows no wait line, countdown or Retry quiz, and the banner reads "You needed 80% to pass.". After `resume_course` the wait line and disabled button returned. | none |
| 12.1 | desktop | pass | The shuffled quiz start page has no attempt elements. After a failed sitting an enabled Try Again link shows at once. | ![](screenshots/page-2026-12-01T14-39-05-792Z.png) |
| 12.2 | desktop | pass | The banner reads "You need 50% to pass. Review the material and try again." The footer has an enabled Retry quiz link. | none |
| 12.3 | desktop | pass | The Course Feedback Survey has no count, callout or wait line. Completion reads "Form complete!" with Previous and Continue. | none |
| 12.4 | desktop | pass | The timed quiz shows the "10 minutes" chip and notice. The runner countdown ran from 9:58 to 9:55 with no console errors. | none |

## Design check

No design states tested.

## Layout probe

| Test | Viewport | URL | Screenshot | Result |
|---|---|---|---|---|
| 2 | desktop | /courses/functionality-demo-show-end-with-quiz/2/ | ![](screenshots/page-2026-12-01T14-28-28-933Z.png) | clean |
| 6 | desktop | /courses/functionality-demo-show-end-with-quiz/2/complete | ![](screenshots/page-2026-12-01T14-32-26-974Z.png) | clean |
| 5 | desktop | /courses/functionality-demo-show-end-with-quiz/2/ | ![](screenshots/page-2026-12-01T14-34-23-069Z.png) | clean |
| 5.6 | mobile | /courses/functionality-demo-show-end-with-quiz/2/ | ![](screenshots/page-2026-12-01T14-34-50-048Z.png) | clean |
| 5.6 | tablet | /courses/functionality-demo-show-end-with-quiz/2/ | ![](screenshots/page-2026-12-01T14-34-55-246Z.png) | clean |
| 1 | desktop | /educator/organisations/demodev/courses/812a4ab3-0833-4923-be2f-c4412fecd99b/__tabs/content | ![](screenshots/page-2026-12-01T14-41-08-967Z.png) | clean |
| 3 | mobile | /courses/functionality-demo-show-end-with-quiz/2/complete | ![](screenshots/page-2026-12-01T14-45-10-549Z.png) | clean |
| 3 | tablet | /courses/functionality-demo-show-end-with-quiz/2/complete | ![](screenshots/page-2026-12-01T14-45-21-460Z.png) | clean |

## Data changes

No data changes were recorded. The run used the dev database's demo content. The demo-content edits made by Tests 8, 9 and 10 were restored with `git checkout` and the content reloaded, so no files changed.

## Bug status

No bugs recorded.

## General notes

- Test 2 step 4 (375px count line) is not a separate shot. The 5.6 mobile shot covers it.
- Test 6 step 8: neither the finish page nor the outline offers a Retry quiz link for this quiz, so there was nothing to press.
- Test 5 step 4: the headless browser keeps the page visible, so the `visibilitychange` path was not exercised. The countdown read correctly after another tab was in front for 5 s.
- Test 8: with JavaScript disabled the clock time shows in UTC, as `local_time` does without JavaScript.
- Test 10: a start typed while the second wait was still running (13 s left) was correctly refused back to the start page.
- Test 11: a paused learner cannot open a quiz start page, which redirects to the course detail page. The results page still shows the count line.
- Tests 8, 9, 10, 12.2, 12.3 and 12.4 have no screenshot. Their checks were made on page text and snapshots.

status: ok · reason: report rendered, 0 bugs documented
