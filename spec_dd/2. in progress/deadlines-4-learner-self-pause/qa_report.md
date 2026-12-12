# Frontend QA report: deadlines-4-learner-self-pause

## Methodology

Screenshots were collected into `spec_dd/2. in progress/deadlines-4-learner-self-pause/screenshots/`. Every image referenced below exists beside this report. The run did not abort at the smoke gate, so every step in `3. frontend_qa.md` was run, except the one noted under General notes (Test 7 step 5).

Tests ran on desktop (1920 wide), with mobile (375x812) and tablet (768x1024) passes for the pause form and the self-pause callout.

## Diff scoping

Class: FULL. Nothing was skipped.

Changed files that triggered it:

- `freedom_ls/deadlines/actions.py`
- `freedom_ls/deadlines/self_pause.py`
- `freedom_ls/learner_interface/forms.py`
- `freedom_ls/learner_interface/templates/learner_interface/course_detail.html`
- `freedom_ls/learner_interface/templates/learner_interface/partials/course_pause_control.html`
- `freedom_ls/learner_interface/templates/learner_interface/partials/course_pause_form.html`
- `freedom_ls/learner_interface/urls.py`
- `freedom_ls/learner_interface/views.py`
- `freedom_ls/learner_progress/queries.py`
- tests and `spec_dd` files

## Smoke gate

Outcome: pass. Pages loaded: `/` and `/courses/functionality-demo-course-parts/detail/`.

## Test results

| Test | Viewport | Result | Notes |
|---|---|---|---|
| 1 | desktop | pass | Default policy (no config row): no Pause course control, console POST to `/pause/` returns 422. |
| 2 | desktop | pass | Config row added: Learners may pause On, Max pauses 2, Max pause days 30. |
| 3 | desktop | fail | Pause course link is indented from the CTA (see B1). |
| 3.form | desktop | pass | Form opens in place, limits line, help texts, min and max dates correct, Cancel restores the link. |
| 3.cancel-console | desktop | fail | Console error on Cancel (see B2). |
| 4 | desktop | pass | Validation errors return 422 with the field and callout messages, values kept. |
| 5 | desktop | pass | Pause with no date: toast, callout and Resume course button. |
| 5.dashboard | desktop | pass | Dashboard eyebrow reads "PAUSED UNTIL 11 JAN 2027". |
| 6 | desktop | pass | Resume toast shows the deadline shift. |
| 7 | desktop | pass | After the limit is used, a muted "You have used all 2 of your pauses." replaces the control. Step 5 could not be run (see General notes). |
| 8 | desktop | pass | Two-tab races are handled with the error callout or a quiet redirect. |
| 9 | desktop | pass | Max pause days 0: no limit sentence, no max date. |
| 10 | desktop | pass | Max pauses 0: no control, POST returns 422. |
| 11 | desktop | pass | Educator-paused course shows no Resume or Pause control, and POST to `/resume/` returns 422. |
| 12 | desktop | pass | Cohort learner, no-registration learner, signed-out and GET-method cases all behave correctly. |
| 13.form | mobile | pass | Form fits at 375 wide. |
| 13.callout | mobile | pass | Callout and button fit. |
| 13.callout | tablet | pass | Callout and button fit. Resume button disables during the request. |

## Design check

No design states tested. The scratch records contain no `design` records.

## Bug B1: Pause course link is indented from the CTA button above it

Manifestations:

- test 3, desktop

![](screenshots/page-2026-12-12T20-48-56-837Z.png)

Expected: the link-styled "Pause course" control's text starts on the same left edge as the "Start course" button and the panel text (x=1209 at 1920 wide). Buttons line up with the text above them.

Actual: the control's text starts at x=1233, which is 24px in. The link-variant button keeps the button's horizontal padding.

## Bug B2: Cancel in the pause form logs an hx-disabled-elt console error

Manifestations:

- test 3.cancel-console, desktop (no screenshot, console error only)

Expected: clicking Cancel swaps the control back in with no console error.

Actual: the console shows `The selector "find button[type=submit]" on hx-disabled-elt returned no matches!`. The Cancel button's `hx-get` inherits `hx-disabled-elt` from the enclosing form. `find` resolves from the Cancel button, which contains no submit button.

## Layout probe

| Test | Viewport | URL | Screenshot | Result |
|---|---|---|---|---|
| 1 | desktop | /courses/functionality-demo-course-parts/detail/ | [screenshot](screenshots/page-2026-12-12T20-47-50-681Z.png) | clean |
| 3 | desktop | /courses/functionality-demo-course-parts/detail/ | [screenshot](screenshots/page-2026-12-12T20-48-56-837Z.png) | clean |
| 4 | desktop | /courses/functionality-demo-course-parts/detail/ | [screenshot](screenshots/page-2026-12-12T20-49-35-998Z.png) | clean |
| 5 | desktop | /courses/functionality-demo-course-parts/detail/ | [screenshot](screenshots/page-2026-12-12T20-50-36-801Z.png) | clean |
| 7 | desktop | /courses/functionality-demo-course-parts/detail/ | [screenshot](screenshots/page-2026-12-12T20-51-18-281Z.png) | clean |
| 11 | desktop | /courses/functionality-demo-course-parts/detail/ | [screenshot](screenshots/page-2026-12-12T20-53-03-917Z.png) | clean |
| 13.form | mobile | /courses/functionality-demo-course-parts/detail/ | [screenshot](screenshots/page-2026-12-12T20-53-54-751Z.png) | clean |
| 13.callout | mobile | /courses/functionality-demo-course-parts/detail/ | [screenshot](screenshots/page-2026-12-12T20-54-06-972Z.png) | clean |
| 13.callout | tablet | /courses/functionality-demo-course-parts/detail/ | [screenshot](screenshots/page-2026-12-12T20-54-13-458Z.png) | clean |

## Data changes

No data changes. No `data_change` records were written. For the record, the dev site deadline config row was created in Test 2 (through the admin) and edited back to Learners may pause On, Max pauses 2, Max pause days 30 after Tests 9 and 10. Test 7 step 5 also called `pause_course` from the shell, which added a pause on `qa_deadline_resumed`'s course progress.

## Bug status

| Bug | Title | Status |
|---|---|---|
| B1 | Pause course link is indented from the CTA button above it | **FIXED** (commit: b2a971240) |
| B2 | Cancel in the pause form logs an hx-disabled-elt console error | **FIXED** (commit: d67f3bfd9) |
| | Test run after the fixes: 3070 passed, 0 failed (learner_interface, qa_helpers, deployment) | **FIXED** |

## General notes

- Plan correction: the admin path in §0.4 is `/admin/freedom_ls_deadlines/sitedeadlineconfig/`. `/admin/deadlines/sitedeadlineconfig/` returns 404.
- Plan correction: Test 7 step 5's admin "Pause course" action does not exist. There is no change-page button or changelist action on course progress records, and no staff UI calls `pause_course`. It was checked through the service instead: `pause_course` with `demodev` as actor on `qa_deadline_resumed` succeeded as a 3rd pause, so staff are not held to the learner limits.
- Test 12: Chromium shows its own error page for the empty 405 body on GET `/resume/`. This is a browser rendering of the response, not an app fault.
- The collapsed Django Debug Toolbar tab overlaps the panel edge on mobile. It is dev tooling only.
- Screenshot `page-2026-12-12T20-49-25-739Z.png` was captured during Test 4 but is not referenced by any record.
- Test 5: the pause raised no notification. The two in the bell are `course.registered` notifications from the seed.

status: ok · reason: 2 bugs — 2 fixed, 0 unresolved; report rendered, screenshots verified
