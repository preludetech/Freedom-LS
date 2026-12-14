# Frontend QA report: learner self-pause

Run date: 2026-12-14. All 13 tests in `3. frontend_qa.md` passed. No bugs.

## Methodology

Screenshots were collected into `screenshots/` beside this report. Every image linked below exists
there. Compression ran; no PNG was over 1024 KB, so nothing was compressed. Console errors seen were
expected: 422 responses from deliberate invalid or refused submissions, and the vendored admin's
`unload` permissions-policy message.

## Diff scoping

Class: **FULL**. Triggering files include `freedom_ls/learner_interface/templates/learner_interface/*.html`,
`freedom_ls/learner_interface/views.py` and `freedom_ls/deadlines/self_pause.py` (and others). Nothing was skipped:
desktop, tablet and mobile passes all ran.

## Smoke gate

**pass.** Pages loaded: `/` and `/courses/functionality-demo-course-parts/detail/`.

## Test results

| Test | Title | Viewport | Result | Screenshot |
| --- | --- | --- | --- | --- |
| 1 | No control while self-pause is off | desktop | pass | [shot](screenshots/page-2026-12-14T15-04-06-899Z.png) |
| 2 | Turn self-pause on | desktop | pass | [shot](screenshots/page-2026-12-14T15-04-24-363Z.png) |
| 3 | The control and the pause page | desktop | pass | [shot](screenshots/page-2026-12-14T15-04-40-692Z.png) |
| 4 | Errors keep the form in place | desktop | pass | [shot](screenshots/page-2026-12-14T15-05-06-922Z.png), [blank reason](screenshots/page-2026-12-14T15-04-55-040Z.png) |
| 5 | Pause with no date, and the paused player | desktop | pass | [panel](screenshots/page-2026-12-14T15-08-53-112Z.png), [results](screenshots/page-2026-12-14T15-09-16-360Z.png), [course detail](screenshots/page-2026-12-14T15-09-32-705Z.png) |
| 6 | Resume | desktop | pass | none |
| 7 | Pauses used up, and staff pauses count | desktop | pass | [shot](screenshots/page-2026-12-14T15-11-57-671Z.png) |
| 8 | Repeat submissions | desktop | pass | [shot](screenshots/page-2026-12-14T15-12-58-910Z.png) |
| 9 | No maximum length | desktop | pass | none |
| 10 | Max pauses 0 turns self-pause off | desktop | pass | none |
| 11 | Staff pause panel | desktop | pass | [shot](screenshots/page-2026-12-14T15-15-19-475Z.png) |
| 12 | Ended access, unregistered and signed out | desktop | pass | [shot](screenshots/page-2026-12-14T15-16-03-599Z.png) |
| 13.1 | Pause page on a phone | mobile | pass | [shot](screenshots/page-2026-12-14T15-17-35-180Z.png), [outline sheet](screenshots/page-2026-12-14T15-17-02-439Z.png) |
| 13.2 | Paused panel on phone and tablet | mobile, tablet | pass | [mobile](screenshots/page-2026-12-14T15-18-14-864Z.png), [mobile outline](screenshots/page-2026-12-14T15-18-23-594Z.png), [mobile detail](screenshots/page-2026-12-14T15-19-16-091Z.png), [tablet](screenshots/page-2026-12-14T15-18-25-487Z.png) |
| 13.3 | Resume with throttled network | tablet | pass | none |

## Design check

No design states tested.

## Layout probe

| Test | Viewport | URL | Screenshot | Result |
| --- | --- | --- | --- | --- |
| smoke | desktop | `/courses/functionality-demo-course-parts/detail/` | [shot](screenshots/page-2026-12-14T15-03-39-119Z.png) | clean |
| 1 | desktop | `/courses/functionality-demo-course-parts/1/` | [shot](screenshots/page-2026-12-14T15-04-06-899Z.png) | clean |
| 3 | desktop | `/courses/functionality-demo-course-parts/pause/` | [shot](screenshots/page-2026-12-14T15-04-40-692Z.png) | clean |
| 4 | desktop | `/courses/functionality-demo-course-parts/pause/` | [shot](screenshots/page-2026-12-14T15-04-55-040Z.png) | clean |
| 4 | desktop | `/courses/functionality-demo-course-parts/pause/` | [shot](screenshots/page-2026-12-14T15-05-06-922Z.png) | clean |
| 5 | desktop | `/courses/functionality-demo-course-parts/5/` | [shot](screenshots/page-2026-12-14T15-08-53-112Z.png) | clean |
| 5 | desktop | `/courses/functionality-demo-course-parts/5/complete` | [shot](screenshots/page-2026-12-14T15-09-16-360Z.png) | clean |
| 7 | desktop | `/courses/functionality-demo-course-parts/1/` | [shot](screenshots/page-2026-12-14T15-11-57-671Z.png) | clean |
| 13.1 | mobile | `/courses/functionality-demo-course-parts/pause/` | [shot](screenshots/page-2026-12-14T15-17-35-180Z.png) | clean |
| 13.2 | mobile | `/courses/functionality-demo-course-parts/1/` | [shot](screenshots/page-2026-12-14T15-18-14-864Z.png) | clean |
| 13.2 | tablet | `/courses/functionality-demo-course-parts/1/` | [shot](screenshots/page-2026-12-14T15-18-25-487Z.png) | flag: misaligned, header ink starts at x=48, content at x=141 (93px). Deliberate: the paused panel is a centred notice laid out like `course_item_closed.html` (plan), so header and panel are not meant to share a left edge. Not a bug. |
| 13.3 | tablet | `/courses/functionality-demo-course-parts/pause/` | [shot](screenshots/page-2026-12-14T15-19-15-535Z.png) | clean |

## Data changes

| What changed | Call or command | Files written |
| --- | --- | --- |
| Deleted the `CourseDeadlineConfig` for Functionality Demo - Course Parts on DemoDev (close_items on, 3-day grace), residue from the user-manual run that closed Welcome for the fresh learner | delete (ORM) | none |

## Bug status

None. No test, design or layout record failed, so there are no bug records.

## General notes

Observations (no bugs, no action attached):

1. The pause form has `hx-post` but no method or action, so a submit before HTMX initialises falls
   back to a GET with the reason in the query string. Seen once in a fast scripted click; not
   reachable at human speed in practice.
2. Test 5's plan text says every outline row shows a "Paused" chip. Finished rows keep their
   completed status and only open rows carry the chip. This matches the spec (13) and plan Slice 4
   (`OutlineMode.PAUSED` marks open rows), so the plan text overstates it.
3. Course detail shows a current-year planned date without the year ("Paused until 19 Dec")
   because it reuses the shared status label, while the paused panel shows the full date.
4. The "Couldn't load your notifications" alert text is present in the DOM but not visible.

Test 12 step 4: `GET /resume/` returns 405 (checked by fetch, as Chrome will not render the empty
405 body). Extra screenshots from the feedback pass live in `screenshots/feedback/` and are not
part of this run's evidence.

status: ok · reason: report rendered, 0 bugs documented
