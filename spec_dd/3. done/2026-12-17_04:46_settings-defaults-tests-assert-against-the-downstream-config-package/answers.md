# Answers: settings-defaults-tests-assert-against-the-downstream-config-package

Asked by `/sdd:start` before the spec was written.

- Q: Which fix should the spec take for the seven tests that import `config.settings_prod`: mark them `fls_internal`, or load FLS's template by file path so they still run in a concrete project? → A: Mark them `fls_internal`, so the portable contract set leaves them out. (asked up front)
- Q: Should the spec cover only the seven tests in `freedom_ls/deployment/tests/test_settings_defaults.py`, or every FLS test that reaches the top-level `config` package? → A: Every test with the same fault, not only the seven named. That includes the second `config.settings_prod` import in `freedom_ls/mail/tests/test_settings_defaults.py`, the four accounts test files that do `from config import settings_base` (`test_views.py`, `test_allauth_pages.py`, `test_forms.py`, `panels/personal_details/test_actions.py`) and `freedom_ls/base/tests/test_context_processors.py`, which reads `BASE_DIR/config/settings_*.py`. (asked up front)
