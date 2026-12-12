# QA report: better error messages (Test 5 only)

## Methodology

This pass ran Test 5 (Missing client IP header) from `3. frontend_qa.md` only, at the user's request. Tests 1-4 and 6 were not run in this pass.

The server ran with `TRUSTED_PROXY_IP_HEADER = "X-Real-IP"` from a scratchpad settings file (`qa_ip_settings`), as the plan says. The browser sent no `X-Real-IP` header except in step 5.4, where it was set with `setExtraHTTPHeaders`.

Screenshots were collected into `screenshots/` beside this report, and every image referenced below exists there.

## Diff scoping

Class: FULL (81 files changed; templates and static among them). Skipped: Tests 1-4 and 6 of the plan, because the user asked for Test 5 only. Within Test 5 all four steps ran. Desktop covered all four steps. Signup was also checked at mobile and login at tablet.

## Smoke gate

Outcome: pass. Pages loaded: `/` (anonymous, 200), `/accounts/login/` (200), and `/` signed in after step 5.4 (200, Dashboard).

## Test results

| Test | Viewport | Result | Notes | Screenshot |
|---|---|---|---|---|
| 5.1 Login | desktop | pass | Login POST without `X-Real-IP` returns 403 titled "We could not check your connection". The copy says the site couldn't confirm the connection details it needs to keep sign-in safe, that the problem is on the site's side and not the account, and to try again in a while and tell the people who run the site. No header name or number shows. It is not the generic "You do not have access" page. "Try again" returns to the login page. | ![](screenshots/page-2026-12-12T10-42-13-682Z.png) |
| 5.2 Signup | desktop | pass | Signup with terms and privacy ticked returns the same client IP page with 403, not the verify-email page. Database check: 0 users, 0 LegalConsent and 0 SignupAttribution rows for qa-noip-signup-20261212@example.com. | ![](screenshots/page-2026-12-12T10-42-27-881Z.png) |
| 5.3 Course application | desktop | pass | Signed out, applied for "Functionality Demo - Application gated course". The details step went through to application form page 1 with the "We've emailed a link" notice. CourseApplication e6ce62eb is a draft, and its AnonymousApplicant has `consent_ip_address` None. | ![](screenshots/page-2026-12-12T10-43-01-269Z.png) |
| 5.4 Login with header | desktop | pass | With `X-Real-IP: 203.0.113.7` set via `setExtraHTTPHeaders`, login redirects to the Dashboard with "Successfully signed in". | ![](screenshots/page-2026-12-12T10-43-14-549Z.png) |
| 5.2 Signup | mobile (375px) | pass | Client IP page, 403. Text wraps cleanly, button fits, no horizontal scroll. | ![](screenshots/page-2026-12-12T10-43-26-556Z.png) |
| 5.1 Login | tablet (768px) | pass | Client IP page, 403, centred and readable. | ![](screenshots/page-2026-12-12T10-43-34-663Z.png) |

There were no failures and no bugs.

## Design check

No design states tested.

## Layout probe

| Test | Viewport | URL | Screenshot | Result |
|---|---|---|---|---|
| 5.1 | desktop | `/accounts/login/` | ![](screenshots/page-2026-12-12T10-42-13-682Z.png) | clean |
| 5.2 | desktop | `/accounts/signup/` | ![](screenshots/page-2026-12-12T10-42-27-881Z.png) | clean |
| 5.3 | desktop | `/applications/application/<pk>/page/1/` | ![](screenshots/page-2026-12-12T10-43-01-269Z.png) | clean |
| 5.4 | desktop | `/` | ![](screenshots/page-2026-12-12T10-43-14-549Z.png) | clean |
| 5.2 | mobile | `/accounts/signup/` | ![](screenshots/page-2026-12-12T10-43-26-556Z.png) | clean |
| 5.1 | tablet | `/accounts/login/` | ![](screenshots/page-2026-12-12T10-43-34-663Z.png) | clean |

## Data changes

| Change | Made by | Files written |
|---|---|---|
| One draft anonymous course application (CourseApplication e6ce62eb) with its AnonymousApplicant, for qa-noip-apply-20261212@example.com, created by the QA's own step 5.3 | Browser course application flow in step 5.3 | none |

No user, LegalConsent or SignupAttribution rows were created for the refused signup in step 5.2.

## Bug status

No bug records. No bugs to track.

## General notes

- Tests 1-4 and 6 were not run in this pass; they remain to be run if the full plan is wanted.
- Step 5.3 shows that a course application still goes through without a client IP; the consent IP is stored as None.
- The scratchpad `qa_ip_settings.py` should be deleted and the Test 5 server stopped, as the plan says.
- The screenshots folder also holds a `.yml` snapshot and a console log from this run; neither is referenced.

status: ok · reason: report rendered, 0 bugs documented
