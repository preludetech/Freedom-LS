# Research: ux_patterns (developer experience of a dev-only forced site)

Users: developers and QA agents running dev servers on random ports.

## 1. How FORCE_SITE_NAME is set and documented today (repo)

- Declared in `freedom_ls/site_aware_models/config.py` as `Setting(default=None)`. Production default is off.
- Consumed in `freedom_ls/site_aware_models/models.py` (`get_cached_site`, around lines 40-80). If set, it does `Site.objects.get(name=force_name)` and ignores the request host.
- Existing error when the name is missing (models.py:59): `FORCE_SITE_NAME='X' does not match any Site. Available sites: [...]`. It raises `Site.DoesNotExist`, chained from the original. QA agent memory shows developers hit this on an empty DB and recognise it; the "Available sites" list is what makes it fixable. Keep this wording and shape.
- Off-request error (models.py:77) tells the caller to "pass the request through, or pin FORCE_SITE_NAME".
- Dev switch in `config/settings_dev.py:201` (FLS's concrete project): `FORCE_SITE_NAME = os.environ.get("FORCE_SITE_NAME", "DemoDev")`. So the switch is a plain setting, with an env var override and a dev-site default. Settings are in the dev settings module only.
- Tests: `freedom_ls/conftest.py:52-65` forces `FORCE_SITE_NAME=None` for every test, so any new middleware must also be inert or irrelevant under test.
- Docs: only `docs/product/configuration-and-extension.md:163` ("Pins the installation to one site instead of resolving by host") and `multi-tenancy-and-isolation.md:18` (says single-site deployments may pin in production, and tests use it). Neither mentions the Django `get_current_site` / allauth gap, and the product doc currently frames pinning as a legitimate production feature. This matters: the idea says the new behaviour is dev-only, so the setting itself is not dev-only, only the host-lookup patch.
- Gotcha recorded in QA memory: with `settings_dev` pinning DemoDev, "every request" is that site, so viewing another site needs a server restart with `FORCE_SITE_NAME=<name>`. The env var override is the established, working UX for this.

## 2. Switch-on patterns

| Pattern | Pro | Con |
|---|---|---|
| Reuse `FORCE_SITE_NAME` (no new setting); middleware added to MIDDLEWARE in dev settings only | Zero new config; matches First-Class-LMS reference; presence in MIDDLEWARE is the opt-in | Production safety depends on a settings file, not code |
| Middleware always listed but no-ops unless a second flag/DEBUG | Single settings list | Hidden coupling; DEBUG-gating is fragile |
| New boolean (e.g. `FORCE_SITE_HOST_LOOKUP`) | Explicit | Another knob; two settings to keep consistent |
| Env var only | Easy for QA agents | FLS already has settings-with-env-default; adds nothing |

Common pattern across frameworks: the dev fallback is switched on by settings composition (a dev settings module or MIDDLEWARE entry) rather than by a runtime flag. Recommended fit for FLS: the middleware ships in `site_aware_models`, projects add it to their dev `MIDDLEWARE` ahead of `CurrentSiteMiddleware`, and it reads the existing `FORCE_SITE_NAME`. No second flag needed.

## 3. Self-reporting patterns

Options, from least to most intrusive:
1. Log line at startup or on first request ("Forcing site X for all hosts"). Project rule: do not add logging unless asked, so only if the spec asks.
2. Django system check (`checks.Warning`/`Error`), run by `runserver`, `check` and `migrate`. Good for the "must never be active in production" requirement: an Error when the middleware is in MIDDLEWARE and `DEBUG=False` (or when `--deploy` checks run) fails `check --deploy`. Checks are a recognised Django mechanism and need no logging.
3. Startup warning in `AppConfig.ready()` or middleware `__init__`. Easy, but noisy in tests and easy to ignore.
4. Visible banner in pages (like django-debug-toolbar panels or a dev ribbon). Heavy; the project builds no unrequested functionality.
5. Fail-loud error when the forced Site does not exist (already present).

Trade-off: the system check is the one pattern that both reports itself to developers (shows on every `runserver`) and enforces the production guard. A middleware `__init__` that raises `ImproperlyConfigured` when `DEBUG` is False is the cheapest equivalent, and is the idiomatic Django way for middleware to refuse bad configuration (middleware may also raise `MiddlewareNotUsed` to silently drop out; silent drop is the worse UX because the failure is invisible).

## 4. Error when the forced site does not exist

- Reuse the existing message format (name, then list of available names). Do not invent a second wording: the middleware should call `get_cached_site`-style lookup or share the error construction so both paths report identically. Avoid repeating code (project convention).
- Fail at request time, not import time, because the DB may be empty or unmigrated during `migrate`/`makemigrations` and the Site table may not exist.
- Raising at request time makes the dev see the error on every page, which the QA memory shows is how agents currently diagnose an empty DB. Good enough; no need for a softer fallback.
- Do not silently fall through to host matching when the name is missing: that reintroduces the confusing `Site.DoesNotExist` for the wrong reason.

## 5. How other multi-site frameworks expose a dev default (web-sourced)

- **Wagtail**: `Site.find_for_request` matches unique hostname, then hostname+port, then falls back to the single `is_default_site` Site; raises if no default. The fallback is data (a flag on a Site row), not a dev setting, so any random-port dev server works without code, but it is also active in production. Notably the docs say a high-numbered port on a known hostname can route to the default site. https://docs.wagtail.org/en/stable/reference/pages/model_reference.html
- **django-multisite**: `SITE_ID = SiteID(default=1)`; "development mode" applies when running tests, or when `DEBUG=True` and the hostname is a top-level name such as `localhost`, and returns an Alias tied to the default SiteID. Unknown hosts get 404 unless `MULTISITE_FALLBACK` names a view. The README names no explicit production safeguard beyond DEBUG; so the guard is DEBUG-gated, which is the weakest of the options. https://github.com/ecometrica/django-multisite
- **django.contrib.sites** (the layer FLS needs to reach): with `SITE_ID` set, `get_current_site` ignores the host; without it, matches host with `Site.objects.get(domain__iexact=host)` and caches in `SITE_CACHE`. A fixed `SITE_ID` is the stock Django "dev default"; FLS deliberately leaves `SITE_ID` unset, so the equivalent is the middleware. https://docs.djangoproject.com/en/stable/ref/contrib/sites/
- **django-tenants** and **Saleor**: from memory, not fetched this run, so treat as unverified. django-tenants resolves tenant by domain table and has a `PUBLIC_SCHEMA_NAME`/public tenant fallback for unknown hosts (`SHOW_PUBLIC_IF_NO_TENANT_FOUND` setting), which is a settings-flag opt-in to a default. Saleor is not host-based multi-site in the same way (single instance, channels chosen by API arguments), so it offers no direct precedent. Search for confirmation before citing either in the spec.

Pattern across them: dev default is either data (Wagtail), a DEBUG-gated heuristic (django-multisite), or a settings flag (django-tenants, stock `SITE_ID`). An explicit settings switch is the more common and safer choice than DEBUG heuristics.

## 6. Keeping it out of production

Observed approaches, strongest first:
1. Not in the production settings module's MIDDLEWARE at all (the settled position in the idea; matches First-Class-LMS reference, added only in `settings_dev.py`).
2. A system check that errors when the middleware is present and `DEBUG=False`, so `check --deploy` and CI catch a mistake.
3. Middleware `__init__` raising `ImproperlyConfigured` when `DEBUG=False`.
4. A test (invariant) asserting the production settings module does not list the middleware. FLS already has `freedom_ls/base/tests/invariants/` with settings-based tests; this fits.
5. DEBUG-only gating as the sole guard (django-multisite): weakest, because DEBUG leaks on in production by mistake.

Recommended combination: (1) plus either (2) or (3), plus (4). Not a banner or log line.

## 7. Open points for the spec

- Seeding Django's private `SITE_CACHE` is a private-API dependency; alternatives are setting `request.site`-style attributes via FLS's own cache (already `_CACHED_SITE_ATTR`), or patching `get_current_site` for allauth. Not a UX question but it determines what the dev sees on a Django upgrade (a break would likely be a silent return to `Site.DoesNotExist` on random ports; a test that logs in on a non-Site host would catch it).
- `docs/product/multi-tenancy-and-isolation.md` presents pinning as a production feature; the spec should say whether production single-site pinning still works with the new middleware absent (it does: only the host-lookup patch is dev-only) and document that in `configuration-and-extension.md`.
- Under tests `FORCE_SITE_NAME=None`, so the middleware must no-op or be absent; decide whether it should no-op on a falsy setting (recommended: yes, so env var `FORCE_SITE_NAME=` unset disables it).

Sources:
- https://docs.wagtail.org/en/stable/reference/pages/model_reference.html
- https://github.com/ecometrica/django-multisite
- https://docs.djangoproject.com/en/stable/ref/contrib/sites/ (from knowledge, not fetched)

status: ok
