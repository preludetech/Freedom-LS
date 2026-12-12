# Frontend QA report: better error messages

Re-run after the change that retries a refused HTMX request once with a fresh token when it is safe (same user, not an origin failure, not already a retry).

## Methodology

Tests followed `3. frontend_qa.md` in a browser at desktop, mobile (375px) and tablet (768px). Screenshots were collected into `screenshots/` beside this report, and every image referenced below exists there. Tests without a screenshot were checked through the page, network log or Mailpit and are noted in the results.

## Diff scoping

Class: FULL. The 73 changed files include base templates, static JS, accounts views, urls and middleware, course_applications, referral_tracking, learner_interface views, config, docs and the spec. Nothing was skipped; all viewports and all tests ran, except 6.1 and 6.2 (see General notes).

## Smoke gate

Pass. Pages loaded: `/`, `/accounts/profile/personal-details`, `/messages/`.

## Test results

| Test | Viewport | Result | Notes |
|---|---|---|---|
| 1.1 | desktop | pass | Spoiled hidden token: 403 "The form was not sent", stale-page copy, "Reload the form" and "Sign in again". A real login then worked. |
| 1.2 | desktop | pass | Cookie cleared: cookie copy, four browser sections each with one vendor link; all four return 200. Nothing names the visitor's browser. |
| 1.3 | desktop | pass | Foreign Origin shows the origin copy. Needs `route.fetch`, see General notes. |
| 1.4 | desktop | pass | Back returns to a working login page. |
| 2.0 | desktop | pass | Header and hidden token spoiled: POST 403, GET `/accounts/csrf-token/` 200, POST with `X-FLS-CSRF-Retry: 1` 200. Sent once, no callout, no reload; the next send went straight through. |
| 2.1 | desktop | pass | After the refused retry: one `role=alert` callout above the composer, draft kept, no reload, no toast. |
| 2.2 | desktop | pass | Second refused submit still gives one callout. |
| 2.3 | desktop | pass | "Reload the page" returns to the thread; a fresh send works. |
| 2.4 | desktop | pass | Token endpoint aborted and cookie cleared: callout has the allow-cookies sentence and no per-browser steps. |
| 2.5 | desktop | pass | Cookie cleared, endpoint reachable: retried POST 200, no callout. |
| 2.6 | desktop | pass | User changed in another tab: no retry sent, "signed in or out in another tab" copy, nothing stored. |
| 3.0 | desktop | pass | Name saved after a silent retry; toast shown, no callout. |
| 3.1 | desktop | pass | One callout inside the Name panel; value kept; panel error hidden. |
| 3.2, 3.3 | desktop | pass | One callout after a second save; "Reload the page" returns to the account page. |
| 3.4 | desktop | pass | Normal save: one 200, no token fetch, no callout. |
| 4.1 to 4.7 | desktop | pass | Expired, already verified, broken, tampered resend, GET 405 and valid link all behave as planned. Exactly one new email on resend. |
| 5.1 | desktop, mobile | pass | Client IP page titled "We could not check your connection", no header name or number, one "Try again". |
| 5.2 to 5.4 | desktop | pass | Signup and course application go through with a null IP; login works with `X-Real-IP` set. |
| 6.1, 6.2 | desktop | skip | See General notes. |
| 6.3 | desktop | pass | 422 with "This field is required." swapped in; no CSRF callout, no token fetch. |
| 6.4 | desktop | pass | `/accounts/csrf-token/` returns JSON with token and user, `Cache-Control: no-store`; POST gives 405. |
| 2.0, 2.1 | tablet | pass | Silent retry works; callout sits above the composer in the thread column. |
| 2.1 | mobile | pass | Callout full width, copy wraps, no overflow. |
| 3.1 | mobile, tablet | pass | Callout inside the Name card, layout intact, no overflow. |

Screenshots:

![](screenshots/page-2026-12-12T06-13-07-608Z.png)
![](screenshots/page-2026-12-12T06-13-25-696Z.png)
![](screenshots/page-2026-12-12T06-15-00-588Z.png)
![](screenshots/page-2026-12-12T06-15-19-811Z.png)
![](screenshots/page-2026-12-12T06-15-49-792Z.png)
![](screenshots/page-2026-12-12T06-16-01-465Z.png)
![](screenshots/page-2026-12-12T06-16-57-372Z.png)
![](screenshots/page-2026-12-12T06-17-56-897Z.png)

## Design check

No design states tested.

## Bugs

No bugs found.

## Layout probe

| Test | Viewport | URL | Screenshot | Result |
|---|---|---|---|---|
| 1.1 | desktop | /accounts/login/ | ![](screenshots/page-2026-12-12T06-13-07-608Z.png) | clean |
| 1.2 | desktop | /accounts/login/ | ![](screenshots/page-2026-12-12T06-13-25-696Z.png) | clean |
| 2.0 | desktop | /messages/<thread>/ | ![](screenshots/page-2026-12-12T06-15-00-588Z.png) | clean |
| 2.1 | desktop | /messages/<thread>/ | ![](screenshots/page-2026-12-12T06-15-19-811Z.png) | clean |
| 3.0 | desktop | /accounts/profile/personal-details | ![](screenshots/page-2026-12-12T06-15-49-792Z.png) | clean |
| 3.1 | desktop | /accounts/profile/personal-details | ![](screenshots/page-2026-12-12T06-16-01-465Z.png) | clean |
| 2.6 | desktop | /messages/<thread>/ | ![](screenshots/page-2026-12-12T06-16-57-372Z.png) | clean |
| 4.3 | desktop | /accounts/confirm-email/<key>/ | ![](screenshots/page-2026-12-12T06-17-56-897Z.png) | clean |
| 2.1 | mobile | /messages/<thread>/ | ![](screenshots/page-2026-12-12T06-18-51-300Z.png) | clean |
| 3.1 | mobile | /accounts/profile/personal-details | ![](screenshots/page-2026-12-12T06-19-01-011Z.png) | clean |
| 3.1 | tablet | /accounts/profile/personal-details | ![](screenshots/page-2026-12-12T06-19-10-068Z.png) | clean |
| 2.1 | tablet | /messages/<thread>/ | ![](screenshots/page-2026-12-12T06-19-21-711Z.png) | clean |
| 5.1 | desktop | /accounts/login/ | ![](screenshots/page-2026-12-12T06-20-30-000Z.png) | clean |
| 5.1 | mobile | /accounts/login/ | ![](screenshots/page-2026-12-12T06-20-40-000Z.png) | clean |

## Data changes

| What changed | Made by | Files written |
|---|---|---|
| Created learner qa-other-user@example.com (pk 74, verified primary EmailAddress) for step 2.6; created signup qa-verify-1797056200828@example.com for Test 4; sent QA messages in the Quinn Learner thread; demodev first name changed and restored to "Demo". | QA run, through the browser and shell | none |
| Test 5 created signup qa-ip-1797056391261@example.com and course application 23e14b20-ceb9-4ec2-b6b8-5679adfb054d (qa-apply-1797056420834@example.com); Test 4 created a second signup qa-verify-1797056249113@example.com (verified). | QA run, through the browser | none |

## Bug status

No bug records. Nothing to resolve.

## General notes

- Tests 6.1 and 6.2 were skipped, as in the previous run. The QA server runs with DEBUG=True, so Django's technical 404 shows instead of `404.html` (`test_error_pages.py` covers that page). `/educator/` returns a 404 for a learner, not the 403 the plan assumes, so the plan's assumption is still wrong.
- The QA plan was corrected during this run. Test 2 step 0 now spoils the hidden `csrfmiddlewaretoken` too, because Django reads it before the header. Test 1 step 3 sends the foreign Origin through `route.fetch`, because Chromium ignores an Origin rewritten by `route.continue`. Tests 2.1 to 3.4 ran with the corrected method.
- In 2.1, focus ends on the body because `hx-disabled-elt` disables the focused Send button. This is the same as the last run.
- The QA user qa-other-user@example.com (pk 74) still exists.
