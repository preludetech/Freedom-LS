# Research: known complaints

Scope: Django sites framework host matching, `SITE_CACHE`, allauth's reliance on the Site, and dev-only overrides. Search was shallow (two web searches). Items marked (inference) or (recall) were not confirmed from a fetched page. Verify them before the spec relies on them.

## 1. Host matching and ports

- Without `SITE_ID`, `get_current_site(request)` compares the domain to `request.get_host()`, which includes the port. Docs: https://docs.djangoproject.com/en/stable/ref/contrib/sites/
- The default Site is `example.com`. A dev server on any other host or port raises `Site.DoesNotExist` ("Site matching query does not exist") until a matching row exists. This is the most common StackOverflow and forum report.
- (recall) Django's `_get_site_by_request` first tries the full host, then retries with the port stripped. So `Site.domain = "localhost"` matches `localhost:8000`. The failure in the idea therefore happens when the Site's domain is a real production-style hostname, not `localhost`. Check the Django source before the spec states this.
- Common workarounds in the wild:
  - Create a Site with `domain="localhost:8000"` in a data migration. This bakes a dev port into data.
  - Set `SITE_ID = 2`. This is wrong for multi-site and masks host-based lookup.
  - Reported by people on ports 8000 and 9000. See https://jackevansevo.github.io/bootstrapping-django-allauth-with-migrations.html
- A random-port QA run (the FLS case) cannot use a per-port Site row. That is why the forced-site approach exists.

## 2. SITE_CACHE staleness

- Ticket #15894, "SITE_CACHE does not invalidate in multiprocess environments". `SITE_CACHE` is a per-process module global, so an edit in one worker does not reach the others. It is open, and the proposal was to move it to Django's cache framework. https://code.djangoproject.com/ticket/15894
- Ticket #30072: several app server instances show stale domain data after an update. Closed as a duplicate. https://code.djangoproject.com/ticket/30072
- The cache is cleared by `Site.objects.clear_cache()` and on Site save/delete signals, but only in the process that handled the change.
- Implication for seeding it ourselves: any entry we write persists for the life of the process. It is keyed by host and is never invalidated by edits made elsewhere. That is acceptable for a dev-only, single-forced-site setup. It is dangerous if it ever runs in a long-lived multi-process production setup.

## 3. Tests polluted by cached sites

- #31121: `test_clear_site_cache` assumes an empty `SITE_CACHE`. Order-dependent failures occur, and the reporter says tests should not each have to clean up. https://code.djangoproject.com/ticket/31121
- #30809: the same test hangs or fails in a full run but passes alone. Closed as invalid. https://code.djangoproject.com/ticket/30809
- #15753: the old workaround clears the cache in `setUp`. https://code.djangoproject.com/ticket/15753
- Implication: a middleware that seeds `SITE_CACHE` would leak the forced Site into later tests unless it cleans up after itself or an autouse fixture calls `Site.objects.clear_cache()`. The spec should say which one.

## 4. allauth's dependence on the Site

- allauth uses `get_current_site(request)` for email links, `SocialApp` lookup and the signup and login context. A missing Site or a wrong `SITE_ID` breaks login pages entirely, not only emails.
- Social login failures ("SocialApp matching query does not exist") are commonly traced to the `SocialApp` not being attached to the Site that matches `SITE_ID`. Example: a user on localhost:9000 fixed it with `SITE_ID = 2`. https://kiwix.lema.org/stackoverflow.com_en_all_2023-11/questions/15409366/django-socialapp-matching-query-does-not-exist
- Related: the django-mailman3 merge request "Allow account connections page to establish SITE_ID from request" shows the same friction downstream. https://gitlab.com/mailman/django-mailman3/-/merge_requests/241
- Implication: seeding the cache for the request host fixes Django's `get_current_site` and anything that calls it, including allauth and admin. A forced Site must also be the one the `SocialApp` is attached to, or social login still fails.

## 5. Middleware ordering surprises

- (inference, not found in the searches) The seeding middleware must run before anything that calls `get_current_site`. That includes `CurrentSiteMiddleware` (FLS's, and Django's own `django.contrib.sites.middleware.CurrentSiteMiddleware`), allauth's account middleware and the admin. The reference implementation inserts it ahead of FLS's `CurrentSiteMiddleware` for this reason.
- Django's `CurrentSiteMiddleware` sets `request.site` once per request. A forced site set after it is ignored silently.

## 6. Dev-only overrides that leak or mask bugs

- No web source was found on this specifically. The points below are general reasoning, flagged as inference.
- Leak into production: a dev-only middleware listed in the base settings, or gated only by an env var, can be enabled by accident. Mitigations:
  - Put it only in the dev settings module.
  - Add a check, or fail at startup, if `DEBUG` is false and the middleware or `FORCE_SITE_NAME` is set.
  - Add a test asserting production settings do not list it.
- Masking multi-tenant leakage: if every host resolves to one Site, host-based bugs become invisible. Examples are queries that skip site filtering, wrong-host links, and cross-site data leaks. QA under a forced site cannot catch them. The spec should state that the forced site is a convenience, not a substitute for multi-host tests.
- Touching private state: `SITE_CACHE` is an undocumented module global in `django.contrib.sites.models`. Django could rename or restructure it, as the multiprocess ticket proposes. Options are to pin it with a test that fails loudly if the attribute or its shape changes, or to override `get_current_site` through a documented route.
- Silent failure: a forced name that matches no Site should raise at startup or on the first request, not fall back to the host lookup. Falling back would hide the misconfiguration.

## Sources

- https://docs.djangoproject.com/en/stable/ref/contrib/sites/
- https://code.djangoproject.com/ticket/15894
- https://code.djangoproject.com/ticket/30072
- https://code.djangoproject.com/ticket/31121
- https://code.djangoproject.com/ticket/30809
- https://code.djangoproject.com/ticket/15753
- https://jackevansevo.github.io/bootstrapping-django-allauth-with-migrations.html
- https://kiwix.lema.org/stackoverflow.com_en_all_2023-11/questions/15409366/django-socialapp-matching-query-does-not-exist
- https://gitlab.com/mailman/django-mailman3/-/merge_requests/241

status: ok
