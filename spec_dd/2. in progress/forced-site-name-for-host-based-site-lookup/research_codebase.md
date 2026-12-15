# Research: codebase (forced-site-name-for-host-based-site-lookup)

## Where FORCE_SITE_NAME lives today

- `freedom_ls/site_aware_models/config.py`: `FORCE_SITE_NAME: str | None`, `Setting(default=None)`. Read as `config.FORCE_SITE_NAME` (an app-settings object, so `override_settings` is honoured per read).
- `freedom_ls/site_aware_models/models.py::get_cached_site(request | None)`: the only consumer. Order: per-request cache attr `_cached_site` -> if `FORCE_SITE_NAME`, `Site.objects.get(name=...)` (raises `Site.DoesNotExist` with a message listing available Site names) -> else `get_current_site(request)` (catches `DisallowedHost`, returns `UnknownSite`) -> else `SiteResolutionError` (no request, nothing pinned). Result is cached on the request.
- `config/settings_dev.py:201`: `FORCE_SITE_NAME = os.environ.get("FORCE_SITE_NAME", "DemoDev")`. `config/settings_base.py` and `settings_prod.py` do not set it (prod default None). No `SITE_ID` anywhere in config (grep found none).
- `freedom_ls/conftest.py::_disable_force_site_name` (module-scoped autouse): `override_settings(FORCE_SITE_NAME=None)` for every test. So tests never see the pinned name unless they override it themselves; a new middleware test must set `FORCE_SITE_NAME` explicitly (as `site_aware_models/tests/test_models.py::TestGetCachedSiteWithForceSiteName` does with `override_settings`).

## Middleware wiring

- `freedom_ls/site_aware_models/middleware.py`: only `CurrentSiteMiddleware` (publishes request on `_thread_locals`, save/restore in try/finally). New middleware goes in this same file or a sibling beside it. Style: `__init__(get_response)` typed `Callable[[HttpRequest], HttpResponse | StreamingHttpResponse]`, `from __future__ import annotations`.
- `config/settings_base.py:179-200` MIDDLEWARE: `CurrentSiteMiddleware` is at line 193, after `XFrameOptionsMiddleware`; `allauth.account.middleware.AccountMiddleware` at 196 (after it). `SessionMiddleware`/`CommonMiddleware` come earlier; `CommonMiddleware` calls `request.get_host()` already, so DisallowedHost surfaces there first in practice.
- `config/settings_dev.py:40-49` (only `if not TESTING`) prepends `DebugToolbarMiddleware`; lines 187-191 append `BrowserReloadMiddleware` (`if not TESTING`). Dev settings already mutate `MIDDLEWARE` by list rebuild. FLS dev has no insertion-before-`CurrentSiteMiddleware` yet.
- Note: `settings_dev.py` is FLS's own demo-project settings; concrete projects (First-Class-LMS) do `from config.settings_dev import *`-style or have their own `settings_dev.py` (see `freedom_ls/base/tests/invariants/test_conftest_fixture_scope.py`, which writes a project settings file with `from config.settings_dev import *`). Whether the FLS package should ship the middleware only (projects add it to their dev settings) or also wire it into FLS `config/settings_dev.py` is a spec decision. The wiring must not land in `settings_base.py`/prod.

## Django / allauth host-based lookup (what fails)

- `django.contrib.sites.shortcuts.get_current_site(request)` -> `Site.objects.get_current(request)` -> `_get_site_by_request`, which consults `django.contrib.sites.models.SITE_CACHE` keyed by `request.get_host()` (when `SITE_ID` is unset), then queries `Site.objects.get(domain__iexact=host)` (retrying without port). No match -> `Site.DoesNotExist`.
- Users: `get_cached_site` itself (only when not forced), `freedom_ls/site_aware_models/factories.py::_get_current_site`, allauth (its adapter/`get_current_site`), Django admin (login/index). `freedom_ls/accounts/allauth_account_adapter.py:94-112` (`format_email_subject`) explicitly notes the host lookup "ignores FORCE_SITE_NAME", i.e. the gap is already a known and documented limitation there.
- `SiteManager.clear_cache()` rebinds `SITE_CACHE` to a new dict, so a middleware must read `sites_models.SITE_CACHE` off the module at each call, never import the name. Site `pre_save/pre_delete` handlers clear only pk and stored-domain keys, so an extra host key goes stale on rename unless rewritten each request. (`SITE_CACHE` is private/undocumented; spec must weigh this and pin a Django-version test.) Repo uses Django 6.x.

## Reference implementation (First-Class-LMS, read-only)

`/home/sheena/workspace/first_class/First-Class-LMS.git/main/apps/project_setup/middleware.py::ForcedSiteHostMiddleware`:
- If `site_aware_config.FORCE_SITE_NAME` truthy: `host = request.get_host()` (catch `DisallowedHost` -> skip, let Django 400); `sites_models.SITE_CACHE[host] = get_cached_site(request)`; then `get_response`.
- Rewritten on every request (fresh query -> a renamed Site isn't stale). Imports `config as site_aware_config` from `freedom_ls.site_aware_models.config` and `get_cached_site` from `.models`. Docstring says "Dev-only middleware. Never add these to production settings."
- Issues to consider when moving it: `get_cached_site` returns a `Site | RequestSite`, only a real `Site` should go into `SITE_CACHE` (with FORCE_SITE_NAME set it is always a `Site`, or raises `Site.DoesNotExist` when the name matches nothing, which would 500 every request, including static/health; the empty-DB case is the documented "FORCE_SITE_NAME='DemoDev' does not match any Site" symptom in `.claude/agent-memory/sdd-qa-data-helper/reference_empty_db_baseline.md`). `get_cached_site(request)` also caches on the request, so the later `CurrentSiteMiddleware` consumers share the one query.
- Wiring in `/home/sheena/workspace/first_class/First-Class-LMS.git/main/config/settings_dev.py:121-132`: after the `FORCE_SITE_NAME = "First Class"` line (22), `MIDDLEWARE.insert(MIDDLEWARE.index("freedom_ls.site_aware_models.middleware.CurrentSiteMiddleware"), "apps.project_setup.middleware.ForcedSiteHostMiddleware")`, with a comment saying dev only. Ordering needs only: after settings are loaded and before anything calling `get_current_site` (allauth `AccountMiddleware`, views). It does not need to precede `CurrentSiteMiddleware` strictly, but both work. Mutating via `.index()` raises `ValueError` if CurrentSiteMiddleware is absent.
- First-Class-LMS `settings_base.py:188-190` has a comment about ordering relative to `CurrentSiteMiddleware` for another middleware; project has no tests found for `ForcedSiteHostMiddleware` (not searched exhaustively).

## Existing tests to model new tests on

- `freedom_ls/site_aware_models/tests/test_middleware.py`: uses `RequestFactory`, `HttpResponse`, `monkeypatch`, direct instantiation `Middleware(get_response)(request)`.
- `freedom_ls/site_aware_models/tests/test_models.py:45-105, 108-143`: `TestGetCachedSiteWithForceSiteName` (forced site, nonexistent site message, cache, query count), `override_settings(FORCE_SITE_NAME=...)`, `Site` fixtures. `SiteResolutionError` tests at 108-143.
- `freedom_ls/accounts/tests/test_allauth_account_adapter.py` and `freedom_ls/base/tests/invariants/test_error_pages.py:107` (`override_settings(DEBUG=False, ALLOWED_HOSTS=["testserver"], FORCE_SITE_NAME=None)`; notes `mock_site_context` patches `get_current_site`) show how host/site resolution is tested; a real regression test should not use `mock_site_context` since it patches the very lookup under test. Tests need `SITE_CACHE` cleanup (`Site.objects.clear_cache()`) between runs to avoid leakage, since `SITE_CACHE` is process-global. `freedom_ls/conftest.py::_clear_django_cache` clears only the Django cache, not `SITE_CACHE`.

## Docs / skills mentioning FORCE_SITE_NAME

- `docs/product/configuration-and-extension.md:163`: settings table row "`FORCE_SITE_NAME` | Pins the installation to one site instead of resolving by host." Needs a note on the new dev-only middleware (or a pointer).
- `docs/product/multi-tenancy-and-isolation.md:18`: "pin the site explicitly with FORCE_SITE_NAME, which skips host-based resolution. This is also how tests run." (Slightly inaccurate for Django's own lookup; the spec's dev-only note belongs here.)
- `claude_plugins/fls-dev/resources/multi_tenant.md:9`: lists `CurrentSiteMiddleware` among components (no `FORCE_SITE_NAME` mention); the fls-dev multi-tenant skill/resource should list the new middleware. No `claude_plugins/fls-dev/skills/multi-tenant/SKILL.md` match found for FORCE_SITE_NAME/SITE_CACHE (grep over `claude_plugins` found none).
- `settings_base.py:670` comment ("get_cached_site keeps FORCE_SITE_NAME ...") for bulk-action site resolution.
- No upgrade notes / CHANGELOG match for FORCE_SITE_NAME found by grep outside spec_dd and `.claude/agent-memory`. Agent memory files under `.claude/agent-memory/sdd-qa-data-helper/` describe QA gotchas (port irrelevant because of FORCE_SITE_NAME=DemoDev) but are not docs.
- Downstream cleanup: First-Class-LMS removes `apps/project_setup/middleware.py` and its `MIDDLEWARE.insert` block in `settings_dev.py`, replacing with the FLS dotted path (per idea). This is the `/fls-dev:update_concrete_projects` pull-in.

## Conflicts / risks

1. `SITE_CACHE` is private Django API (module global in `django.contrib.sites.models`); version-sensitive. Alternative would be overriding via `SITE_ID` (rejected: pk differs per DB) or replacing `get_current_site` (invasive).
2. Prod safety: put the class in a clearly dev-named location/docstring and optionally make `__init__` raise `MiddlewareNotUsed`/`ImproperlyConfigured` when `settings.DEBUG` is false (spec decision; the reference only relies on convention). `settings_prod.py` must not reference it; consider an invariant test that `settings_prod`/`settings_base` MIDDLEWARE lacks it.
3. Test settings: `TESTING` mode and `FORCE_SITE_NAME=None` autouse fixture mean the middleware is a no-op in the suite unless a test opts in.
4. `Site.DoesNotExist` from `get_cached_site` inside the new middleware would fail every request when the forced name matches no Site (existing behaviour is already that on any page that resolves a site, but static/error pages now also hit it); decide whether to swallow or let it surface.
5. Multi-process/thread safety: `SITE_CACHE` is a plain dict shared across threads; writes of the same key/value are benign.

status: ok
