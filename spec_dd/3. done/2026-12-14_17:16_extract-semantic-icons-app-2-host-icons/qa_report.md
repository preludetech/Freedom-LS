# Frontend QA report: extract-semantic-icons-app-2-host-icons

This is the second QA run, after the PR review fixes. The branch already contained origin/main, so there was no rebase. Every test passed and there are no bug records.

## Methodology

I ran the plan in `3. frontend_qa.md` in a browser at desktop (1920x1080), mobile (375px) and tablet (768px). I collected the screenshots in `screenshots/` beside this report, and every image referenced below exists there. Steps 0.4, 4 and 5 are command or file checks. Step 4 ran on a temporary copy of the demo content, which was deleted afterwards. Step 5 edited `static/icons/dev_demo_badge.svg` and reverted it with `git checkout`, and `static/` is clean.

## Diff scoping

The class is **FULL**. The triggering files include `freedom_ls/icons/templates/cotton/icon.html`, `static/icons/dev_demo_badge.svg`, `static/icons/dev_demo_set.json`, `freedom_ls/icons/*.py`, `config/settings_dev.py`, `freedom_ls/content_engine/icon_validation.py` and `freedom_ls/content_engine/schema.py`. Docs, tests and spec files make up 66 paths in total. Nothing was skipped: the desktop, mobile and tablet passes all ran.

## Smoke gate

The smoke gate **passed**. It loaded `/` and `/courses/`.

## Design check

No design states tested.

## Test results

| Test | Viewport | Result | Screenshot | Notes |
| --- | --- | --- | --- | --- |
| 0.4 | n/a | pass | none | `manage.py check` reports no issues and has no `icons.*` line. |
| 2 password show/hide | desktop | pass | [login](screenshots/page-2026-12-14T14-54-03-780Z.png) | The icon swaps show_password, hide_password, show_password. The field toggles between password and text. The icons are `aria-hidden` and carry `data-icon`. |
| 1 /courses/ | desktop | pass | [courses](screenshots/page-2026-12-14T14-55-03-689Z.png) | 51 icon svgs, all with `data-icon` and valid accessibility attributes. Only the 3 debug-toolbar svgs lack `data-icon`. No icon is wider than 80px. |
| 1 dashboard `/` | desktop | pass | [dashboard](screenshots/page-2026-12-14T14-55-39-235Z.png) | 93 svgs, all valid. The user menu opens. The carousel arrows are 20px. |
| 1 topic | desktop | pass | [topic](screenshots/page-2026-12-14T14-55-28-066Z.png) | The course home redirects to the first topic (200). The topic and check icons render. |
| 1 educator home | desktop | pass | [educator](screenshots/page-2026-12-14T14-55-51-949Z.png) | The nav icons all carry `data-icon` and `aria-hidden`. |
| 1 cohort | desktop | pass | [overview](screenshots/page-2026-12-14T14-56-11-684Z.png), [learners](screenshots/page-2026-12-14T14-56-48-307Z.png) | 57 svgs, all valid. The sort icon goes sort_asc, sort_desc, sort_asc on clicks. The org switcher chevron rotates 0, 180, 0 degrees. |
| 1 cohort dropdown | desktop | pass | [dropdown](screenshots/page-2026-12-14T14-57-00-000Z.png) | `aria-expanded=true`, the chevron is rotated 180 degrees and the menuitemradio is visible. |
| 1 admin | desktop | pass | [admin](screenshots/page-2026-12-14T14-57-09-497Z.png) | The page returns 200. Unfold draws no `<c-icon>` svgs and shows no raw semantic names. See General notes for the `/favicon.ico` 404. |
| 3.1 own SVG | desktop | pass | [courses](screenshots/page-2026-12-14T14-58-03-267Z.png), [dashboard](screenshots/page-2026-12-14T14-58-28-226Z.png) | Course A shows the outline badge in `currentColor`. The svg has `data-icon=dev_demo_badge`, `role=img` and the course title as `aria-label`. It is 36px on `/courses/` and 48px on the dashboard at desktop. |
| 3.2 override | desktop | pass | [courses](screenshots/page-2026-12-14T14-58-03-267Z.png) | Course B shows the heroicons bookmark-square glyph, not a bell. It carries `data-icon=dev_demo_marker`, `role=img` and the course title as `aria-label`. |
| 5 SVG edit | desktop | pass | [element](screenshots/element-2026-12-14T14-58-14-186Z.png) | After adding a second `<circle>`, a reload without a server restart showed 2 circles. After the revert and a reload it was back to 1. |
| 3.1 | mobile | pass | [courses](screenshots/page-2026-12-14T14-58-38-696Z.png) | The badge and marker are 36px. All 51 svgs are well-formed. There is no horizontal overflow (scrollWidth 375). |
| 1 cohort | mobile | pass | [cohort](screenshots/page-2026-12-14T14-58-54-006Z.png) | The "Open navigation panel" toggle opens the bottom sheet. Every nav icon is 16px. Esc closes the sheet. There is no overflow. |
| 1 dashboard | mobile | pass | [dashboard](screenshots/page-2026-12-14T14-59-11-483Z.png) | 93 svgs, all well-formed. The badge and marker are 36px. There is no overflow. |
| 3.1 | tablet | pass | [dashboard](screenshots/page-2026-12-14T14-59-21-524Z.png) | The badge and marker are 36px. 93 svgs, all well-formed. There is no overflow. |
| 1 cohort | tablet | pass | [learners](screenshots/page-2026-12-14T14-59-33-375Z.png) | The nav toggle is shown. The table becomes stacked cards. The sort control and quick-view icons render. 57 svgs, all well-formed. There is no overflow. |
| 3.3 literal glyph | desktop | pass | [courses](screenshots/page-2026-12-14T15-00-16-757Z.png) | With `icon=bell` and `icon_fallback=dev-demo:bell` the card shows a bell. It has `role=img` with the course title as label, and the page loads without console errors. |
| 3.4 unknown icon | desktop | pass | [courses](screenshots/page-2026-12-14T15-00-16-757Z.png) | With `icon=not-a-real-icon` and no fallback, the card shows the default course icon (`data-icon=course`). The page returns 200 with no console errors. |
| 4 content validation | n/a | pass | none | `dev_demo_badge` and `dev_demo_marker` exit 0. `cuorse` exits 1 with an error on the `icon` field that names the registered sets (dev-demo, heroicons, lucide, phosphor, tabler) and lists no semantic names. |

## Layout probe

| Test | Viewport | URL | Screenshot | Result |
| --- | --- | --- | --- | --- |
| 2 | desktop | `/accounts/login/` | [shot](screenshots/page-2026-12-14T14-54-03-780Z.png) | clean |
| 1-courses | desktop | `/courses/` | [shot](screenshots/page-2026-12-14T14-55-03-689Z.png) | clean |
| 1-dashboard | desktop | `/` | [shot](screenshots/page-2026-12-14T14-55-39-235Z.png) | clean |
| 1-topic | desktop | `/courses/forklift-safety-basics/1/` | [shot](screenshots/page-2026-12-14T14-55-28-066Z.png) | clean |
| 1-educator | desktop | `/educator/organisations/demodev/dashboard` | [shot](screenshots/page-2026-12-14T14-55-51-949Z.png) | clean |
| 1-cohort | desktop | `/educator/organisations/demodev/cohorts/13c2b23e-cde5-48e1-bd1c-159fafc815a7/__tabs/learners` | [shot](screenshots/page-2026-12-14T14-56-48-307Z.png) | clean |
| 1-admin | desktop | `/admin/` | [shot](screenshots/page-2026-12-14T14-57-09-497Z.png) | clean |
| 3.1 | desktop | `/courses/` | [shot](screenshots/page-2026-12-14T14-58-03-267Z.png) | clean |
| 3.1 | desktop | `/` | [shot](screenshots/page-2026-12-14T14-58-28-226Z.png) | clean |
| 3.1 | mobile | `/courses/` | [shot](screenshots/page-2026-12-14T14-58-38-696Z.png) | clean |
| 1-cohort | mobile | `/educator/organisations/demodev/cohorts/13c2b23e-cde5-48e1-bd1c-159fafc815a7` | [shot](screenshots/page-2026-12-14T14-58-54-006Z.png) | flag "overlap: header and sidebar ink intersect", judged not a defect (see General notes) |
| 1-dashboard | mobile | `/` | [shot](screenshots/page-2026-12-14T14-59-11-483Z.png) | clean |
| 3.1 | tablet | `/` | [shot](screenshots/page-2026-12-14T14-59-21-524Z.png) | clean |
| 1-cohort | tablet | `/educator/organisations/demodev/cohorts/13c2b23e-cde5-48e1-bd1c-159fafc815a7/__tabs/learners` | [shot](screenshots/page-2026-12-14T14-59-33-375Z.png) | clean |
| 3.3 | desktop | `/courses/` | [shot](screenshots/page-2026-12-14T15-00-16-757Z.png) | clean |

## Data changes

| What changed | Made by | Files written |
| --- | --- | --- |
| Before any change: admin demodev@email.com was already registered on course B "Content Widgets - Demo Reference" (`icon='notes'`, `icon_fallback=''`) and course A "Forklift Safety Basics" (`icon=''`, `icon_fallback=''`). Nothing was created. | none | none |
| Course A forklift-safety-basics: `icon` '' to `dev_demo_badge`. Course B content-widgets-demo-reference: `icon` `notes` to `dev_demo_marker`. Both `icon_fallback` values stay ''. | `sdd:qa-data-helper`, queryset `.update()` | none |
| Course A: `icon` to `bell`, `icon_fallback` to `dev-demo:bell`. Course B: `icon` to `not-a-real-icon`, `icon_fallback` ''. This bypasses validation. | `sdd:qa-data-helper`, queryset `.update()` | none |
| Restored the step 0.6 values: course A `icon=''` and `icon_fallback=''`. Course B `icon='notes'` and `icon_fallback=''`. | `sdd:qa-data-helper` | none |

Step 5 also edited and reverted `static/icons/dev_demo_badge.svg` by hand. It is back to its committed state.

## Bug status

No bug records, so there are no rows.

## General notes

- **Admin favicon 404.** The admin page logs a 404 for `/favicon.ico`. Admin templates don't extend `_base.html`, which holds the favicon link, so the browser falls back to `/favicon.ico`. This is pre-existing and unrelated to this branch.
- **Dashboard badge size.** The plan says the dashboard badge is shown at a "smaller size". That holds only below desktop, where it is 36px, the same as `/courses/`. At desktop the dashboard tile is 48px against 36px on `/courses/`. That is the dashboard's existing design, not something this branch changed. It is the same result as the previous QA run.
- **Mobile overlap flag.** The flag on the mobile cohort page is the open navigation bottom sheet over the blurred page. That is the phone design described in `claude_plugins/fls-dev/skills/panel-framework/SKILL.md`, where the shell side panel rises as a bottom sheet. I recorded it as a pass.
- **Literal glyph has no `data-icon`.** The literal glyph from test 3.3 carries no `data-icon` attribute, because `data-icon` holds semantic names only. This is the same as main, and the previous QA run noted it too.
- **Debug toolbar svgs.** Three debug-toolbar svgs lack `data-icon`. They are not FLS icons.
- **Not tested.** Nothing in the plan was skipped.

status: ok · reason: report rendered, 0 bugs documented
