# Prior art: making a forced Site reach Django's host-based lookup

Note: this worker had no shell, so `git log -S` was not run. Findings come from file search of the spec archive, First-Class-LMS source and its agent-memory notes, plus Django source.

## 1. History in FLS

- `spec_dd/3. done/2026-03-12_09:95_worktree-dx/research_force_site.md` introduced `FORCE_SITE_NAME`.
  - It considered `SITE_ID` and rejected it: the pk is unpredictable per database (auto-increment, depends on creation order).
  - It also rejected computing `SITE_ID` in `settings_dev.py` from the DB (fails at import when the DB or table does not exist yet).
  - It chose to change only FLS's `get_cached_site()`. It noted "only active in dev".
  - It never considered Django's own `get_current_site` callers (allauth, admin) beyond the fallback.
- `spec_dd/3. done/2026-03-13_12:53_bug-FORCE_SITE_NAME-is-ignored-for-existing-sites/` fixed the first leak of this class.
  - `UserManager.get_queryset()`, `AccountAdapter.is_open_for_signup()` and the xapi `hello()` endpoint called `get_current_site(request)` and so ignored the forced name. Login failed with "invalid credentials" on port 8010.
  - Fix: replace those FLS call sites with `get_cached_site(request)`. Its acceptance criteria allowed `get_current_site` only inside `get_cached_site` (fallback), factories/fixtures and conftest.
  - That fix covers only FLS code. Third-party callers (allauth's `get_entrance_context_data`, Django admin, sitemaps) were out of reach, which is the gap this idea fills.
- Current `freedom_ls/site_aware_models/models.py:37-77` (`get_cached_site`) reads `config.FORCE_SITE_NAME`, raises a descriptive error when the name matches no Site, and accepts `request=None` only when pinned. `config.py` defines `FORCE_SITE_NAME` (default None).
- `freedom_ls/conftest.py:52-65` forces `FORCE_SITE_NAME=None` in every test, so a new middleware must not rely on test settings.
- Related roadmap item: `spec_dd/1. next/dev-site-bootstrap-command/idea.md` (create or rename the Site named by `FORCE_SITE_NAME` on the dev host). It is a different problem (no Site row) and leaves the port mismatch unsolved.
- QA agent notes in `.claude/agent-memory/sdd-qa-data-helper/` repeatedly record the symptom:
  - `Site.DoesNotExist` on `/accounts/login/` when curl or the test client uses host `testserver` or the wrong port.
  - `create_demo_data` gives DemoDev the domain `127.0.0.1:8000`, so any other port fails.
  - One note says a Client with a `testserver` host raises it in `_get_login_attempts_cache_key`. That is "not a real bug, just the wrong host".
  - These are workarounds, not fixes: use port 8000, or hit the running server with curl.

## 2. History in First-Class-LMS (read-only)

- `apps/project_setup/middleware.py`, `ForcedSiteHostMiddleware`, installed in `config/settings_dev.py:131`.
- Why it was added (from its docstring and `.claude/agent-memory/fls-dev-qa-data-helper/bootstrap_and_gotchas.md` lines 20-27, 47-51):
  - `/fls-dev:do_qa` runs the dev server on a random port, for example 8885.
  - allauth's login, signup and password-reset pages (via `get_entrance_context_data`) and the admin call Django's `get_current_site`, which matches `Site.domain` (host including port, then host with the port stripped).
  - The dev Site's domain is `127.0.0.1:8000`, so any other port gave a 500 with `Site.DoesNotExist`.
- Workarounds tried before the middleware, in order:
  - (a) run on :8000.
  - (b) set `SITE_ID` to the pk. Rejected as pk-fragile, which repeats the March FLS research.
  - (c) rewrite `Site.domain` to `127.0.0.1:<port>` by hand. Applied once on 2026-07-19 to port 8517, then restored to 8000 after QA. The agent suggested a `qa_set_local_site_port` command.
- The middleware:
  - Runs only when `FORCE_SITE_NAME` is truthy.
  - Computes `request.get_host()`. It catches `DisallowedHost` and skips, so Django returns the 400 later.
  - Sets `sites_models.SITE_CACHE[host] = get_cached_site(request)` on every request.
  - Always re-queries, because Django's `Site` save/delete signal handlers clear only the pk key and the stored-domain key, not this extra host key. Without the rewrite, a renamed Site would be served stale.
  - Reads `SITE_CACHE` off the module on each call, because `SiteManager.clear_cache()` rebinds the global to a new dict. A `from ... import SITE_CACHE` would go stale.
- Its tests (`apps/project_setup/tests/test_forced_site_middleware.py`) cover:
  - the four auth pages (`account_login`, `account_signup`, `account_reset_password`, `admin:login`) returning 200 on an unnamed port;
  - the forced site winning over another Site whose domain matches the host;
  - no change when `FORCE_SITE_NAME` is None;
  - a renamed Site not served stale;
  - a source-text check that production settings never mention the middleware.
- First-Class-LMS `apps/conftest.py` (lines 10-21, 81-110) shows a second side effect. With `FORCE_SITE_NAME` set in `settings_dev`, tests need the same Site row, and the fixture patches `get_current_site` and seeds `SITE_CACHE["testserver"]`. A shipped middleware must not change that test behaviour.
- The idea has been carried through four FLS integration reports (2026-11-13, 11-15, 11-17, 11-19) as "already on the roadmap". No FLS attempt exists yet. Contact-us QA (2026-10-04) records the middleware as what lets admin and allauth work on any port.

## 3. Django internals that shape the options

Source: https://github.com/django/django/blob/main/django/contrib/sites/models.py

- `SiteManager.get_current(request)` uses `SITE_ID` (via `_get_site_by_id`) if it is set. Otherwise `_get_site_by_request` runs.
- `_get_site_by_request` tries `SITE_CACHE[host]` and `domain__iexact=host`. On `Site.DoesNotExist` it retries with the port stripped (`split_domain_port`), so a Site with a portless domain such as `127.0.0.1` or `localhost` already matches any port. The failure happens only when the stored domain carries a different port, as in `127.0.0.1:8000`.
- `SITE_CACHE` is a module-level dict with no public API. `clear_cache()` rebinds the global (`global SITE_CACHE; SITE_CACHE = {}`).
- Django's docs (https://docs.djangoproject.com/en/dev/ref/contrib/sites/) offer no hook for a name-based or forced lookup. `SITE_ID` and `CurrentSiteMiddleware` (sets `request.site`) are the documented tools. FLS has its own `CurrentSiteMiddleware`.

## 4. Elsewhere

- A GitHub issue (https://github.com/imagegenius/docker-obico/issues/26) shows the same traceback from allauth views through `get_current_site` to `Site.matching query does not exist`. A web search surfaced no Django ticket or Stack Overflow answer proposing a forced-site override.
- The common community advice matches the workarounds above:
  - make `Site.domain` match the dev host, with or without a port;
  - set `SITE_ID = 1`;
  - restart the server after any change, because of `SITE_CACHE`.
- I found no widely used package that fakes the site for the host lookup. I did not search exhaustively.

## 5. What went wrong or needs care (for the spec)

1. `SITE_ID` fails for FLS because the pk is unpredictable and the DB may not exist at import time. This was rejected twice (FLS, March 2026; First-Class-LMS, 2026).
2. Hand-editing `Site.domain` mutates shared data, must be undone, and breaks the next port. It was tried once and judged a stopgap.
3. Replacing `get_current_site` call sites works only for code you own (March 2026 fix), not for allauth or the admin.
4. Seeding `SITE_CACHE` touches a private Django dict. This needs:
   - re-reading the module global each time (`clear_cache()` rebinds it);
   - rewriting the entry on every request (stale on rename);
   - handling `DisallowedHost`;
   - clearing or ignoring the entry in tests (FLS's conftest forces `FORCE_SITE_NAME=None`; First-Class-LMS's conftest seeds `SITE_CACHE["testserver"]`).
5. The cache entry is process-wide. It is harmless under a forced single-site dev server, but wrong under any multi-site setup. That is why the idea limits it to development.
6. An untested guard is the only protection against production use in First-Class-LMS (a source-text check). The spec should decide where the guard lives, since `site_aware_models` would hold the class but not the settings files.
7. A cleaner alternative worth weighing: patch the lookup path instead of the cache (for example, wrap `Site.objects.get_current` or `django.contrib.sites.shortcuts.get_current_site`). That is more invasive and just as private.

Sources:
- https://github.com/django/django/blob/main/django/contrib/sites/models.py
- https://docs.djangoproject.com/en/dev/ref/contrib/sites/
- https://github.com/imagegenius/docker-obico/issues/26

status: ok
