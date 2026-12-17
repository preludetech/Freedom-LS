---
requires_migrations: false
requires_template_review: false
changed_template_paths: []
requires_settings_change: false
changed_settings: []
requires_package_upgrade: true
changed_packages:
  - django-panel-framework==3c6288f46d7772e2bfeb455811efa57c614d991f  # commit pin; replaced by the release tag when the branch finishes
requires_npm_install: false
changed_npm_packages: []
requires_tailwind_rebuild: false
---

# Upgrade notes: organisation-switcher-initials-match-mark

## Breaking changes

None for a project that uses FLS's own `c-panel-icon` (`freedom_ls/base/templates/cotton/panel-icon.html`): every icon set in `freedom_ls/icons/mappings.py` already maps `unknown`.

The new django-panel-framework version adds `unknown` to the icon names it requires. A project that overrides `c-panel-icon` with its own template, or uses an icon set that does not map `unknown`, must draw `unknown`, or `manage.py check` reports `panel_framework.E010`.

## Manual steps

- Run `uv sync` to install the new django-panel-framework version from `pyproject.toml`.
- Run `uv run manage.py check` and confirm it reports no `panel_framework.E010` for `unknown`.

The educator Organisation switcher now draws `Organisation.initials` (through `freedom_ls.educator_interface.scoping.organisation_initials`, set as `initials_of` on `EDUCATOR_SCOPE`), and the `unknown` icon for a name with no letters. A project that builds its own `ScopeConfig` keeps the old letters unless it sets `initials_of`.
