# Frontend QA report: user-manual-bugs-render-2026-12-08-upstream

Result: 1 bug found (B1, UNRESOLVED, red lane). Every other test passed.

## Methodology

Screenshots were collected into `screenshots/` next to this report, and every image linked below exists there (21 PNGs in the folder). Desktop ran at 1440x900, the plan's width. Test 7 ran at 390px. The mobile and tablet sweeps ran at 375x812 and 768x1024. No fixer ran in this QA pass.

Before QA, the pre-step front-end check found and fixed one bug in commit 83bef1568: the course progress changelist threw `TypeError ... getComputedStyle` in unfold's numericRangeFilter when there was no course progress data. `SafeSliderNumericFilter` now renders the "Not enough data." message outside `.admin-numeric-filter-wrapper`. It is already fixed and is not a bug of this run.

Four screenshots in the folder are not tied to a record, so they are not linked: `page-2026-12-09T18-14-56-862Z.png`, `page-2026-12-09T18-21-07-245Z.png`, `page-2026-12-09T18-29-22-172Z.png`, `page-2026-12-09T18-29-29-121Z.png`.

## Diff scoping

Class: FULL. Nothing was skipped. Changed files that triggered it:

- `freedom_ls/accounts/admin.py`
- `freedom_ls/api_admin/admin.py`
- `freedom_ls/deadlines/admin.py`
- `freedom_ls/learner_progress/admin.py`
- `freedom_ls/mail/admin.py`
- `freedom_ls/site_aware_models/admin_filters.py`
- `freedom_ls/site_aware_models/static/site_aware_models/css/admin.css`
- `freedom_ls/site_aware_models/templates/site_aware_models/filters/numeric_slider.html`
- `freedom_ls/tests/playwright_helpers.py`
- `pyproject.toml`
- `uv.lock`
- test files

Desktop, mobile and tablet passes all ran.

## Smoke gate

Outcome: pass. Pages loaded: `/` and `/admin/`.

## Design check

No design states tested.

## Test results

| Test | Viewport | Result | Notes |
|---|---|---|---|
| 1 | desktop | pass | Admin index renders with sidebar and app list. The Users link opens the changelist (51 rows). `/static/unfold/js/htmx/htmx.js` loaded and there was no `cdn.jsdelivr.net` request. No script errors. |
| 2 | desktop | pass | Password row shows the argon2 summary and a Reset password button. A mismatched pair re-shows the form with errors. A matching strong password returns "Password changed successfully." and the learner signed in with it. |
| 3 | desktop | pass | Export downloads `User-2026-12-09.csv` at once with all 57 site users. `=SUM(1)` is written as `'=SUM(1)`. The bulk action exports exactly the 2 selected staff rows. Staff with no permissions get HTTP 403 and no download. |
| 4 | desktop | pass | The organisation page has an Object permissions link. The user and group forms render. Granting and removing Can view organisation works. Saving the organisation with no edits shows no errors. |
| 5 | desktop | pass | Revoke, Resume course and Resend each show the right action only on the right rows, and each opens its confirmation inside the admin. Cancel on revoke left the key active. Resume and Resend were not confirmed. |
| 6 | desktop | pass | The slider filter renders with no script errors. The 2026-12-09 date range returns 2 rows, including 22:30. From-time 12:00 returns only the 22:30 row. A To-date earlier than From-date returns HTTP 200 and an empty list with Reset filters. Reset restores all 7 rows. |
| 7.1 | mobile | fail | See B1. |
| 7.1 | tablet | fail | See B1. |
| 7.2 | mobile | pass | The force-delete chevron is on the force-delete page, not the user change page. It is 16x16, untransformed when closed, and turns 180 degrees when open. |
| 7.3 | mobile | pass | Generate cohort report: width 390, no horizontal scroll, label, select and button fit. |
| 7.4 | mobile | pass | Send Test Webhook: width 390, no horizontal scroll, label, select and Preview & Send fit. |
| 7.5 | mobile | pass | The header control opens the sidebar as a drawer. The "Django administration" link goes to `/admin/`. |
| 8 | desktop | pass | Learner dashboard, topic Next over HTMX (outline reads 14%), educator dashboard and cohort Overview and Learners tabs all load over HTMX. No console errors or failed HTMX requests. |
| viewport-sweep | mobile | pass | Nine admin pages at 375x812: HTTP 200, no overflow, no probe flags, no off-screen buttons, no script errors. |
| viewport-sweep | tablet | pass | The same nine pages at 768x1024: same result. |

Screenshots:

- Test 1: ![](screenshots/page-2026-12-09T18-15-05-770Z.png)
- Test 2: ![](screenshots/page-2026-12-09T18-20-07-279Z.png)
- Test 3: ![](screenshots/page-2026-12-09T18-20-36-372Z.png)
- Test 4: ![](screenshots/page-2026-12-09T18-21-29-593Z.png)
- Test 5: ![](screenshots/page-2026-12-09T18-22-15-900Z.png)
- Test 6: ![](screenshots/page-2026-12-09T18-23-54-423Z.png)
- Test 7.3: ![](screenshots/page-2026-12-09T18-27-03-703Z.png)
- Test 7.4: ![](screenshots/page-2026-12-09T18-30-14-519Z.png)
- Test 7.5: ![](screenshots/page-2026-12-09T18-27-47-509Z.png)
- Test 8: ![](screenshots/page-2026-12-09T18-29-58-794Z.png)

## B1: Changelist cells split mid-word below lg now that unfold 0.112 renders tables instead of cards

Manifestations:

- Test 7.1, mobile (390px)
- Test 7.1, tablet (768px)

![](screenshots/page-2026-12-09T18-25-43-384Z.png)
![](screenshots/page-2026-12-09T18-31-01-754Z.png)

Expected: on a phone each changelist row reads cleanly. Values wrap at word boundaries, or the table scrolls sideways inside its card. Nothing is cut off and labels stay whole words.

Actual: unfold 0.112 dropped the below-lg card layout. Rows are now table rows inside an `overflow-x-auto` wrapper. FLS's `admin.css` still sets `overflow-wrap: anywhere` on every `#result_list td` and `th` below 1024px, a workaround for the old 45px card cells. On a table it collapses each column's min-content width. The 11-column course progress table squeezes into the screen with words broken every few letters ("Functio/nality", "Standa/rd Markd/own", learner emails split). Nothing is cut off, there is no page-level horizontal overflow, and the column headers stay whole words. Narrow changelists such as learner messaging config (2 columns) and the outbound email changelist look fine.

Triage: red lane, UNRESOLVED. This is a product decision. The spec keeps `admin.css` workarounds unless a failing test forces a change, the QA plan expects changelist cards on a phone, and unfold 0.112 now draws a sideways-scrolling table. Pick one:

- Let wide changelists scroll sideways: scope or drop the `overflow-wrap: anywhere` rule on `#result_list td/th` below lg.
- Rebuild cards in FLS CSS.
- Keep the current wrapping.

## Layout probe

| Test | Viewport | URL | Screenshot | Result |
|---|---|---|---|---|
| 1 | desktop | `/admin/` | ![](screenshots/page-2026-12-09T18-15-05-770Z.png) | clean |
| 1 | desktop | `/admin/freedom_ls_accounts/user/` | ![](screenshots/page-2026-12-09T18-15-18-313Z.png) | clean |
| 2 | desktop | `/admin/freedom_ls_accounts/user/73/password/` | ![](screenshots/page-2026-12-09T18-19-13-227Z.png) | clean |
| 3 | desktop | `/admin/freedom_ls_accounts/user/?is_staff__exact=1` | ![](screenshots/page-2026-12-09T18-20-36-372Z.png) | clean |
| 4 | desktop | `/admin/freedom_ls_organisations/organisation/<pk>/permissions/` | ![](screenshots/page-2026-12-09T18-20-56-893Z.png) | clean |
| 6 | desktop | `/admin/freedom_ls_learner_progress/courseprogress/?completed_time_from_0=2026-12-09&completed_time_to_0=2026-12-07` | ![](screenshots/page-2026-12-09T18-24-40-581Z.png) | clean |
| 7.1 | mobile | `/admin/freedom_ls_learner_progress/courseprogress/` | ![](screenshots/page-2026-12-09T18-25-43-384Z.png) | clean (probe does not detect the mid-word wrapping, see B1) |
| 7.1 | mobile | `/admin/freedom_ls_messaging_policy/learnermessagingconfig/` | ![](screenshots/page-2026-12-09T18-27-58-584Z.png) | clean |
| 7.3 | mobile | `/admin/freedom_ls_reports/generatedreport/generate/` | ![](screenshots/page-2026-12-09T18-27-03-703Z.png) | clean |
| 7.4 | mobile | `/admin/freedom_ls_webhooks/webhookendpoint/<pk>/send-test/` | ![](screenshots/page-2026-12-09T18-30-14-519Z.png) | clean |
| 7.1 | tablet | `/admin/freedom_ls_learner_progress/courseprogress/` | ![](screenshots/page-2026-12-09T18-31-01-754Z.png) | clean (probe does not detect the mid-word wrapping, see B1) |
| 8 | desktop | `/educator/organisations/demodev/cohorts/<pk>` | ![](screenshots/page-2026-12-09T18-29-58-794Z.png) | clean |

## Data changes

| What changed | Made by | Files written |
|---|---|---|
| Loaded demo content (`content_save demo_content DemoDev`), then added `qa_create_admin_render_seed`. It creates a formula-name user, a password-change learner, a no-permission staff user, active and revoked API keys, open and ended course pauses, resendable and non-resendable outbound emails, course progress completed on 2026-12-06, 2026-12-08 and twice on 2026-12-09 (09:15 and 22:30) plus incomplete rows, a learner messaging config and a registered learner. | `sdd:qa-data-helper` | `freedom_ls/qa_helpers/management/commands/qa_create_admin_render_seed.py`, `freedom_ls/qa_helpers/tests/management/commands/test_qa_create_admin_render_seed.py`, `.claude/agent-memory/sdd-qa-data-helper/reference_admin_render_seed_command.md`, `.claude/agent-memory/sdd-qa-data-helper/MEMORY.md` |
| Added a `--webhook-only` step to the seed command and ran it. It creates one active WebhookEndpoint "QA render send-test endpoint" on DemoDev pointing at `https://example.invalid/hook`. Earlier pks are unchanged. | `sdd:qa-data-helper` | `freedom_ls/qa_helpers/management/commands/qa_create_admin_render_seed.py`, `.claude/agent-memory/sdd-qa-data-helper/reference_admin_render_seed_command.md` |

## Bug status

| Bug | Title | Status |
|---|---|---|
| B1 | Changelist cells split mid-word below lg now that unfold 0.112 renders tables instead of cards | **FIXED** (commit: d8e6a1f7c) — Changelist cells split mid-word below lg now that unfold 0.112 renders tables instead of cards — after the fix: ![](screenshots/fixed/page-2026-12-09T18-50-16-816Z.png) ![](screenshots/fixed/page-2026-12-09T18-50-24-307Z.png) ![](screenshots/fixed/page-2026-12-09T18-50-30-961Z.png) |

## General notes

- Test 1: the browser requested `/favicon.ico` and got a 404, because admin pages have no favicon link. This is not from the unfold upgrade. Django's own `RelatedObjectLookups.js` logs an `unload` permissions-policy notice, already accepted as a known vendored console error.
- Test 4: guardian's permission chooser is Django's two-list Available/Chosen widget, not checkboxes. It works. After saving, guardian keeps you on the manage page.
- Test 5: Resume course and Resend were opened but not confirmed, so those state changes were not exercised.
- Test 6: at 1440px the 11-column course progress table scrolls sideways inside its card, so the right-hand date columns sit past the edge until scrolled. This is unfold's changelist behaviour and the layout probe flags nothing.
- Test 7.2: the plan expected the force-delete chevron on the user change page. It is on the force-delete page (`/admin/freedom_ls_accounts/user/force-delete/?ids=73`), and the user change page has no force-delete disclosure. Test 7.2 has no screenshot.
- The viewport sweeps have no screenshots; their records carry none.
- Test 8: the topic page console had two warnings, both from the YouTube embed.

status: ok · reason: report rendered, 1 bug documented (B1 fixed by /sdd:qa_fix; 0 unresolved)
