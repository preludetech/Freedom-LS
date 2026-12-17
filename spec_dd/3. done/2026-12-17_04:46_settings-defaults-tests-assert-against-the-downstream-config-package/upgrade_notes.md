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

# Upgrade notes: settings-defaults-tests-assert-against-the-downstream-config-package

Only tests changed. No FLS runtime code, setting, template, migration or package changed.

## Breaking changes

None

## Manual steps

Seventeen FLS tests that import the top-level `config` package, name it in a dotted string or read
files under `config/` are now marked `fls_internal`. In a concrete project `config` is the
project's own package, so those tests were checking the project's settings and URLconf instead of
FLS's. A project whose pytest `-m` expression includes `not fls_internal` stops running them
without any change.

Remove from your `pyproject.toml` `addopts` any `--deselect` that names one of these tests. pytest
ignores a `--deselect` that matches nothing, so the lines are harmless but dead. First-Class-LMS
has three, each prefixed with the project's path to the FLS submodule:

- `freedom_ls/deployment/tests/test_settings_defaults.py::test_prod_settings_sets_trusted_proxy_ip_header`
- `freedom_ls/deployment/tests/test_settings_defaults.py::test_prod_settings_blank_trusted_client_ip_header_env_falls_back_to_default`
- `freedom_ls/deployment/tests/test_settings_defaults.py::test_prod_settings_trusted_proxy_ip_header_is_overridable_by_env`

The marked tests are in these files:

- `freedom_ls/deployment/tests/test_settings_defaults.py` (seven tests)
- `freedom_ls/mail/tests/test_settings_defaults.py` (one)
- `freedom_ls/accounts/tests/test_views.py` (one)
- `freedom_ls/base/tests/test_context_processors.py` (two)
- `freedom_ls/base/tests/components/test_panel_reference_base.py` (five)
- `freedom_ls/blog/tests/test_views.py` (one)

FLS's tests never checked your project's `config/settings_prod.py` on purpose: they passed only
while your file matched FLS's template in the lines they read. They no longer run against it at
all. If you want your production settings tested, write those tests in your own project.
