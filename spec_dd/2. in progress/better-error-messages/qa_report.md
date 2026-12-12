# Frontend QA report: better error messages

Result: 1 bug (B1, a styling miss on the cookie 403 page). Every other test passed.

## Methodology

The whole plan ran: Tests 1 to 6, at desktop, mobile (375x812) and tablet (768x1024) where it applied.

- Tests 1 to 4 and 6.2 to 6.4 ran on the branch server (port 8803).
- Test 5 ran on a separate server (port 8641). It had `TRUSTED_PROXY_IP_HEADER=X-Real-IP`, set from a scratchpad settings file. The file was deleted afterwards.
- Test 6.1 ran on a throwaway `DEBUG=False` server (port 8466). The branch server has `DEBUG=True`, which shows Django's technical 404 page instead of ours. That server did not serve static files, so the page was unstyled. No screenshot was kept.
- Mobile and tablet covered the callouts, the cookie 403 page, the broken-link page and the client IP page.

Screenshots were collected into `spec_dd/2. in progress/better-error-messages/screenshots/`. Every image linked below exists beside this report.

## Diff scoping

Class: FULL. Changed files that triggered it include `freedom_ls/base/templates/403_csrf.html`, `403_client_ip.html`, `partials/csrf_failure_callout.html`, `alpine-components.js`, `interface-swap-fallback.js` and `freedom_ls/accounts/templates/account/email_confirm.html`, plus 60 more Python, docs and spec files.

Nothing was skipped. All viewports and all tests ran.

## Smoke gate

Passed. Pages loaded: `/` and `/accounts/profile/`.

## Design check

No design states tested.

## Test results

| Test | Viewport | Result | Notes |
|---|---|---|---|
| 1.1 Out-of-date form | desktop | pass | 403 "The form was not sent". Copy as expected. Reload the form gives a working login. No CSRF or token wording. |
| 1.2 Blocked cookies | desktop, mobile, tablet | pass | Cookie copy shows. Four browser sections, one help link each. Chrome, Safari and Edge links land on real help pages. See notes on the Firefox link. |
| 1.2-visual | desktop, mobile, tablet | fail | See B1. |
| 1.3 Bad origin | desktop | pass | Site-setup copy. Nothing sent. |
| 1.4 Back button | desktop | pass | Back returns the login form. 403s carry `Cache-Control: no-store`. |
| 2.0 Retry fixes it (composer) | desktop | pass | One refused POST, token GET, retry POST 200. Message posted. No callout. |
| 2.1 Unfixable refusal (composer) | desktop, mobile, tablet | pass | One red callout directly before the form. Text kept. No reload. No toast. |
| 2.2 Submit again | desktop | pass | Still exactly one callout. |
| 2.3 Reload the page | desktop | pass | Lands back on the thread. A fresh send works. |
| 2.4 Cookie cannot come back | desktop | pass | Callout carries the cookie sentences. No per-browser steps. |
| 2.5 Token endpoint reachable | desktop | pass | Fresh token fetched. Message posted. No callout. |
| 2.6 Someone else signed in | desktop | pass | "Signed in or out in another tab" copy. Nothing saved under either account. |
| 3.0 Retry fixes it (panel) | desktop | pass | Saved. No callout. No "could not be saved". |
| 3.1 Unfixable refusal (panel) | desktop, mobile, tablet | pass | Callout sits inside the Name panel. Value kept. No reload. Layout intact. |
| 3.2 to 3.4 | desktop | pass | One callout on repeat. Reload works. Normal save works. |
| 4.1 Signup | desktop | pass | One verification email. |
| 4.2 Expired link | desktop | pass | "Send me a new link" with no email field. Exactly one new email. Its link verifies. |
| 4.3 Already verified | desktop | pass | Sign in link works. |
| 4.4 Broken link | desktop, mobile | pass | No resend button. Sign in offered. |
| 4.5 Tampered key, resend | desktop | pass | Back on the broken-link page. No new email. |
| 4.6 Direct GET of resend URL | desktop | pass | 405, `Allow: POST`. No email. |
| 4.7 Valid link | desktop | pass | Confirm button shows. Confirming works. |
| 5.1 Login with no client IP | desktop, mobile, tablet | pass | "We could not check your connection" 403. No header name or number. Try again returns to login. |
| 5.2 Signup with no client IP | desktop | pass | Client IP page. No user and no LegalConsent rows created. |
| 5.3 Course application | desktop | pass | Application went through to page 1. |
| 5.4 With header set | desktop | pass | Login reaches the Dashboard. |
| 6.1 404 page | desktop | pass | Copy unchanged. "Go to your dashboard" goes to `/`. "Browse courses" goes to `/courses/`. |
| 6.2 Generic 403 | desktop | pass | "You do not have access to this page" with the two expected actions. Not the client IP page. |
| 6.3 Normal 422 | desktop | pass | "This field is required." under each field. No CSRF callout. |
| 6.4 `/accounts/csrf-token/` | desktop | pass | Signed out gives an empty `user`. Signed in gives the user id. POST gives 405. |

Screenshots for the passing tests are in the layout table below.

## B1: Cookie 403 page draws a box around each browser section

Manifestations:

- 1.2-visual, desktop
- 1.2-visual, mobile
- 1.2-visual, tablet

![](screenshots/page-2026-12-12T11-03-21-516Z.png)
![](screenshots/page-2026-12-12T11-11-42-934Z.png)
![](screenshots/page-2026-12-12T11-12-21-105Z.png)

Expected: the four browser disclosures (Chrome, Firefox, Safari, Edge) are separated by space, with no box around each. The rule is `.claude/skills/brand-guidelines/visual.md`, principle 3 and the Visual checklist ("no box around each option"). The spec only asks for one `<details>` per browser. It does not ask for a box.

Actual: each `<details>` in `freedom_ls/base/templates/403_csrf.html` has `rounded-default border border-base-200 px-4 py-3`. That makes four bordered boxes. `border-base-200` is not in the built Tailwind output, so the border falls back to the text colour (rgb(26,35,50)). The boxes read as heavy dark outlines.

## Layout probe

| Test | Viewport | URL | Screenshot | Result |
|---|---|---|---|---|
| smoke | desktop | `/accounts/profile/personal-details` | ![](screenshots/page-2026-12-12T11-02-39-441Z.png) | clean |
| 1.1 | desktop | `/accounts/login/` (403) | ![](screenshots/page-2026-12-12T11-02-52-691Z.png) | clean |
| 1.2 | desktop | `/accounts/login/` (403 cookie) | ![](screenshots/page-2026-12-12T11-03-21-516Z.png) | clean |
| 1.3 | desktop | `/accounts/login/` (403 origin) | ![](screenshots/page-2026-12-12T11-04-40-323Z.png) | clean |
| 2.0 | desktop | `/messages/<thread>/` | ![](screenshots/page-2026-12-12T11-05-16-223Z.png) | clean |
| 2.1 | desktop | `/messages/<thread>/` | ![](screenshots/page-2026-12-12T11-06-11-726Z.png) | clean |
| 2.4 | desktop | `/messages/<thread>/` | ![](screenshots/page-2026-12-12T11-06-30-091Z.png) | clean |
| 3.1 | desktop | `/accounts/profile/personal-details` | ![](screenshots/page-2026-12-12T11-08-25-345Z.png) | clean |
| 4.2 | desktop | `/accounts/confirm-email/<expired>/` | ![](screenshots/page-2026-12-12T11-09-18-124Z.png) | clean |
| 4.3 | desktop | `/accounts/confirm-email/<expired>/` | ![](screenshots/page-2026-12-12T11-09-37-290Z.png) | clean |
| 4.4 | desktop | `/accounts/confirm-email/<tampered>/` | ![](screenshots/page-2026-12-12T11-09-45-943Z.png) | clean |
| 4.7 | desktop | `/accounts/confirm-email/<valid>/` | ![](screenshots/page-2026-12-12T11-10-20-389Z.png) | clean |
| 6.2 | desktop | `/admin/freedom_ls_api/apikey/revoke/` | ![](screenshots/page-2026-12-12T11-10-40-784Z.png) | clean |
| 3.1 | mobile | `/accounts/profile/personal-details` | ![](screenshots/page-2026-12-12T11-11-21-147Z.png) | clean |
| 2.1 | mobile | `/messages/<thread>/` | ![](screenshots/page-2026-12-12T11-11-33-286Z.png) | clean |
| 1.2 | mobile | `/accounts/login/` (403 cookie) | ![](screenshots/page-2026-12-12T11-11-42-934Z.png) | clean |
| 4.4 | mobile | `/accounts/confirm-email/<tampered>/` | ![](screenshots/page-2026-12-12T11-12-03-662Z.png) | clean |
| 1.2 | tablet | `/accounts/login/` (403 cookie) | ![](screenshots/page-2026-12-12T11-12-21-105Z.png) | clean |
| 3.1 | tablet | `/accounts/profile/personal-details` | ![](screenshots/page-2026-12-12T11-12-46-490Z.png) | clean |
| 2.1 | tablet | `/messages/<thread>/` | ![](screenshots/page-2026-12-12T11-12-57-047Z.png) | clean |
| 5.1 | desktop | `/accounts/login/` (403 client IP) | ![](screenshots/page-2026-12-12T11-13-21-371Z.png) | clean |
| 5.3 | desktop | `/applications/application/<pk>/page/1/` | ![](screenshots/page-2026-12-12T11-13-49-735Z.png) | clean |
| 5.1 | mobile | `/accounts/login/` (403 client IP) | ![](screenshots/page-2026-12-12T11-14-02-945Z.png) | clean |
| 5.1 | tablet | `/accounts/login/` (403 client IP) | ![](screenshots/page-2026-12-12T11-14-03-515Z.png) | clean |

The layout probe flagged nothing. The boxed details on the cookie 403 page are a design miss (B1), not a layout fault.

## Data changes

| What changed | Made by | Files |
|---|---|---|
| Records created by this run's browser steps: verified users `qa-verify-r4-20261212@example.com` (EmailAddress pk 81) and `qa-verify2-r4-20261212@example.com` (Test 4). A draft CourseApplication 2bafd8ba with its anonymous applicant `qa-noip-apply-r4-20261212@example.com` (Test 5.3). Messages ending in "r4" in the demodev and Quinn Learner thread (Test 2). The existing `qa.staff.noperms@email.com` (pk 84) was reused for Tests 2.6 and 6.2. | Browser steps of this run | none |

## Bug status

| Bug | Title | Status |
|---|---|---|
| B1 | Cookie 403 page draws a box around each browser section | **FIXED** (commit: 0384db8a4). The border and padding classes came off the four `<details>`, and the padding moved to each `<summary>` so the tap row stays 48px tall. Re-checked in the browser: borders are 0px and the sections are separated by space. ![](screenshots/page-2026-12-12T11-17-26-851Z.png) |
| B2 | Cookie help links sit 24px in from the browser names above them | **FIXED** (commit: 205865199). Found while re-checking B1, and present in the first screenshots too: the `btn-link` vendor links have 24px left padding, which breaks "buttons line up with the text above them". The fix adds `px-0` to the four links. Re-checked at 1920, 768 and 375px: each link starts on the same left edge as its browser name (704/704, 128/128, 16/16px), with no sideways scroll. ![](screenshots/page-2026-12-12T11-19-08-746Z.png) |

Test run after the fixes (`02a363c37..HEAD`, targeted): 18,525 passed, 0 failed.

## General notes

- After a refused send in the message composer, a later successful send (without reloading) left the old callout on screen. The spec is silent on clearing it after a later success. The retry path does remove it. This is an observation, not a failure.
- Focus: in the composer, Ctrl+Enter keeps focus in the textarea. Clicking Send drops focus to `<body>`, because the form's `hx-disabled-elt` disables the clicked button during the request. On the panel page, focus lands on First name through the panel form's own `refocusAfterRequest`. Neither is the callout moving focus.
- `border-base-200` (and other `border-base-*` classes) appear in about 15 places across freedom_ls templates. No such token exists in the built Tailwind output, so those borders render in the text colour. Only the `403_csrf.html` use belongs to this branch. The rest predate it.
- The Mozilla cookie help link serves a bot "Client Challenge" page to automation (headless Chromium and curl). It returns 200 at the right URL, so it is not a 404. Its page title could not be read.
- Test 1.4: browser Forward into the POST result hits Chrome's resubmit guard (`ERR_CACHE_MISS`). That is expected browser behaviour.
- Test 4.6: Chrome shows its own error page for the empty 405 body.
- Mobile 2.1: the dev branch badge overlaps "Ctrl+Enter to send". It is dev tooling only.
- Test 6.1 has no screenshot, because the throwaway server rendered unstyled.

status: ok · reason: 2 bugs — 2 fixed, 0 unresolved; report rendered, screenshots verified
