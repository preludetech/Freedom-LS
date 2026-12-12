# QA report: better error messages (frontend)

## Methodology

Screenshots were collected into `spec_dd/2. in progress/better-error-messages/screenshots/`. Every image linked below exists beside this report. One screenshot (`page-2026-12-12T09-30-29-458Z.png`) was retaken because the debug toolbar covered it, so it is not linked. Tests 1 to 4 and Test 6 (except 6.1) ran on port 8937. Test 5 and Test 6.1 ran on separate servers started from this branch on port 8990, using settings files kept in the scratchpad and deleted afterwards.

Before QA the branch was rebased onto main (34 commits replayed, 6 conflicts resolved by hand):

- `test_allauth_pages.py` kept both sides' tests.
- A docs date was resolved.
- A manual `captured:` line was resolved.
- The profile flow test kept the branch's reordering plus main's show/hide toggle checks.
- `forms.py` kept main's `-> dict[str, object] | None` signature with the branch's client IP check.
- `test_forms.py` kept both imports.

The lost-change check was clean. The full remote test run passed (21532 passed, 0 failed; run tested `cf972b8b6`). Pre-commit was clean and the branch was force-pushed. The upstream-change review said `unchanged`. The rebase front-end check was folded into this run, which visits the same pages at three viewports.

## Diff scoping

Class: **FULL**. Changed files that triggered it:

- `freedom_ls/accounts/templates/account/email_confirm.html`
- `freedom_ls/base/static/base/js/alpine-components.js`
- `freedom_ls/base/static/base/js/interface-swap-fallback.js`
- `freedom_ls/base/templates/403_client_ip.html`
- `freedom_ls/base/templates/403_csrf.html`
- `freedom_ls/base/templates/_base.html`
- `freedom_ls/base/templates/partials/csrf_failure_callout.html`
- `freedom_ls/accounts/*.py`, `freedom_ls/base/*.py`, `freedom_ls/course_applications/*.py`, `freedom_ls/referral_tracking/*.py`, `config/*.py`
- `docs/**`

Nothing was skipped. Everything ran, including mobile and tablet passes.

## Smoke gate

**Pass.** Pages loaded: `/`, `/accounts/profile/`, `/messages/1c1b341b-e080-491d-bfdc-2e8ef3afbaf4/`. No failure URL or reason.

## Test results

| Test | Viewport | Result | Notes |
|---|---|---|---|
| 1.1 | desktop | pass | Spoiled hidden token gives the 403 "The form was not sent" page with out-of-date copy, "Reload the form" and "Sign in again". Reload returned to the login page and a real login reached the dashboard. No CSRF or token wording. |
| 1.2 | desktop | pass | Cookie deleted gives the cookie copy and four details (Chrome, Firefox, Safari, Edge), each with one vendor link. All four links return 200 on real cookie help pages (Mozilla served a bot "Client Challenge" page to automation, not a 404). No browser sniffing. Response has `Cache-Control: no-store`. |
| 1.2 | mobile | pass | Page fits at 375px; copy, details and buttons stack. Only the dev-only branch badge and debug toolbar tab overlap. |
| 1.2 | tablet | pass | Centred column at 768px, no overflow. |
| 1.3 | desktop | pass | Origin rewritten through `route.fetch` gives the origin copy. |
| 1.4 | desktop | pass | Back after the cookie and origin refusals returned the login page. 403 responses carry `Cache-Control: no-store`. |
| 2.0 | desktop | pass | Spoiled `hx-headers` and hidden field: POST 403, `GET /accounts/csrf-token/` 200, POST with `X-FLS-CSRF-Retry: 1` returned 200. Message sent, no callout, no reload. A second send made one POST with no retry. |
| 2.1 | desktop | pass | Garbage token: one retry, then one red callout directly above `#composer` with "Nothing was sent..." and "Reload the page". Text kept, no reload, scroll unchanged, no toast. See the focus note under General notes. |
| 2.1 | mobile | pass | Callout sits above the composer inside the chat column at 375px, text kept, thread still bottom-scrolled, no overflow. |
| 2.2 | desktop | pass | Second submit still shows exactly one callout. |
| 2.3 | desktop | pass | "Reload the page" went to the same `/messages/<thread>/` URL; a fresh send saved with no callout. |
| 2.4 | desktop | pass | Token endpoint aborted and cookie deleted: callout has the allow-cookies sentence and no per-browser details. Text kept. |
| 2.5 | desktop | pass | Cookie deleted, endpoint reachable: POST 403, token GET 200, POST 200. Saved, no callout. |
| 2.6 | desktop | pass | After signing out and in as another account in a second tab: POST 403, token GET (user changed), no retry. "Signed in or out in another tab" callout. The message was saved under neither account. |
| 3.0 | desktop | pass | Name panel with spoiled `hx-headers` and hidden field: 403, token GET, retry POST 200. Value saved, no callout, no reload. |
| 3.1 | desktop | pass | Callout inside the Name panel directly above `#account-name-form` (12px gap). Typed "Augusta" kept, no reload, the panel's "could not be saved" message hidden. |
| 3.1 | mobile | pass | Callout wraps inside the panel (callout 33-342px within panel 16-359px), no horizontal overflow (scrollWidth 375). |
| 3.1 | tablet | pass | Callout inside the full-width Name panel, no overflow. |
| 3.2 | desktop | pass | Second save under the route still shows one callout. |
| 3.3 | desktop | pass | "Reload the page" returned to `/accounts/profile/personal-details`. |
| 3.4 | desktop | pass | Normal save with a valid token: one POST 200, no retry, no callout. |
| 4.1 | desktop | pass | Fresh signup reached "Verify Your Email Address". One verification email in Mailpit. EmailAddress pk 78. |
| 4.2 | desktop | pass | Expired key (minted with time_machine at 2020-01-01): "This link has expired. We have not sent a new one yet." and "Send me a new link", with only hidden inputs. Click led to the "we have sent an email" page. Mailpit showed exactly one new email, and its link confirmed the address. |
| 4.3 | desktop | pass | Expired URL again: "This email address is already verified." with a working Sign in link. |
| 4.4 | desktop | pass | Tampered key: "This link doesn't work.", sign-in sends a fresh link if unverified, Sign in link, no Send button. |
| 4.4 | mobile | pass | Broken-link page fits 375px, no overflow. |
| 4.5 | desktop | pass | POST of a tampered key with a valid token to `/accounts/verification/resend/` returned to the "link doesn't work" page. Mailpit count for the address unchanged (2). |
| 4.6 | desktop | pass | GET of `/accounts/verification/resend/` returns 405 and sends nothing. The 405 body is empty, so the browser shows its own "This page isn't working" screen; the plan asks only for a 405. |
| 4.7 | desktop | pass | Second signup's real link shows allauth's "Confirm" button. Confirming while signed out redirects to login and the address is verified. |
| 5.1 | desktop | pass | With `TRUSTED_PROXY_IP_HEADER=X-Real-IP` and no header sent, login gives a 403 "We could not check your connection" page with its own title. It says the problem is on the site's side, to try again and tell the people who run the site. No header name or number. "Try again" returns to login. Not the "You do not have access" page. |
| 5.1 | mobile | pass | Client IP page fits 375px, no overflow. |
| 5.2 | desktop | **fail** | See B1 below. |
| 5.3 | desktop | pass | Signed out, applying to the application-gated demo course with no header: details step POST 302 to application page 1, "We've emailed a link...". |
| 5.4 | desktop | pass | With `X-Real-IP: 203.0.113.7` set, login POST 302 to the dashboard. |
| 6.1 | desktop | pass | The branch server on 8937 has DEBUG=True (technical 404). On a DEBUG=False server from this branch: 404 "We cannot find that page", copy unchanged, "Go to your dashboard" goes to `/`, "Browse courses" goes to `/courses/`. |
| 6.2 | desktop | pass | Staff user with no groups or permissions (pk 84) on `/admin/freedom_ls_api/apikey/revoke/`: 403 "You do not have access to this page" with "Browse courses" and "Sign in as a different account". Not the client IP page. Signed back in as demodev. |
| 6.3 | desktop | pass | Add email dialog submitted empty (required attribute removed): 422, "This field is required." swapped in, no CSRF callout. |
| 6.4 | desktop | pass | `/accounts/csrf-token/` returns the JSON token and `user` empty when signed out, `user` "7" when signed in. POST returns 405. |

Screenshots for the tests with images:

- 1.1 desktop: ![](screenshots/page-2026-12-12T09-22-52-275Z.png)
- 1.2 desktop: ![](screenshots/page-2026-12-12T09-23-13-985Z.png)
- 1.3 desktop: ![](screenshots/page-2026-12-12T09-23-39-256Z.png)
- 2.1 desktop: ![](screenshots/page-2026-12-12T09-24-40-598Z.png)
- 3.1 desktop: ![](screenshots/page-2026-12-12T09-26-40-815Z.png)
- 3.1 mobile: ![](screenshots/page-2026-12-12T09-26-55-645Z.png)
- 3.1 tablet: ![](screenshots/page-2026-12-12T09-27-01-215Z.png)
- 4.2 desktop: ![](screenshots/page-2026-12-12T09-28-09-531Z.png)
- 4.4 mobile: ![](screenshots/page-2026-12-12T09-29-11-764Z.png)
- 1.2 mobile: ![](screenshots/page-2026-12-12T09-29-18-674Z.png)
- 1.2 tablet: ![](screenshots/page-2026-12-12T09-29-23-969Z.png)
- 2.1 mobile: ![](screenshots/page-2026-12-12T09-29-34-950Z.png)
- 5.1 desktop: ![](screenshots/page-2026-12-12T09-30-38-835Z.png)
- 5.1 mobile: ![](screenshots/page-2026-12-12T09-30-44-722Z.png)
- 6.2 desktop: ![](screenshots/page-2026-12-12T09-31-56-907Z.png)

## Design check

No design states tested. No test in this plan names a design screenshot, so no design comparison ran.

## B1: Spec and QA plan still say signup succeeds without the client IP header; code refuses it

Manifestations:

- Test 5.2, desktop

Screenshots: none.

Expected (QA plan 5.2 and `1. spec.md` lines 108 and 132): with the trusted header missing, signup goes through to "verify your email" and the LegalConsent rows store a null IP.

Actual: signup shows the 403 client IP page and writes no account (no `qa.noip.1797067850705` user exists). This matches the ticked code-review item "signup refuses a request with no client IP before the account is written" (commit `138b68021`), the upgrade notes and `docs/deployment-security-checklist.md`. The spec and QA plan disagree with the shipped code and docs.

## Layout probe

| Test id | Viewport | URL | Screenshot | Result |
|---|---|---|---|---|
| 1.1 | desktop | /accounts/login/ (403) | ![](screenshots/page-2026-12-12T09-22-52-275Z.png) | clean |
| 1.2 | desktop | /accounts/login/ (403) | ![](screenshots/page-2026-12-12T09-23-13-985Z.png) | clean |
| 1.3 | desktop | /accounts/login/ (403) | ![](screenshots/page-2026-12-12T09-23-39-256Z.png) | clean |
| 2.1 | desktop | /messages/<thread>/ | ![](screenshots/page-2026-12-12T09-24-40-598Z.png) | clean |
| 3.1 | desktop | /accounts/profile/personal-details | ![](screenshots/page-2026-12-12T09-26-40-815Z.png) | clean |
| 3.1 | mobile | /accounts/profile/personal-details | ![](screenshots/page-2026-12-12T09-26-55-645Z.png) | clean |
| 3.1 | tablet | /accounts/profile/personal-details | ![](screenshots/page-2026-12-12T09-27-01-215Z.png) | clean |
| 4.2 | desktop | /accounts/confirm-email/<expired>/ | ![](screenshots/page-2026-12-12T09-28-09-531Z.png) | clean |
| 4.4 | mobile | /accounts/confirm-email/<tampered>/ | ![](screenshots/page-2026-12-12T09-29-11-764Z.png) | clean |
| 1.2 | mobile | /accounts/login/ (403) | ![](screenshots/page-2026-12-12T09-29-18-674Z.png) | clean |
| 1.2 | tablet | /accounts/login/ (403) | ![](screenshots/page-2026-12-12T09-29-23-969Z.png) | clean |
| 2.1 | mobile | /messages/<thread>/ | ![](screenshots/page-2026-12-12T09-29-34-950Z.png) | clean |
| 5.1 | desktop | /accounts/login/ (403 client IP) | ![](screenshots/page-2026-12-12T09-30-38-835Z.png) | clean |
| 5.1 | mobile | /accounts/login/ (403 client IP) | ![](screenshots/page-2026-12-12T09-30-44-722Z.png) | clean |
| 6.2 | desktop | /admin/freedom_ls_api/apikey/revoke/ | ![](screenshots/page-2026-12-12T09-31-56-907Z.png) | clean |

## Data changes

| What changed | Made by | Files written |
|---|---|---|
| Ran `qa_create_error_pages_seed` (idempotent): demodev and qa.learner login-ready, one message thread | seed command | none |
| demodev first name saved blank by a 6.3 probe, then restored to "Demo" | QA run (browser) | none |
| Signed up `qa.verify.1797067672931@example.com` (EmailAddress pk 78) and `qa.verify2.1797067734729@example.com` for Test 4; both now verified | QA run (browser signup) | none |
| Test 5 wrote an anonymous application for `qa.apply.noip.1797067889860@example.com`; the Test 5.2 signup was refused and wrote nothing | QA run (browser) | none |
| Created staff user `qa.staff.noperms@email.com` (pk 84): is_staff, no groups, permissions or roles, verified email | `sdd:qa-data-helper` | none |
| Files the helper wrote for the staff user | `sdd:qa-data-helper` | `.claude/agent-memory/sdd-qa-data-helper/qa_staff_noperms_user_script.py`, `.claude/agent-memory/sdd-qa-data-helper/reference_staff_noperms_user.md`, `.claude/agent-memory/sdd-qa-data-helper/MEMORY.md` |

## Bug status

| Bug | Status |
|---|---|
| B1 | **UNRESOLVED** — Spec and QA plan still say signup succeeds without the client IP header; code refuses it (reason: the spec documents and the shipped code and docs disagree; which is right is a product decision, and it touches sign-up security) |

## General notes

- **Focus after a mouse-click submit (2.1).** On the message composer the focus lands on BODY after a mouse click, because `hx-disabled-elt` disables the focused Send button. With Ctrl+Enter the focus stays in the textarea. This is composer behaviour, not the callout script, so it is not logged as a bug.
- **Empty 405 body (4.6).** The 405 from a direct GET of the resend URL has an empty body, so the browser shows its own error screen. The plan asks only for a 405.
- **Mozilla help link (1.2).** The Firefox help link answered automation with a bot "Client Challenge" page rather than a 404. It is a real page.
- **First name is optional (6.3).** The first name field turned out to be optional, so the blank-save probe wrote an empty value. It was restored to "Demo".
- **Dev-only overlap.** At mobile width the dev branch badge and the debug toolbar tab overlap on the cookie 403 page. This does not ship.
- **Unlinked screenshot.** `page-2026-12-12T09-26-49-465Z.png` is in the screenshots folder but no record references it, so it is not linked.

status: ok · reason: 1 bug — 0 fixed, 1 unresolved; report rendered, screenshots verified
