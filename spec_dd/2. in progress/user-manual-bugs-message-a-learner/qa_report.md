# QA report: header menus open on top of the quick view

All 9 tests passed. No bugs were found.

## Methodology

- The dev server ran on port 8762 and served this branch (the badge confirmed it). The QA admin was logged in.
- The branch was rebased onto main just before the run.
- Screenshots were collected into `spec_dd/2. in progress/user-manual-bugs-message-a-learner/screenshots/`. Every image referenced below exists beside this report.
- Viewports: desktop 1280x800, phone 390x844 (also 375x812), tablet 768x1024, and 1920x1080 for a repeat of Test 1.

## Diff scoping

Class: **FULL**. The changed files that triggered it:

- `claude_plugins/fls-dev/skills/alpine-js/SKILL.md`
- `freedom_ls/base/static/base/js/alpine-components.js`
- `freedom_ls/base/templates/cotton/dropdown-menu.html`
- `freedom_ls/base/templates/partials/header_bar.html`
- `freedom_ls/base/templates/partials/header_bar_user_menu.html`
- `freedom_ls/comms/static/comms/js/alpine-components.js`
- `freedom_ls/comms/templates/comms/partials/messages_button.html`
- `freedom_ls/comms/templates/comms/partials/notification_bell.html`
- tests and spec files

Nothing was skipped. Desktop, tablet and mobile passes all ran.

## Smoke gate

Pass. Pages loaded: `/` and `/educator/organisations/demodev/learners`.

## Design check

No design states tested. No test names a design screenshot, so no `design` records exist.

## Test results

| Test | Viewport | Result | Screenshot |
|---|---|---|---|
| 1 Messages panel above quick view | desktop | pass | ![](screenshots/page-2026-12-09T18-14-56-776Z.png) |
| 1 (repeat at 1920x1080) | desktop | pass | ![](screenshots/page-2026-12-09T18-24-41-245Z.png) |
| 2 Bell panel and account menu above quick view | desktop | pass | ![](screenshots/page-2026-12-09T18-15-14-435Z.png) ![](screenshots/page-2026-12-09T18-15-31-053Z.png) |
| 3 Escape closes only the top layer | desktop | pass | ![](screenshots/page-2026-12-09T18-15-58-593Z.png) ![](screenshots/page-2026-12-09T18-16-09-151Z.png) |
| 4 Phone layout | mobile | pass | ![](screenshots/page-2026-12-09T18-16-35-023Z.png) ![](screenshots/page-2026-12-09T18-16-54-000Z.png) ![](screenshots/page-2026-12-09T18-17-05-382Z.png) |
| 5 Resizing with a panel open | desktop | pass | none |
| 5 (768x1024 step) | tablet | pass | ![](screenshots/page-2026-12-09T18-17-41-307Z.png) |
| 6 Panels without a quick view | desktop | pass | ![](screenshots/page-2026-12-09T18-18-59-351Z.png) |
| 7 Failed panel load | desktop | pass | ![](screenshots/page-2026-12-09T18-19-19-030Z.png) |
| 8 Other dropdowns unchanged | desktop | pass | ![](screenshots/page-2026-12-09T18-21-48-031Z.png) ![](screenshots/page-2026-12-09T18-20-59-426Z.png) |
| 8 Other dropdowns unchanged | mobile | pass | ![](screenshots/page-2026-12-09T18-22-11-060Z.png) |
| 9 Learner interface header | desktop | pass | none |
| 9 Learner interface header | mobile | pass | ![](screenshots/page-2026-12-09T18-24-26-351Z.png) |

Details per test:

- **Test 1**
  - The Messages panel's right edge (1152) matches the button's right edge. It sits 8px below the button, is 384px (24rem) wide, and has a 1px border, an 8px radius and a shadow.
  - Every sampled point, and **See all messages**, hit-tests to the panel. The quick view stayed open. **See all messages** loads `/messages/`.
  - The 1920x1080 repeat gave the same result, with scrollWidth 1920.
- **Test 2**
  - The bell panel opens over the quick view, with right edges aligned at 1200 and an 8px gap. **See all** is visible and on top.
  - Clicking Messages closes the bell and opens Messages. Clicking the avatar closes Messages and opens the account menu right-aligned under the avatar, with Account, Educator Interface, Admin Panel and Sign Out all on top of the drawer.
  - Hovering Sign Out changes its background to rgb(243,244,246). A click on an empty part of the page closes the menu and the quick view stays open.
- **Test 3**
  - Escape closes the Messages panel and the bell panel, and focus lands on the trigger with a visible focus ring. The quick view stays open, and a second Escape closes it.
  - The account menu opens via Tab and Enter with focus on Account. ArrowDown moves focus to Educator Interface. Escape closes the menu, focus returns to the avatar, and the quick view stays open.
- **Test 4**
  - At 390x844 the quick view is a bottom sheet (y 422, h 422). Both panels fill 390x844 with every sampled point on top, and the close control and **See all messages** are reachable.
  - After each close (close control, then Escape) the sheet came back identical: same learner, y 422, h 422, scrollTop 0.
  - The account menu sits at 214-374 x 64-230, inside the viewport, with all four items on top. scrollWidth stayed 390 throughout.
  - At 375x812 both panels fill the screen and scrollWidth is 375.
  - The plan's step "close the panel with its trigger" does not fit the phone layout. The full-screen panel covers its header trigger, so the panel's own close control was used. This is the plan's wording not fitting the layout, not a failure.
- **Test 5**
  - At 1280x800 the Messages panel sits at x 768 with its right edge matching the button and an 8px gap.
  - Narrowed to 390, it switches to full screen (0,0 390x800). Widened back to 1280, it returns to x 768 with the right edges aligned.
  - At 768x1024 the Messages panel is at 264-648 and the bell panel at 312-696. Each is under its button with an 8px gap and fully inside the viewport. scrollWidth is 768, and only one panel is open at a time.
- **Test 6**
  - Rapid clicking on each button ends in the state of the last click, and `aria-expanded` matches. The filled icon shows only while the panel is open, for both the Messages and bell icons.
  - Opening Messages shows "Loading..." with `aria-busy`, then the rows. The fade uses a 0.15s opacity transition (0.74 mid-open, 0.43 mid-close) and then `display: none`.
  - Step 3 (bell row action) did not apply: all notifications were read, "Mark all as read" was disabled, and no row action was offered.
  - The account menu closes on a 300px wheel scroll. The console shows 0 errors and no `InvalidStateError`.
- **Test 7**
  - With `/notifications/panel/` routed to a 500, the open bell panel shows "Couldn't load your notifications." and **Try again**.
  - After removing the failure and clicking **Try again**, the list loaded in the same panel. A 5ms poller and a toggle listener never saw the panel close.
  - The only console errors were the two the forced 500 produced.
- **Test 8**
  - The Learners, Cohorts, Staff and Courses tables have no three-dots row menu. The selection bar's **More actions** menu (`panel-dropdown-menu`) stood in. It opens under its trigger with right edges aligned, a border and a shadow, is not a popover (unchanged), and Escape closes it.
  - With a quick view open, the **More actions** trigger is reachable and its menu opens beside the drawer as before.
  - The organisation switcher at 1280x800 opens below its trigger (24,173 206x201) and closes on Escape.
  - At 390x844 the table Sort menu opens below its trigger (8-232) and Escape closes it. The organisation switcher opens in flow inside the navigation sheet (17-373). scrollWidth is 390.
- **Test 9**
  - On the admin's learner dashboard (`/`) and a course page (`/courses/content-widgets-demo-reference/1/`) at 1280x800, Messages (768,66, 384 wide) and the bell (816,66, 384 wide) open under their buttons with right edges aligned and an 8px gap. Every sampled point is on top and **See all** is in view. The account menu sits at 1088-1248 x 66-232.
  - All three close on Escape and on a click elsewhere. There were no page errors.
  - At 390x844, Messages and the bell fill 390x844. They close on Escape and on their close control; a click elsewhere is impossible with a full-screen panel. The account menu sits at 214-374 x 64-230, inside the viewport, and closes on Escape and on a click elsewhere. scrollWidth is 390.

## Layout probe

| Test | Viewport | URL | Screenshot | Result |
|---|---|---|---|---|
| 1 | desktop | /educator/organisations/demodev/learners | ![](screenshots/page-2026-12-09T18-14-56-776Z.png) | clean |
| 3 | desktop | /educator/organisations/demodev/learners | ![](screenshots/page-2026-12-09T18-15-58-593Z.png) | clean |
| 4 | mobile | /educator/organisations/demodev/learners | ![](screenshots/page-2026-12-09T18-17-05-382Z.png) | clean |
| 5 | tablet | /educator/organisations/demodev/learners | ![](screenshots/page-2026-12-09T18-17-41-307Z.png) | clean |
| 6 | desktop | / | ![](screenshots/page-2026-12-09T18-18-59-351Z.png) | clean |
| 7 | desktop | / | ![](screenshots/page-2026-12-09T18-19-19-030Z.png) | clean |
| 8 | desktop | /educator/organisations/demodev/learners | ![](screenshots/page-2026-12-09T18-21-48-031Z.png) | clean |
| 9 | mobile | /courses/content-widgets-demo-reference/1/ | ![](screenshots/page-2026-12-09T18-24-26-351Z.png) | clean |

## Data changes

No data changes.

## Bug status

No bugs.

## General notes

### Observations

- In Test 8, the Status and Add filter chips on the Learners page are native `<details>` disclosures from the panel-framework package. They open under their chips but do not close on Escape or on a click elsewhere. This branch does not touch them and the package has no Escape handler for them. It is pre-existing behaviour outside this branch, so it is not a bug here.

### Not tested, and difficulties

- Test 6 step 3 (a bell row action) was not exercised, because no notification offered one (see Test 6 above).
- Test 5's resize steps and Test 9's desktop pass have no screenshot. Their measurements are in the notes above.
- The capture check passed: the first screenshot was written to `qa-screenshots/` with no bytes returned.

status: ok · reason: report rendered, 0 bugs documented
