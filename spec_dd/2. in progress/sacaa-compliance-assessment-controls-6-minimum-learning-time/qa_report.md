# Frontend QA report: Minimum learning time

## Methodology

The plan in `3. frontend_qa.md` was run in a browser against a dev server on port 8811, started from this branch (the branch badge was checked). Screenshots were collected into `screenshots/` beside this report, and every image linked below exists there. The branch already contained origin/main, so no rebase ran. Tests ran as `demodev@email.com`, mostly at desktop width. Test 1.5, 9.8 and 12 also ran at mobile (375px) and tablet (768px).

## Diff scoping

Class: **FULL**. Changed files that triggered it:

- `freedom_ls/learner_interface/templates/...`
- `freedom_ls/learner_interface/static/.../alpine-components.js`
- `freedom_ls/educator_interface/templates/...`
- `freedom_ls/learner_progress/...`
- `freedom_ls/content_engine/...`
- `freedom_ls/form_engine/...`
- `demo_content/functionality_demo_minimum_learning_time/...`

Nothing was skipped. Every test in the plan ran (Tests 1 to 15), including the mobile and tablet passes.

## Smoke gate

Passed. Pages loaded: `/` and `/courses/functionality-demo-minimum-learning-time/1/`.

## Design check

No test in the plan is a `-design` test, so no design check applied. No design states tested.

## Test results

| Test | Viewport | Result | Notes |
|---|---|---|---|
| 1 | desktop | pass | Next disabled. Muted sentence above the footer with no border, tint or icon. Next has `aria-describedby`. Status region empty. No presence dialog. No console errors. |
| 1.5 | mobile, tablet | pass | Sentence wraps above the footer with no sideways scroll. Previous and Next stay on one row. Finish Course stays on its row. |
| 2 | desktop | pass | Count goes down about 1 per second. `/interaction` POSTs every 5 to 7 seconds, 200, JSON with `learning_seconds_left`. Next opens at zero. The "Next is now available." announcement stayed unchanged for 35 seconds. Estimated minimum shows "of 1 minute 28 seconds". |
| 2 (accessibility) | desktop | fail | See bug B1. |
| 3.1 to 3.3 | desktop | pass | Estimated minimum opened inside the idle allowance. 88 seconds credited, under 150. |
| 3.4 | desktop | pass | 0 credited while idle. The first scroll after the gap credited exactly 150 (the cap). |
| 3.5 | desktop | pass | No sentence on First. After 3 minutes idle and a scroll, +150 seconds (38 to 188), not 180. |
| 3.6 | desktop | pass | Count froze at about 2:32 and "Learning time only counts while you're active on the page." showed. One scroll removed the line and the count resumed. |
| 4 | desktop | pass | Forced Next returned to Last with the sentence still shown and Next disabled. Part 4 stayed locked. The typed `/5/` URL redirected to the course page. No `complete_time` on Last. |
| 5 | desktop | pass | Placement kept on the topic and cleared on the dashboard. Two minutes on the dashboard were not credited. After sign-out and sign-in, only the time actually on the page was credited. |
| 6 | desktop | pass | Completed topics show a plain Next link, no sentence, no disabled state. |
| 7 | desktop | pass | Required time is in words and is longer than the 0.6 second audio clip. Playing the clip and idling 20 seconds produced only the click's own pings. |
| 8 | desktop | pass | First has no sentence. On Last: "Next opens after 1 minute 37 seconds more learning time in Part with a total. You have 23 seconds of 2 minutes." First's time counted. The counter variants (120, and 20 with 100) enabled Next. |
| 9.1 to 9.7 | desktop | pass | Start Form disabled with the course sentence, no idle line. Forced start POST and GET redirected to the start page with no FormProgress created. The part sentence showed when the course total was over 4 minutes. Start Form enabled once Read was high enough. An open sitting shows "Continue Form". |
| 9.8 | mobile | pass | Sentence wraps above the footer, no sideways scroll. |
| 10 | desktop | pass | Sentence starts "Finish Course opens after". Status reads "Finish Course is now available." |
| 11.1 to 11.4 | desktop | pass | On a paused course: no sentence, no footer buttons, no `/interaction` POSTs. Counters unchanged. |
| 11.5 | desktop | pass | With access ended, pings returned null for both values. Counters unchanged. Access restored. |
| 12.1 to 12.8 | desktop | pass | LEARNING TIME column, quick view, learner course page order, figure, note text and rows all as specified. "Not recorded" and the over-minimum total (5 minutes 30 seconds of 4 minutes) also correct. |
| 12.9 | mobile | pass | Cards with the Learning time row. `scrollWidth` 375 on both pages. |
| 12 | tablet | pass | At 768 the Courses tab uses cards. No sideways scroll. |
| 12.10, 12.11 | desktop | pass | No column for a learner on no-minimum courses. The learners list Courses cell is unchanged. |
| 13 | desktop | pass | Topic progress shows `learning_seconds` read-only. The Topics inline shows it read-only per row. |
| 14.1, 14.2 | desktop | pass | Notice under the title, no learning-time sentence, "Are you still there?" at about 25 seconds, exit at 45 seconds with the sign-out message. |
| 14.3 | desktop | pass | Timed quiz topic has no clock and no `/interaction` POST. |
| 14.4 | desktop | pass | Presence quiz fill page keeps its presence clock. No `learning_seconds` written on any presence, timed quiz or reference topic. |
| 14.5 | desktop | pass | Reference topic: no sentence, no clock, no POST. |
| 14.6 | desktop | pass | No console errors on the presence, timed quiz or reference pages. See general notes for one `htmx:oobErrorNoTarget`. |
| 15 | desktop | pass | With every minimum removed: plain Next, no sentence, no POSTs, Start Form enabled, no Learning time cell. Content restored. |

## B1: Enabled Next and Finish Course keep `aria-describedby` pointing at the stale shortfall sentence

Manifestations:

- Test 2 (accessibility), desktop. Also seen on Finish Course in Test 10.

![](screenshots/page-2026-12-07T09-34-02-604Z.png)

- Expected: once the minimum is met and Next is enabled, the button no longer has an accessible description from the shortfall sentence. `aria-describedby` is removed or the description is cleared, so a screen reader does not read a reason that no longer applies.
- Actual: Next and Finish Course keep `aria-describedby="learning-time-reason"`. That element is hidden, but its text is the stale "Next opens after 0 seconds more learning time on this page. You have 1 minute of 1 minute." `aria-describedby` still reads hidden referenced text.

## B2: Player breadcrumb squeezes the current-page crumb to one letter at 375px

Manifestations:

- Test 9.8 (breadcrumb), mobile.

![](screenshots/page-2026-12-07T10-12-21-573Z.png)

- Expected: the current-page crumb ("Quiz") stays readable at 375px, and the longer ancestor crumbs give up space first.
- Actual: all crumbs shrink equally (`min-w-0` flex items). "Quiz" gets a 12px box and reads "Q" with no visible ellipsis, while the course crumb keeps 155px.
- Pre-existing and not part of this diff. The cause is in `freedom_ls/learner_interface/templates/learner_interface/partials/player_breadcrumbs.html`. The probe is in `.sdd-work/qa_probe_breadcrumb.md`. Its suggested fix is `shrink-0 max-w-[60%]` on the current-page `li`.

## Layout probe

| Test | Viewport | URL | Screenshot | Result |
|---|---|---|---|---|
| 14.3 | desktop | `/courses/functionality-demo-timed-quiz/1/` | ![](screenshots/page-2026-12-07T09-31-50-991Z.png) | clean |
| smoke | desktop | `/` | ![](screenshots/page-2026-12-07T09-31-10-445Z.png) | clean |
| 1 | desktop | `/courses/functionality-demo-minimum-learning-time/1/` | ![](screenshots/page-2026-12-07T09-32-20-089Z.png) | clean |
| 3.6 | desktop | `/courses/qa-one-topic-minimum-2/1/` | ![](screenshots/page-2026-12-07T09-52-30-967Z.png) | clean |
| 8 | desktop | `/courses/functionality-demo-minimum-learning-time/4/` | ![](screenshots/page-2026-12-07T09-54-51-622Z.png) | clean |
| 9 | desktop | `/courses/functionality-demo-minimum-learning-time/6/` | ![](screenshots/page-2026-12-07T09-56-09-008Z.png) | clean |
| 12 | desktop | `/educator/organisations/demodev/learners/<id>/__tabs/courses` | ![](screenshots/page-2026-12-07T09-57-16-486Z.png) | clean |
| 12.3 | desktop | same URL, quick view | ![](screenshots/page-2026-12-07T09-57-29-841Z.png) | clean |
| 12.4 | desktop | `/educator/organisations/demodev/learner-courses/<id>` | ![](screenshots/page-2026-12-07T09-57-39-017Z.png) | clean |
| 14.1 | desktop | `/courses/functionality-demo-presence-rule/1/` | ![](screenshots/page-2026-12-07T10-04-46-775Z.png) | clean |
| 12.9 | mobile | `/educator/organisations/demodev/learners/<id>/__tabs/courses` | ![](screenshots/page-2026-12-07T10-06-55-003Z.png) | clean |
| 12.9 | mobile | `/educator/organisations/demodev/learner-courses/<id>` | ![](screenshots/page-2026-12-07T10-07-06-467Z.png) | clean |
| 12 | tablet | `/educator/organisations/demodev/learners/<id>/__tabs/courses` | ![](screenshots/page-2026-12-07T10-07-13-991Z.png) | clean |
| 1.5 | mobile | `/courses/qa-one-topic-minimum-2/1/` | ![](screenshots/page-2026-12-07T10-11-53-425Z.png) | clean |
| 1.5 | tablet | `/courses/qa-one-topic-minimum-2/1/` | ![](screenshots/page-2026-12-07T10-12-04-681Z.png) | clean |
| 9.8 | mobile | `/courses/functionality-demo-minimum-learning-time/6/` | ![](screenshots/page-2026-12-07T10-12-21-573Z.png) | clean (the layout record has no flags; the breadcrumb squeeze is logged as B2) |

## Data changes

| What changed | Made by | Files written |
|---|---|---|
| Deleted demodev's CourseProgress (and 2 TopicProgress) and FormProgress on "Functionality Demo - minimum learning time". Registration kept active. | `sdd:qa-data-helper` | none |
| Re-ran `content_save ./demo_content DemoDev` so the demo course matches the branch. | test plan section 0 seed | none |
| Created course "QA one-topic minimum" (slug `qa-one-topic-minimum-2`, topic `minimum_learning_minutes: 5`) from scratchpad content via `content_save demo_content` plus a scratch path. Registered demodev. | `sdd:qa-data-helper` | none |
| Set `TopicProgress.learning_seconds` on demo learner rows several times. | test plan section 0 counter commands | none |
| Created CoursePause `dc547a0e` via `pause_course` on demodev's minimum-learning-time CourseProgress. This raised an audit entry and an in-app notification. Ended later via the admin Resume page. | `sdd:qa-data-helper` | none |
| Set LearnerCourseRegistration `49986dd4` `is_active` to False for Test 11.5. Restored to True afterwards with the helper's restore command. | `sdd:qa-data-helper` | none |
| Reset the QA one-topic counter to 0 for the mobile and tablet sentence check. | test plan section 0 counter commands | none |
| Deleted demodev's open Quiz FormProgress `6fcd967d` and its CourseFormAttempt so the start page offers Start Form again (for 9.8). | `sdd:qa-data-helper` | none |
| Loaded a scratch copy of `demo_content` with the 5 minimum lines removed from the minimum-learning-time course (same UUIDs, Retired: 0). Restored afterwards with `content_save ./demo_content <scratch qa_content> DemoDev`, and the minimums were verified back. | `sdd:qa-data-helper` | none in the repo (scratch copies are in the session scratchpad and were left for session cleanup) |

## Bug status

| Bug | Title | Status |
|---|---|---|
| B1 | Enabled Next and Finish Course keep `aria-describedby` pointing at the stale shortfall sentence | **FIXED** (commit: d7c35e567). Re-checked: Finish Course loses `aria-describedby` when it opens; "Finish Course is now available." still announced; presence-rule and timed-quiz pages clean |
| B2 | Player breadcrumb squeezes the current-page crumb to one letter at 375px | **FIXED** (commit: 06a7fd73b). Re-checked at 375: "Quiz", "Last" and "Rule switched off" show in full while ancestor crumbs truncate; desktop unchanged |

**Test run after the fixes** (commits cf90b1b43..HEAD, targeted tier): 1950 passed, 0 failed.

## General notes

- B2 is pre-existing player chrome and not part of this diff. It was judged from the template content, not from git history.
- The Django admin console showed "Permissions policy violation: unload". It comes from Django's `RelatedObjectLookups.js` and is unrelated to this branch.
- One `htmx:oobErrorNoTarget` appeared once. It only happened when a script raced a Previous click against an in-flight Next POST. It was never seen on normal Next presses.
- Test 3.5: a first attempt credited nothing for the idle gap. The data helper's own GET of another course's topic as demodev moved LastInteraction mid-wait, which is correct behaviour. The re-run was clean.
- Test 7: the topic was already complete for step 3, so no countdown was visible to watch.
- Test 1.5: all demo-course gated topics were already complete, so the two-button plus sentence layout was checked on the one-topic course instead.
- Test 4 ran on "Last" instead of "Explicit minimum", because Explicit minimum was already completed. It uses the same server gate.
- Test 12.10: the timed-quiz-only learner's course row has no link, since nothing is reportable. There was no learner course page to check.
- Test 15: the Learning time column was still shown in the educator Courses tab, because the QA one-topic course still records. The demo course's cell was empty, as expected.
- Screenshots `page-2026-12-07T09-58-30-829Z.png` and `page-2026-12-07T09-58-41-346Z.png` (admin, Test 13) exist but are not linked from a layout record.

status: ok · reason: 2 bugs — 2 fixed, 0 unresolved; report rendered, screenshots verified
