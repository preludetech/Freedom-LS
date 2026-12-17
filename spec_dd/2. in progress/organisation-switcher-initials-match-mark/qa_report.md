# QA report: the Organisation switcher draws the same initials as the organisation mark

All four tests passed. No bugs were found.

## Methodology

Screenshots were collected into `spec_dd/2. in progress/organisation-switcher-initials-match-mark/screenshots/`. Every image referenced below exists beside this report. The test plan is `3. frontend_qa.md`.

Viewport coverage:

- Mobile: Test 1.
- Tablet: Tests 2 and 3.
- Desktop: Tests 1 to 4.

| Test | Viewport | Result | Screenshot | Notes |
|---|---|---|---|---|
| 1 | desktop | pass | ![](screenshots/page-2026-12-17T08-26-18-370Z.png) | Trigger shows NO. Menu shows Northside NO and Acme Corp Ltd AC. Logo Org shows its logo. Tiles are 24x24 and NO is not clipped (scrollWidth 24). Names are aligned with the other options. |
| 1 | desktop | pass | ![](screenshots/page-2026-12-17T08-26-25-976Z.png) | Organisation settings for Northside: the profile logo preview and the course-page mark both show NO, the same letters as the switcher tile. |
| 1 | mobile | pass | ![](screenshots/page-2026-12-17T08-27-21-024Z.png) | In the navigation sheet the trigger shows NO. The options are AC, NO, NL, DE and HC, plus the Logo Org image and the 123 icon. Tiles fit and names are not shifted. |
| 2 | desktop | pass | ![](screenshots/page-2026-12-17T08-26-30-382Z.png) | The 123 option and trigger draw the question-mark-circle icon (data-icon=unknown). It is centred, smaller than the tile, on the grey fill. The settings preview mark shows the same icon. The chevron is on the right and turns up when the menu opens. |
| 2 | tablet | pass | ![](screenshots/page-2026-12-17T08-27-29-862Z.png) | On 123 the trigger and checked option draw the unknown icon. Other tiles match desktop. The chevron turns up while the menu is open. |
| 3 | tablet | pass | none | Solo Educator lands on `/educator/organisations/123/dashboard`. There is a single unknown-icon tile, no Switch organisation button, and the tile is not inside a button. |
| 3 | desktop | pass | ![](screenshots/page-2026-12-17T08-27-56-951Z.png) | The Organisation box shows 123 with the question-mark icon, no chevron, and is not a button. No console errors. |
| 4 | desktop | pass | ![](screenshots/page-2026-12-17T08-27-09-476Z.png) | Switching Northside to Acme Corp Ltd updated the page and the trigger to AC. Switching back restored NO. The create item's dashed + tile is unchanged. Created Zed: its option shows ZE, and the switcher landed on Zed with ZE on the trigger. Learner avatar chips are unchanged (D for the one-word demodev_sN names). No console errors and no broken images. |

Three screenshots in `screenshots/` are not tied to a test record: `page-2026-12-17T08-26-56-764Z.png`, `page-2026-12-17T08-27-42-934Z.png` and `page-2026-12-17T08-27-54-230Z.png`. They are supporting captures.

## Diff scoping

The class is FULL. The changed files that triggered it were:

- `freedom_ls/educator_interface/scoping.py`
- `freedom_ls/educator_interface/tests/test_scoping.py`
- `freedom_ls/educator_interface/tests/test_views.py`
- `pyproject.toml`
- `uv.lock`
- the spec docs

Nothing was skipped. Everything ran, per the viewport coverage above.

## Smoke gate

The smoke gate passed. It loaded `/` and `/educator/organisations/northside/dashboard`.

## Design check

No design states tested.

## Layout probe

Not run. No layout-probe records were written for this run.

## Data changes

| What changed | Made by | Files written |
|---|---|---|
| The `create_demo_data --yes` command ran on an empty branch dev DB. It created the organisations Northside, Acme Corp Ltd, 123 and Logo Org on DemoDev. Logo Org has an 8x8 PNG logo. It also created the user `solo.educator@example.com` (password `testpass123`) with `organisation_admin` on 123 only, using `qa_create_single_org_educator`. | Commands run through the QA data helper | none |
| The organisation Zed was created through the UI in Test 4. | Test 4 itself | none |

## Bug status

| Bug | Status |
|---|---|
| none found | n/a |

## General notes

- Nothing was left untested. The Solo Educator test on tablet has no screenshot, so it is covered by notes only.
- No difficulties, and nothing out of place was seen.

status: ok · reason: report rendered, 0 bugs documented
