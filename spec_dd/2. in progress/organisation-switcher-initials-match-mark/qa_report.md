# Frontend QA report: Organisation switcher draws the same initials as the organisation mark

Branch `organisation-switcher-initials-match-mark`. This is the second QA run, re-checking after the pull request review fixes. Server ran on port 8997.

**Result: 14 test records, all pass. No bugs.**

## Methodology

Screenshots were collected into `screenshots/` beside this report, and every image referenced below exists there. The plan is `3. frontend_qa.md`. Tests 1 to 4 ran at the desktop, mobile and tablet viewports, and below `lg` the switcher was used inside the navigation sheet.

## Diff scoping

Class: `FULL`. Changed files that triggered it: `freedom_ls/educator_interface/scoping.py`, `freedom_ls/organisations/models.py`, their tests, `pyproject.toml`, `uv.lock`, `claude_plugins/fls-dev/resources/mockup_shells.md`, `claude_plugins/fls-dev/skills/panel-framework/SKILL.md`, `docs/user_manual/reference/about-educator-roles.md`, the qa-data-helper agent memory and the spec documents. Non-`.py` files changed (Rule 4), so nothing was skipped and everything ran.

## Smoke gate

Pass. Pages loaded: `/` and `/educator/organisations/northside/dashboard`.

## Design check

No design states tested. There were no `<section>.<n>-design` tests.

## Test results

| Test | Viewport | Result | Screenshot | Notes |
|---|---|---|---|---|
| 1 | desktop | pass | ![](screenshots/page-2026-12-17T10-39-15-108Z.png) | Trigger `NO`. Menu tiles `NO`, `AC` (Acme Corp Ltd), `AL` ((Acme) Ltd), and Logo Org shows its image, which loaded. Settings and course-page previews show `NO`. Every letter tile is 24x24 with grey fill and 10px bold blue text, centred. All names start at x=68. |
| 1 | mobile | pass | ![](screenshots/page-2026-12-17T10-43-46-230Z.png) | In the sheet: trigger `NO`, tiles as on desktop, plus unknown icon for 123 and `ZE` for Zed. Rows are 40px, no wrapping (menu 341px wide), menu inside the viewport. |
| 1 | tablet | pass | ![](screenshots/page-2026-12-17T10-44-39-370Z.png) | Menu 734px wide inside the viewport, same tiles, rows 40px, names aligned. |
| 2 | desktop | pass | ![](screenshots/page-2026-12-17T10-40-37-708Z.png) | The 123 option and the trigger after choosing it both draw the unknown icon (16px svg centred in the 24px tile, same grey fill). Previews match. Chevron stays on the right (11px gap), points down closed and up open, `aria-expanded` toggles. |
| 2 | mobile | pass | ![](screenshots/page-2026-12-17T10-44-00-172Z.png), ![](screenshots/page-2026-12-17T10-44-05-441Z.png) | Chose 123 in the sheet and landed on `/123/dashboard`. Trigger shows the icon with the chevron on the right. Previews show the same icon. No sideways scroll (scrollWidth 375). |
| 2 | tablet | pass | ![](screenshots/page-2026-12-17T10-44-57-392Z.png) | Trigger and previews show the icon. No sideways scroll (scrollWidth 768). |
| 3 | desktop | pass | ![](screenshots/page-2026-12-17T10-41-58-831Z.png) | Solo Educator lands on `/educator/organisations/123/dashboard`. The Organisation box is a plain span reading `123` with the unknown icon. It has no chevron and no focusable element, and clicking it opens nothing. |
| 3 | mobile | pass | ![](screenshots/page-2026-12-17T10-42-51-178Z.png) | In the sheet: same as desktop. |
| 3 | tablet | pass | ![](screenshots/page-2026-12-17T10-43-18-667Z.png) | In the sheet: same as desktop. |
| 4 | desktop | pass | ![](screenshots/page-2026-12-17T10-41-09-721Z.png) | Switching to Acme Corp Ltd gave `AC`, and back restored `NO`. The create item's dashed tile is unchanged. Creating Zed landed on `/zed/dashboard` with `ZE` on the trigger, and the option shows `ZE` and is checked. Learner chips show `D` (demo learners have no names, so the first letter of the username) and Solo Educator shows `SE`. No console errors or warnings, and every `<img>` loaded. |
| 4 | mobile | pass | none | Switching to Acme Corp Ltd and back worked as on desktop. No console errors or warnings. |
| 4 | tablet | pass | none | Switching to Acme Corp Ltd landed on its settings with `AC`, and back restored 123. No console errors or warnings. |

## Layout probe

| Test | Viewport | URL | Screenshot | Result |
|---|---|---|---|---|
| 1 | desktop | `/educator/organisations/northside/dashboard` | ![](screenshots/page-2026-12-17T10-39-15-108Z.png) | clean |
| 1 | desktop | `/educator/organisations/northside/organisation-settings` | ![](screenshots/page-2026-12-17T10-39-38-796Z.png) | clean |
| 2 | desktop | `/educator/organisations/123/organisation-settings` | ![](screenshots/page-2026-12-17T10-40-37-708Z.png) | clean |
| 4 | desktop | `/educator/organisations/zed/dashboard` | ![](screenshots/page-2026-12-17T10-41-09-721Z.png) | clean |
| 4 | desktop | `/educator/organisations/demodev/learners` | ![](screenshots/page-2026-12-17T10-41-22-440Z.png) | clean |
| 3 | desktop | `/educator/organisations/123/dashboard` | ![](screenshots/page-2026-12-17T10-41-58-831Z.png) | clean |
| 3 | mobile | `/educator/organisations/123/dashboard` | ![](screenshots/page-2026-12-17T10-43-07-588Z.png) | clean |
| 3 | tablet | `/educator/organisations/123/dashboard` | ![](screenshots/page-2026-12-17T10-43-24-693Z.png) | clean |
| 1 | mobile | `/educator/organisations/northside/dashboard` | ![](screenshots/page-2026-12-17T10-43-46-230Z.png) | clean |
| 2 | mobile | `/educator/organisations/123/organisation-settings` | ![](screenshots/page-2026-12-17T10-44-05-441Z.png) | clean |
| 2 | tablet | `/educator/organisations/123/organisation-settings` | ![](screenshots/page-2026-12-17T10-44-57-392Z.png) | clean |

At mobile the probe flagged header/sidebar overlap only while the modal navigation sheet was open over the dimmed page (or still animating closed). That is how the shell draws navigation below `lg`, so it is not a defect. The layout records above were taken with the sheet closed and have no flags.

## Data changes

| What changed | Made by | Files written |
|---|---|---|
| Created organisation "(Acme) Ltd" (slug `acme-ltd`, no logo) on DemoDev. Deleted leftover organisation "Zed" from the previous run so Test 4 can create it again. Northside, Acme Corp Ltd, 123, Logo Org and Solo Educator (`solo.educator@example.com` / `testpass123`) were already correct. | `sdd:qa-data-helper` | none |

## Bug status

No bugs.

| Bug | Status |
|---|---|
| none | n/a |

## General notes

- Pre-existing observation, not a failure and not caused by this branch: at desktop the switcher menu is 206px wide, so "Northwind Logistics" wraps onto two lines. Its tile is still 24px and its name starts at the same x as the other options. At mobile and tablet the menu is wider and it does not wrap. Close-up: ![](screenshots/element-2026-12-17T10-39-27-407Z.png)
- Test 4 at mobile and tablet had no screenshot. Their results are in the notes above.
- Screenshot compression ran and found nothing over 1024KB.
