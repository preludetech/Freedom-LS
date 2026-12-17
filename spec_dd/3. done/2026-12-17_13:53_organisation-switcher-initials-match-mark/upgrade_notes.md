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
requires_tailwind_rebuild: true
---

# Upgrade notes: organisation-switcher-initials-match-mark

## Breaking changes

None for a project that uses FLS's own `c-panel-icon` (`freedom_ls/base/templates/cotton/panel-icon.html`): every icon set in `freedom_ls/icons/mappings.py` already maps `unknown`.

The new django-panel-framework version adds `unknown` to the icon names it requires. A project that overrides `c-panel-icon` with its own template, or uses an icon set that does not map `unknown`, must draw `unknown`, or `manage.py check` reports `panel_framework.E010`.

## Manual steps

- Run `uv sync` to install the new django-panel-framework version from `pyproject.toml`.
- Run `npm run tailwind_build` to rebuild the stylesheet. The new version includes django-panel-framework v0.20.1, whose `panel-callout` adds a rule for a one-item list.
- Run `uv run manage.py check` and confirm it reports no `panel_framework.E010` for `unknown`.

The educator Organisation switcher now draws `Organisation.initials` (through `freedom_ls.educator_interface.scoping.organisation_initials`, set as `initials_of` on `EDUCATOR_SCOPE`), and the `unknown` icon for a name with no letters. A project that builds its own `ScopeConfig` keeps the old letters unless it sets `initials_of`.

`Organisation.initials` now skips punctuation and digits: "(Acme) Ltd" gives "AL" where it gave "(", and "1st Choice" gives "SC" where it gave "1". The organisation mark and the switcher both change.

The new django-panel-framework version also includes v0.20.1: a `panel-callout` whose slot holds a one-item list, such as a form's single `non_field_errors` message, no longer shows a bullet before it. A list of two or more items keeps its bullets.
