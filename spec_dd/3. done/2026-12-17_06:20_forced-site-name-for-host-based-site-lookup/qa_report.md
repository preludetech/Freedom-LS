# QA report: forced-site-name-for-host-based-site-lookup (run 2)

## Methodology

This is the second QA run, after the PR review fixes. The branch was rebased onto `main` first. One unrelated upstream hotfix commit came in (learners table width). There were no conflicts, and the targeted tests passed (3943 passed).

The dev server ran on port 8996. DemoDev's stored domain is `127.0.0.1:8000`, so browsing on port 8996 exercises the fix: the site lookup has to succeed even though the host does not match the stored domain.

Screenshots were collected into `screenshots/` beside this report. Every image linked below comes from the scratch records.

## Diff scoping

Class: **FULL**. Rule 4 applies: non-`.py` paths such as `.secrets.baseline` and markdown files force FULL.

Changed files that triggered it:
- `.claude/agent-memory/sdd-qa-data-helper/reference_empty_db_baseline.md`
- `.secrets.baseline`
- `claude_plugins/fls-dev/resources/multi_tenant.md`
- `config/settings_dev.py`
- `docs/product/configuration-and-extension.md`
- `docs/product/multi-tenancy-and-isolation.md`
- `freedom_ls/accounts/allauth_account_adapter.py`
- `freedom_ls/api/tests/test_authentication.py`
- `freedom_ls/base/tests/invariants/test_forced_site_host_middleware_settings.py`
- `freedom_ls/conftest.py`
- `freedom_ls/educator_interface/tests/invariants/test_system_checks.py`
- `freedom_ls/site_aware_models/apps.py`
- `freedom_ls/site_aware_models/checks.py`
- `freedom_ls/site_aware_models/middleware.py`
- `freedom_ls/site_aware_models/tests/test_checks.py`
- `freedom_ls/site_aware_models/tests/test_middleware.py`
- `freedom_ls/tests/site_context.py`
- spec documents, the previous `qa_report.md` and screenshots under the spec directory

Nothing was skipped. Mobile and tablet ran on a sample of pages, not on every page.

## Smoke gate

**Pass.** Pages loaded: `/` and `/admin/`.

## Design check

No design states tested.

## Layout probe

| Test id | Viewport | URL | Screenshot | Result |
|---|---|---|---|---|
| 1.2 | desktop | /accounts/login/ | ![](screenshots/page-2026-12-17T04-00-50-707Z.png) | clean |
| 1.3 | desktop | /accounts/signup/ | ![](screenshots/page-2026-12-17T04-00-56-957Z.png) | clean |
| 1.4 | desktop | /accounts/password/reset/ | ![](screenshots/page-2026-12-17T04-01-02-708Z.png) | clean |
| 3.1 | desktop | /accounts/login/ | ![](screenshots/page-2026-12-17T04-01-10-756Z.png) | clean |
| 4.1 | desktop | /accounts/password/reset/done/ | ![](screenshots/page-2026-12-17T04-01-18-907Z.png) | clean |
| 2.1 | desktop | / | ![](screenshots/page-2026-12-17T04-01-40-848Z.png) | clean |
| 6.1 | desktop | /courses/forklift-safety-basics/detail/ | ![](screenshots/page-2026-12-17T04-01-49-985Z.png) | clean |
| 6.2 | desktop | /educator/organisations/demodev/cohorts | ![](screenshots/page-2026-12-17T04-01-56-381Z.png) | clean |
| 5.1 | desktop | /admin/login/ | ![](screenshots/page-2026-12-17T04-02-14-165Z.png) | clean |
| 5.2 | desktop | /admin/ | ![](screenshots/page-2026-12-17T04-02-24-694Z.png) | clean |
| 5.3 | desktop | /admin/freedom_ls_accounts/user/ | ![](screenshots/page-2026-12-17T04-02-31-208Z.png) | clean |
| 6.2 | mobile | /educator/organisations/demodev/cohorts | ![](screenshots/page-2026-12-17T04-02-49-133Z.png) | clean |
| 2.3 | mobile | /educator/organisations/demodev/cohorts | ![](screenshots/page-2026-12-17T04-02-55-985Z.png) | clean |
| 1.2 | mobile | /accounts/login/ | ![](screenshots/page-2026-12-17T04-03-03-628Z.png) | clean |
| 1.3 | mobile | /accounts/signup/ | ![](screenshots/page-2026-12-17T04-03-09-998Z.png) | clean |
| 1.2 | tablet | /accounts/login/ | ![](screenshots/page-2026-12-17T04-03-15-999Z.png) | clean |
| 6.2 | tablet | /educator/organisations/demodev/cohorts | ![](screenshots/page-2026-12-17T04-03-25-150Z.png) | clean |

## Test results

All tests passed. Notes per test:

| Test id | Viewport | Status | Notes |
|---|---|---|---|
| 1.2 | desktop | pass | Sign-in form with the FirstClass header and footer. No error page, no console errors. The first shot (`page-2026-12-17T04-00-43-662Z.png`) was covered by the debug toolbar and was retaken after hiding it. |
| 1.3 | desktop | pass | Sign-up form with Terms and Privacy consent checkboxes. No error. |
| 1.4 | desktop | pass | Password-reset form renders. No error. |
| 1.5 | desktop | pass | No console errors on login, signup or password reset. |
| 3.1 | desktop | pass | Form re-renders with "The email address and/or password you specified are not correct." plus the "New here?" callout. No server error, no console errors. |
| 4.1 | desktop | pass | Confirmation page shown. Mailpit email to demodev@email.com, subject "[FirstClass] Reset your password". The body names FirstClass. The reset link is `http://127.0.0.1:8996/accounts/password/reset/key/...` (the browsed host). The footer reads "FirstClass \| 127.0.0.1:8000" (DemoDev's stored domain). |
| 2.1 | desktop | pass | Signed in as demodev@email.com. Redirected to the `/` dashboard with a "Successfully signed in" toast and DemoDev's courses. No console errors. |
| 6.1 | desktop | pass | Course detail renders with DemoDev content. No console errors. |
| 6.2 | desktop | pass | Educator cohort list shows DemoDev's 2 cohorts. No console errors. |
| 2.3 | desktop | pass | Sign Out from the user menu lands on `/` signed out. Header shows Login and Sign up, with a "You have signed out." toast. No console errors. |
| 5.1 | desktop | pass | Admin login form renders, no error. The only console error is the `/favicon.ico` 404. |
| 5.2 | desktop | pass | Admin sign-in redirects to `/` (LOGIN_REDIRECT_URL); `/admin/` then shows the index. No Sites section, as the plan says. No console errors. |
| 5.3 | desktop | pass | Accounts > Users lists 51 users, all DemoDev's. The only console error is the known vendored `RelatedObjectLookups.js` unload entry. |
| 6.2 | mobile | pass | Cohort list collapses to cards with hamburger nav. Nothing overflows. |
| 2.3 | mobile | pass | User menu opens within the 375px viewport with Account, Educator Interface, Admin Panel and Sign Out. Sign Out lands on `/` signed out. |
| 1.2 | mobile | pass | Full-width fields and buttons, nothing overflows. |
| 1.3 | mobile | pass | Full-page shot: every field and both consent checkboxes fit at 375px. |
| 1.2 | tablet | pass | Form centred at a reasonable width. Header keeps Login and Sign up. |
| 6.2 | tablet | pass | Signed in again at 768px. Nav collapses to the hamburger, the table fits with all five columns, and DemoDev's 2 cohorts show. No console errors. |
| server-log | desktop | pass | Server log for the whole run: no `Site.DoesNotExist`, no traceback, no 5xx. The only 404 is `/favicon.ico` on the admin login page. |
| superseded-shot | desktop | skip | The first login shot, covered by the expanded debug toolbar. Retaken as `page-2026-12-17T04-00-50-707Z.png`. Kept only because the capture check took it: ![](screenshots/page-2026-12-17T04-00-43-662Z.png) |

## Data changes

No data changes. The database already held the DemoDev seed from the first run.

## Bug status

No bugs found.

| Bug | Status |
|---|---|
| (none) | n/a |

## General notes

Pre-existing observations outside this branch. No action is attached to any of them.

- The admin login title reads "Log in | None".
- `/favicon.ico` returns 404 on admin pages.
- The vendored `RelatedObjectLookups.js` logs an unload console error on admin changelists.
- At 375px the collapsed debug-toolbar tab overlaps the password eye icon on the login page. This is dev tooling only.

status: ok · reason: report rendered, 0 bugs documented
