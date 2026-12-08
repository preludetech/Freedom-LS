# QA report: the organisation switcher on the panel framework

Result: all tests in `3. frontend_qa.md` passed. No failing tests, no bugs.

## Methodology

Screenshots were collected into `screenshots/` beside this report, and every image referenced here exists there. Tests ran in a browser against a dev server on this branch, at 1280px (desktop), 768px (tablet) and 375px (mobile). Most checks were made by driving the page and reading the DOM, so many tests have no screenshot (shown as "none" in the table below).

The dev database had no DemoDev site at the start. `create_demo_data --yes` and `content_save demo_content DemoDev` were run first, then the plan's own seeds.

Test 8 ran on a dev server started with `FORCE_SITE_NAME=QAEmptySite`, after `qa_create_superuser_without_organisations`.

The console log `screenshots/console-2026-12-08T01-24-38-575Z.log` holds only expected output. That is 404s for the favicon and the deliberate 404 checks, and the expected 422 from the duplicate-name submit.

### Test results

| Test | Viewport | Result | Screenshot | Notes |
|---|---|---|---|---|
| 1.1-1.2 | desktop | pass | ![](screenshots/page-2026-12-08T01-24-48-127Z.png) | `/educator/` redirects to the remembered organisation's dashboard. The sidebar shows the "Organisation" heading over a bordered button with tile, truncated name and caret. The debug toolbar is visible in this first shot only. |
| 1.3-1.5 | desktop | pass | ![](screenshots/page-2026-12-08T01-24-58-379Z.png) | "Switch organisation" menu: 10 `menuitemradio` rows with tiles, and `aria-checked` on the current one only. A separator and "Create organisation" with a plus icon follow. It is a popover under the button. The option group scrolls (scrollHeight 704 > clientHeight 288), while the separator and create item stay below it. |
| 1.6-1.7 | desktop | pass | ![](screenshots/page-2026-12-08T01-25-11-180Z.png) | Switching from Cohorts to DemoDev shows DemoDev's cohorts. The URL slug, switcher and tab title update, "Now viewing DemoDev" is announced, and there is no full reload (the window marker survived). Back returns to Coastal Flight School's Cohorts. |
| 1.8 | desktop | pass | none | ArrowDown focuses the checked option, then walks all 10 organisations and "Create organisation". Escape closes the menu and focus returns to "Switch organisation". |
| 2.1-2.4 | desktop | pass | none | Switching from a DemoDev cohort page to Harbour College lands on its `/cohorts` with "Switched to Harbour College — that cohort isn't in this organisation". Loading the cohort URL directly under harbour-college is a 404. |
| 3.1-3.2 | desktop | pass | ![](screenshots/page-2026-12-08T01-26-53-755Z.png) | The create item closes the menu and opens the "Create organisation" dialog. It has one Name field (focused), Cancel and Create. There is no Add another, slug, logo or bio. |
| 3.3-3.5 | desktop | pass | ![](screenshots/page-2026-12-08T01-27-10-982Z.png) | Escape closes the dialog and focus lands on "Switch organisation". An empty submit is stopped by the browser's required check, with focus on Name and no server round trip. The duplicate name "DemoDev" gives a 422 with the "1 field to fix." summary and "Another organisation already has this name." on Name. There is no error page. |
| 3.6-3.9 | desktop | pass | none | "QA Created 239064" saves. The dialog closes, there is no full reload, and it lands on `/organisations/qa-created-239064/dashboard`. The switcher names it (tile "Q2": the initials filter takes the first letter of the first and last words, so a trailing number gives a digit). It is the checked option. `/educator/` in a new tab redirects into it. "QA Created 239064!" saves with slug `qa-created-239064-2`. |
| 1.3-1.6 | mobile | pass | ![](screenshots/page-2026-12-08T01-27-37-310Z.png) | At 375px the menu opens in flow inside the navigation sheet and pushes the links down. There is no horizontal scroll (scrollWidth 375). Switching to Harbour College closes the sheet and loads its Cohorts. |
| 3.2-3.6 | mobile | pass | ![](screenshots/page-2026-12-08T01-28-28-979Z.png) | Choosing Create organisation closes the sheet and opens the dialog as a bottom sheet that fits the viewport. Saving "QA Mobile 314364" lands on its dashboard with the sheet closed and the switcher naming it. |
| 1.3-1.4 | tablet | pass | ![](screenshots/page-2026-12-08T01-28-43-323Z.png) | At 768px the menu opens in flow in the navigation sheet. The list scrolls, the create item is pinned below, and there is no horizontal scroll. |
| 6.1-6.4 | desktop | pass | none | The learner import page shows the switcher naming DemoDev, and the option links point at the Learners section. Switching lands on Harbour College's Learners list. A generated cohort report downloaded with 200 `application/pdf` and an attachment filename. |
| 7 | desktop | pass | none | Dashboard, Cohorts, Learners, Courses, Staff and Audit log each return 200 with their own link `aria-current` and the title "<page> — <organisation> — <site>". The switcher sits above the navigation groups and the user block is at the bottom. `/accounts/` shows no switcher and marks "Personal details" current. |
| 4.1-4.4 | desktop | pass | none | A single-organisation educator sees static text (tile and "DemoDev", no button, no caret) and no "Create organisation" anywhere. `/educator/create/` is 403. Anonymous `/educator/create/` redirects to login. |
| 5.1-5.3 | desktop | pass | none | With a second organisation the menu lists DemoDev and Harbour College only, with no separator and no create item. An organisation with no role and an invented slug give the same 404 page. |
| 8.1-8.4 | desktop | pass | ![](screenshots/page-2026-12-08T01-31-29-246Z.png) | On QAEmptySite, `/educator/` is 200 with no redirect. It shows the heading "No organisations yet", "Create one to get started.", a "Create organisation" button, no switcher and no navigation links. |
| 8.4-8.7 | mobile | pass | none | At 375px there is no horizontal scroll on the landing. The button opens the same Create organisation dialog (one Name field). Saving "QA First 499797" is a full page load into its dashboard with the switcher naming it and 6 navigation links. `/educator/` then redirects into it. |

## Diff scoping

Class: `FULL`. The changed files were templates, static JS, views, forms, qa_helpers and the package pin. Nothing was skipped, and all passes ran: desktop, tablet and mobile.

## Smoke gate

Outcome: pass. Pages loaded: `/` and `/educator/`, which redirected to `/educator/organisations/coastal-flight-school/dashboard`. The run was not aborted.

## Design check

no design states tested

## Layout probe

| Test | Viewport | URL | Screenshot | Result |
|---|---|---|---|---|
| 1.2 | desktop | `/educator/organisations/coastal-flight-school/dashboard` | [page-2026-12-08T01-24-48-127Z.png](screenshots/page-2026-12-08T01-24-48-127Z.png) | clean |
| 1.3 | mobile | `/educator/organisations/demodev/cohorts` | [page-2026-12-08T01-27-37-310Z.png](screenshots/page-2026-12-08T01-27-37-310Z.png) | Flags: "stacked: sidebar ink spans x=0..375, more than half of the 375px viewport" and "overlap: content and sidebar ink intersect". Both come from the navigation sheet being open over the page when the shot was taken. Below 1024px the sheet is a full-width bottom sheet over the content by design, so this was recorded as a pass, not a layout fault. |
| 8.4 | desktop | `/educator/` | [page-2026-12-08T01-31-29-246Z.png](screenshots/page-2026-12-08T01-31-29-246Z.png) | clean |

## Data changes

| What changed | Call or command | Files written |
|---|---|---|
| Granted, then revoked, the `organisation_admin` role for `qa.single.org.educator@example.com` on Harbour College (DemoDev site). The revoke was done by re-running `qa_create_single_org_educator`. | `qa_create_single_org_educator` (grant and revoke) | none |

Other data created during the run, which has no `data_change` record:

- the demo data and demo content set-up on a database that had no DemoDev site
- the plan's seed commands
- the superuser from `qa_create_superuser_without_organisations`
- the organisations created by the tests: "QA Created 239064", "QA Created 239064!", "QA Mobile 314364" and "QA First 499797"

## Bug status

| Bug | Status |
|---|---|
| none (no `bug` records) | n/a |

## General notes

- There are no per-bug sections because no bugs were found.
- Open decision, already in `todo.md`: below 1024px, focus after closing the create dialog lands on "Open navigation panel", not the switcher trigger. Test 3.3 only asks about 1280px, where focus does return to the trigger, so this is not a failure.
- The initials tile for "QA Created 239064" reads "Q2", because the initials filter takes the first letter of the first and last words. Nothing in the plan says what the tile should show for a trailing number, so this was observed and not flagged.
- Test 8 step 8 (restart the server without `FORCE_SITE_NAME`) belongs to run teardown. The scratch records do not show it, so check that the dev server is back on DemoDev.
- The debug toolbar showed in the first screenshot only and was hidden afterwards.

status: ok · reason: report rendered, 0 bugs documented
