# Frontend QA report: Inactivity auto exit

## Methodology

Screenshots were collected into `screenshots/` beside this report, and every image referenced below is expected to exist there. The plan in `3. frontend_qa.md` was run in a browser against the dev server, at desktop (1920px) for most tests, and at mobile (375px) and tablet (768px) for the responsive checks. The smoke gate passed, so no steps were skipped because of it.

## Diff scoping

Class: FULL. Changed files: templates, static JS and python under `freedom_ls/` (67 files). Nothing was skipped: the desktop, mobile and tablet passes all ran.

## Smoke gate

Outcome: pass. Pages loaded: `/` and `/courses/functionality-demo-presence-rule/1/`.

## Design check

no design states tested

## Bug B1: Warning dialog closes the desktop course outline column

Manifestations:
- 2.1-outline (desktop)
- 2.1 (desktop, layout probe)
- 5.1-5.4 (desktop)

Screenshots:

![](screenshots/page-2026-12-02T08-27-28-438Z.png)
![](screenshots/page-2026-12-02T08-28-08-020Z.png)
![](screenshots/page-2026-12-02T08-32-16-871Z.png)

Expected: at 1920px the course outline stays as a column beside the content while the presence warning shows and after it is dismissed. Only the mobile/tablet outline sheet (a modal side-panel dialog) is closed before the warning opens.

Actual: `presenceClock` closes every `dialog.side-panel-dialog[open]` before `showModal`. At desktop the always-open outline column is closed too and stays gone after the warning is dismissed. It was seen on "Start here" and on "Inherits the part rule".

## Bug B2: Back to an enforced page shows a cached copy the server never saw, so the clock is not enforced

Manifestations:
- 5.7 (desktop)

Screenshots: none.

Expected: pressing Back to an enforced topic loads it fresh from the server. The GET re-stamps `LastInteraction` with the page's rule, so the server can exit an idle learner.

Actual: Chromium serves the enforced topic from its HTTP cache on history navigation. No GET reaches the server (server log). The page shows a full clock, but `LastInteraction` holds no rule because the dashboard visit cleared it. When the countdown reaches zero, the auto-exit POST finds no snapshot for the placement and re-arms, so an idle learner is never exited. Enforced pages send no `Cache-Control: no-store` (curl shows only `Vary: Cookie`).

## Test results

All other tests passed (desktop unless noted).

| Test | Viewport | Result | Screenshot | Notes |
|---|---|---|---|---|
| 1.1 | desktop | pass | ![](screenshots/page-2026-12-02T08-32-16-871Z.png) | Notice reads "every 2 minutes 30 seconds" |
| 1.2 | desktop | pass | ![](screenshots/page-2026-12-02T08-25-47-609Z.png) | "every 45 seconds" |
| 1.3 | desktop | pass | ![](screenshots/page-2026-12-02T08-40-20-991Z.png) | Quiz start page notice "2 minutes 30 seconds" |
| 1.4, 1.4a | desktop | pass | | Rule-off and last topics: no notice, no clock element. Quiz complete page has neither |
| 1.5 | desktop | pass | | Fill page: no notice, clock carries data-form-page |
| 1.6 | mobile | pass | ![](screenshots/page-2026-12-02T08-52-11-836Z.png) | Notice wraps under the title, no horizontal scroll |
| 2.1 | desktop | pass | ![](screenshots/page-2026-12-02T08-27-28-438Z.png) | Dialog at about 25s: heading, "We'll sign you out in 0:20 unless you carry on.", counting down, button focused (outline column loss is B1) |
| 2.2 | desktop | pass | | aria-labelledby, aria-describedby and role=timer present |
| 2.3 | desktop | pass | | Pointer move already closes and resets. Focus returned to BODY, which held it before |
| 2.4 | desktop | pass | | Escape closed it, reopened 26s later |
| 2.5 | desktop | pass | | Pointer movement closed the dialog and reset the clock |
| 2.6 | desktop | pass | | Letter key closed it |
| 2.7 | mobile | pass | ![](screenshots/page-2026-12-02T08-52-44-650Z.png) | Dialog 19..356 of 375, button visible, no horizontal scroll |
| 2.7 | tablet | pass | ![](screenshots/page-2026-12-02T08-54-31-499Z.png) | Dialog 160..608 of 768, centred. Outline is a sheet at this width and stays closed |
| 2.8 | desktop | pass | | Console: only the pre-existing favicon.ico 404 and the known vendored admin unload violation |
| 3.1-3.4 | desktop | pass | | 90s of key presses: no dialog. 17 POSTs to /interaction, all 200, minimum gap 4.98s. Interval 45, then 150 after moving on |
| 4.1-4.5 | desktop | pass | ![](screenshots/page-2026-12-02T08-28-50-203Z.png) | "Signing you out." then login with `next`. Callout text exact, no toast |
| 4.6-4.8 | desktop | pass | | Anonymous at `/`. Sign-in lands in the course with no callout. One row client_countdown/logout/45 |
| 5.1-5.4 | desktop | pass | ![](screenshots/page-2026-12-02T08-33-18-403Z.png) | Dialog at 90s with "1:00" copy. One assertive announcement at 20s. Dashboard at 151s with callout, no toast |
| 5.5-5.6 | desktop | pass | | Link lands in the course. Callout gone on the next dashboard visit |
| 5.7 | desktop | FAIL | | See B2 |
| 5.8 | desktop | pass | | One row client_countdown/dashboard/150 |
| 6.1-6.7 | desktop | pass | | Server exits late returns to dashboard or login with callout. server_check row. Next visit shows the topic. `/courses/` exits likewise |
| 7.1-7.5 | desktop | pass | | Left via the header link, aged 900s: topic opens, no exit, no new row |
| 7.6 | desktop | pass | | Left for the rule-off topic, aged 900s, Previous: no exit, no callout |
| 8.1-8.3 | desktop | pass | | Next after aging: full-page dashboard with callout. Outline shows the topic In progress |
| 8.4-8.5 | desktop | pass | | Exit to dashboard. Resume shows page 1 with nothing saved |
| 9.1-9.3 | desktop | pass | ![](screenshots/page-2026-12-02T08-43-15-874Z.png) | Dialog at 91s with the unsaved-answers sentence. Exit with no beforeunload prompt |
| 9.4 | desktop | pass | | Start page offers Continue Form. Unsaved answer gone |
| 9.5 | desktop | pass | | Answer and Next reach page 2 with no exit. No dialog after 30s idle |
| 10.1-10.2 | desktop | pass | | Boosted Next to the inheriting topic, clock 150. No dialog at 62s |
| 10.3 | desktop | pass | | Rule-off topic idle 180s: no dialog and no requests |
| 10.4 | desktop | pass | | Notice shown, dialog 91s after arriving |
| 11.1-11.3 | mobile | pass | ![](screenshots/page-2026-12-02T08-52-44-650Z.png) | Warning opened as :modal with the sheet closed. After Escape no stuck backdrop, page usable |
| 12.1-12.4 | desktop | pass | | Tab 2 showed the dialog, its exit POST returned 200 with time left and it stayed on the topic. No new row |
| 13.1 | desktop | pass | | Timed quiz course: no notice, no clock element, no presence requests. Quiz countdown runs |
| 13.2 | desktop | pass | | `/educator/` and `/admin/` load with a lapsed record, no exit, no new row |
| 13.3-13.4 | desktop | pass | | Normal Sign Out shows the "You have signed out." toast, no presence callout |
| 13.5 | desktop | pass | ![](screenshots/page-2026-12-02T08-50-28-416Z.png) | Admin list: 8 rows, no add link. Detail read-only |
| 14.1-14.4 | desktop | pass | | Keys removed: no notice, clock or dialog. Restored with git checkout and content_save. demo_content git status clean |

## Layout probe

| Test | Viewport | URL | Screenshot | Result |
|---|---|---|---|---|
| 1.2 | desktop | /courses/functionality-demo-presence-rule/1/ | ![](screenshots/page-2026-12-02T08-25-47-609Z.png) | clean |
| 2.1 | desktop | /courses/functionality-demo-presence-rule/1/ | ![](screenshots/page-2026-12-02T08-28-08-020Z.png) | course outline sidebar region missing after the warning dialog opened (was present at load) (see B1) |
| 1.3 | desktop | /courses/functionality-demo-presence-rule/4/ | ![](screenshots/page-2026-12-02T08-40-20-991Z.png) | clean |
| 2.7 | mobile | /courses/functionality-demo-presence-rule/1/ | ![](screenshots/page-2026-12-02T08-52-44-650Z.png) | clean |
| 2.7 | tablet | /courses/functionality-demo-presence-rule/2/ | ![](screenshots/page-2026-12-02T08-54-31-499Z.png) | clean |

## Data changes

| What changed | Agent call or command | Files written |
|---|---|---|
| Registered demodev@email.com on "Functionality Demo - presence rule" via self_register (Learner 620a1d45, LearnerCourseRegistration 10d41c93, CourseProgress 626ff47c). Without a progress record no page is enforced | QA data helper agent, self_register | Database rows only, no files |
| Registered demodev@email.com on "Functionality Demo - timed quiz" via self_register. Test 13.1 needs the timed quiz open | QA data helper agent, self_register | Database rows only, no files |

## Bug status

- **FIXED** (commit: bcb6f8ca7) — B1: Warning dialog closes the desktop course outline column. Re-verified at 1920px: the outline column stays open while the warning shows and after it closes; at 375px the outline sheet still closes under the warning.
- **FIXED** (commit: c1343bd8e) — B2: Back to an enforced page shows a cached copy the server never saw. Re-verified: Back from the dashboard now requests the topic from the server and LastInteraction is re-stamped with the 150-second rule.

## General notes

- Tests 8.2 and 8.4 pressed Next with a script click, so no ping preceded it. This is intended to exercise the server check on a late post.
- Test 2.3: moving the pointer to the button already closes and resets the dialog, since a pointer move counts as an interaction. The button press itself was therefore not isolated.
- The vendored admin RelatedObjectLookups unload violation and the favicon.ico 404 appear in the console. Both are pre-existing and unrelated to this change.
- Aging the learner's clock (Tests 6, 7, 8, 13.2) and the content edit in Test 14 were done through shell commands, as the plan describes. Test 14 left `demo_content` clean.
- Untracked files `.claude/agent-memory/sdd-qa-data-helper/` changed during the run (data helper memory). They are unrelated to the product code.

status: ok · reason: 2 bugs — 2 fixed, 0 unresolved; report rendered, screenshots verified
