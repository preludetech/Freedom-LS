# QA report: header menus open on top of the quick view

## Methodology

Tests followed `3. frontend_qa.md`, driven in a browser at desktop (1280x800), tablet (768x1024) and phone (390x844). Screenshots were collected into `screenshots/` beside this report, and every image referenced below exists there. Test 8.3 was skipped (see General notes). Everything else ran. Result: 1 failing test (6.2), 1 bug (B1), fixed on this branch.

## Diff scoping

Class: **FULL**. Changed files that triggered it:

- `freedom_ls/base/static/base/js/alpine-components.js`
- `freedom_ls/base/templates/cotton/dropdown-menu.html`
- `freedom_ls/base/templates/partials/header_bar.html`
- `freedom_ls/base/templates/partials/header_bar_user_menu.html`
- `freedom_ls/comms/static/comms/js/alpine-components.js`
- `freedom_ls/comms/templates/comms/partials/messages_button.html`
- `freedom_ls/comms/templates/comms/partials/notification_bell.html`
- plus tests and spec docs

Nothing was skipped by scoping. Every pass ran, including mobile and tablet.

## Smoke gate

Outcome: **pass**. Pages loaded: `/` and `/educator/organisations/demodev/learners`.

## Test results

| Test | Viewport | Result | Screenshot | Notes |
|---|---|---|---|---|
| 0.capture | desktop | pass | ![](screenshots/page-2026-12-09T10-55-05-590Z.png) | Capture check. |
| 1 | desktop | pass | ![](screenshots/page-2026-12-09T10-57-16-327Z.png) | Messages panel is 384px wide, 8px below the button, right-aligned, over the quick view. Quick view stayed open. **See all messages** loads `/messages/`. |
| 2.1 | desktop | pass | ![](screenshots/page-t2-bell.png) | Bell panel over the quick view, **See all** clickable. |
| 2.2 | desktop | pass | none | Opening Messages closed the bell panel. |
| 2.3-2.4 | desktop | pass | ![](screenshots/page-2026-12-09T10-57-42-488Z.png) | Account menu opens over the quick view. All items are hittable and Sign Out shows hover. |
| 2.5 | desktop | pass | none | Click elsewhere closed the menu. Quick view stayed open. |
| 3.1-3.2 | desktop | pass | none | First Escape closed the panel with focus on the Messages button. Second Escape closed the quick view. |
| 3.3 | desktop | pass | none | Same for the bell. |
| 3.4 | desktop | pass | ![](screenshots/page-t3-account-keyboard.png) ![](screenshots/page-2026-12-09T10-58-15-946Z.png) | Keyboard path works and focus returns to the avatar. No console errors. |
| 4.1 | mobile | pass | ![](screenshots/page-t4-sheet.png) | Bottom sheet. |
| 4.2-4.3 | mobile | pass | ![](screenshots/page-t4-msg.png) | Full-screen panel. The sheet is restored unchanged. The panel covers its trigger, so the first close used the panel's own close button. |
| 4.4 | mobile | pass | ![](screenshots/page-t4-bell.png) | Same as the Messages panel. |
| 4.5-4.6 | mobile | pass | ![](screenshots/page-2026-12-09T10-58-44-935Z.png) | Account menu inside the viewport. No horizontal scroll. |
| 5.1 | mobile | pass | ![](screenshots/page-t5-narrowed.png) | Panel became full screen on narrowing. |
| 5.2 | desktop | pass | none | Panel returned to its place under the button. |
| 5.3 | tablet | pass | ![](screenshots/page-2026-12-09T10-59-10-392Z.png) ![](screenshots/page-t5-msg-768.png) | Both panels under their buttons, inside the viewport. |
| 6.1 | desktop | pass | none | Rapid clicks end in the state of the last click. The filled icon shows only on the open trigger. |
| 6.2 | desktop | **fail** | ![](screenshots/page-t6-loading.png) ![](screenshots/page-t6-msg-open.png) | See B1. |
| 6.3 | desktop | pass | none | Mark all as read kept the panel open and focus inside the bell component. |
| 6.4 | desktop | pass | none | Account menu closed once the page scrolled. |
| 6.5 | desktop | pass | none | No page errors and no `InvalidStateError`. |
| 7 | desktop | pass | ![](screenshots/page-t7-failed.png) | Failure message and **Try again** shown. Retry loaded in the same panel with no flicker. |
| 8.1 | mobile | pass | ![](screenshots/page-t8-sort-mobile.png) | Sort dropdown unchanged. The table has no per-row three-dots menu. |
| 8.2 | desktop | pass | ![](screenshots/page-t8-switch-organisation.png) ![](screenshots/page-t8-switcher-mobile.png) | Organisation switcher unchanged at 1920x1080 and 390x844. |
| 8.3 | desktop | skip | none | No row actions menu exists to open behind the quick view. |
| 9 | desktop | pass | ![](screenshots/page-t9-course-msg.png) ![](screenshots/page-t9-course-bell.png) ![](screenshots/page-t9-course-acct.png) | Dashboard and course page: all three menus open, and close on Escape and on a click elsewhere. |
| 9 | mobile | pass | ![](screenshots/page-2026-12-09T11-02-16-008Z.png) | Same at 390x844. No horizontal scroll. |

## Design check

No design states tested.

## B1: Header Messages and bell panels show a blank panel while loading

Manifestations:

- test 6.2, desktop

Screenshots:

![](screenshots/page-t6-loading.png)

Loaded state for comparison:

![](screenshots/page-t6-msg-open.png)

**Expected:** while the panel's content loads, the open panel shows the loading indicator (spinner and "Loading...").

**Actual:** the panel is blank until the rows arrive. The `x-show="loading"` block renders `<c-loading-indicator>`, an `.htmx-indicator` that stays at opacity 0 unless an ancestor has `.htmx-request`. htmx sets `.htmx-request` on `#messages-panel` (and `#notification-panel`), which is a sibling of the loading block, not an ancestor. The same markup is in `notification_bell.html`. This is pre-existing: the loading block and the indicator are identical on `main`, and this branch did not touch them. The panel fade in and out works as expected (opacity sampled from 0 to 1 on open and from 1 to 0 on close).

## Layout probe

| Test | Viewport | URL | Screenshot | Result |
|---|---|---|---|---|
| 0.capture | desktop | `/` | [page-2026-12-09T10-55-05-590Z.png](screenshots/page-2026-12-09T10-55-05-590Z.png) | clean |
| 1 | desktop | `/educator/organisations/demodev/learners` | [page-2026-12-09T10-57-16-327Z.png](screenshots/page-2026-12-09T10-57-16-327Z.png) | clean |
| 4.5-4.6 | mobile | `/educator/organisations/demodev/learners` | [page-2026-12-09T10-58-44-935Z.png](screenshots/page-2026-12-09T10-58-44-935Z.png) | clean |
| 5.3 | tablet | `/educator/organisations/demodev/learners` | [page-2026-12-09T10-59-10-392Z.png](screenshots/page-2026-12-09T10-59-10-392Z.png) | clean |
| 9 | mobile | `/courses/content-widgets-demo-reference/1/` | [page-2026-12-09T11-02-16-008Z.png](screenshots/page-2026-12-09T11-02-16-008Z.png) | clean |

## Data changes

| What changed | Command | Files written |
|---|---|---|
| Seeded the DemoDev site: demo data, 24 demo courses, the QA messaging scenario (Lena Learner `qa-learner@email.com`, Eddie Educator `qa-educator@email.com`, QA Profile Picture Cohort), 2 conversations for `demodev@` (with Lena and `demodev_s10`), 3 course-registration notifications for `demodev@`, and `demodev@` registered on Content Widgets - Demo Reference | `create_demo_data --yes`, `content_save demo_content DemoDev`, `qa_create_profile_picture_messaging_scenario` | none (database rows only) |

## Bug status

- **FIXED** (commit: 66c0b8cd9) — Header Messages and bell panels show a blank panel while loading. The loading block in both panels now carries `htmx-request`, so the spinner and "Loading..." show while the content loads ([after the fix](screenshots/page-reverify-loading-msg.png)). A browser test that delays the panel response covers both panels. Commit 3bff62de8 switched the new template comment to `{% comment %}`.

## General notes

- Test 8.3 was skipped: the Learners table has no row actions menu to open behind the quick view. Test 8.1 likewise found no per-row three-dots menu. The table's Sort and More actions dropdowns show only below `md`, so they were checked at 390 wide.
- On phone the full-screen panel covers its own trigger. The "close with the trigger" step in Test 4.3 was therefore done with the panel's close button.
- The Django debug toolbar was open in the first capture and collapsed afterwards.
- In Test 7 a "Route is already handled" message came from a leftover Playwright route in the test harness, not from the page.
- B1 was not caused by this branch: the same loading markup is on `main`. It is fixed on this branch.

status: ok · reason: 1 bug — 1 fixed, 0 unresolved; report rendered, screenshots verified
