# Frontend QA report: FLS adopts the panel framework's page shell

Test plan: `3. frontend_qa.md`. Run date 2026-12-12.

## Methodology

Screenshots were collected into `screenshots/` beside this report. Every image referenced below
exists there; none are missing. Screenshot compression ran: no PNG was over 1 MB, so nothing was
compressed.

Before QA the branch was rebased onto main (24 commits replayed cleanly, no conflicts). The full
test suite passed remotely (21,558 passed, 0 failed), pre-commit was clean, and the branch was
force-pushed. The rebase's separate front-end smoke check was folded into this QA pass, which
visits the same pages at the same three viewports (375, 768, 1920) with console checks.

Test 5 at 375 was measured but not shot (the record has no screenshot).

## Diff scoping

Class: **FULL**. The diff touches 100 files. The front-end ones that triggered the class include
`_base.html`, `_base_interface.html` (deleted), `_account_shell.html`, `allauth/layouts/manage.html`,
`educator_interface/_shell.html`, `learner_interface/_course_base.html`, `alpine-components.js` and
`theme.css`. Nothing was skipped: all three viewports and all eight tests ran.

## Smoke gate

Pass. Pages loaded: `/` and `/educator/organisations/demodev/cohorts`. The run did not abort.

## Design check

No design states tested.

## Bug B1: On a short shell page at 1920 and 768 the compact footer sits just below the fold

Manifestations:

- `shared-footer`, desktop (1920)
- `shared-footer`, tablet (768)

![](screenshots/page-2026-12-12T10-28-15-427Z.png)
![](screenshots/page-2026-12-12T10-31-12-694Z.png)

Expected: the shared checklist line "at 1920 the footer stays at the bottom of the viewport on a page
shorter than the screen" (spec requirement 12).

Actual: the shell wrapper's min-height is 100dvh minus the site header. The canvas fills the
viewport and the compact footer starts at y=1080 at 1920 and y=1024 at 768, so the page scrolls by
the footer's height (scrollHeight 1121 on the cohorts list). The deleted `_base_interface.html` set
the same height rule and the previous QA run recorded the same position, so this predates the
branch. The plan's Test 1 line "the canvas reaches the bottom of the viewport on a short list" holds
as things stand and conflicts with the shared line, so which look is intended is a product
decision. Red lane: no fixer runs.

## Bug B2: Scripted controls outside the shell navigation stay visible and inert with JavaScript off

Manifestations:

- `6-controls`, desktop (1920)
- `6-controls`, mobile (375)

![](screenshots/page-2026-12-12T10-34-20-581Z.png)
![](screenshots/page-2026-12-12T10-34-21-755Z.png)

Expected: Test 6, with scripting off no visible button does nothing.

Actual: at 1920 the cohorts table's selection bar shows its greyed bulk actions (Register for a
course, Deactivate a course registration, Deactivate, Reactivate). At 375 the Sort button and the
mobile Filter sheet (Reset, Close, Cancel, Show results) render inline and inert. The navigation and
outline toggles are correctly hidden. This is the same defect as the previous run's B1 and is
already a user decision item in `todo.md`; the selection bar at 1920 is a newly seen instance. Red
lane: whether every scripted control must hide or degrade without JavaScript is a product decision,
and the table parts live in django-panel-framework. No fixer runs.

## Layout probe

| Test | Viewport | URL | Screenshot | Result |
|---|---|---|---|---|
| 7 | desktop | `/accounts/login/` | [shot](screenshots/page-2026-12-12T10-27-30-940Z.png) | clean |
| 1 | desktop | `/educator/organisations/demodev/cohorts` | [shot](screenshots/page-2026-12-12T10-28-15-427Z.png) | clean |
| 1 | desktop | `/educator/organisations/demodev/cohorts/<id>` | [shot](screenshots/page-2026-12-12T10-29-00-401Z.png) | clean |
| 1 | mobile | `/educator/organisations/demodev/cohorts` | [shot](screenshots/page-2026-12-12T10-29-14-680Z.png) | clean |
| 2 | mobile | `/educator/organisations/demodev/cohorts` | [shot](screenshots/page-2026-12-12T10-29-21-928Z.png) | clean (header/sidebar overlap reported while the navigation sheet was open; that is the sheet design) |
| 1 | tablet | `/educator/organisations/demodev/cohorts` | [shot](screenshots/page-2026-12-12T10-29-58-579Z.png) | clean |
| 2 | tablet | `/educator/organisations/demodev/cohorts` | [shot](screenshots/page-2026-12-12T10-30-07-782Z.png) | clean (same sheet overlap note) |
| 3 | desktop | `/accounts/profile/personal-details` | [shot](screenshots/page-2026-12-12T10-30-43-577Z.png) | clean |
| 3 | desktop | `/accounts/logout/` | [shot](screenshots/page-2026-12-12T10-31-12-694Z.png) | clean |
| 3 | mobile | `/accounts/profile/personal-details` | [shot](screenshots/page-2026-12-12T10-31-19-943Z.png) | clean |
| 3 | mobile | `/accounts/logout/` | [shot](screenshots/page-2026-12-12T10-31-26-492Z.png) | clean |
| 3 | tablet | `/accounts/profile/personal-details` | [shot](screenshots/page-2026-12-12T10-31-32-217Z.png) | clean |
| 4 | desktop | `/courses/deadline-upcoming-course/2/` | [shot](screenshots/page-2026-12-12T10-32-02-142Z.png) | clean |
| 4 | mobile | `/courses/deadline-upcoming-course/2/` | [shot](screenshots/page-2026-12-12T10-32-23-629Z.png) | clean |
| 4 | tablet | `/courses/deadline-upcoming-course/2/` | [shot](screenshots/page-2026-12-12T10-32-39-852Z.png) | clean |
| 5 | desktop | `/courses/qa-ended-access-course/1/complete` | [shot](screenshots/page-2026-12-12T10-33-57-986Z.png) | clean |
| 5 | tablet | `/courses/qa-ended-access-course/1/complete` | [shot](screenshots/page-2026-12-12T10-34-06-601Z.png) | clean |
| 7 | mobile | `/accounts/login/` | [shot](screenshots/page-2026-12-12T10-36-14-353Z.png) | clean |
| 8 | desktop | `/educator/organisations/demodev/cohorts` | [shot](screenshots/page-2026-12-12T10-35-17-403Z.png) | clean |

## Test results summary

| Test | Result | Notes |
|---|---|---|
| 1 Educator page | pass | Flush-left sidebar with rule, no gap, user chip at the bottom, back link once and aligned with the h1. |
| 2 Bottom sheet | pass | Sheet and backdrop at 375 and 768, Escape and backdrop tap close, no sideways scroll. Reload shows it closed (phone state is never stored, as before). Storage keys: `sidebar-educator`, `sidebar-account`, `sidebar-course-toc`. |
| 3 Account and manage | pass | Sidebar labelled "Account". Manage heading band full width, card in the gutter, one `<main>`. Profile picture dialog not exercised: the admin has no picture. |
| 4 Learner course page | pass | Outline 320px column at 1920 with 48px gap and 32px padding. Next and Previous swapped only the content. Deadline line shown above the title. Outline sheet labelled "Course outline". |
| 5 Hidden outline | pass | No outline column or toggle at any viewport. |
| 6 Scriptless render | pass for navigation, fail for inert controls | Navigation and outline layout match the scripted render. See B2. |
| 7 Short and entrance page | pass | Login has no sidebar or toggle and the full footer. Wrong password shows the error callout. Correct login shows the "Successfully signed in" toast once. See B1 for the short-page footer position. |
| 8 Toasts and overlays | pass | Quick view closes with no backdrop. Confirm modal Cancel and Confirm both work. "Name saved" toast once in `#toast-region-polite`. Deactivate and Reactivate re-render the panel and raise no toast by design. |

Supporting shots: [login error](screenshots/page-2026-12-12T10-27-40-417Z.png),
[dashboard after login](screenshots/page-2026-12-12T10-27-51-061Z.png),
[ended-access course detail](screenshots/page-2026-12-12T10-33-44-339Z.png),
[scriptless course topic 1920](screenshots/page-2026-12-12T10-34-21-048Z.png),
[scriptless course outline 375](screenshots/page-2026-12-12T10-34-22-222Z.png),
[course outline sheet 375](screenshots/page-2026-12-12T10-32-30-832Z.png),
[confirm modal](screenshots/page-2026-12-12T10-35-41-586Z.png),
[Name saved toast](screenshots/page-2026-12-12T10-36-04-306Z.png).

## Data changes

No data changes this run (no `data_change` records). The ended-access learner and course were seeded
by the previous QA run. Test 8 deactivated then reactivated "QA cohort empty", leaving it as it was.

## Bug status

| Bug | Title | Status |
|---|---|---|
| B1 | On a short shell page at 1920 and 768 the compact footer sits just below the fold | **UNRESOLVED** (decided: the footer sits at the bottom of the viewport and the canvas reaches down to it. Reason it is still open: the fix attempt was blocked. Dropping the wrappers' min-height is not enough, because the framework's docked `.side-panel-dialog` (sticky, `height: calc(100vh - var(--sidebar-top))` at lg) keeps the grid row full height. The fix needs `height: min(calc(100vh - var(--sidebar-top, 0px)), 100%)` in the package's `panel_framework/css/side_panel.css`, made in the paired package worktree and pinned) |
| B2 | Scripted controls outside the shell navigation stay visible and inert with JavaScript off | **WONTFIX** — Scripted controls outside the shell navigation stay visible and inert with JavaScript off (reason: FLS requires JavaScript; only the shell navigation and course outline toggles must hide when scripting is off, and Test 6 has been narrowed to match) |

Both are red lane (product decisions), so no fixer runs. B2 is the same defect as the previous run's
B1 and is already a user decision item in `todo.md`.

## General notes

- The DjDT collapsed tab and the dev branch badge overlap page edges in the shots. This is dev
  tooling only.
- `/accounts/sessions/` and `/accounts/3rdparty/` return 404 on this dev config, so the Sign Out
  page stood in as the manage page.
- The only console errors seen were those two 404 navigations plus a favicon 404 on Django's 404
  page.
- With JavaScript off, times show a "SAST" suffix. With JavaScript on they do not. A script
  localises them, so this is not a shell concern.
- The topic's own markdown repeats its title as an h2. This is content, not the shell.
- The profile picture removal dialog was not tested because the admin has no picture.

status: ok · reason: 2 bugs — 0 fixed, 1 wontfix, 1 unresolved (B1 needs a package CSS rule); report rendered, screenshots verified
