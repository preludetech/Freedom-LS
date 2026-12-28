---
name: playwright-tests
description: "FreedomLS browser flow tests: the shared fixtures, why every browser test is transaction=True, and where layout checks go. Use when writing or extending a Playwright test in the FreedomLS repo."
allowed-tools: Read, Grep, Glob
---

# Playwright tests (FreedomLS overlay)

Read `Skill(ds:playwright-tests)` first for the flow rule and the generic mechanics. This overlay covers only what is specific to FLS. Detail: `${CLAUDE_PLUGIN_ROOT}/resources/playwright-testing.md`.

## Fixtures

A conftest imports the signed-in page fixtures and `mock_site_context` by name: see "Shared fixtures" in `Skill(fls-dev:testing)` for how, and for their modules.

- `logged_in_page`: a page signed in, without the form, as `logged_in_user`, an email-verified learner. The page starts on `about:blank`, so the test calls `page.goto(...)` first.
- `login_via_ui`, in the same module as `logged_in_page`: drives the allauth form, for a test whose subject is signing in.
- Educator, cohort-admin and superuser pages: `freedom_ls/educator_interface/tests/playwright_fixtures.py`.
- `live_server_site` (`freedom_ls/conftest.py`): binds the test `Site` to the live server's host. The signed-in page fixtures already use it.
- `QA_VIEWPORTS` and `assert_no_horizontal_overflow` (`freedom_ls/tests/playwright_helpers.py`): the layout check. A flow resizes one page through `QA_VIEWPORTS`, once per viewport.

## Why transaction=True and a session per test

The browser uses its own database connection, so every browser test is `@pytest.mark.django_db(transaction=True)`. That flushes the database after each test and deletes the session row a reused cookie points at, so `sign_in` makes the session in the test, after its user exists. The module docstring of `freedom_ls/tests/playwright_fixtures.py` has the full reasoning.

## Flow trade-off

A flow stops at its first failing step, so one failure hides the steps after it. The retained trace (`test-results/<test>/trace.zip`) shows which step failed. Extend the existing flow for a page with a step and an assertion instead of adding a file.

## What belongs in a Client test

Anything a rendered response proves: status codes, redirects, permissions, form validation, `HX-Request` handling, `HX-Trigger` headers, 422 responses, markup attributes. A browser test covers behaviour only a browser runs: JS, Alpine state, htmx swaps in the page, `<dialog>`, history, layout.

## Markers and CI

`Skill(fls-dev:testing)` covers the `playwright` marker, the rest of the marker taxonomy and the CI jobs.
