# QA report: organisation configuration through the educator interface

## Methodology

The plan in `3. frontend_qa.md` was run in the browser against the dev server. Screenshots were collected into `screenshots/` beside this report, and every image linked below exists there. Tests ran at desktop; the mobile (375px) and tablet (768px) viewports were run for the three pages named in the plan's Viewports section. The smoke gate passed, so no steps were skipped because of an abort.

Summary: 7 bugs (B1-B7) found. One test (2.4) was skipped.

## Diff scoping

Class: `FULL`. Changed files that triggered it include `freedom_ls/educator_interface/templates/...`, `freedom_ls/messaging_policy/templates/...`, `freedom_ls/educator_interface/static/educator_interface/js/alpine-components.js` and 70 more. Nothing was skipped by scoping: everything ran.

## Smoke gate

Outcome: pass. Pages loaded: `/` and `/educator/organisations/northside/organisation-settings`.

## Design check

No design states tested.

## Bug B1: Logo field headings are larger than the Logos panel title

Manifestations:
- `1.2-heading-hierarchy` (desktop)

![](screenshots/page-2026-12-11T15-58-50-677Z.png)

Expected: each logo field's heading sits below the panel title in the hierarchy (smaller than the 18px "Logos" h2), as section headings do in other panels.

Actual: the three h3 field headings in `organisation_logos_form.html` carry only `font-semibold` and render at 24px, larger than the panel title.

## Bug B2: Messaging settings rows are drawn as bordered boxes inside the card

Manifestations:
- `4.checklist-sections` (desktop)

![](screenshots/page-2026-12-11T15-58-50-677Z.png)

Expected: rows are sections inside one card, never cards inside a card.

Actual: each row is a `<fieldset>` keeping the browser's default 1px border and padding, so every row reads as a box inside the panel (`messaging_setting_row.html`).

## Bug B3: Organisation settings page heading is only the organisation's name

Manifestations:
- `1.2-page-heading` (desktop)

![](screenshots/page-2026-12-11T15-58-50-677Z.png)

Expected: the page says what it is. The plan asked for a subtitle if the default ObjectViewConfig heading does not read well.

Actual: the heading reads "Northside" and the tab title "Northside — Northside — DemoDev". Nothing names the page Organisation settings.

## Bug B4: Override and Use default drop keyboard focus to the page body

Manifestations:
- `4.5-focus` (desktop)

![](screenshots/page-2026-12-11T17-02-00-000Z.png)

Expected: after Override, focus moves to the revealed Open/Closed choice. After Use default, focus returns to the Override button.

Actual: both buttons hide themselves on activation and `document.activeElement` becomes `<body>`. The fix belongs in `inheritableSetting` in `educator_interface/static/educator_interface/js/alpine-components.js`.

## Bug B5: Messaging settings form has no CSRF token, so the JavaScript-off save is refused

Manifestations:
- `4.6` (desktop)

![](screenshots/page-2026-12-11T17-05-00-000Z.png)

Expected: with JavaScript off, choosing a radio and pressing Save stores the value.

Actual: the POST answers 403 "CSRF token missing". `messaging_policy/partials/messaging_settings_form.html` renders no `csrfmiddlewaretoken` field (the About form has one). HTMX supplies the token from `<body hx-headers>` only when JavaScript runs.

## Bug B6: Read-only messaging settings look like links and repeat the choice

Manifestations:
- `5.6-5.7` (desktop)

![](screenshots/page-2026-12-11T17-20-00-000Z.png)

Expected: read-only rows show each flag's label as plain text, its current choice once, and the inherited value.

Actual: flag labels are in the primary link colour though not interactive, and an inheriting row shows "Use default" then "Use default: Open, from the platform default" (`messaging_policy/panels/messaging_settings.html`, read-only branch).

## Bug B7: Registration messaging settings dialog stays open after Save

Manifestations:
- `6.1-6.2` (desktop)

![](screenshots/page-2026-12-11T17-27-00-000Z.png)

Expected: Save stores the value, shows the toast and closes the dialog.

Actual: the value is stored and the toast shows. The 200 response carries `HX-Trigger: closeModal` with `HX-Reswap: none`. `closeModal` fires on the form, but `#app-modal` stays open. Dispatching `closeModal` on body by hand closes it. Every save leaves the dialog open.

## Layout probe

| Test id | Viewport | URL | Screenshot | Result |
| --- | --- | --- | --- | --- |
| 1.2 | desktop | `/educator/organisations/northside/organisation-settings` | ![](screenshots/page-2026-12-11T15-58-50-677Z.png) | clean |
| 3.6 | desktop | `/educator/organisations/northside/organisation-settings` | ![](screenshots/page-2026-12-11T16-55-10-000Z.png) | clean |
| viewports | mobile | `/educator/organisations/northside/organisation-settings` | ![](screenshots/page-2026-12-11T16-44-52-111Z.png) | clean |
| viewports | mobile | `/educator/organisations/northside/cohorts/<Cohort A>/__tabs/settings` | ![](screenshots/page-2026-12-11T16-44-53-723Z.png) | clean |
| viewports | mobile | `/educator/organisations/northside/cohorts/<Cohort A>/__tabs/courses` | ![](screenshots/page-2026-12-11T16-44-55-415Z.png) | clean |
| viewports | tablet | `/educator/organisations/northside/organisation-settings` | ![](screenshots/page-2026-12-11T16-44-56-987Z.png) | clean |
| viewports | tablet | `/educator/organisations/northside/cohorts/<Cohort A>/__tabs/settings` | ![](screenshots/page-2026-12-11T16-44-58-744Z.png) | clean |
| viewports | tablet | `/educator/organisations/northside/cohorts/<Cohort A>/__tabs/courses` | ![](screenshots/page-2026-12-11T16-45-00-325Z.png) | clean |

## Data changes

| What changed | Agent call or command | Files written |
| --- | --- | --- |
| The branch dev database had no DemoDev site (dropped by a batch worktree teardown). It was rebuilt, then `create_demo_data --yes`, `content_save demo_content DemoDev` and the plan's `qa_create_direct_messaging_scenario` seed were run. | DB drop, DB create, Migrate | none |
| Re-verifying the JavaScript-off save set Northside's cohort-peer messaging flag to Open. | Browser save on organisation settings | none |

## Bug status

- **FIXED** (commit: 37e9fe788) — B1 Logo field headings are larger than the Logos panel title
- **FIXED** (commit: 8a7b5a2a2) — B2 Messaging settings rows are drawn as bordered boxes inside the card
- **FIXED** (commit: 5d4868095, tab title: 286acd7e9 with django-panel-framework 85ffef2) — B3 Organisation settings page heading is only the organisation's name (the user chose the subtitle; the tab title now reads "Organisation settings — Northside — DemoDev" through the new `InstanceView.get_document_heading()`) — after the fix: ![](screenshots/fixed/page-2026-12-12T04-21-19-408Z.png)
- **FIXED** (commit: 519c46190) — B4 Override and Use default drop keyboard focus to the page body
- **FIXED** (commit: 7c7351000) — B5 Messaging settings form has no CSRF token, so the JavaScript-off save is refused (approved by the user)
- **FIXED** (commit: 2ad8d9ad8) — B6 Read-only messaging settings look like links and repeat the choice
- **FIXED** (commit: b850550e4) — B7 Registration messaging settings dialog stays open after Save

## General notes

- Test 2.4 was skipped. The course page's organisation card (`course_detail.html`) shows only for a course offered by exactly one organisation. The seeded course "Functionality Demo - Course Parts" has no single organisation, so no card renders for `l1`. The data helper could not be used because the subagent pool hit its usage limit during this run. The bio on the learner's course page is therefore unverified.
- Passing tests with no screenshot (1.1, 1.3-1.5, 2.1-2.3, 3.2, 5.5, 5.8, 6.4) were checked in the browser and recorded as notes only.
- Test 3.2: the first drop used a hand-copied, corrupted PNG and was correctly refused with the invalid-image message. The real file uploaded through the input saved.
- Test 5.2: Closed equals the platform default, so the organisation's course-peer flag was overridden to Open to show a change in the cohort's inherited value.
- At 375px the only control below 24px is the course-title link (22px tall), which predates this branch.
- Settings changed during the run were reverted where the plan asked (site flag put back to inherit, Northside name change reverted).

status: ok · reason: 7 bugs — 7 fixed, 0 unresolved; tab-title follow-up fixed by /sdd:qa_fix; report rendered, screenshots verified
