# Idea: settings-defaults tests should not import a downstream project's `config.settings_prod`

## What

Seven tests in `freedom_ls/deployment/tests/test_settings_defaults.py` load FLS's production
settings template with `importlib.import_module("config.settings_prod")`. In a concrete project
that bare name means the project's own `config` package. Django binds `sys.modules["config"]` to
the project's package when it boots `config.settings_dev`, so these tests check the project's
production settings rather than FLS's template.

Fix one of two ways:

- Test FLS's template where it lives, without relying on the top-level `config` name. One option
  is to load the file by path with `importlib.util.spec_from_file_location`.
- If the tests are only meant for FLS's own repo, mark them `fls_internal` so the portable
  contract set leaves them out.

## Why

The tests pass in a concrete project only while its `settings_prod.py` matches FLS's template in
the lines they check. First-Class-LMS deliberately sets
`TRUSTED_PROXY_IP_HEADER = "X-Real-IP"`, because its edge sends that header. Two of the tests now
fail there, and a third passes only by coincidence. The project deselects all three in its
`pyproject.toml` `addopts`. The other four tests that import `config.settings_prod` have the same
fault and pass only because the project's file still matches FLS's in those lines.

Every concrete project runs FLS's portable contract test set as its integration gate. A test that
checks the project's own deliberate choices instead of FLS's template leaves that gate either
wrongly failing or passing without checking anything.

## Reference

First-Class-LMS (`/home/sheena/workspace/first_class/First-Class-LMS.git/main`), `pyproject.toml`
`addopts`: three `--deselect` lines for
`freedom_ls/deployment/tests/test_settings_defaults.py::test_prod_settings_sets_trusted_proxy_ip_header`,
`::test_prod_settings_blank_trusted_client_ip_header_env_falls_back_to_default` and
`::test_prod_settings_trusted_proxy_ip_header_is_overridable_by_env`, with the comment above them
that explains the fault. Once FLS ships the fix, the project drops those deselects.
