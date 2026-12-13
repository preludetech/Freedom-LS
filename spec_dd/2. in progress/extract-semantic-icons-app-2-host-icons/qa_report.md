# QA report: host projects add icon names, own SVGs and whole icon sets

Result: every test passed. There are no bugs and there were no design tests.

## Methodology

Screenshots were collected into `screenshots/` beside this report. Every image referenced below exists there. The run followed `3. frontend_qa.md`.

Step 4 of the plan was corrected during this run. The plan copied only the course directory, which made the category check fail for every `icon:` value. It now copies `demo_content/course_categories.yaml` beside the course copy. The step 4 results below come from the corrected procedure.

## Diff scoping

Class: FULL. Changed files that triggered it include `freedom_ls/icons/templates/cotton/icon.html`, `static/icons/dev_demo_badge.svg`, `static/icons/dev_demo_set.json`, `freedom_ls/icons/*.py`, `freedom_ls/content_engine/icon_validation.py` and `config/settings_dev.py`. Nothing was skipped: desktop, tablet and mobile passes were all in scope.

## Smoke gate

Pass. Pages loaded: `/` and `/courses/`.

## Design check

No design states tested.

## Layout probe

| Test id | Viewport | URL | Screenshot | Result |
| --- | --- | --- | --- | --- |
| 2 | desktop | `/accounts/login/` | ![](screenshots/page-2026-12-13T06-34-26-382Z.png) | clean |
| 1 | desktop | `/` | ![](screenshots/page-2026-12-13T06-34-59-859Z.png) | clean |
| 1 | desktop | `/courses/` | ![](screenshots/page-2026-12-13T06-35-07-785Z.png) | clean |
| 1 | desktop | `/courses/content-widgets-demo-reference/1/` | ![](screenshots/page-2026-12-13T06-35-16-099Z.png) | clean |
| 1 | desktop | `/educator/organisations/demodev/dashboard` | ![](screenshots/page-2026-12-13T06-35-36-092Z.png) | clean |
| 1 | desktop | `/educator/organisations/demodev/cohorts/<id>` | ![](screenshots/page-2026-12-13T06-35-54-378Z.png) | clean |
| 1 | desktop | `/admin/` | ![](screenshots/page-2026-12-13T06-36-01-315Z.png) | clean |
| 3.1 | desktop | `/courses/` | ![](screenshots/page-2026-12-13T06-36-25-821Z.png) | clean |
| 3.1 | desktop | `/` | ![](screenshots/page-2026-12-13T06-36-34-399Z.png) | clean |
| 3.1 | mobile | `/courses/` | ![](screenshots/page-2026-12-13T06-36-46-970Z.png) | clean |
| 1 | mobile | `/educator/organisations/demodev/cohorts` | ![](screenshots/page-2026-12-13T06-36-59-931Z.png) | clean (see note 1) |
| 3.1 | tablet | `/` | ![](screenshots/page-2026-12-13T06-37-08-696Z.png) | clean |
| 3.3 | desktop | `/courses/` | ![](screenshots/page-2026-12-13T06-37-23-697Z.png) | clean |

## Test results

| Test id | Viewport | Result | Screenshot | Notes |
| --- | --- | --- | --- | --- |
| 0.4 | desktop | pass | none | `manage.py check` reports no issues. |
| 2 | desktop | pass | ![](screenshots/page-2026-12-13T06-34-26-382Z.png) | `show_password` swaps to `hide_password` and back. The field toggles between password and text. |
| 1 | desktop | pass | ![](screenshots/page-2026-12-13T06-34-59-859Z.png) | `/` has 57 icons, all with `data-icon` and `aria-hidden` or `role=img`. No console errors. |
| 1 | desktop | pass | ![](screenshots/page-2026-12-13T06-35-07-785Z.png) | `/courses/` has 49 well-formed icons. |
| 1 | desktop | pass | ![](screenshots/page-2026-12-13T06-35-16-099Z.png) | The course home redirects to the first topic. The topic and next icons are fine. One svg without `data-icon` is a KaTeX sqrt glyph, not an icon. |
| 1 | desktop | pass | ![](screenshots/page-2026-12-13T06-35-36-092Z.png) | Educator dashboard sidebar icons render. Cohort table sort icons swap from `sort_neutral` to `sort_asc` on click. |
| 1 | desktop | pass | ![](screenshots/page-2026-12-13T06-35-54-378Z.png) | Cohort overview icons are fine. |
| 1 | desktop | pass | ![](screenshots/page-2026-12-13T06-36-01-315Z.png) | Admin home uses unfold's own icon font and has no `<c-icon>` svgs. It renders with no console errors. |
| 3.1 | desktop | pass | ![](screenshots/page-2026-12-13T06-36-25-821Z.png) | Course A shows the outline badge from `static/icons/dev_demo_badge.svg` in `currentColor`. The svg has `data-icon=dev_demo_badge`, `role=img` and `aria-label` equal to the course title. |
| 3.1 | desktop | pass | ![](screenshots/page-2026-12-13T06-36-34-399Z.png) | The badge also shows on the dashboard row (see note 2). |
| 3.2 | desktop | pass | ![](screenshots/page-2026-12-13T06-36-25-821Z.png) | Course B shows the heroicons `bookmark-square` override, not a bell. `data-icon=dev_demo_marker`. |
| 3.1 | mobile | pass | ![](screenshots/page-2026-12-13T06-36-46-970Z.png) | Badge and override render at 375px. All 49 icons are well-formed. |
| 1 | mobile | pass | ![](screenshots/page-2026-12-13T06-36-59-931Z.png) | The menu toggle opens the navigation sheet. Every nav icon renders. |
| 3.1 | tablet | pass | ![](screenshots/page-2026-12-13T06-37-08-696Z.png) | The dashboard at 768px shows the badge and override at the row's smaller size. 45 icons are well-formed. |
| 3.3 | desktop | pass | ![](screenshots/page-2026-12-13T06-37-23-697Z.png) | `icon=bell` with `icon_fallback=dev-demo:bell` shows a bell and no error (see note 3). |
| 3.4 | desktop | pass | ![](screenshots/page-2026-12-13T06-37-23-697Z.png) | `icon=not-a-real-icon` shows the default course icon. The page loads with no console errors. |
| 4 | desktop | pass | none | On a temp copy, `dev_demo_badge` and `dev_demo_marker` exit 0. `cuorse` exits 1 with an icon error that lists no semantic names. The plan was corrected as described under Methodology. |
| 5 | desktop | pass | ![](screenshots/element-2026-12-13T06-37-48-734Z.png) | An added `<circle>` appeared on reload without a server restart. After `git checkout` the original (1 circle) was back. Course icon fields were restored to their step 0.6 values. |

## Data changes

| What changed | Agent call or command | Files written |
| --- | --- | --- |
| The dev DB was unseeded: only the example.com site existed and login returned 500. Ran `create_demo_data --yes` and `content_save demo_content DemoDev`. Created a Learner for demodev@email.com and registered it on "Content Widgets - Demo Reference" (icon `notes`, fallback empty) and "Forklift Safety Basics" (icon empty, fallback empty). | `create_demo_data --yes`, `content_save demo_content DemoDev`, and a QA data helper call for the Learner and registrations | none |

Step 3 and 5 edits to the courses' icon fields were restored to the values above. The step 5 SVG edit was reverted with `git checkout`.

## Bug status

No `bug` records, so there are no rows.

| Bug | Status |
| --- | --- |
| none | n/a |

## General notes

1. On mobile, the layout probe flagged "header and sidebar ink intersect" on the educator cohorts page. That is the open modal navigation sheet over the blurred backdrop, by design, so it is recorded as clean.
2. The plan expected the dashboard badge to be smaller than the `/courses/` one. At desktop the dashboard tile is `size-12`, larger than the `size-9` on `/courses/`. This is the dashboard's existing card design and this branch did not change it. At tablet the dashboard row uses the smaller `size-9` tile. The plan wording may be worth correcting.
3. In step 3.3, a literal glyph svg carries no `data-icon`. This is also true on `main`, where `data-icon` holds a semantic name only.
4. The dev DB had no demo data at the start, so the plan's step 0.6 data was created from scratch. The login credentials in the QA config worked only after seeding.
5. The admin home (unfold) uses its own icon font, so it has no `<c-icon>` icons to check.

status: ok · reason: report rendered, 0 bugs documented
