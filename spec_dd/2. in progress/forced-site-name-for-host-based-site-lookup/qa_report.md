# Frontend QA report: forced-site-name-for-host-based-site-lookup

Result: no bugs found. 23 of 25 test records passed. Two were skipped because of a QA plan error (see General notes).

## Methodology

The dev server ran on port 8222. The forced DemoDev Site's domain is `127.0.0.1:8000`. That port mismatch is what the change is meant to handle, so the run does exercise the fix. Screenshots were collected into `screenshots/` beside this report, and every image linked below is named by a record and sits in that directory. Each test was run at desktop width. Some were also run at tablet (768px) and mobile (375px).

## Diff scoping

Class: FULL. The diff held non-Python paths (`.secrets.baseline` and the spec documents), so the rule that forces a full run applied. Changed files:

- `.secrets.baseline`
- `config/settings_dev.py`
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
- the spec documents under `spec_dd/2. in progress/forced-site-name-for-host-based-site-lookup/`

Nothing was skipped because of scoping. Everything was in scope. The tablet and mobile passes ran only on a sample of pages (the plan lists desktop steps).

## Smoke gate

Pass. Pages loaded: `/` and `/accounts/login/`. The run was not aborted.

## Design check

No design states tested.

## Layout probe

| Test | Viewport | URL | Screenshot | Result |
|---|---|---|---|---|
| 1.2 | desktop | /accounts/login/ | ![](screenshots/page-2026-12-16T03-18-13-431Z.png) | clean |
| 1.3 | desktop | /accounts/signup/ | ![](screenshots/page-2026-12-16T03-18-10-609Z.png) | clean |
| 1.4 | desktop | /accounts/password/reset/ | ![](screenshots/page-2026-12-16T03-18-07-603Z.png) | clean |
| 3.1 | desktop | /accounts/login/ | ![](screenshots/page-2026-12-16T03-18-33-008Z.png) | clean |
| 2.1 | desktop | / | ![](screenshots/page-2026-12-16T03-18-43-462Z.png) | clean |
| 4.1 | desktop | /accounts/password/reset/done/ | ![](screenshots/page-2026-12-16T03-19-03-886Z.png) | clean |
| 5.1 | desktop | /admin/login/ | ![](screenshots/page-2026-12-16T03-19-33-108Z.png) | clean |
| 5.2 | desktop | /admin/ | ![](screenshots/page-2026-12-16T03-20-42-934Z.png) | clean |
| 6.1 | desktop | /courses/forklift-safety-basics/detail/ | ![](screenshots/page-2026-12-16T03-20-57-930Z.png) | clean |
| 6.2 | desktop | /educator/organisations/demodev/cohorts | ![](screenshots/page-2026-12-16T03-21-13-704Z.png) | clean |
| 6.2 | tablet | /educator/organisations/demodev/cohorts | ![](screenshots/page-2026-12-16T03-21-38-978Z.png) | clean |
| 1.2 | tablet | /accounts/login/ | ![](screenshots/page-2026-12-16T03-21-49-247Z.png) | clean |
| 1.2 | mobile | /accounts/login/ | ![](screenshots/page-2026-12-16T03-21-56-019Z.png) | clean |
| 1.3 | mobile | /accounts/signup/ | ![](screenshots/page-2026-12-16T03-22-01-723Z.png) | clean |

## Test results

| Test | Title | Viewport | Result | Notes |
|---|---|---|---|---|
| 1.2 | Login page renders | desktop | pass | 200 with the sign-in form and the dev header (FirstClass). No error page, no console errors. |
| 1.3 | Signup page renders | desktop | pass | 200 with the sign-up form and the Terms and Privacy consent checkboxes. |
| 1.4 | Password-reset page renders | desktop | pass | 200 with the reset form. |
| 1.5 | Console clean on account pages | desktop | pass | No console errors on login, signup or password reset. |
| 3.1 | Wrong password fails cleanly | desktop | pass | Form re-renders with allauth's invalid-credentials message. No server error. |
| 2.1 | Sign in end to end | desktop | pass | Signed in as demodev@email.com. Redirected to the dashboard showing DemoDev's courses. |
| 2.3 | Sign out | desktop | pass | Lands on `/` signed out with "You have signed out." |
| 4.1 | Password reset email | desktop | pass | See below. |
| 5.1 | Admin login form | desktop | pass | 200 with the admin login form. |
| 5.2 | Admin sign-in and index | desktop | pass | Admin index loads. Users changelist shows 51 users (1 admin, 50 learners), all DemoDev's. |
| 5.3 | Admin list page | desktop | skip | QA plan error, see General notes. |
| 5.4 | Site change page | desktop | skip | QA plan error, see General notes. |
| 6.1 | Dashboard and course page | desktop | pass | Both render with DemoDev content. No console errors. |
| 6.2 | Educator cohort list | desktop | pass | Shows DemoDev's 2 cohorts. No console or server errors. |
| 6.2 | Educator cohort list | tablet | pass | Nav collapses to the hamburger. Table fits with all five columns. |
| 2.3 | Sign out | tablet | pass | Works at 768px. |
| 1.2 | Login page | tablet | pass | Form centred at a reasonable width. |
| 1.2 | Login page | mobile | pass | Full-width fields and buttons, nothing overflows. |
| 1.3 | Signup page | mobile | pass | All fields and both consent checkboxes fit. |
| plan-correction | QA plan corrected during run | desktop | pass | See General notes. |

Test 4.1 detail: the password reset for demodev@email.com showed the "We have sent you an email" confirmation. The email went to Mailpit. Subject: `[FirstClass] Reset your password`. The body names FirstClass, the footer reads `FirstClass | 127.0.0.1:8000` (DemoDev's stored domain), and the reset link is `http://127.0.0.1:8222/accounts/password/reset/key/...`, the host that was browsed.

## Data changes

| What changed | Made by | Files written |
|---|---|---|
| The branch dev database had no DemoDev Site (only example.com) and no users. Ran `create_demo_data --yes` and `content_save demo_content DemoDev`. Result: Sites Demo, DemoDev (127.0.0.1:8000), Bloom, Prelude, Wrend; admin demodev@email.com; 50 learners; 24 courses; 2 cohorts on DemoDev. | `sdd:qa-data-helper` | none |

## Bug status

No bugs recorded.

## General notes

- Tests 5.3 and 5.4 were skipped because the QA plan was wrong. The admin has no Sites section: `freedom_ls/site_aware_models/admin.py` unregisters `django.contrib.sites.Site`, so `/admin/sites/site/` is a 404 by design. The Users changelist stood in as the admin list page (test 5.2). The plan has since been corrected.
- Test 4 in the plan said the reset email prints to the server console. The dev settings deliver it to Mailpit, so it was read there. The plan now says so.
- Before the demo data was seeded, the first request returned a 500 with the intended message "FORCE_SITE_NAME does not match any Site. Available sites: [...]". No server error appeared after seeding.
- After admin sign-in the login redirected to `/` (`LOGIN_REDIRECT_URL`), not the admin index. `/admin/` was then opened directly.
- Two observations that predate this branch and are outside it: the admin login page title reads "Log in | None" (the Unfold `SITE_TITLE` setting is commented out in `settings_base`), and `/favicon.ico` returns 404 on admin pages.

status: ok · reason: report rendered, no bugs documented
