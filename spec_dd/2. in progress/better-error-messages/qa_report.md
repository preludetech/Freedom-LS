# QA report: better error messages

## Methodology

Screenshots were collected into `spec_dd/2. in progress/better-error-messages/screenshots/`. All 13 images linked below exist beside this report. The run followed `3. frontend_qa.md`. Tests 1 to 4 and 6 ran on one dev server. Test 5 ran on a second server with `TRUSTED_PROXY_IP_HEADER=X-Real-IP`. The run did not abort.

## Diff scoping

Class: FULL. Changed files that triggered it: templates under base and accounts, `alpine-components.js`, and views and utils. Nothing was skipped by scoping. The mobile and tablet passes ran for the pages with a visual change (see the Layout probe). Two tests were skipped for other reasons (6.1 and 6.2, see General notes).

## Smoke gate

Pass. Pages loaded: `/` and `/accounts/login/` (the 403 CSRF page).

## Design check

No design states tested.

## Test results

All desktop unless noted. 27 pass, 2 skipped, 0 failed.

| Test | Result | Notes |
|---|---|---|
| 1.1 | pass | Stale token gives a 403 with no-store and the stale copy. "Reload the form" returns to login and a real login works. |
| 1.2 | pass | Cookie copy with four details sections (Chrome, Firefox, Safari, Edge). Each has a link to a real vendor help page. |
| 1.3 | pass | Bad origin gives a 403 with the origin copy and no details sections. Sent through Playwright's request API, because Chromium ignores an Origin override on a routed request. |
| 1.4 | pass | Back after each 403 returns the login page. |
| 2.1 | pass | One callout above the composer. The typed text stays, the page does not navigate, and there is no toast. |
| 2.2 | pass | A second submit still shows exactly one callout. |
| 2.3 | pass | "Reload the page" goes to the thread URL, and a fresh send works. |
| 2.4 | pass | With the cookie cleared, the callout adds the cookie sentence and has no per-browser sections. |
| 3.1 | pass | Callout sits inside the Name panel. The typed value stays and the panel's own "could not be saved" message stays hidden. |
| 3.2 | pass | Still one callout after a second save. |
| 3.3 | pass | Reload returns to the personal details page with no callout. |
| 3.4 | pass | A normal save works with no callout. |
| 4.1 | pass | Signed up `qa-bem-verify-1@example.com` and one mail arrived in Mailpit. |
| 4.2 | pass | Expired key shows the expired copy and a "Send me a new link" button, with no email field. One new mail was sent and its link verified the address. |
| 4.3 | pass | Already verified shows the already-verified copy and a Sign in link, with no resend form. |
| 4.4 | pass | Altered key shows "This link doesn't work." and a Sign in link, with no resend button. |
| 4.5 | pass | Resend with a tampered key lands on the broken-link page and sends no mail. |
| 4.6 | pass | GET of the resend URL returns 405 and sends no mail. |
| 4.7 | pass | Covered by 4.2. A genuine link showed allauth's confirm button and confirming worked. |
| 5.1 | pass | The client IP 403 page has its own title and a Try again button. It names no header and no number. It is not the generic 403 page. Also passed at mobile. |
| 5.2 | pass | Signup went through and the LegalConsent rows have no IP. |
| 5.3 | pass | A signed-out course application went through. |
| 5.4 | pass | With `X-Real-IP` sent, login works. |
| 6.1 | skip | The QA server runs with DEBUG=True, so Django's technical 404 shows. |
| 6.2 | skip | `/educator/` is a 404 for a learner, not a 403. |
| 6.3 | pass | A panel form with empty required fields gives a 422 swap with field errors and no CSRF callout. |
| 1.2 mobile and tablet | pass | No horizontal scroll. Details stack and actions fit. |
| 2.1 mobile | pass | Callout sits above the composer and wraps cleanly. |
| 3.1 mobile and tablet | pass | Callout stays inside the Name panel. |

## Layout probe

| Test | Viewport | URL | Screenshot | Result |
|---|---|---|---|---|
| 1.1 | desktop | `/accounts/login/` | ![](screenshots/page-2026-12-11T15-15-48-781Z.png) | clean |
| 1.2 | desktop | `/accounts/login/` | ![](screenshots/page-2026-12-11T15-19-47-668Z.png) | clean |
| 2.1 | desktop | `/messages/<thread>/` | ![](screenshots/page-2026-12-11T15-20-38-344Z.png) | clean |
| 3.1 | desktop | `/accounts/profile/personal-details` | ![](screenshots/page-2026-12-11T15-22-02-432Z.png) | clean |
| 4.2 | desktop | `/accounts/confirm-email/<expired key>/` | ![](screenshots/page-2026-12-11T15-22-56-999Z.png) | clean |
| 4.4 | desktop | `/accounts/confirm-email/<broken key>/` | ![](screenshots/page-2026-12-11T15-23-23-479Z.png) | clean |
| 5.1 | desktop | `/accounts/login/` (client IP 403) | ![](screenshots/page-2026-12-11T15-24-30-589Z.png) | clean |
| 5.1 | mobile | `/accounts/login/` (client IP 403) | ![](screenshots/page-2026-12-11T15-25-18-744Z.png) | clean |
| 1.2 | mobile | `/accounts/login/` (cookie 403) | ![](screenshots/page-2026-12-11T15-25-29-396Z.png) | clean |
| 2.1 | mobile | `/messages/<thread>/` | ![](screenshots/page-2026-12-11T15-25-42-875Z.png) | clean |
| 3.1 | mobile | `/accounts/profile/personal-details` | ![](screenshots/page-2026-12-11T15-25-52-627Z.png) | clean |
| 3.1 | tablet | `/accounts/profile/personal-details` | ![](screenshots/page-2026-12-11T15-26-00-585Z.png) | clean |
| 1.2 | tablet | `/accounts/login/` (cookie 403) | ![](screenshots/page-2026-12-11T15-26-09-650Z.png) | clean |

## Data changes

| What changed | Made by | Files written |
|---|---|---|
| Seeded DemoDev demo data (`create_demo_data`, `content_save`). Added a QA admin, a learner and a message thread. | the new `qa_create_error_pages_seed` management command | `freedom_ls/qa_helpers/management/commands/qa_create_error_pages_seed.py` (untracked) |

Test 4 and test 5 also created accounts by signing up: `qa-bem-verify-1@example.com`, `qa-bem-noip-1@example.com` and `qa-bem-apply-1@example.com`. No scratch record covers them.

## Bug status

No bugs recorded. No rows.

## General notes

- 6.1 skipped: the QA server runs with DEBUG=True, so it shows Django's technical 404 and not `404.html`. `freedom_ls/base/tests/invariants/test_error_pages.py` covers the page's copy and actions, and it passed in the full suite.
- 6.2 skipped: the test plan assumes a learner opening `/educator/` gets a 403. They get a 404, by design. No learner-reachable view raising PermissionDenied was found. `freedom_ls/base/tests/test_views.py` covers `permission_denied` rendering `403.html`. The plan's assumption should be corrected.
- 4.5 extra: a key containing `/` redirects to the login page and does not error.
- 4.6: the 405 body is empty, so Chromium shows its own error page.
- 2.1: focus ends on body. The Send button is disabled by `hx-disabled-elt` during the request, and the callout moves no focus.
- Nit, 1.2: the link-style button inside each details section is indented about 24px from the summary text, because of the button's own padding.
- Nit, 3.1: the callout's "Reload the page" button is default size, while the panel footer's Save is small.
- 1.4 observation, not from this branch: after Back from any login POST (a plain wrong-password login too), clicking Log in in headless Chromium sends no request until the page is reloaded. It looks like a back/forward cache artefact of the test browser.
- In the 1.2 mobile shot, the branch badge over the Edge row is dev tooling.

status: ok · reason: report rendered, 0 bugs documented
