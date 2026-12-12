# QA report: better error messages

Result: 1 bug (B1, minor), 1 test skipped (6.2), everything else passed.

## Methodology

Tests ran in a browser against the plan in `3. frontend_qa.md`. Screenshots were collected into `screenshots/` beside this report, and every image referenced below exists there. Tests 1 to 4 and 6 ran on the dev server. Tests 5 and 6.1 each ran on a separate server from this branch, with a settings file in the scratchpad that was deleted afterwards.

## Diff scoping

Class: FULL. Changed files that triggered it: `403_csrf.html`, `403_client_ip.html`, `partials/csrf_failure_callout.html`, `_base.html`, `alpine-components.js`, `account/email_confirm.html`, plus backend `.py` and docs (see `git diff main...HEAD`). Nothing was skipped: desktop, tablet and mobile passes all ran.

## Smoke gate

Pass. Pages loaded: `/` and `/accounts/profile/personal-details`.

## Design check

No design states tested (no `design` records this run).

## Bug B1: CSRF callout above the message composer pushes the newest messages out of view

Manifestations:
- `2.1-thread-scroll`, desktop
- `2.1`, mobile
- `2.1`, tablet

Expected: when the CSRF failure callout is inserted before `#composer`, a thread log that was scrolled to the bottom stays scrolled to the bottom, so the newest messages stay visible above the callout.

Actual: the callout takes height from `#thread-log` (clientHeight 778 to 632 at 1920x1080) while its scrollTop stays at 236. The last 146px of the log, which holds the newest messages, slides out of view under the callout. The max scroll goes from 236 to 382. In the callout screenshots the last visible bubble is an older message. Severity is minor.

Desktop callout:

![](screenshots/page-2026-12-12T07-00-31-811Z.png)

Desktop cookie callout:

![](screenshots/page-2026-12-12T07-00-54-331Z.png)

Mobile:

![](screenshots/page-2026-12-12T07-06-37-745Z.png)

Tablet:

![](screenshots/page-2026-12-12T07-07-10-815Z.png)

## Test results

| Test | Title | Viewport | Result | Screenshot | Notes |
|---|---|---|---|---|---|
| 1.1 | Out-of-date form | desktop | pass | ![](screenshots/page-2026-12-12T06-56-28-359Z.png) | Spoiled hidden token on login gave a 403 "The form was not sent" with the out-of-date copy, "Reload the form" and "Sign in again". Reload the form returns a working login form, and a real login then reached the dashboard. Sign in again lands on the login page. |
| 1.1 | Out-of-date form | tablet | pass | ![](screenshots/page-2026-12-12T07-07-33-527Z.png) | Spoiled sign-out form at 768px: centred, both buttons on one row. Reload the form goes to `/accounts/logout/`, Sign in again to `/accounts/logout/?next=/accounts/login/`. |
| 1.2 | Blocked cookies | desktop | pass | ![](screenshots/page-2026-12-12T06-57-41-140Z.png) | Cookie copy, four details sections (Chrome, Firefox, Safari, Edge), each with a vendor link opening in a new tab. The Chrome, Safari and Edge links land on real cookie help pages (200, matching titles). The Firefox link returns 200, but Mozilla serves a bot "Client Challenge" to headless Chromium and curl, so the title could not be read. It is not a 404. No copy claims to know the visitor's browser. |
| 1.2 | Blocked cookies | mobile | pass | ![](screenshots/page-2026-12-12T07-06-24-369Z.png) | At 375px the copy wraps, the sections are full width, buttons stack centred, no horizontal overflow. |
| 1.3 | Bad origin | desktop | pass | ![](screenshots/page-2026-12-12T06-59-31-310Z.png) | POST re-sent with Origin `https://elsewhere.example` gave a 403 with the origin copy. |
| 1.4 | Back button | desktop | pass | none | Back after the out-of-date, cookie and origin 403s each returned the login page with its form. Forward to the 403 gives ERR_CACHE_MISS, so the 403 is not served from cache. |
| 2.0 | Out-of-date token, fixed by the page | desktop | pass | ![](screenshots/page-2026-12-12T07-00-14-549Z.png) | POST 403, GET `/accounts/csrf-token/` 200, POST with `X-FLS-CSRF-Retry: 1` 200. Message sent, no callout, no reload. A second send went straight through with no retry. |
| 2.1 | Refusal the retry cannot fix | desktop | pass | ![](screenshots/page-2026-12-12T07-00-31-811Z.png) | One retry POST, then a red callout directly before `#composer` with the out-of-date sentence, "Nothing was sent. Copy anything you typed before you reload." and "Reload the page". The field kept its text, the page did not reload, there was no toast, and the header's load-failure alerts stayed hidden. See B1 for the thread scroll. |
| 2.1 | Refusal the retry cannot fix | mobile | pass | ![](screenshots/page-2026-12-12T07-06-37-745Z.png) | Callout 341px wide, copy wraps, button fits, text kept, no overflow. B1 applies. |
| 2.1 | Refusal the retry cannot fix | tablet | pass | ![](screenshots/page-2026-12-12T07-07-10-815Z.png) | Callout sits in the thread column above the composer, two-column layout kept. B1 applies. |
| 2.1-thread-scroll | Thread stays pinned to bottom | desktop | fail | ![](screenshots/page-2026-12-12T07-00-54-331Z.png) | See B1. |
| 2.2 | Second submit | desktop | pass | none | Still exactly one callout, field still holds the text. |
| 2.3 | Reload the page | desktop | pass | none | "Reload the page" navigated to the same thread URL (200, not 405, not the `/send/` endpoint). A fresh send then saved with no callout. |
| 2.4 | Cookie gone, cookie cannot come back | desktop | pass | ![](screenshots/page-2026-12-12T07-00-54-331Z.png) | Callout carries the cookie sentences and "Allow cookies for this site, then reload.", with no per-browser sections. Text kept. |
| 2.5 | Cookie gone, token endpoint reachable | desktop | pass | none | POST 403, token GET, retry POST. Message saved, no callout, `csrftoken` cookie restored. |
| 2.6 | Someone else signed in | desktop | pass | none | The token GET returned a different user id and no retry POST was sent. The callout shows the "signed in or out in another tab" copy. The message was never posted under either account. |
| 3.0 | Panel, fixed by the page | desktop | pass | none | POST 403, token GET, retry POST 200. "DemoRetry" saved and persists after reload, no callout, no reload, the panel's failure message not visible. |
| 3.1 | Panel, unfixable refusal | desktop | pass | ![](screenshots/page-2026-12-12T07-03-11-424Z.png) | One callout, the form's previous sibling, inside the Name panel-surface and within its width. Field kept its text, no reload, the panel's own failure message hidden. |
| 3.1 | Panel, unfixable refusal | mobile | pass | ![](screenshots/page-2026-12-12T07-06-51-603Z.png) | Callout (33-342) inside the Name card (16-359), copy wraps, no overflow. |
| 3.1 | Panel, unfixable refusal | tablet | pass | ![](screenshots/page-2026-12-12T07-07-22-917Z.png) | Callout inside the Name card, layout intact. |
| 3.2 | Save again | desktop | pass | none | Still one callout. |
| 3.3 | Reload the page | desktop | pass | none | Returned to `/accounts/profile/personal-details` (200). |
| 3.4 | Regression: normal save | desktop | pass | none | 200, no callout, value persisted (name restored to "Demo"). |
| 4.1 | Valid link (signup) | desktop | pass | none | Signed up qa.verify.r3a@example.com through the UI. One verification email in Mailpit. EmailAddress pk 75 read from the key's signed payload. |
| 4.2 | Expired link | desktop | pass | ![](screenshots/page-2026-12-12T07-03-54-629Z.png) | Expired key minted with time_machine at 2020-01-01. "This link has expired. We have not sent a new one yet." with "Send me a new link" and no email field. Clicking it went to "Verify Your Email Address", and Mailpit went from 1 to 2 emails. The new link's Confirm verified the account. |
| 4.3 | Already verified | desktop | pass | ![](screenshots/page-2026-12-12T07-04-11-464Z.png) | "This email address is already verified." with a Sign in link that works. Signing in as the new account reached the dashboard. |
| 4.4 | Broken link | desktop | pass | ![](screenshots/page-2026-12-12T07-04-21-760Z.png) | "This link doesn't work.", the fresh-link sentence and Sign in. No "Send me a new link" button. |
| 4.4 | Broken link | mobile | pass | ![](screenshots/page-2026-12-12T07-06-58-587Z.png) | Reads cleanly at 375px, Sign in button full tap size. |
| 4.5 | Tampered key, resend | desktop | pass | none | POST with the cookie token landed back on the "link doesn't work" page. Mailpit count unchanged (2). The page has no hidden csrf input, so the cookie token was used. |
| 4.6 | Direct GET of resend URL | desktop | pass | none | 405 with `Allow: POST` and an empty body (Chromium shows its own error page for an empty 405). No email sent. |
| 4.7 | Valid link still works | desktop | pass | none | Signed up qa.verify.r3b@example.com. Allauth's "Please confirm..." and Confirm showed, and confirming gave "You have confirmed qa.verify.r3b@example.com." |
| 5.1 | Login, no client IP header | desktop | pass | ![](screenshots/page-2026-12-12T07-09-31-018Z.png) | With `TRUSTED_PROXY_IP_HEADER=X-Real-IP` and no header sent, login gave a 403 titled "We could not check your connection", label "Sign-in unavailable". The copy says the site's connection check failed, not your account, try again shortly. It names no header and shows no number, and "Try again" returns to the login form. It is not the generic "You do not have access" page. See General notes for sign-out. |
| 5.2 | Signup, no client IP header | desktop | pass | none | qa.noip.r3@example.com signed up with terms and privacy ticked (302 to "Verify Your Email Address"). Admin shows its two LegalConsent rows (Terms 1.0, Privacy 1.3) with an empty IP. |
| 5.3 | Course application | desktop | pass | none | Applied for "Functionality Demo - Application gated course" as qa.applicant.r3@example.com. The details step accepted the POST (302) and moved on to the question pages with the "We've emailed a link" notice. The remaining question pages were not filled in. |
| 5.4 | Login with header set | desktop | pass | none | With `X-Real-IP: 203.0.113.7`, login worked normally (302 to dashboard). |
| 6.1 | `/no-such-page/` | desktop | pass | ![](screenshots/page-2026-12-12T07-10-39-427Z.png) | The branch server runs DEBUG=True and shows Django's technical 404. Checked on a third server from this branch with DEBUG=False: 404 "We cannot find that page", copy unchanged, "Go to your dashboard" to `/` and "Browse courses" to `/courses/`. That server's stylesheet did not load, so the shot is unstyled and only the content was checked. |
| 6.2 | Educator page as a learner | desktop | skip | none | The plan's premise does not hold. `/educator/` returns a 404 to a signed-in learner (checked with DEBUG on and off), not the generic 403. No learner-reachable URL raises PermissionDenied (the remaining paths are staff-only admin views). Same finding as the previous two QA runs. |
| 6.3 | HTMX validation error | desktop | pass | none | Password panel submitted empty (required attributes removed client-side): 422, "This field is required." under each field, no CSRF callout, no csrf-token fetch. The Name panel was tried first, but first name is optional there, so it saved with 200. qa.learner's first name was restored to "Quinn" straight away. |
| 6.4 | `/accounts/csrf-token/` | desktop | pass | none | Signed in: 200 JSON `{token (64 chars), user: '70'}`, `Cache-Control: no-store`, POST 405. Signed out: `user` is empty. |

## Layout probe

All layout records came back clean. The `capture-check` row was a capture sanity check on the personal details page.

| Test | Viewport | URL | Screenshot | Result |
|---|---|---|---|---|
| capture-check | desktop | `/accounts/profile/personal-details` | ![](screenshots/page-2026-12-12T06-56-11-569Z.png) | clean |
| 1.1 | desktop | `/accounts/login/` (403) | ![](screenshots/page-2026-12-12T06-56-28-359Z.png) | clean |
| 1.2 | desktop | `/accounts/login/` (403 cookie) | ![](screenshots/page-2026-12-12T06-57-41-140Z.png) | clean |
| 1.3 | desktop | `/accounts/login/` (403 origin) | ![](screenshots/page-2026-12-12T06-59-31-310Z.png) | clean |
| 2.0 | desktop | `/messages/<thread>/` | ![](screenshots/page-2026-12-12T07-00-14-549Z.png) | clean |
| 2.1 | desktop | `/messages/<thread>/` (callout) | ![](screenshots/page-2026-12-12T07-00-31-811Z.png) | clean |
| 2.4 | desktop | `/messages/<thread>/` (cookie callout) | ![](screenshots/page-2026-12-12T07-00-54-331Z.png) | clean |
| 3.1 | desktop | `/accounts/profile/personal-details` (callout) | ![](screenshots/page-2026-12-12T07-03-11-424Z.png) | clean |
| 4.2 | desktop | `/accounts/confirm-email/<expired>/` | ![](screenshots/page-2026-12-12T07-03-54-629Z.png) | clean |
| 4.3 | desktop | `/accounts/confirm-email/<expired>/` (verified) | ![](screenshots/page-2026-12-12T07-04-11-464Z.png) | clean |
| 4.4 | desktop | `/accounts/confirm-email/<tampered>/` | ![](screenshots/page-2026-12-12T07-04-21-760Z.png) | clean |
| 1.2 | mobile | `/accounts/login/` (403 cookie) | ![](screenshots/page-2026-12-12T07-06-24-369Z.png) | clean |
| 2.1 | mobile | `/messages/<thread>/` (callout) | ![](screenshots/page-2026-12-12T07-06-37-745Z.png) | clean |
| 3.1 | mobile | `/accounts/profile/personal-details` (callout) | ![](screenshots/page-2026-12-12T07-06-51-603Z.png) | clean |
| 4.4 | mobile | `/accounts/confirm-email/<tampered>/` | ![](screenshots/page-2026-12-12T07-06-58-587Z.png) | clean |
| 2.1 | tablet | `/messages/<thread>/` (callout) | ![](screenshots/page-2026-12-12T07-07-10-815Z.png) | clean |
| 3.1 | tablet | `/accounts/profile/personal-details` (callout) | ![](screenshots/page-2026-12-12T07-07-22-917Z.png) | clean |
| 1.1 | tablet | `/accounts/logout/` (403) | ![](screenshots/page-2026-12-12T07-07-33-527Z.png) | clean |
| 5.1 | desktop | `/accounts/login/` (403 client IP) | ![](screenshots/page-2026-12-12T07-09-31-018Z.png) | clean |

The probe's "clean" does not cover B1: the scroll position of the thread log is not a layout flag.

## Data changes

No data changes (no `data_change` records this run). Accounts and edits made through the UI as the plan directs are listed under General notes.

## Bug status

| Bug | Title | Status |
|---|---|---|
| B1 | CSRF callout above the message composer pushes the newest messages out of view | **FIXED** (commit: 4d3df0a30) |

- **FIXED** (commit: 4d3df0a30) — CSRF callout above the message composer pushes the newest messages out of view. Re-driven at 1920x1080: with the callout in place, `#thread-log` stays at the bottom (scrollTop 382 of 382, was 236 of 382). The panel callout on the profile page was spot-checked and is unchanged.
- Test run after the fix (targeted, 652f3b01..HEAD): 18494 passed, 0 failed.

## General notes

- **Superseded screenshots.** Two screenshots are not referenced by any record. `page-2026-12-12T06-56-02-686Z.png` had the debug toolbar still open and was retaken as `page-2026-12-12T06-56-11-569Z.png`. `page-2026-12-12T07-06-15-864Z.png` had dev tooling over the content and was retaken as `page-2026-12-12T07-06-24-369Z.png`.
- **Dev tooling.** From the mobile pass on, the debug toolbar handle and the branch badge were hidden by an injected style before each screenshot.
- **Accounts created through the UI**, as the plan's steps direct:
  - qa.verify.r3a@example.com and qa.verify.r3b@example.com (both verified)
  - qa.noip.r3@example.com (unverified)
  - an application in progress for qa.applicant.r3@example.com
- **Edit restored.** qa.learner's first name was blanked once by 6.3 and restored to "Quinn".
- **Separate servers.** Test 5 and 6.1 each ran on a separate server from this branch with a settings file in the scratchpad, deleted afterwards.
- **Firefox help link (1.2).** The link returns 200, but Mozilla's bot challenge hid the page title, so only the status was checked.
- **Sign-out with a missing IP header (5.1).** On the server with the header missing, signing out shows the same "We could not check your connection" page, because allauth's logout also needs the client IP. A signed-in visitor cannot sign out while the header is missing. The spec is silent on sign-out, and the page is clearer than the generic 403 it replaces. No action attached.
- **Not tested.** 6.2 (see its row). The remaining question pages of the course application in 5.3 were not filled in, because the changed code is in the details step.
- **Static files on the DEBUG=False server (6.1).** The stylesheet did not load, so that shot is unstyled. Expected for `runserver --insecure` outside dev settings.

status: ok · reason: 1 bug — 1 fixed, 0 unresolved; report rendered, screenshots verified
