---
requires_migrations: false
requires_template_review: false
changed_template_paths: []
requires_settings_change: true
changed_settings:
  - MIDDLEWARE  # optional: add ForcedSiteHostMiddleware to development settings only
requires_package_upgrade: false
changed_packages: []
requires_npm_install: false
changed_npm_packages: []
requires_tailwind_rebuild: false
---

# Upgrade notes: forced-site-name-for-host-based-site-lookup

FLS now ships `freedom_ls.site_aware_models.middleware.ForcedSiteHostMiddleware`. With
`FORCE_SITE_NAME` set, it makes Django's own `get_current_site(request)` return the forced Site on
any host, so the admin and allauth's login, signup and password-reset pages work on a dev server
whose port differs from the forced Site's domain. It is for development only. A new system check,
`freedom_ls_site_aware_models.E001`, is an error whenever the middleware is in `MIDDLEWARE` and
`DEBUG` is False. It runs on every `manage.py` command, `migrate` included, not only under
`check --deploy`.

## Breaking changes

None. A project that does not add the middleware behaves as before.

## Manual steps

To use it, add it to your development settings only, directly before `CurrentSiteMiddleware` and
so before allauth's `AccountMiddleware` and anything else that calls `get_current_site`:

```python
MIDDLEWARE.insert(
    MIDDLEWARE.index("freedom_ls.site_aware_models.middleware.CurrentSiteMiddleware"),
    "freedom_ls.site_aware_models.middleware.ForcedSiteHostMiddleware",
)
```

Never add it to base or production settings; `manage.py check` reports E001 if you do.

Any project test that runs the system checks under the test runner (for example with
`call_command("check")`) sees E001, because the test runner forces `DEBUG` to False. Take the
middleware out of `MIDDLEWARE` for that test, as FLS's
`freedom_ls/educator_interface/tests/invariants/test_system_checks.py` does.

FLS's `freedom_ls/conftest.py` now clears Django's Site cache (`Site.objects.clear_cache()`) around
every test. `clear_cache()` rebinds `django.contrib.sites.models.SITE_CACHE`, so test code that
imports the name `SITE_CACHE` keeps writing to a dict Django no longer reads. Reach it through the
module instead (`from django.contrib.sites import models as sites_models`, then
`sites_models.SITE_CACHE`).

First-Class-LMS:

- Delete `apps/project_setup/middleware.py` and its tests, and replace the
  `apps.project_setup.middleware.ForcedSiteHostMiddleware` insert in `config/settings_dev.py` with
  the FLS dotted path above.
- Recheck the fixture in `apps/conftest.py` that imports `SITE_CACHE` and seeds
  `SITE_CACHE["testserver"]` against the note on `clear_cache()` above.
