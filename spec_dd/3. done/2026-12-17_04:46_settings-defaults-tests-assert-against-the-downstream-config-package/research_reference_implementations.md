# Research: reference implementations

## 1. In-repo reference

### The reference test
`freedom_ls/mail/tests/test_settings_defaults.py` lines 12-18 (comment sits above the decorator, plus the docstring):

```python
# A downstream project's own settings_prod may keep SMTP as its default, so only
# FLS's settings make this promise.
@pytest.mark.fls_internal
def test_prod_settings_queue_email_when_no_backend_is_set(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The default backend is the contract under test: production queues unless told otherwise."""
```

Form: per-test decorator in a mixed file, comment above it giving the downstream reason. The other
tests in that file are unmarked. The second `config.settings_prod` import in that file
(`test_prod_settings_let_a_deployment_send_through_smtp_directly`, line 30) is NOT marked. It is
the "second import" named in answers.md.

### Registration (`pyproject.toml` line 97-104)
`addopts` has `--strict-markers -m 'not ci_only and not weasyprint and not dev_tooling' ...`.
`markers` entry:
```
"fls_internal: marks tests that only pass under FLS's own settings, theme, branding or demo content (not portable to a concrete downstream)",
```
Note the default `-m` does NOT exclude `fls_internal`: FLS's own run includes them. Downstreams
add the exclusion in their own filter string.

### Where the rules are written
- `claude_plugins/fls-dev/resources/testing.md` lines 28-34: marker taxonomy; "Reach-for-`fls_internal`-last
  rule" (ask whether the test genuinely depends on FLS's own repo/brand/demo state or is a contract
  test in disguise); "Scoping the marker": file-level `pytestmark` only when every test in the file
  is coupled, otherwise mark individual tests. Line 69: demo-content files get `pytestmark`.
- `claude_plugins/fls-dev/skills/testing/SKILL.md` has the marker section and the downstream filter
  string. `claude_plugins/fls-dev/resources/concrete_spec_integration.md` line ~121-123 has the
  portable contract set command.

### Every other `fls_internal` use (51 test files under `freedom_ls/`, plus 2 in `claude_plugins/`)
- Module-level `pytestmark = pytest.mark.fls_internal` (the dominant form):
  - `freedom_ls/*/tests/demo_content/*.py` (about 30 files in content_engine, learner_interface, blog).
    Reason is in the module docstring: "Marked `fls_internal`: it reads `demo_content/`, which only this repo ships."
    `content_engine/tests/demo_content/test_form_link.py` and `test_picture_titles.py` do
    `from config.settings_base import BASE_DIR` and are marked this way (already excluded).
  - `freedom_ls/base/tests/invariants/*.py` (8 files) and `freedom_ls/api/tests/invariants/test_api_docs.py`:
    bare `pytestmark`, no reason comment (repo-source scans via `FREEDOM_LS_PACKAGE_DIR`).
  - `freedom_ls/contrib/conformance/tests/test_app_labels.py`, `test_conformance_meta.py`,
    `test_timestamped_models.py`: bare `pytestmark`.
- List-form `pytestmark = [pytest.mark.fls_internal, pytest.mark.dev_tooling]` (or `django_db`):
  `freedom_ls/qa_helpers/tests/**` (8 files).
- Per-test decorator `@pytest.mark.fls_internal`:
  `freedom_ls/mail/tests/test_settings_defaults.py:14` (with comment),
  `freedom_ls/content_engine/tests/test_course_icon.py:190`,
  `freedom_ls/content_engine/tests/test_validate.py:2099`,
  `claude_plugins/fls-content/validate/tests/test_validator.py:1824` and `:1835`.
- Not a use: `freedom_ls/tests/demo_content_fixtures.py` mentions it in a docstring only.

Observed gap: no `fls_internal` marker on any test in
`freedom_ls/deployment/tests/test_settings_defaults.py` (it has the 7 faulty tests).

## 2. How other reusable Django packages split host-dependent tests

Web search for per-package host-project test handling returned little direct documentation. What I
could confirm, and what transfers:

- **pytest custom markers + `-m` selection** (official). Register markers in config, one line each
  with a description; `-m "not X"` excludes, `-m "a or b"` combines; typos error under
  `strict_markers`. This is exactly the FLS mechanism (`--strict-markers` is already on).
  https://docs.pytest.org/en/stable/example/markers.html
- **pytest-django settings**: module precedence is `--ds` option, then `DJANGO_SETTINGS_MODULE` env,
  then the config-file option. Official advice: override single settings with the `settings`
  fixture rather than swapping the module; use a separate test settings module for test-only
  config. Relevance: the host's `DJANGO_SETTINGS_MODULE` decides what `config` means, which is the
  fault here. The docs offer no guard against importing a host's package by bare name.
  https://pytest-django.readthedocs.io/en/latest/configuring_django.html
- **django-oscar**: the test suite runs from Oscar's own repo (pytest, `make test`) against its own
  `tests/` settings; the separate `sandbox` is a minimal example project for manual use, not a
  test target. Pattern: package tests assert against the package's own settings in the package
  repo, never the host's. https://github.com/django-oscar/django-oscar/blob/3.2.3/docs/source/internals/contributing/running-tests.rst
  and https://django-oscar.readthedocs.io/en/3.2/internals/sandbox.html
- **Wagtail, django-allauth, Saleor, Open edX plugins**: searches found no documented host-run
  test subset or marker split. Not verified; do not cite them as precedent. (Allauth and Wagtail
  keep their suites in-repo with their own test settings.)

Takeaway: the marker-plus-`-m` split is standard pytest practice; FLS's `fls_internal` is a local
convention, not borrowed from a named package.

## 3. Guard test against a forbidden import

- **In this repo (best reference):** `freedom_ls/icons/tests/invariants/test_import_guard.py`
  parses each `.py` file with `ast.parse`, walks `ast.Import` / `ast.ImportFrom` nodes
  (`node.level == 0`, `node.module`), and reports `"<path>:<line>: import X"`. A second scanner
  finds `BASE_DIR` reads via `ast.Name`/`ast.Attribute`/`getattr(..., "BASE_DIR")`. Same AST
  pattern also in `freedom_ls/educator_interface/tests/invariants/test_boundaries.py`,
  `freedom_ls/comms/tests/invariants/test_boundaries.py` and
  `freedom_ls/base/tests/invariants/test_panel_framework_public_imports.py` (this one is
  `fls_internal`). Guards live in `tests/invariants/`.
- **External:** pytest-archon, `archrule(...).match("pkg.domain*").should_not_import("pkg.web*").check("pkg")`
  inside an ordinary test; checks top-level, in-function and `TYPE_CHECKING` imports and
  transitive ones. It forbids imports between package modules, not per-marker, so it cannot say
  "unmarked tests must not import `config`" without a custom rule. https://github.com/jwbargsten/pytest-archon
  Also `import-guard` (runtime denial, not a source scan): https://github.com/Anexen/import-guard
  and `flake8-import-guard`: https://pypi.org/project/flake8-import-guard/
- No published example of "unmarked test files must not import module X" was found. A guard for
  this spec needs a custom scan: AST-walk test files, skip those with `fls_internal` (module
  `pytestmark` or per-test decorator), flag `config` / `config.*` imports, and also
  `importlib.import_module("config...")` string calls (`ast.Call`), since the faulty deployment
  and mail tests use that form rather than an import statement. The icons guard is the template.
  The guard test itself imports no `config` and would need to be portable or marked.

status: ok
