# Frontend QA report (second run, after the PR review fixes)

## Methodology

Screenshots were collected into `screenshots/` beside this report, and every image linked below exists there. The branch was rebased onto main at the start of this run (panel-framework v0.17.0 upgrade). The rebase front-end check was folded into this run, which visits the same plan pages at the same three viewports. A per-run capture check confirmed that default-named files land in `qa-screenshots/` and that no image bytes are returned. The first capture still shows the debug toolbar open, so it was retaken after collapsing it.

## Diff scoping

Class: **FULL**. Changed files that triggered it: `freedom_ls/educator_interface/templates/...`, `freedom_ls/educator_interface/panels/...`, `freedom_ls/reports/...`, `pyproject.toml` and `uv.lock`. Nothing was skipped. Desktop, tablet and mobile passes all ran.

## Smoke gate

Pass. Pages loaded: `/` and `/educator/organisations/qa-render-org/learners`.

## Design check

No design states tested.

## Layout probe

| Test id | Viewport | URL | Screenshot | Result |
|---|---|---|---|---|
| 1.1280 | desktop-1280 | /educator/organisations/qa-render-org/learners | ![](screenshots/page-2026-12-16T01-46-09-235Z.png) | clean |
| 1.1024 | desktop-1024 | /educator/organisations/qa-render-org/learners | ![](screenshots/page-2026-12-16T01-46-46-720Z.png) | clean |
| 1.4 | mobile | /educator/organisations/qa-render-org/learners | ![](screenshots/page-2026-12-16T01-46-58-474Z.png) | clean |
| 1 | tablet | /educator/organisations/qa-render-org/learners | ![](screenshots/page-2026-12-16T01-47-08-882Z.png) | clean |
| 2.1 | desktop-1280 | /educator/organisations/qa-render-org/cohorts/<north>/__tabs/learners | ![](screenshots/page-2026-12-16T01-47-34-555Z.png) | clean |
| 3.1920 | desktop | /educator/organisations/qa-render-org/staff | ![](screenshots/page-2026-12-16T01-48-08-029Z.png) | clean |
| 3.375 | mobile | /educator/organisations/qa-render-org/staff | ![](screenshots/page-2026-12-16T01-48-21-436Z.png) | clean |
| 5.2 | desktop-1280 | /educator/organisations/qa-render-org/learners/<sipho>/__tabs/history | ![](screenshots/page-2026-12-16T01-51-13-059Z.png) | clean |
| 6.2 | mobile | /educator/organisations/qa-render-org/learners/<sipho>/__tabs/history | ![](screenshots/page-2026-12-16T01-54-43-910Z.png) | clean |
| 5.2 | mobile | /educator/organisations/qa-render-org/learners/<sipho>/__tabs/history | ![](screenshots/page-2026-12-16T01-54-54-760Z.png) | clean |
| 5.2 | tablet | /educator/organisations/qa-render-org/learners/<sipho>/__tabs/history | ![](screenshots/page-2026-12-16T01-55-03-410Z.png) | clean |
| 4.2 | mobile | /educator/organisations/qa-render-org/dashboard | ![](screenshots/page-2026-12-16T01-55-15-127Z.png) | clean |

## Test results

All tests passed.

| Test id | Viewport | Result | Screenshot | Notes |
|---|---|---|---|---|
| capture-check | desktop-1280 | pass | ![](screenshots/page-2026-12-16T01-46-01-557Z.png) | Default-named file landed in `qa-screenshots/`. This shot still shows the debug toolbar open; retaken after collapsing it. |
| 1.1280 | desktop-1280 | pass | ![](screenshots/page-2026-12-16T01-46-09-235Z.png) | Ordinary names and ~30-char emails whole on their own lines. Long Email Learner's email cut with an ellipsis. Courses cell 224px (14rem) wide, titles cut with the full title in the title attribute. Table 958px fits its scroller, with Last active inside the card. Page scrollWidth 1280. Quick view opens from the eye trigger at the end of the Learner cell (![](screenshots/page-2026-12-16T01-46-27-983Z.png)). |
| 1.1024 | desktop-1024 | pass | ![](screenshots/page-2026-12-16T01-46-46-720Z.png) | Cards. Every name and email whole, Long Email fits whole on the wide card. scrollWidth 1024. |
| 1.4 | mobile | pass | ![](screenshots/page-2026-12-16T01-46-58-474Z.png) | 375x812 cards, names whole, ~30-char emails cut with an ellipsis (allowed). scrollWidth 375. |
| 1 | tablet | pass | ![](screenshots/page-2026-12-16T01-47-08-882Z.png) | 768x1024 cards, names and emails whole, hamburger nav, no sideways scroll. |
| 2.1 | desktop-1280 | pass | ![](screenshots/page-2026-12-16T01-47-34-555Z.png) | QA North Cohort Learners tab: Learner, Status, Courses, Last active, actions (no Cohorts). Names and emails whole, Long Email cut. Table 958px fits its scroller. Remove and Move controls inside the card. |
| 2.2 | desktop-1280 | pass | ![](screenshots/page-2026-12-16T01-47-49-343Z.png) | Workplace Health and Safety Fundamentals 2027, Overview tab, Direct registrations: six names and emails whole. Table fits its card. |
| 3.1280 | desktop-1280 | pass | ![](screenshots/page-2026-12-16T01-47-58-760Z.png) | Staff shows as a table. Names and emails whole, "You" badge under the name at the same left edge. Actions inside the right edge. |
| 3.1920 | desktop | pass | ![](screenshots/page-2026-12-16T01-48-08-029Z.png) | Table fits card (1598/1598), names whole, actions inside. Spare width goes between the Staff member cell (capped at max-w-64, unchanged) and Roles, as before. |
| 3.375 | mobile | pass | ![](screenshots/page-2026-12-16T01-48-21-436Z.png) | Cards, names and emails whole, "You" badge under the name, no sideways scroll. |
| 4.2-4.3 | desktop-1280 | pass | ![](screenshots/page-2026-12-16T01-48-45-171Z.png) | Dashboard Needs attention: Failed Only reads In progress beside Failed most recent quiz and No attempts left. No row reads Not started beside a failed-quiz flag. No Records reads Not started with no "No recorded activity" badge. |
| 4.4 | desktop-1280 | pass | ![](screenshots/page-2026-12-16T01-49-06-763Z.png) | QA North Cohort: Failed Only and Opened Only In progress at 0%, Halfway In progress 50%, No Records Not started. Not-started figure is 10 of 13, which excludes Failed Only, Opened Only and Halfway. |
| 4.5 | desktop-1280 | pass | ![](screenshots/page-2026-12-16T01-49-22-803Z.png) | Failed Only Courses tab: In progress with both flags. Quick view In progress. Learner course page Progress card In progress (![](screenshots/page-2026-12-16T01-49-29-979Z.png)). |
| 4.6-4.7 | desktop-1280 | pass | none | No Records Courses tab reads Not started. Learners page Status column still shows account status (Active; filter offers Active/Pending/Inactive), unchanged. |
| 5.2 | desktop-1280 | pass | ![](screenshots/page-2026-12-16T01-51-13-059Z.png) | North Admin on Sipho Move: History tab shows, with the muted scope line above the table. The two adds to QA North and the North to South "Changed shift" move show. The South to East "Relocated" move and the extra attempt do not. Sort by When keeps the scope line. The Who filter lists only System and Amara Okafor, and applying it keeps the scope line. What=moved with When=30d shows only the Changed shift move, scope line kept. Paging could not be exercised with 3 entries; an out-of-range history-page=2 falls back to the entries with the scope line kept. |
| 5.2 | mobile | pass | ![](screenshots/page-2026-12-16T01-54-54-760Z.png) | Scope line wraps cleanly above Filter/Sort/Export; cards; no sideways scroll. |
| 5.2 | tablet | pass | ![](screenshots/page-2026-12-16T01-55-03-410Z.png) | Scope line above the toolbar, cards, hamburger nav, no sideways scroll. |
| 5.3 | desktop-1280 | pass | none | CSV export (200 text/csv) holds exactly the 3 rows shown. No Relocated or extra-attempt row. |
| 5.4-5.6 | desktop-1280 | pass | none | East Admin on Sipho's History: only the Relocated move, scope line shown. Unrelated Admin: learner page 404 and `__tabs/history` 404. North Viewer: page 200 with tabs Overview, Courses, Messages (no History); `__tabs/history` 404. |
| 5.7 | desktop-1280 | pass | none | North Admin on QA North Cohort History: 22 entries, no scope line. Who filter lists only System and Amara Okafor. |
| 5.8 | desktop-1280 | pass | none | North Admin sidebar: Dashboard, Cohorts, Learners, Courses (no Audit log). `/audit-log` answers 404. |
| 6.1 | desktop-1280 | pass | ![](screenshots/page-2026-12-16T01-54-38-980Z.png) | Organisation admin on Sipho's History: all 5 entries, no scope line. |
| 6.2 | mobile | pass | ![](screenshots/page-2026-12-16T01-54-43-910Z.png) | 375x812: entries as cards, no sideways scroll; tab strip scrolls to keep History in view. |
| 7 | desktop-1280 | pass | ![](screenshots/page-2026-12-16T01-54-05-321Z.png) | North Admin on Quiet Learner's History: scope line above the normal empty message "No history for this learner yet. ..."; no rows. |
| 4.2 | mobile | pass | ![](screenshots/page-2026-12-16T01-55-15-127Z.png) | Dashboard Needs attention at 375: Failed Only In progress with both flags wrapping cleanly; others Not started; no sideways scroll. |

## Data changes

No data changes.

## Bug status

No bugs found, so there are no rows.

## General notes

None of these observations is a bug.

- Every page logs one console error: a 404 for `/media/organisations/e0531d81-...-profile.png`. An organisation logo file is missing from local dev media. This is dev data residue, not this branch.
- History entries written by the QA seed command show the actor as "demodev@email.com" (avatar "D"). Entries recorded elsewhere show "Amara Okafor" for the same user, and the Who filter lists the name. This is a stored actor label from the seed, not a rendering fault.
- Pre-step rebase onto main (v0.17.0 panel-framework upgrade): the pin conflicts were resolved to main's pin. The paired package branch was rebased onto package main, with the CHANGELOG conflict resolved by keeping the branch's Unreleased entry above 0.17.0. Package tests: 2179 passed. The branch was force-pushed and re-pinned to 10bb89f. The full FLS suite passed remotely (22704 passed, 0 failed). The upstream-change review found it unchanged.
- The test plan's URLs use `/educator/<org>/...`; the real paths are `/educator/organisations/<org>/...`.
- Paging on the learner History could not be exercised with 3 entries.

status: ok · reason: report rendered, 0 bugs documented
