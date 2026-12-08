# Frontend QA report: the organisation switcher on the panel framework

## Methodology

Tests followed `3. frontend_qa.md`. Screenshots were collected into `screenshots/` beside this report, and every image referenced below exists there. The run completed: the smoke gate passed, so no steps were skipped because of an abort.

## Diff scoping

Class: FULL. The changed files include `educator_interface/_shell.html`, `partials/organisation_switcher.html`, `alpine-components.js`, `cotton/dropdown-menu.html`, `cotton/panel-dropdown-menu.html`, `educator_interface/views.py` and `urls.py`, `organisations/forms.py` and `site_aware_models/slugs.py`, plus 80+ more (docs, tests, spec files). Nothing was skipped: desktop, tablet and mobile passes all ran.

## Smoke gate

Passed. Pages loaded: `/` and `/educator/`, which redirected to `/educator/organisations/coastal-flight-school/dashboard`.

## Design check

No design states tested. The plan has no `-design` tests.

## Test results

| Test | Viewport | Result | Notes |
|---|---|---|---|
| 1.2 | desktop | pass | `/educator/` redirects to the organisation dashboard. Sidebar shows the "Organisation" heading over a bordered button with tile, name and caret. ![](screenshots/page-2026-12-08T13-04-36-467Z.png) |
| 1.3 | desktop | pass | Menu "Switch organisation" with one radio item per organisation, check on the current one only, separator, "Create organisation". ![](screenshots/page-2026-12-08T13-04-49-107Z.png) |
| 1.4 | desktop | pass | Popover sits directly under the button inside the sidebar column. |
| 1.5 | desktop | pass | 13 organisations: the group is capped at 288px and scrolls. Separator and Create stay fixed below it. |
| 1.6 | desktop | pass | Switched from Cohorts to Northside Training. URL, switcher and title updated, with no full reload. ![](screenshots/page-2026-12-08T13-05-05-824Z.png) |
| 1.7 | desktop | pass | Back restored DemoDev Cohorts and the switcher. |
| 1.8 | desktop | pass | Arrow Down starts on the checked item, walks every item then Create, and wraps. Escape closes the menu and returns focus to the button. |
| 2.1-2.3 | desktop | pass | Switching from a cohort page landed on the new organisation's cohort list with the info toast "Switched to Northside Training — that cohort isn't in this organisation". ![](screenshots/page-2026-12-08T13-07-50-440Z.png) |
| 2.4 | desktop | pass | A direct load of the cohort URL under the other slug returned 404 with no softened message. |
| 3.1-3.2 | desktop | pass | The dialog "Create organisation" has a single focused Name field plus Cancel and Create. ![](screenshots/page-2026-12-08T13-08-10-266Z.png) |
| 3.3 | desktop | pass | Escape closed the dialog and focus returned to the switcher button. |
| 3.4 | desktop | pass | The browser's required-field check blocks an empty submit. The dialog stays open with focus on Name. |
| 3.5 | desktop | pass | A duplicate name returned 422. The dialog stayed open with the summary "1 field to fix." and the field error "Another organisation already has this name." ![](screenshots/page-2026-12-08T13-08-26-822Z.png) |
| 3.6-3.7 | desktop | pass | "QA Created 1308" saved. The dialog closed, the URL and switcher updated with no reload, and it is the checked item when reopened. ![](screenshots/page-2026-12-08T13-08-38-446Z.png) |
| 3.8 | desktop | pass | `/educator/` in a new tab redirected into the new organisation. |
| 3.9 | desktop | pass | "QA Created 1308!" saved with slug `qa-created-1308-2`. |
| 6.1-6.2 | desktop | pass | The import page shows the switcher naming DemoDev. ![](screenshots/page-2026-12-08T13-09-10-081Z.png) |
| 6.3 | desktop | pass | Switching from the import page landed on the other organisation's Learners list. |
| 6.4 | desktop | pass | The cohort report PDF downloaded without failure. |
| 7.1-7.3 | desktop | pass | Sidebar order, active link marking and tab titles are correct on all six pages, before and after a switch. |
| 7.5a | desktop | pass | The settings icon opens `/accounts/profile/personal-details` with no switcher. ![](screenshots/page-2026-12-08T13-10-37-420Z.png) |
| 7.5b | desktop | skip | The account area has only one page for this user, so moving between its pages cannot be exercised. The branch does not change `freedom_ls/accounts`. |
| 4.1-4.2 | desktop | pass | The single-organisation educator sees a static bordered row with no caret and no Create link. ![](screenshots/page-2026-12-08T13-11-06-303Z.png) |
| 4.3 | desktop | pass | `/educator/create/` as that educator returned 403. |
| 4.4 | desktop | pass | Logged out, `/educator/create/` redirected to the login page. |
| 4.2 | mobile | pass | The navigation sheet shows a static DemoDev row and no Create. ![](screenshots/page-2026-12-08T13-11-27-300Z.png) |
| 5.2 | desktop | pass | With two grants the menu lists two organisations, with no separator and no Create. ![](screenshots/page-2026-12-08T13-12-54-437Z.png) |
| 5.2 | mobile | pass | The menu opens in flow inside the sheet, with two organisations and no Create. scrollWidth is 375. ![](screenshots/page-2026-12-08T13-13-07-117Z.png) |
| 5.3 | desktop | pass | An organisation with no role and an invented slug both return the same 404. |
| 1.3-1.5 | mobile | pass | The menu opens in flow and pushes the nav links down. The group scrolls, with the separator and Create fixed below it. ![](screenshots/page-2026-12-08T13-13-24-048Z.png) |
| 7.4 | mobile | pass | With the sheet and menu open, scrollWidth is 375 for both document and sheet. ![](screenshots/page-2026-12-08T13-13-24-048Z.png) |
| 1.6 | mobile | pass | Chose Harbour College. The sheet closed, with no reload. ![](screenshots/page-2026-12-08T13-14-06-736Z.png) |
| 3.2 | mobile | pass | The dialog opens as a bottom sheet with Name focused, and it fits the viewport. ![](screenshots/page-2026-12-08T13-14-16-716Z.png) |
| 3.6 | mobile | pass | "QA Mobile 1314" saved with no reload and scrollWidth 375. |
| 1.3-1.6 | tablet | pass | At 768px the sheet holds the switcher, and switching closes the sheet. scrollWidth is 768. ![](screenshots/page-2026-12-08T13-14-38-075Z.png) |
| 8.1-8.4 | desktop | pass | On QAEmptySite `/educator/` returned 200 with the landing "No organisations yet" and a Create button, with no switcher or nav links. ![](screenshots/page-2026-12-08T13-15-10-357Z.png) |
| 8.4 | mobile | pass | The landing fits at 375px. ![](screenshots/page-2026-12-08T13-15-16-079Z.png) |
| 8.5-8.7 | desktop | pass | Created "QA First 1315" with a full page load into its dashboard. `/educator/` then redirected into the organisation. ![](screenshots/page-2026-12-08T13-15-31-552Z.png) |
| 8.8 | desktop | pass | Nothing further needed the server. Step 14 stops the QAEmptySite server. |

## Layout probe

| Test | Viewport | URL | Screenshot | Result |
|---|---|---|---|---|
| 1.2 | desktop | `/educator/organisations/coastal-flight-school/dashboard` | [shot](screenshots/page-2026-12-08T13-04-36-467Z.png) | clean |
| 1.3 | desktop | `/educator/organisations/coastal-flight-school/dashboard` | [shot](screenshots/page-2026-12-08T13-04-49-107Z.png) | clean |
| 1.6 | desktop | `/educator/organisations/northside-training/cohorts` | [shot](screenshots/page-2026-12-08T13-05-05-824Z.png) | clean |
| 2.3 | desktop | `/educator/organisations/northside-training/cohorts` | [shot](screenshots/page-2026-12-08T13-07-50-440Z.png) | clean |
| 3.2 | desktop | `/educator/organisations/demodev/cohorts` | [shot](screenshots/page-2026-12-08T13-08-10-266Z.png) | clean |
| 3.7 | desktop | `/educator/organisations/qa-created-1308/dashboard` | [shot](screenshots/page-2026-12-08T13-08-38-446Z.png) | clean |
| 6.2 | desktop | `/educator/organisations/demodev/learners/import/` | [shot](screenshots/page-2026-12-08T13-09-10-081Z.png) | clean |
| 7.5a | desktop | `/accounts/profile/personal-details` | [shot](screenshots/page-2026-12-08T13-10-37-420Z.png) | clean |
| 4.2 | desktop | `/educator/organisations/demodev/dashboard` | [shot](screenshots/page-2026-12-08T13-11-06-303Z.png) | clean |
| 4.2 | mobile | `/educator/organisations/demodev/dashboard` | [shot](screenshots/page-2026-12-08T13-12-43-486Z.png) | clean |
| 5.2 | desktop | `/educator/organisations/demodev/cohorts` | [shot](screenshots/page-2026-12-08T13-12-54-437Z.png) | clean |
| 1.4 | mobile | `/educator/organisations/demodev/cohorts` | [shot](screenshots/page-2026-12-08T13-13-24-048Z.png) | clean (see note) |
| 1.6 | mobile | `/educator/organisations/harbour-college/cohorts` | [shot](screenshots/page-2026-12-08T13-14-06-736Z.png) | clean |
| 3.2 | mobile | `/educator/organisations/harbour-college/cohorts` | [shot](screenshots/page-2026-12-08T13-14-16-716Z.png) | clean |
| 1.4 | tablet | `/educator/organisations/demodev/cohorts` | [shot](screenshots/page-2026-12-08T13-14-38-075Z.png) | clean |
| 1.6 | tablet | `/educator/organisations/northside-training/cohorts` | [shot](screenshots/page-2026-12-08T13-14-45-087Z.png) | clean |
| 8.4 | desktop | `/educator/` | [shot](screenshots/page-2026-12-08T13-15-10-357Z.png) | clean |
| 8.4 | mobile | `/educator/` | [shot](screenshots/page-2026-12-08T13-15-16-079Z.png) | clean |
| 8.6 | desktop | `/educator/organisations/qa-first-1315/dashboard` | [shot](screenshots/page-2026-12-08T13-15-31-552Z.png) | clean |

Note: with the mobile navigation sheet open, the probe reported "stacked" and "overlap" flags. The modal bottom sheet sits over dimmed content, which is the documented design below 1024px, so these flags are expected and not defects. The layout record for that page was taken with the sheet closed and is clean.

## Data changes

| What changed | Made by | Files written |
|---|---|---|
| Test 5.1: created ObjectRoleAssignment `f01d800b-a252-4d9a-aef8-77b4bd4c5e84`, `organisation_admin` for `qa.single.org.educator@example.com` on Organisation `northside-training` (site DemoDev). The existing DemoDev grant is untouched. Re-running `qa_create_single_org_educator` deactivates it. | `assign_object_role` in a one-off `manage.py shell` script | none |
| Test 8.1: created site QAEmptySite and superuser `qa.empty.site.superuser@example.com`. It deleted 2 leftover organisation rows on QAEmptySite from earlier runs. Test 8 then created organisation "QA First 1315" there. Test 3 created "QA Created 1308", "QA Created 1308!" (slug `qa-created-1308-2`) and "QA Mobile 1314" on DemoDev. | `qa_create_superuser_without_organisations`, plus UI creations | none |

## Bug status

No bugs. No `bug` records exist, so there are no rows.

| Bug | Status |
|---|---|
| none | n/a |

## General notes

- Test 7.5b was skipped. The account area has only one page (Personal details) for this user, and the branch does not change `freedom_ls/accounts`.
- Observation, not a bug: on a mouse open the switcher's scrolling list does not bring the checked organisation into view. With many organisations (15 at that point) the current one can sit below the fold. The spec does not require it.
- The organisation list held QA residue from earlier runs (13 organisations at the start of Test 1.5).
- The Test 8 server ran with `FORCE_SITE_NAME=QAEmptySite`. Step 14 stops it so the next run starts on DemoDev.

status: ok · reason: report rendered, 0 bugs documented
