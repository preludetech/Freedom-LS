# Research: best practices for a dev-only forced site reaching host-based site lookup

Sources are the Django source in this worktree's `.venv` (Django 6.x, Python 3.13) and FLS code. I did no web fetches. The conclusions below come from reading source, so no URLs are cited. The Django docs for the sites framework (https://docs.djangoproject.com/en/stable/ref/contrib/sites/) cover `SITE_ID`, `get_current_site`, `Site.objects.get_current` and `clear_cache`. They say nothing that makes `SITE_CACHE` public.

## What Django actually does (verified in source)

`django/contrib/sites/models.py`:
- `SITE_CACHE = {}` is a module-level dict. It has no underscore, but the docs don't document it. The only documented cache control is `Site.objects.clear_cache()`.
- `SiteManager.get_current(request)`: if `settings.SITE_ID` is truthy, it returns `_get_site_by_id(SITE_ID)` and ignores the request. Otherwise it calls `_get_site_by_request`.
- `_get_site_by_request` reads `host = request.get_host()`. It checks `SITE_CACHE[host]`, then falls back to `SITE_CACHE[domain]` with the port stripped. On a miss it queries `domain__iexact`. Both lookups can raise `Site.DoesNotExist`.
- `clear_cache()` rebinds the module global (`SITE_CACHE = {}`). It does not clear the dict in place. Any code that did `from ...models import SITE_CACHE` before a clear then holds a stale, orphaned dict. A middleware that seeds the cache must therefore reach it as `models.SITE_CACHE` at call time. It must not import the name.
- `clear_site_cache` is connected to `pre_save` and `pre_delete` for `Site`. It deletes `SITE_CACHE[pk]` and `SITE_CACHE[<domain read from the DB>]`. It does not know about arbitrary host keys such as `localhost:8123`. A seeded entry for a random dev host therefore survives edits to the Site. Edits to the forced Site (rename, domain change) would be served stale until restart. In dev that is mostly harmless but worth a note, because the seed would sit forever.
- `shortcuts.get_current_site(request)` calls `Site.objects.get_current(request)` when `django.contrib.sites` is installed.

allauth (the version installed here): the only Sites reference in the package is `allauth/utils.py:173`. That is `Site.objects.get_current()` with no request, used only when building a URL with `request=None`. So allauth has no request-based Sites lookup of its own in this version. Request-based pages that fail with `Site.DoesNotExist` most likely come through `get_current_site(request)` (Django admin, FLS's own `get_cached_site` fallback, and allauth's `get_current_site` usage via adapter or templates). The spec should confirm the exact failing call sites by reproducing the failure. The no-request call at `utils.py:173` is a separate path that `SITE_ID` would fix and a `SITE_CACHE` seed under a host would not.

FLS: `site_aware_models/models.py::get_cached_site` already honours `config.FORCE_SITE_NAME` by `Site.objects.get(name=...)`, with a per-request cache. It falls back to `get_current_site(request)` only when no name is forced. `FORCE_SITE_NAME` is also used legitimately in production as a pin for single-tenant installs (see the `test_allauth_account_adapter.py` tests: "A single-tenant install pinned with FORCE_SITE_NAME"). The new behaviour must therefore be a separate opt-in. It must not be derived from `FORCE_SITE_NAME` being set. Dev settings set it by default (`config/settings_dev.py:201`, `"DemoDev"`).

## Is seeding SITE_CACHE supported or stable?

- It is not documented API, and it is not formally private either. The name has no underscore and has existed unchanged since the sites framework was added. The structure (a dict keyed by pk, host and domain) has been stable across many Django versions. In Django 6.x it is unchanged, with `_get_site_by_request` added when port-fallback logic was introduced. It is "de facto stable, officially undocumented".
- The risks are:
  1. Django could rename it or change its keying. The release notes won't promise otherwise.
  2. `clear_cache()` rebinding the global (above).
  3. A seed is a process-global side effect. The dict is shared across threads, and a seed under one host key affects any later request with the same host, which is what we want in dev.
  4. A stale seed after Site edits (above).
- Mitigations: a regression test that exercises the real `get_current_site` with a forced host against the installed Django, so an upstream change breaks CI. Access `SITE_CACHE` via module attribute at call time. Seed per request (cheap dict write) so that `clear_cache()` or a Site edit self-heals on the next request.

## Alternatives, compared

1. `SITE_ID` in dev settings. This is the documented, supported mechanism: `get_current` ignores the request entirely. It cannot do it as a drop-in, because it needs a pk, not a name. Dev settings are evaluated before the DB is ready, and the forced site is named. It also changes semantics for multi-tenant dev: `FORCE_SITE_NAME` is meant to be switchable via environment, and a pk differs between databases. A settings-time DB lookup is an anti-pattern (import-time queries break `migrate` on an empty DB). A middleware could set `settings.SITE_ID` at runtime, but mutating settings per process is global and not thread-safe in principle. Verdict: sound if the project accepts a pk-based env var. Not a fit for a name-based setting.
2. Patching or wrapping `request.get_host()`. A middleware could set the request's host to the forced Site's `domain`. This is a hack with wide side effects: `build_absolute_uri`, CSRF origin checks, cookies, redirects and password-reset links would all render the Site's real domain on a different port, and break the dev server's own links. Not recommended.
3. Rewriting the `Host` header (`request.META["HTTP_HOST"]`). Same side effects as 2, and ALLOWED_HOSTS and CSRF trusted-origin validation then run against the rewritten value. Not recommended.
4. Overriding ALLOWED_HOSTS. It does not address the problem, since the failure is the `Site.domain` match, not host validation. It is only relevant for the `DisallowedHost` edge, which `get_cached_site` already handles with `UnknownSite`.
5. Custom middleware that sets `request.site` only. FLS does not read `request.site` from Django, since `get_current_site(request)` ignores it. This would fix only code that reads FLS's attribute, not the failing Django and admin call sites. Insufficient on its own.
6. allauth adapter hooks. allauth's adapter has no documented hook for "which Site". In this installed version it only calls `Site.objects.get_current()` without a request, and FLS's `allauth_account_adapter.py` already overrides the site for mail. An adapter cannot influence the admin or other `get_current_site` callers. Insufficient as the only fix.
7. Seeding `SITE_CACHE` under the request host, as First-Class-LMS does. It is the only option that fixes every caller of `get_current_site` / `Site.objects.get_current(request)` without touching the host, settings, DB or third-party code. It has the private-cache caveats above.
8. Wrapping/replacing the lookup (for example, monkeypatching `SiteManager._get_site_by_request`). More invasive than seeding and depends on a truly private method. Worse than 7.

Recommendation: option 7, with seeding done defensively, in a middleware placed before `CurrentSiteMiddleware`. Back it with a canary test on the real Django lookup.

## How to guarantee dev-only

- Do not enable it via `FORCE_SITE_NAME` alone. That setting is also a production pin (see above). Use a separate explicit mechanism: the middleware is added only in `config/settings_dev.py` (as First-Class-LMS does), and is not in `settings_base.py` `MIDDLEWARE`.
- Defence in depth: the middleware's `__init__` raises `MiddlewareNotUsed` (or `ImproperlyConfigured`) when `settings.DEBUG` is false. An alternative is a Django system check (`django.core.checks.register`, `Tags.security` or a custom tag) that returns an `Error` if the middleware path is in `MIDDLEWARE` and `DEBUG` is false. `manage.py check --deploy` and `runserver` would surface it. A check is louder than `MiddlewareNotUsed` (which fails open by silently disabling the middleware). Using both is reasonable: the check for a loud failure, the `__init__` guard so the code is inert even if the check is skipped.
- Add a test that loads `settings_prod` (and any other non-dev settings module) and asserts the middleware path is absent from `MIDDLEWARE`.
- The DEBUG guard is a weaker proof than the settings-module scoping, because some installations run `DEBUG=True` on shared hosts. Settings placement is the primary guard, with the DEBUG check as the second.
- Security angle: the middleware makes any Host resolve to one tenant, which defeats host-based tenant isolation. That is the point in dev, and is a data-exposure bug if it ever ran in production, which is why the active guard matters.

## Thread safety and cache invalidation

- The dict is process-global, and `dict.__setitem__` is atomic under the GIL. Concurrent seeding of the same key to the same value is harmless. Django's own lookup does the same unsynchronised check-then-set.
- Cache the forced Site per process, not per request: one `Site.objects.get(name=...)` per cache miss, then a dict write. Do the get once and keep it only in `SITE_CACHE`, so that Django's own invalidation semantic applies where it can.
- Invalidation: `pre_save`/`pre_delete` clear only the pk and the stored domain keys. Host-keyed seeds are not cleared. Options: seed every request (cheap, self-healing); or re-seed when `SITE_CACHE.get(host)` is not the forced Site's current pk; or also connect a Site `post_save` / `pre_delete` receiver that drops seeded host keys. Per-request seeding is simplest and needs no tracking.
- `Site.objects.clear_cache()` rebinds the global, so re-resolve the dict from the module on every request (see above).
- FLS's `get_cached_site` does its own `Site.objects.get(name=...)` per request, which is a query per request and unrelated to `SITE_CACHE`. The middleware should resolve the forced Site through the same code path, so there is one definition of "the forced site". It must reuse the `Site.DoesNotExist` message that names the available sites.
- Key choice: seed `request.get_host()` (which may carry a port, e.g. `localhost:8123`), because `_get_site_by_request` checks the full host first. This matches the First-Class-LMS implementation. Calling `get_host()` can raise `DisallowedHost`. The middleware must let it propagate, or catch it, so the existing `UnknownSite` handling stays in charge.
- Tests (pytest, `override_settings`): a request with an unknown host plus the middleware resolves via `get_current_site`. The same request without the middleware raises `Site.DoesNotExist`. A forced name that matches no Site gives the existing helpful error. The `clear_cache()` and Site-edit cases are covered. The middleware is inert when `DEBUG` is false.

## Open questions for the spec

1. Which exact call sites fail today (admin, login, signup, FLS fallback)? The no-request `utils.py:173` path is not fixed by seeding.
2. A separate setting name for the opt-in, or placement in `settings_dev.py` only? Which is the project's convention?
3. Should the check be a Django system check, the `MiddlewareNotUsed` guard, or both?
4. Seed per request or once at startup?

status: ok
