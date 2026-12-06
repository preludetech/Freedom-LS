# Frontend QA report: Minimum learning time

## Methodology

The run followed `3. frontend_qa.md` against the dev server in a browser at desktop width. Mobile (375 px) and tablet (768 px) passes were done for tests 1.5, 9.8 and 12.7. Screenshots were collected into `screenshots/` beside this report, and every image linked below exists there. Page snapshots (`.yml`) and console logs sit in the same folder. The run did not abort: the smoke gate passed, so every test section ran or was skipped for the reasons under General notes.

## Diff scoping

Class: **FULL**. Changed files that triggered it:

- templates and static files under `learner_interface` and `educator_interface`
- `learning_time.py`
- `presence.py`
- `views.py`
- `gather.py`
- `admin.py`
- migrations
- `demo_content/functionality_demo_minimum_learning_time/`

Nothing was skipped by scoping. Everything ran, including the mobile and tablet passes.

## Smoke gate

Outcome: **pass**. Pages loaded: `/` and `/courses/functionality-demo-minimum-learning-time/1/`. No failure URL or reason.

## Design check

no design states tested

## Bug B1: Learning-time sentence on a topic page is not aligned with the topic column

Manifestations:

- 1.2, desktop
- 3.6, desktop
- 8.3, desktop
- 1.5, tablet

Expected: the reason sentence and the idle line share the left edge of the topic title, body and footer bar (x=808 at 1920 px, x=48 at 768 px), directly above the footer.

Actual: they start at x=504 at 1920 px and x=24 at 768 px. The presence_clock root (class `contents`) and its `mt-8` wrapper sit in the wide `max-w-7xl` wrapper, outside the narrow column the topic and footer use. The quiz start page is aligned. Mobile at 375 px is aligned.

![](screenshots/page-2026-12-05T12-59-23-740Z.png)
![](screenshots/page-2026-12-05T13-09-14-203Z.png)
![](screenshots/page-2026-12-05T13-14-19-438Z.png)
![](screenshots/page-2026-12-05T13-26-23-919Z.png)

## Bug B2: Demo course intro says the clock never stops for inactivity

Manifestations:

- 0.course-intro, desktop

Expected: the course text says learning time only counts while the learner is active. The count stops after 150 s without activity even with no presence rule.

Actual: `demo_content/functionality_demo_minimum_learning_time/course.md` says "no page here has a presence rule, so the clock never stops for inactivity". The idle line seen in 3.6 shows this is wrong.

No screenshot.

## Bug B3: Demo topic Read sets its own estimated minimum

Manifestations:

- 12.read-minimum, desktop

Expected: only `part.yaml` of "Part ending in a quiz" sets `minimum_learning_estimated: true`. The topic Read sets no minimum of its own, so the part minimum is the only rule there.

Actual: `04. Part ending in a quiz/01. read/content.md` sets `minimum_learning_estimated: true`. Read therefore has a 14 s topic minimum of its own and gates its own Next. The educator list shows "Minimum 14 seconds". Its description says it "sets a part minimum through its own estimate", which misstates what a topic key does.

![](screenshots/page-2026-12-05T13-22-01-681Z.png)

## Layout probe

| Test id | Viewport | URL | Screenshot | Result |
|---|---|---|---|---|
| 1.2 | desktop | `/courses/functionality-demo-minimum-learning-time/1/` | ![](screenshots/page-2026-12-05T12-59-23-740Z.png) | misaligned: header ink starts at x=808, content at x=504 (-304px) |
| 3.6 | desktop | `/courses/functionality-demo-minimum-learning-time/1/` | ![](screenshots/page-2026-12-05T13-09-14-203Z.png) | misaligned: the learning-time sentences start at x=504, the topic title, body and footer at x=808 |
| 8.3 | desktop | `/courses/functionality-demo-minimum-learning-time/4/` | ![](screenshots/page-2026-12-05T13-14-19-438Z.png) | misaligned: learning-time sentence starts at x=504, Previous button and title at x=808 |
| 9.2 | desktop | `/courses/functionality-demo-minimum-learning-time/6/` | ![](screenshots/page-2026-12-05T13-15-24-822Z.png) | clean |
| 12.1 | desktop | `/educator/organisations/demodev/learners/<pk>/__tabs/courses` | ![](screenshots/page-2026-12-05T13-22-01-681Z.png) | clean |
| 12.7 | mobile | `/educator/organisations/demodev/learners/<pk>/__tabs/courses` | ![](screenshots/page-2026-12-05T13-22-29-664Z.png) | clean |
| 1.5 | mobile | `/courses/functionality-demo-minimum-learning-time/1/` | ![](screenshots/page-2026-12-05T13-26-18-802Z.png) | clean |
| 1.5 | tablet | `/courses/functionality-demo-minimum-learning-time/1/` | ![](screenshots/page-2026-12-05T13-26-23-919Z.png) | misaligned: header ink starts at x=48, content at x=24 (-24px) |
| 9.8 | mobile | `/courses/functionality-demo-minimum-learning-time/6/` | ![](screenshots/page-2026-12-05T13-27-31-042Z.png) | clean |
| 9.8 | tablet | `/courses/functionality-demo-minimum-learning-time/6/` | ![](screenshots/page-2026-12-05T13-27-37-026Z.png) | clean |

## Data changes

The scratch records name no agent call or command beyond the data-helper work described, so that column says so.

| What changed | Agent call or command | Files written |
|---|---|---|
| Created a Learner (organisation DemoDev) for demodev@email.com and a LearnerCourseRegistration on Functionality Demo - minimum learning time | data helper (not recorded) | none |
| Deleted demodev@email.com CourseProgress for the minimum learning time course to reset the record (repeated between tests) | data helper (shell) | none |
| Temporarily set Topic Explicit minimum `minimum_learning_minutes` to 5 to observe the idle line; restored to 1 afterwards | data helper (shell) | none |
| Loaded a scratch course QA one-topic minimum (one topic, `minimum_learning_minutes: 1`) from the scratchpad and registered demodev@email.com on it | data helper (content load) | none |
| Created then ended a CoursePause on demodev@email.com minimum learning time record | data helper (shell) | none |
| Deactivated then reactivated demodev@email.com registration on the minimum learning time course | data helper (shell) | none |
| Registered another DemoDev learner on Functionality Demo - timed quiz for the no-recording-course check | data helper (shell) | none |
| Registered demodev@email.com on the presence rule, timed quiz and reference material demo courses | data helper (shell) | none |
| Loaded a copy of the demo content with every minimum key removed for Test 15, then restored with `content_save ./demo_content` (with `--allow-course-retire`, which retired the scratch course) | data helper (`content_save`) | none recorded |

## Bug status

- **FIXED** (commit: cce233b6f) — B1 Learning-time sentence on a topic page is not aligned with the topic column. Re-verified: the sentence's left edge matches the title at 1920, 768 and 375 px.
- **FIXED** (commit: f6d717036) — B2 Demo course intro says the clock never stops for inactivity. Re-verified: the intro now says learning time only counts while you're active, and no page signs you out or shows a presence dialog.
- **FIXED** (commit: 4b5d7c0f2) — B3 Demo topic Read sets its own estimated minimum. Re-verified after reloading the content: Read has no minimum of its own, and the part minimum equals Read's estimate (20 s).
- **FIXED** (commit: 355da540d) — test run after the fixes: test_minimum_learning_time_flow.py::test_the_page_counts_down_idles_and_opens_next_when_the_server_confirms (the alignment check now waits for the outline to re-dock after a resize)
- **FIXED** (commit: 6bbb801f7) — Learning-time durations of a minute or more dropped their seconds ("You have 1 minute of 1 minute" with 13 s left). Below an hour they now show minutes and seconds — after the fix: ![](screenshots/fixed/page-2026-12-06T11-40-35-639Z.png) ![](screenshots/fixed/page-2026-12-06T11-40-53-585Z.png) ![](screenshots/fixed/page-2026-12-06T11-41-09-450Z.png)

## General notes

Passed with no issue: tests 1.1, 1.3, 1.4, 1.6, 2, 3.1-3.3, 3.5, 4, 5, 6, 7.1-7.2, 8, 9, 10, 11, 12.1-12.9, 13, 14 (except 14.4), and 15 (except 15.3).

Not tested:

- **7.3** skipped. The clip is a one-second pronunciation button, so playing it and idling 20 s shows nothing beyond the idle behaviour checked in 3.5 and 3.6.
- **14.4** partial. The presence rule course's quiz sits behind locked items, so its fill pages were not reached. No `learning_seconds` was written on the presence rule, timed quiz or reference courses. Form-page crediting is covered by `test_form_minimum_learning_time.py`.
- **15.3** skipped. After the record reset the quiz placement was locked behind earlier items, so its start page was not reached in the stripped state. The no-minimum quiz gate is covered by `test_form_minimum_learning_time.py`.

Difficulties and tangential observations:

- Test 3.6 needed the Explicit minimum raised to 5 minutes temporarily, because every demo minimum is under the 150 s idle allowance. It was restored to 1.
- Test 10 needed a scratch one-topic course, because the demo course ends in the quiz. No automated test covers the "Finish Course" wording.
- With an 88 s minimum the sentence read "You have 1 minute of 1 minute" while 13 s were still left. Decided after QA: durations below an hour now show minutes and seconds (fixed in 6bbb801f7, see Bug status).
- Test 3.1-3.3: Estimated minimum (88 s) opened before the 150 s idle allowance ran out, as the plan allows.
- Console: the only errors seen were a 403 from a QA fetch without a CSRF header, a missing favicon, and Django admin's own RelatedObjectLookups unload policy warning. None come from this branch.
- No page in the demo course showed "Are you still there?", as the test plan expects. The wrong claim fixed in B2 was that the clock never stops for inactivity.

status: ok · reason: 4 bugs — 4 fixed, 0 unresolved; report rendered, screenshots verified
