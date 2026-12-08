---
requires_migrations: false
requires_template_review: true
changed_template_paths:
  - freedom_ls/educator_interface/templates/educator_interface/_shell.html
  - freedom_ls/educator_interface/templates/educator_interface/partials/organisation_switcher.html  # deleted
  - freedom_ls/base/templates/cotton/panel-dropdown-menu.html
requires_settings_change: false
changed_settings: []
requires_package_upgrade: true
changed_packages:
  - django-panel-framework @ git+https://github.com/preludetech/django-panel-framework.git@cea0fe62ede7c5e68ff6eab7a9bda28f52ce6371
requires_npm_install: false
changed_npm_packages: []
requires_tailwind_rebuild: true
---

# Upgrade notes: panels-framework-add-organisation-switcher

The educator interface's organisation switcher now comes from the panel framework's generic scope switcher. FLS declares it as `EDUCATOR_SCOPE` in `freedom_ls/educator_interface/scoping.py`. A superuser also gets a "Create organisation" item in the switcher, which opens a dialog served at the new URL `educator_interface:scope_create` (`/educator/create/`).

## Breaking changes

These names are gone. Code in a downstream project that uses them must move to the replacements:

- `educator_interface/partials/organisation_switcher.html` is deleted. `educator_interface/_shell.html` now includes the framework's `panel_framework/partials/scope_switcher.html`. To restyle the switcher, override that framework template instead.
- `freedom_ls.educator_interface.exceptions` is deleted, and `OrganisationScopeDenied` with it. Catch `panel_framework.scoping.ScopeDenied` instead. It is still an `Http404`.
- `freedom_ls.educator_interface.views.scope_request` and `_attach_organisation` are deleted. A view outside the panel interface that needs the organisation from its URL calls `freedom_ls.educator_interface.scoping.resolve_organisation(request, organisation_slug)` instead. It returns the same `OrganisationScopedRequest`.
- `LAST_ORGANISATION_SESSION_KEY` is removed from `freedom_ls.educator_interface.panels.common.request`. The session key itself is unchanged (`educator_interface_last_organisation_slug`), so signed-in educators keep their remembered organisation.
- On `OrganisationScopedRequest`, `accessible_organisations` is renamed `panel_accessible_scopes`. It is now a `Sequence`, not a `list`, fetched the first time it is read. Code that only iterates it, indexes it or takes its length keeps working. Code that calls a `list` method on it must call `list()` on it first.
- The switch request header `X-Organisation-Switch` is now `X-Scope-Switch`. A template or script that sends the old header gets a plain navigation instead of a switch.

## Manual steps

1. Run `uv sync` to install the new `django-panel-framework` pin.
2. If the project overrides `educator_interface/_shell.html`, re-apply its customisations to the new version, which includes the switcher only when `request.panel_scope_config` is set. Remove any override of `educator_interface/partials/organisation_switcher.html`.
3. `c-panel-dropdown-menu` now takes a `trigger_class` that wins over `trigger_variant`. An override of `freedom_ls/base/templates/cotton/panel-dropdown-menu.html` should pass it through.
4. Rebuild Tailwind with `npm run tailwind_build`, so the classes in the framework's scope switcher and create dialog are in the CSS bundle.
