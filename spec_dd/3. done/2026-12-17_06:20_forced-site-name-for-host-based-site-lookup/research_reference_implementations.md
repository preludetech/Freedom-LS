# Research: reference implementations for a forced Site in host-based lookup

## Summary

- First-Class-LMS (FCL) solves it with a dev-only middleware that writes the forced Site into Django's module-level `SITE_CACHE` under the request host, once per request, before anything calls `get_current_site`.
- Django 6.x has no public hook. The only supported alternative is `SITE_ID`, which needs a pk. FLS's `FORCE_SITE_NAME` names the Site, and pks differ per database.
- No surveyed project offers "force one Site by name on any host" for dev. They resolve by host or alias, with a default or fallback site (Wagtail, multisite, django-hosts). The FCL approach is the only direct precedent found.

## 1. First-Class-LMS `ForcedSiteHostMiddleware`

Files (read-only):
- `/home/sheena/workspace/first_class/First-Class-LMS.git/main/apps/project_setup/middleware.py`
- `/home/sheena/workspace/first_class/First-Class-LMS.git/main/config/settings_dev.py` (lines ~19-22 and ~121-131)
- `/home/sheena/workspace/first_class/First-Class-LMS.git/main/apps/project_setup/tests/test_forced_site_middleware.py`

### What it does
- `__call__`: if `site_aware_config.FORCE_SITE_NAME` is set, take `request.get_host()`. Then do `sites_models.SITE_CACHE[host] = get_cached_site(request)`. Then call `get_response`.
- `get_cached_site` (FLS) resolves `Site.objects.get(name=FORCE_SITE_NAME)`. It memoises on the request attribute `_cached_site`, so the DB query happens at most once per request. The Site is re-queried on every request, because the request cache does not persist between requests.
- `request.get_host()` raises `DisallowedHost` for hosts outside `ALLOWED_HOSTS`. The middleware catches it and skips the seed. Django's own handling then returns a 400.
- It must run before `CurrentSiteMiddleware`. The settings use `MIDDLEWARE.insert(MIDDLEWARE.index(CurrentSiteMiddleware), ...)`, inside the dev settings only. In `settings_dev.py`, `FORCE_SITE_NAME = "First Class"`.
- Why it works: `SiteManager.get_current` first checks `SITE_ID`. With no `SITE_ID` it calls `_get_site_by_request`. That checks `host not in SITE_CACHE` and queries only on a miss. A pre-seeded host key therefore short-circuits the `domain__iexact` query. It also skips the port-stripped fallback, which is where `Site.DoesNotExist` comes from.
- The docstring gives two reasons for rewriting the entry on every request. Django's `pre_save`/`pre_delete` handlers `clear_site_cache` only evict the Site's pk and its stored domain, not the extra host key, so a rename would otherwise be served stale. And `SiteManager.clear_cache()` does `global SITE_CACHE; SITE_CACHE = {}`, which rebinds the module attribute. The code reads `sites_models.SITE_CACHE` off the module each call and does not import the name, so it always writes to the live dict.

### Tests (5)
- Parametrised GET of `account_login`, `account_signup`, `account_reset_password` and `admin:login` on host `127.0.0.1:8791` while the Site domain is `127.0.0.1:8000`: expects 200.
- The forced Site wins over another Site whose domain matches the request host exactly.
- With `FORCE_SITE_NAME=None`, host lookup is untouched (the matching "Elsewhere" Site is returned).
- A renamed forced Site is not served stale.
- A source-text check that `ForcedSiteHostMiddleware` does not appear in `settings_prod.py` or `settings_base.py`.

### Edge cases handled
Disallowed host; rename staleness; `clear_cache()` rebinding; the setting being unset; an exact-domain Site existing for the same host (the forced Site wins).

### Weaknesses and risks
1. It writes to a private, undocumented module global, `django.contrib.sites.models.SITE_CACHE`. The code has been stable for years, but it is not public API, and a Django change to the cache shape or `_get_site_by_request` would break it silently. (The 6.x source is below.)
2. The cache is a process-global dict, and its entries have no TTL. A host key seeded in one request stays for later requests. If `FORCE_SITE_NAME` is unset or changed at runtime (tests using `override_settings`), the stale `host -> forced Site` entry survives. The "without forced site" test passes only because no earlier test seeded that host. Test isolation therefore depends on `Site.objects.clear_cache()` or on a unique host per test.
3. The Site object stored in the cache is shared across threads and requests. It is mutable but is effectively treated as read-only.
4. Cache growth: one entry per distinct host. Dev only, so it is bounded in practice. A spoofed `Host` is limited by `ALLOWED_HOSTS`.
5. One extra DB query per request (`Site.objects.get(name=...)`) even when `CurrentSiteMiddleware` or the context processors need the same Site. That is cheap in dev.
6. "Dev only" is enforced only by where the line sits in the settings file, plus a source-text test. A project that lists it in base settings by mistake would silently pin production hosts to one Site.
7. It does not cover `Site.objects.get_current()` with no request (for example allauth's `build_absolute_uri` when `request is None`, at `allauth/utils.py:173`). That path uses `SITE_ID` or raises `ImproperlyConfigured`. The host-key seed cannot help there.
8. The coupling in the other direction: FCL's `get_cached_site` falls through to `get_current_site(request)` when `FORCE_SITE_NAME` is unset. The middleware only seeds when it is set, so no loop is possible.

## 2. Django 6.x source (in the repo `.venv`)

`.venv/lib/python3.13/site-packages/django/contrib/sites/models.py`:
- `SITE_CACHE = {}` at module level (line 9).
- `_get_site_by_id`: keyed by pk.
- `_get_site_by_request`: `host = request.get_host()`. Cache key is the host with its port. On `Site.DoesNotExist` it strips the port and tries the bare domain, keyed the same way. A second miss re-raises.
- `get_current(request=None)`: if `settings.SITE_ID` is truthy, use `_get_site_by_id`. Otherwise, if there is a request, use `_get_site_by_request`. Otherwise raise `ImproperlyConfigured`.
- `clear_cache()` rebinds the global (`SITE_CACHE = {}`).
- `shortcuts.get_current_site(request)`: if `django.contrib.sites` is installed, return `Site.objects.get_current(request)`. Otherwise return `RequestSite(request)`.
- Public hooks: only `SITE_ID`, and subclassing or replacing the manager (which would have to be installed as `Site.objects`, impractical). `SITE_ID` can be set per request or thread, since `get_current` reads it with `getattr(settings, "SITE_ID", "")` each call. `django-multisite` uses this by replacing `SITE_ID` with a `SiteID` object.

FLS (`freedom_ls/site_aware_models/models.py`): `get_cached_site` already resolves `FORCE_SITE_NAME` by name, caches on `request._cached_site`, and wraps `DisallowedHost` into `UnknownSite`. `config.FORCE_SITE_NAME` is in `site_aware_models/config.py`. The conftest forces it to `None` during tests.

## 3. allauth

- allauth does not call `get_current_site` in its own modules (grep of `allauth/*.py` found only `allauth/utils.py:171-176` and `allauth/app_settings.py:17`). It reaches the Site through `Site.objects.get_current()` (no request, so it relies on `SITE_ID`) and through `allauth.utils.build_absolute_uri`. Per the earlier idea text, the host-based failure comes through Django's `get_current_site` in allauth and the admin.
- With no request, allauth needs `SITE_ID` (`Site.objects.get_current()` with no argument). The `SITE_ID` route would help that case; the host-key seed does not.
- allauth has no setting to force the Site. FLS's own adapter notes (`freedom_ls/accounts/allauth_account_adapter.py:101`) say Django's lookup ignores `FORCE_SITE_NAME`.
- Reference: https://docs.allauth.org/en/latest/installation/quickstart.html (SITE_ID guidance; not re-fetched here).

## 4. Other projects

- django-multisite (https://github.com/ecometrica/django-multisite): replaces `SITE_ID` with a `SiteID(default=1)` object, and `DynamicSiteMiddleware` sets the active Site per request from an `Alias` table (host match). `ALLOWED_HOSTS` is built from the aliases. In development mode (tests, or `DEBUG` with a top-level host such as `localhost`) it returns the default alias's Site. A no-match host gets a 404 or `MULTISITE_FALLBACK`. So it has a "dev returns the default Site" behaviour, but it is not tied to a named forced Site. It avoids the private cache by owning `SITE_ID`.
- Wagtail `Site.find_for_request` (https://docs.wagtail.org/en/stable/reference/pages/model_reference.html): matches hostname, then hostname and port, then falls back to `is_default_site`. It caches on `request._wagtail_site`. Its own Site model, so there is no Django `SITE_CACHE` to touch. The default-site fallback is the same idea as "serve one Site on any host", but it is a DB flag, not a setting. The docs warn that a high port on a known hostname can still land on the default site.
- django-hosts (https://django-hosts.readthedocs.io/en/latest/): host-to-urlconf routing. It has `DEFAULT_HOST`, `HOST_PORT` and a `HostSiteManager` / `cached_host_site()` callback with a 3600 s cache. No dev-specific forced-site feature, and no contrib.sites integration documented.
- django-tenants, Saleor and django CMS: not researched in this pass (time-boxed). Background knowledge only, unverified: django-tenants resolves the tenant from the domain table, with a `PUBLIC_SCHEMA` default. Saleor resolves the Site via `Site.objects.get_current()` with `SITE_ID`. django CMS uses `SITE_ID` and `Site.objects.get_current()`. None are known to have a forced-by-name development option.

## 5. Options the spec can weigh

1. FCL approach: seed `SITE_CACHE[host]` per request. This is minimal and proven, with 5 tests. It uses the private global and must be read from the module each time.
2. Make `SITE_ID` resolve to the forced Site's pk. `SITE_ID` is read on every `get_current` call and is the public hook, and it also fixes the no-request path (allauth `build_absolute_uri`). But it needs a pk, which means resolving the pk at startup (DB access at settings or `ready()` time is fragile) or using a lazy `SiteID`-like object, and ordering is a risk with migrations and tests. This is the django-multisite pattern.
3. Patch or wrap `Site.objects.get_current` in dev. This is invasive and equally private.
4. Rely on `SITE_CACHE` seeding but clear the stale host key when `FORCE_SITE_NAME` is off. This mitigates risk 2 above for tests.

Safeguards to carry over from FCL: catch `DisallowedHost`; read `sites_models.SITE_CACHE` by attribute; re-seed on every request; keep the middleware out of base and prod settings, with a test proving it. Suggested additions: remove or ignore the seeded key when `FORCE_SITE_NAME` is unset, and a check or warning if it is active while `DEBUG=False`.

status: ok
