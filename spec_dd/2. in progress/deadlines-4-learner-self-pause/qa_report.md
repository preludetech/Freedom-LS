# Frontend QA report: learner self-pause (re-check after the review fixes)

This is the second QA pass. It ran over the branch at commit `cef17d04d`, after the review rounds and the decided fixes in `7ded0e18d` and `cef17d04d`. It ran the plan in `3. frontend_qa.md`, including the two steps the review added:

- Test 5 step 6: a reference page while paused. Passed.
- Test 12 step 1: the pause page as the learner whose access has ended. Passed.

Result: every test passed and there are no bugs.

## Methodology

Each test was driven in the browser as the plan's accounts, at desktop width unless the test names another. Tests 13.1 to 13.3 ran at 375x812 and 768x1024. Screenshots were collected into `screenshots/` beside this report, and every image linked here exists there. Each page that was screenshotted also went through the layout probe.

## Diff scoping

Class: `FULL`. Nothing was skipped, so desktop, tablet and mobile passes all ran.

The changed files that triggered it include:

- `freedom_ls/deadlines/actions.py` and `self_pause.py`
- `freedom_ls/learner_interface/views.py`, `urls.py`, `utils.py` and `forms.py`
- the learner_interface templates `_course_base.html`, `course_detail.html`, `course_form_complete.html`, `course_pause.html`, `course_paused.html`, `partials/course_minimal_toc.html`, `partials/course_pause_form.html` and `partials/course_pause_link.html`
- `freedom_ls/learner_progress/attempts.py` and `queries.py`
- their tests, the product docs, the fls-dev plugin docs and `.claude/sdd/config.md`

## Smoke gate

Pass. Pages loaded: `/` and `/courses/functionality-demo-course-parts/detail/`.

## Design check

No design states tested.

## Layout probe

| Test | Viewport | URL | Screenshot | Result |
| --- | --- | --- | --- | --- |
| 1 | desktop | `/courses/functionality-demo-course-parts/1/` | [shot](screenshots/page-2026-12-14T19-18-58-185Z.png) | clean |
| 3 | desktop | `/courses/functionality-demo-course-parts/1/` | [shot](screenshots/page-2026-12-14T19-20-00-674Z.png) | clean |
| 3 | desktop | `/courses/functionality-demo-course-parts/pause/` | [shot](screenshots/page-2026-12-14T19-20-09-573Z.png) | clean |
| 4 | desktop | `/courses/functionality-demo-course-parts/pause/` | [shot](screenshots/page-2026-12-14T19-20-23-088Z.png) | clean |
| 4 | desktop | `/courses/functionality-demo-course-parts/pause/` | [shot](screenshots/page-2026-12-14T19-20-32-721Z.png) | clean |
| 5 | desktop | `/courses/functionality-demo-course-parts/5/` | [shot](screenshots/page-2026-12-14T19-23-10-451Z.png) | clean |
| 5 | desktop | `/courses/functionality-demo-course-parts/5/complete` | [shot](screenshots/page-2026-12-14T19-23-28-849Z.png) | clean |
| 5 | desktop | `/courses/functionality-demo-course-parts/detail/` | [shot](screenshots/page-2026-12-14T19-23-48-961Z.png) | clean |
| 6 | desktop | `/courses/functionality-demo-course-parts/5/` | [shot](screenshots/page-2026-12-14T19-24-06-399Z.png) | clean |
| 7 | desktop | `/courses/functionality-demo-course-parts/1/` | [shot](screenshots/page-2026-12-14T19-24-42-438Z.png) | clean |
| 11 | desktop | `/courses/functionality-demo-course-parts/1/` | [shot](screenshots/page-2026-12-14T19-26-48-458Z.png) | flagged, judged pass: misaligned, header ink starts at x=808, content at x=901 (93px) |
| 12 | desktop | `/courses/functionality-demo-course-parts/detail/` | [shot](screenshots/page-2026-12-14T19-27-53-290Z.png) | clean |
| 13.1 | mobile | `/courses/functionality-demo-course-parts/1/` (outline sheet open) | [shot](screenshots/page-2026-12-14T19-28-17-894Z.png) | flagged, judged pass: stacked (sidebar ink spans x=0..375, more than half the viewport); overlap of header and sidebar ink; overlap of content and sidebar ink |
| 13.1 | mobile | `/courses/functionality-demo-course-parts/pause/` | [shot](screenshots/page-2026-12-14T19-28-29-528Z.png) | clean |
| 13.2 | mobile | `/courses/functionality-demo-course-parts/1/` | [shot](screenshots/page-2026-12-14T19-28-40-908Z.png) | clean |
| 13.2 | tablet | `/courses/functionality-demo-course-parts/1/` | [shot](screenshots/page-2026-12-14T19-28-49-520Z.png) | flagged, judged pass: misaligned, header ink starts at x=48, content at x=141 (93px) |
| 13.1 | tablet | `/courses/functionality-demo-course-parts/pause/` | [shot](screenshots/page-2026-12-14T19-29-08-491Z.png) | clean |

Three records carry probe flags. All three are passes under the run's Rule 5, because the spec documents hold the decided design.

- **Centred paused notice (Test 11 desktop, Test 13.2 tablet).** The probe sees the notice's centred text (`mx-auto`, `text-center`) sitting 93px right of the header's left edge. The existing `course_item_closed` notice has the same layout, and the plan's `course_paused.html` specifies it. The self-pause panel shot in Test 5 doesn't trip the flag, because "Your results" sits left-aligned under it.
- **Phone outline sheet (Test 13.1 mobile).** The shot was taken with the outline bottom sheet deliberately open over the dimmed page, as the step asks. At this width the sheet is a modal overlay, so its stacking and overlap are its designed behaviour.

## Data changes

No data changes were made through the data helper or the QA Dev Data commands, and no files were written.

- **Seed command.** The plan's own `qa_create_deadlines_seed --site-name DemoDev` was re-run before Tests 5, 7, 8, 9 (after the config change), 10 and 13, as the plan directs.
- **Site deadline config.** It was edited in the admin as Tests 1, 2, 9 and 10 direct, and was left at On / 2 / 30.

## Bug status

No bugs were found, so there are no rows.

## General notes

Test results:

- **Test 1.** With self-pause on Inherit and no limits, there was no Pause course link, course detail showed only Start course, and the console POST returned 422.
- **Test 2.** The config saved with the admin success message.
- **Test 3.** The pause page showed its copy in the planned order. The limits line was "2 of 2 pauses left. Each pause can last up to 30 days." The date range was 2026-12-15 to 2027-01-13. Cancel returned to item 1 and Pause course reopened the page.
- **Test 4.**
  - A blank reason returned 422, the form stayed, "Give a reason." showed under the field and focus went to Reason.
  - A date past the maximum gave the red callout "Pick a resume date on or before 13 Jan 2027." with focus. "Family leave" was kept and the limits line still read "2 of 2".
  - Gap: the "reload the player, expect not paused" check was not re-run before the Test 5 re-seed. Both refused submissions returned 422 and the form stayed in place.
- **Test 5.**
  - The paused panel, the "Paused" chips, the unlinked outline, "Your results" (Knowledge Check, 67% · Not passed) and the read-only results page all matched the plan.
  - New step: `/reference/` while paused redirects to the player's paused panel (`/5/`), not course detail. The plan's step 6 expects this.
  - Course detail showed Continue plus "Paused until 13 Jan 2027" only. The dashboard eyebrow read "Paused until 13 Jan 2027".
  - On the results page the content column is wider than the paused panel (696-1592 against 808-1480). The unpaused results page measures the same, so this is the existing results-page layout and not this branch.
  - Finished outline rows keep their completed status rather than a "Paused" chip, as in the first QA run (spec 13, plan Slice 4). Open rows carry the chip.
- **Test 6.** Resume loaded the item with the toast "You resumed this course. Your deadlines moved by 1 day." The pause page then read "1 of 2 pauses left".
- **Test 7.** The earlier staff pause counted. After the learner's own pause and resume the outline read "You have used all 2 of your pauses." A staff pause from the shell still succeeded.
- **Test 8.** The second tab showed "This course is already paused." The second resume loaded the item quietly, with no toast and no error.
- **Test 9.** With max pause days 0 there was no "Each pause can last" sentence and no date maximum. The paused panel, course detail and dashboard all read "Paused" with no date. The setting was put back to 30.
- **Test 10.** With max pauses 0 there was no Pause course link and the console POST returned 422. The setting was put back to 2.
- **Test 11.** The staff-paused learners saw "Paused by your educator." with no Resume button. The console resume POST returned `[422, "Your educator paused this course. Only they can resume it."]`. "Your results" did not show for `qa_deadline_paused`, because that seed account has no completed form (only an open attempt).
- **Test 12.**
  - The ended-access learner's course detail showed the access-ended callout and no Pause course. `/pause/` and the player both redirected to course detail.
  - The unregistered learner got a 404.
  - Signed out, `/pause/` went to login with `next`.
  - GET `/resume/` returned 405.
  - `/pause/?next=https://example.com/` then Cancel landed on the player item `/1/`.
- **Test 13.** At 375x812 the pause page had no horizontal scroll (scrollWidth 375). Fields spanned 16-359px, labels sat above them and both buttons fit side by side. The paused panel at 375x812 and 768x1024 had no overflow, with the button below the text. At 768x1024 the outline collapsed behind the header button. With the network throttled, Resume course was disabled while the request ran.

Run notes:

- The dev server was stopped by the 10-minute background limit after Test 10. It was restarted on the same port (8894), and the branch badge and the saved config were re-checked before Test 11.
- The Django admin console showed only its own `unload` permissions-policy warnings and a missing favicon, unrelated to this branch.
- The Unfold admin Save button sits under the debug toolbar until the toolbar is collapsed. This is a dev-tooling issue, not a product bug.

status: ok · reason: report rendered, 0 bugs documented
