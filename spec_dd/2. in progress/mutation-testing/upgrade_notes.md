---
requires_migrations: false
requires_template_review: false
changed_template_paths: []
requires_settings_change: false
changed_settings: []
requires_package_upgrade: false
changed_packages: []
requires_npm_install: false
changed_npm_packages: []
requires_tailwind_rebuild: false
---

# Upgrade notes: mutation-testing

## Breaking changes

None.

## Manual steps

None. No action needed. The change adds `mutmut==3.10.0` to FLS's own `dev` dependency group and a
`[tool.mutmut]` section to FLS's `pyproject.toml`, for running mutation tests against FLS itself.
Neither reaches a project that installs FLS as a dependency. The rest of the change is new tests.
