# QA report: panel-framework-dialogs-without-javascript

## Methodology

Screenshots were collected into `spec_dd/2. in progress/panel-framework-dialogs-without-javascript/screenshots/`. Every image referenced in this report was checked with Glob and exists beside the report.

The JavaScript-off tests ran in a second browser context with JavaScript disabled, carrying the logged-in session. Screenshots from that context were written straight into the screenshot directory. The layout probe script needs JavaScript in the page. In the JavaScript-off context the layout records therefore come from a horizontal-overflow measurement (document scroll width against the viewport) and a visual review of each screenshot. Region flags were not measured there.

The JavaScript-on tests (5.1 to 5.5, 5.x-messages) ran in the normal context.

The smoke gate passed, so no steps were skipped because of it.

## Diff scoping

Class: `FULL`. Changed files that triggered it:

- `freedom_ls/educator_interface/templates/educator_interface/modal/*.html`
- `freedom_ls/educator_interface/panels/**`
- the django-panel-framework pin (`pyproject.toml`, `uv.lock`)
- tests

Nothing was skipped. All viewports and all sections ran.

## Smoke gate

Outcome: pass. Pages loaded: `/` and `/accounts/profile/personal-details`.

## Results

| Test | Viewport | Result | Note |
|---|---|---|---|
| 1.1-1.2 | desktop | pass | Remove picture is a link. Its href is the action URL with `next=/accounts/profile/personal-details`. |
| 1.3 | desktop | fail | Dialog opens correctly, but Tab leaves it for the site header and footer. See B1. |
| 1.4 | desktop | pass | Cancel returns to the exact page URL. The picture is still there. |
| 1.5 | desktop | pass | Header close is a link to the Personal details page. |
| 1.6 | desktop | pass | Confirm lands on Personal details with a full page load, initials shown and the "Profile picture removed" message. |
| 1.7 | mobile | pass | Bottom sheet, 375px wide, no overflow, focus on Cancel. |
| 1.3 | tablet | pass | Dialog centred at 512px wide, no overflow. |
| 2.1 | desktop | pass | Table has no filter or search, so sort (first name descending) and page 2 were used as state. |
| 2.2 | desktop | pass | Deactivate dialog names Liam Xaba over the same sorted page-2 rows. `next` carries the state. Focus on Cancel. |
| 2.3-validation | desktop | pass | Over-length reason answers 422 with the dialog open, "1 field to fix." and focus on the error summary. Cancel returns to the starting URL. |
| 2.3 | desktop | fail | Submitting for a registration deactivated meanwhile gives a bare 404, not a refusal in the dialog. See B2. |
| 2.4 | desktop | pass | Deactivating Jonah Visser answers 303 and returns to the starting URL. The row shows Inactive. No success message is set by the action. |
| 2.5 | desktop | pass | Reactivate dialog opens. Cancel returns to the exact starting URL. |
| 5.2 | desktop | fail | JavaScript on. Dialog opens in place and closes on success, but the table refresh loses sort and page. See B3. |
| 3.1 | desktop | pass | Change role to Cohort admin goes through the confirmation step and returns to the Settings tab URL. No message shown. |
| 3.2 | desktop | fail | Search lists matches as plain text that cannot be picked (B4). First steps open with no focus inside the dialog (B5). |
| 3.3 | desktop | pass | Move is disabled until a destination is chosen. "Show what changes" previews, then Move answers 303 and the membership changes. Return goes to the tab address. |
| 3.4 | desktop | pass | Change cohorts keeps the filtered table (`?staff-role=cohort_admin`) and lists both cohorts after. First step opens with no focus (B5). |
| 3.5 | desktop | pass | Cancel returns to the page with its query for each dialog tested. |
| 4.1-4.2 | desktop | pass | Preview opens the wide (1024px) dialog over the course outline, focus on the heading. |
| 4.3 | desktop | pass | Next and Previous are links and step between items over the same outline page. |
| 4.4 | desktop | pass | Quiz preview opens with settings shown. Next steps into Page 1. |
| 4.5 | desktop | pass | Header close returns to the exact outline URL. |
| 4.2 | mobile | pass | Full-width sheet, 375px wide, Previous and Next in the footer, no overflow. |
| 4.2 | tablet | pass | Preview dialog 707px wide inside the viewport, no overflow. |
| 5.1 | desktop | pass | JavaScript on. Remove picture opens in place, Cancel closes and restores focus, confirm removes the picture and shows the toast. |
| 5.3 | desktop | pass | JavaScript on. Escape with a typed reason shows "Discard changes?". Discard closes with the URL unchanged. |
| 5.4 | desktop | pass | JavaScript on. Quick view opens and Escape closes it. |
| 5.5 | desktop | pass | JavaScript on. Outline preview opens in place, Next and Previous step without a page load, Escape closes. |
| 5.x-messages | desktop | pass | JavaScript on. Change cohorts closes with 204 and shows no toast, so the missing message with JavaScript off matches existing behaviour. |
| 6.1-6.4 | desktop | pass | Hostile or missing `next` values (external URL, `//`, `/\`, `javascript:`, `../..`, other section, none) all fall back to the action's own page. A valid `next` with a query is kept. |
| 6.5 | desktop | pass | Reloading with the dialog open shows the same dialog. Nothing is submitted. |
| 6.6 | desktop | pass | Submit, Back, submit again answers 404 with no 500. |
| 6.7 | desktop | pass | Cohort viewer loading `add_learner` directly gets the 403 page. Pages he cannot see answer 404. |
| 6.8 | desktop | fail | Bulk "Add to cohort" confirmation opens correctly, but Tab reaches the site header and footer. Same cause as B1. |

### Screenshots

| Test | Screenshot |
|---|---|
| 1.1-1.2 | ![](screenshots/page-2026-12-16T05-55-01-449Z.png) |
| 1.3 desktop | ![](screenshots/page-2026-12-16T05-55-01-897Z.png) |
| 1.6 | ![](screenshots/page-2026-12-16T05-56-13-202Z.png) |
| 1.7 mobile | ![](screenshots/page-2026-12-16T05-56-00-066Z.png) |
| 1.3 tablet | ![](screenshots/page-2026-12-16T05-56-12-780Z.png) |
| 2.1 | ![](screenshots/page-2026-12-16T05-56-28-152Z.png) |
| 2.2 | ![](screenshots/page-2026-12-16T05-57-20-995Z.png) |
| 2.3-validation | ![](screenshots/page-2026-12-16T05-57-37-071Z.png) |
| 2.4 | ![](screenshots/page-2026-12-16T05-58-01-927Z.png) |
| 3.1 | ![](screenshots/page-2026-12-16T05-59-34-621Z.png) |
| 3.3 | ![](screenshots/page-2026-12-16T06-01-08-551Z.png) |
| 3.4 | ![](screenshots/page-2026-12-16T06-04-18-090Z.png) |
| 4.1-4.2 | ![](screenshots/page-2026-12-16T06-05-27-764Z.png) |
| 4.3 | ![](screenshots/page-2026-12-16T06-05-44-381Z.png) |
| 4.4 | ![](screenshots/page-2026-12-16T06-05-46-760Z.png) |
| 4.2 mobile | ![](screenshots/page-2026-12-16T06-05-49-673Z.png) |
| 4.2 tablet | ![](screenshots/page-2026-12-16T06-05-50-579Z.png) |
| 5.1 | ![](screenshots/page-2026-12-16T06-08-37-077Z.png) |
| 5.3 | ![](screenshots/page-2026-12-16T06-08-52-955Z.png) |
| 5.4 | ![](screenshots/page-2026-12-16T06-08-55-917Z.png) |
| 5.5 | ![](screenshots/page-2026-12-16T06-09-00-335Z.png) |
| 6.1-6.4 | ![](screenshots/page-2026-12-16T06-06-18-440Z.png) |
| 6.6 | ![](screenshots/page-2026-12-16T06-06-20-451Z.png) |
| 6.7 | ![](screenshots/page-2026-12-16T06-06-49-447Z.png) |

## Design check

No design states tested.

## B1: Site header and footer stay focusable behind a server-opened dialog

Manifestations:

- 1.3, desktop
- 6.8, desktop

![](screenshots/page-2026-12-16T05-55-01-897Z.png)
![](screenshots/page-2026-12-16T06-07-12-099Z.png)

Expected: with JavaScript off, the page behind a server-opened dialog cannot be tabbed into. Tab cycles inside the dialog only.

Actual: `main#interface-main` and the navigation dialog are inert. The site header (logo link, messages button, notifications button, user menu) and the footer links (Terms and Conditions, Privacy Policy) sit outside both and take focus on Tab. This happens on Personal details and on the educator Learners list's bulk confirmation.

## B2: A registration deactivated meanwhile answers a bare 404 instead of a refusal in the dialog

Manifestations:

- 2.3, desktop

![](screenshots/page-2026-12-16T05-57-41-192Z.png)

Expected: the page stays in the same state behind, the dialog stays open with a message saying the change was not made, and focus is on that message.

Actual: the deactivate action's row lookup only finds active registrations. Submitting the dialog for a registration another educator already deactivated answers 404, with or without JavaScript. The implementation plan left this lookup unchanged. QA test 6.6 accepts a "not available" page for a repeated submit.

## B3: With JavaScript on, a table loses its sort and page when a dialog's success refreshes it

Manifestations:

- 5.2, desktop

No screenshot was taken.

Expected: success closes the dialog and refreshes the table in place, keeping its state.

Actual: after a successful deactivation on the course learners table sorted and on page 2, the `registrationChanged` refresh re-fetches the panels without the table's own parameters. The URL loses its query and the table returns to page 1 in default order. The refresh code (`views._merge_current_url_state` in django-panel-framework) is unchanged by this branch. The JavaScript-off path keeps the state.

## B4: With JavaScript off, Add staff member lists search matches that cannot be picked

Manifestations:

- 3.2, desktop

![](screenshots/page-2026-12-16T05-59-51-798Z.png)

Expected: the matching people are listed and one can be picked to continue.

Actual: the noscript Search submit lists matches as plain "Name, email" text. Nothing in the list can be chosen. The person has to retype the full email address in the box and press Next.

## B5: Hand-written multi-step dialogs open with no focus inside them when JavaScript is off

Manifestations:

- 3.2, desktop
- 3.4, desktop

![](screenshots/page-2026-12-16T05-59-51-798Z.png)
![](screenshots/page-2026-12-16T06-04-18-090Z.png)

Expected: a server-opened dialog has exactly one autofocus: the error summary when there are errors, else the first field of a form dialog, else Cancel.

Actual: the Add staff member email and role steps and the Change cohorts first step open with focus on `<body>` and no autofocus element. These are hand-written templates under `freedom_ls/educator_interface/templates/educator_interface/modal/`. The package's own form and confirm dialogs, and these dialogs' confirmation steps, do take focus.

## Layout probe

Measured by horizontal overflow and visual review (JavaScript off), not by the probe script. No region flags were measured.

| Test | Viewport | URL | Screenshot | Result |
|---|---|---|---|---|
| 1.7 | mobile | `/accounts/profile/personal-details/__panels/profile-picture/__actions/remove_profile_picture` | ![](screenshots/page-2026-12-16T05-56-00-066Z.png) | clean |
| 1.3 | tablet | `/accounts/profile/personal-details/__panels/profile-picture/__actions/remove_profile_picture` | ![](screenshots/page-2026-12-16T05-56-12-780Z.png) | clean |
| 1.3 | desktop | `/accounts/profile/personal-details/__panels/profile-picture/__actions/remove_profile_picture` | ![](screenshots/page-2026-12-16T05-55-01-897Z.png) | clean |
| 3.1 | desktop | `/educator/organisations/demodev/cohorts/<pk>/__tabs/settings/__panels/staff/__actions/change_role` | ![](screenshots/page-2026-12-16T05-59-34-621Z.png) | clean |
| 3.2 | desktop | `/educator/organisations/demodev/staff/__actions/add_staff_member` | ![](screenshots/page-2026-12-16T05-59-51-798Z.png) | clean |
| 3.3 | desktop | `/educator/organisations/demodev/learners/<pk>/__tabs/overview/__panels/cohorts/__actions/move` | ![](screenshots/page-2026-12-16T06-00-52-084Z.png) | clean |
| 4.2 | desktop | `/educator/organisations/demodev/courses/<pk>/__tabs/content/__panels/content/__actions/preview_content` | ![](screenshots/page-2026-12-16T06-05-27-764Z.png) | clean |
| 4.2 | mobile | `/educator/organisations/demodev/courses/<pk>/__tabs/content/__panels/content/__actions/preview_content` | ![](screenshots/page-2026-12-16T06-05-49-673Z.png) | clean |
| 4.2 | tablet | `/educator/organisations/demodev/courses/<pk>/__tabs/content/__panels/content/__actions/preview_content` | ![](screenshots/page-2026-12-16T06-05-50-579Z.png) | clean |
| 6.8 | desktop | `/educator/organisations/demodev/learners/__actions/add_to_cohort` | ![](screenshots/page-2026-12-16T06-07-12-099Z.png) | clean |

## Data changes

| What changed | Made by | Files written |
|---|---|---|
| Seeded the empty dev database: `create_demo_data`, demo content, and the new `qa_create_dialogs_without_js_scenario` command (24 registered learners on "Functionality Demo - show end with Quiz", 2 cohort staff, 2 staff candidates, 1 plain learner, a profile picture for demodev) | `sdd:qa-data-helper` | `freedom_ls/qa_helpers/management/commands/qa_create_dialogs_without_js_scenario.py`, `.claude/agent-memory/sdd-qa-data-helper/reference_dialogs_without_js_scenario_command.md`, `.claude/agent-memory/sdd-qa-data-helper/MEMORY.md` |

## Bug status

| Bug | Title | Status |
|---|---|---|
| B1 | Site header and footer stay focusable behind a server-opened dialog | **FIXED** (commit: eb8c500dd), verified in the browser |
| B2 | A registration deactivated meanwhile answers a bare 404 instead of a refusal in the dialog | **FIXED** (commit: 5bbc9f3d0) — A registration deactivated meanwhile answers a bare 404 instead of a refusal in the dialog — after the fix: ![](screenshots/fixed/page-2026-12-17T03-40-50-149Z.png) |
| B3 | With JavaScript on, a table loses its sort and page when a dialog's success refreshes it | **FIXED** (commit: package 247e6ba, pinned in 69dff15c6) — With JavaScript on, a table loses its sort and page when a dialog's success refreshes it — after the fix: ![](screenshots/fixed/page-2026-12-17T03-40-30-709Z.png) |
| B4 | With JavaScript off, Add staff member lists search matches that cannot be picked | **FIXED** (commit: ecfe67aa6) — With JavaScript off, Add staff member lists search matches that cannot be picked — after the fix: ![](screenshots/fixed/page-2026-12-17T03-41-48-190Z.png) ![](screenshots/fixed/page-2026-12-17T03-42-11-922Z.png) ![](screenshots/fixed/page-2026-12-17T03-42-43-082Z.png) ![](screenshots/fixed/page-2026-12-17T03-42-45-102Z.png) |
| B5 | Hand-written multi-step dialogs open with no focus inside them when JavaScript is off | **FIXED** (commit: 65cb0e3e8), verified in the browser |
| — | With JavaScript off, the Search button in Add staff member sits flush against the email field | **FIXED** (commit: aa727dd5a) — With JavaScript off, the Search button in Add staff member sits flush against the email field — after the fix: ![](screenshots/fixed/page-2026-12-17T05-27-26-381Z.png) |
| — | Tests after the last fix | Passed: targeted run over aa727dd5a, 3940 passed, 0 failed, 0 skipped |

## General notes

- The course learners table has no filter or search, so Test 2 used sort and page as the table state.
- Test 2 step 3 as written (a refusal for a registration deactivated meanwhile) is bug B2. The validation-error path was tested with an over-length reason instead (record `2.3-validation`).
- Tomas Staffelbach's cohort role was changed to Cohort admin in test 3.1. It was changed back to Cohort viewer through the same dialog before test 6.7.
- The demodev profile picture was removed in test 1.6, uploaded again through the page for test 5.1, and removed again there.
- Observation, no action: with JavaScript off, a dialog opened from a default-tab address (for example `/learners/<pk>`) returns to that page's tab address (`/learners/<pk>/__tabs/overview`).
- Observation, no action: the reason field's `maxlength` stops a real browser reaching the over-length error.
- Observation, no action: mobile dialog buttons measured 32px tall in a mouse-pointer context.
- Missing success messages after Change role, Add staff member, Move, Change cohorts and Deactivate are already filed as a Decide item. JavaScript on shows none either. Pressing Enter in the Add staff member email box runs Search, not Next. This is also already filed as a Decide item.
- All referenced screenshot files exist. No references were dropped.

status: ok · reason: 5 bugs and 1 follow-up layout fix, all fixed and 0 unresolved; report rendered, screenshots verified
