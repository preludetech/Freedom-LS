# Research: best practices (topic `best_practices`)

Sources: pytest docs (markers, `-m`, `pytestmark`, `--strict-markers`), pytest-django docs, ruff docs for `flake8-tidy-imports`, import-linter docs, plus the repo. Findings from general knowledge of those docs are marked (docs); repo facts are marked (repo).

## Repo facts
- `fls_internal` is already registered in `pyproject.toml` (line ~101) with the description "only pass under FLS's own settings, theme, branding or demo content (not portable to a concrete downstream)". `addopts` already has `--strict-markers` (repo). So the spec adds no new marker, only applies the existing one.
- Module-level `pytestmark = pytest.mark.fls_internal` is already the house style (`tests/test_dev_icon_settings.py`, `tests/test_fls_test_tiers.py`, which stacks markers as a list) (repo).
- Top-level `config` imports in tests today (repo grep): four accounts files (`from config import settings_base`), `content_engine/tests/demo_content/test_form_link.py` and `test_picture_titles.py` (`config.settings_base import BASE_DIR`), `deployment/tests/test_storage.py` (`MEDIA_ROOT`), `tests/test_entrypoints.py` (`config.asgi`/`config.wsgi`), `tests/test_settings_dev.py` (already `dev_tooling`). Those go beyond the files named in answers.md. The spec's sweep should decide each one.
- `tests/test_check_test_partition.py` exists, so a partition check on markers already exists. A guard could extend it.

## 1. Pytest marker practice
- Register every marker in `[tool.pytest.ini_options] markers` and run with `--strict-markers`, so a typo (`fls_internl`) is a collection error and not a silently unmarked test. (docs) https://docs.pytest.org/en/stable/how-to/mark.html and https://docs.pytest.org/en/stable/reference/reference.html#confval-markers
- Module-level `pytestmark = pytest.mark.x` (or a list) marks every test in the file, including methods in classes. Use it when the whole module is affected. A class decorator marks the class. A function decorator marks one test. All stack. (docs) https://docs.pytest.org/en/stable/how-to/mark.html#marking-whole-classes-or-modules
- When only part of a module reaches `config`, decorate those tests individually, or move them to their own module. Moving is cleaner: the file name then says what it is, and a module-level `pytestmark` cannot be forgotten on one test.
- Deselect with `-m "not fls_internal"`. Expressions combine with `and`/`or`/`not`. (docs) https://docs.pytest.org/en/stable/example/markers.html. Caveat: a second `-m` on the command line replaces `addopts`' `-m`, it does not combine with it. The downstream project must give one full expression (e.g. `not ci_only and not fls_internal`). Check how the portable set invokes it (repo `pyproject.toml` line 97 and 135).
- Pitfall: `-m` filters after collection. A module-level `from config import ...` still runs when the file is collected, even if every test is deselected. If the import fails or binds the wrong module, collection errors or side effects still happen. Fixes, in order of preference:
  1. Import `config` inside the test function or a fixture, so it runs only when the test runs (deselected tests never run it).
  2. Exclude the file from collection with `--ignore` or `collect_ignore` in a conftest. This works but hides files from the marker.
  3. Keep the module-level import only when `config` is always importable (true in FLS and in a concrete project, where `config` resolves to the project's own package). The failure is then wrong-assertion, not ImportError, so collection is safe, but a function-level import still makes the dependency visible.
- Marker semantic: a marker says "this test is internal". It does not skip. Downstream selection is where exclusion happens, so the marker only works if the portable set's command or `addopts` includes `not fls_internal`. Verify the downstream gate really applies it (First-Class-LMS `pyproject.toml` `addopts`).

## 2. Reusable apps and host-project settings
- Common practice (pytest-django, django-allauth, DRF, wagtail): the package's tests run under their own test settings module (`DJANGO_SETTINGS_MODULE` in the package's pytest config). Tests of the app use the `settings` fixture / `override_settings` to set exactly what they need, and never import the settings module. https://pytest-django.readthedocs.io/en/latest/helpers.html#settings
- Tests of a settings template or project layout (what a cookiecutter or project template ships) belong to the template repo, not to the app tests that others run. They are repo-internal by nature. This is the same as the `fls_internal` meaning. (general practice; no single canonical source)
- Tests that must run downstream should read behaviour through Django (`django.conf.settings`, `apps.get_app_config`, `reverse`, `import_string`) because those resolve to whatever settings the host booted with.
- Tests that assert the exact value a downstream project is allowed to override (e.g. `TRUSTED_PROXY_IP_HEADER`) are template tests. They fail downstream by design, so they are internal.

## 3. Stopping recurrence
- Option A, AST scan test (a pytest test that parses every `test_*.py` and `conftest.py`, finds `import config`, `from config ...` and `importlib.import_module("config...")`, and requires the module or function to carry `fls_internal`). Pros: it can check the marker is present (the real invariant), handles the string form via `import_module` literals, no new dependency, and fits the existing `test_check_test_partition.py`. Cons: it is custom code; dynamic strings and `BASE_DIR / "config"` file reads (like `test_context_processors.py`) escape it; marker detection needs per-test AST handling for decorators vs `pytestmark`.
- Option B, ruff `flake8-tidy-imports` banned-api (`[tool.ruff.lint.flake8-tidy-imports.banned-api] "config".msg = ...` with `TID251`, possibly per-file ignores). https://docs.astral.sh/ruff/settings/#lint_flake8-tidy-imports_banned-api Pros: fast, runs in the existing pre-commit, clear message. Cons: it bans, it cannot say "allowed when marked", so every legitimate internal test needs a `# noqa: TID251` or a per-file-ignores entry. Matches `import config.x` and `from config import y` but not `import_module("config.x")` strings. A noqa/per-file-ignore is a second place to keep in sync with the marker.
- Option C, import-linter (`forbidden` contract from `freedom_ls.*.tests` to `config`). https://import-linter.readthedocs.io/en/stable/contract_types.html Pros: graph-aware (catches indirect imports through helpers). Cons: heavy for this; needs the package roots configured; same no-"unless marked" limitation; ignore lists (`ignore_imports`) mirror the marker list; tests are often outside the package graph.
- Trade-off summary: A enforces the true rule ("reaches config implies marked") and is the best fit. B is a cheap complement that forces a conscious `noqa`. C is not worth it here.
- Also consider a runtime guard: a conftest autouse check that fails when a non-`fls_internal` test run causes `config` to be in `sys.modules` from FLS's own tree. It catches indirect reach, but is brittle because the dev settings module is `config.*` and so `config` is always in `sys.modules`. Not recommended.

## 4. A test that needs one settings value
- Use the `settings` fixture (pytest-django) or `django.conf.settings`: `from django.conf import settings` then `settings.MEDIA_ROOT`. Under a downstream project this returns the host's value, which is the right thing to assert for behaviour. To pin a value, `settings.X = ...` through the fixture or `@override_settings`.
- For `BASE_DIR`-style paths used to locate FLS files (demo content, templates), derive from the package: `Path(freedom_ls.__file__).parent`, `importlib.resources.files("freedom_ls...")`, or `Path(__file__).resolve().parents[n]`, not `config.settings_base.BASE_DIR`, which downstream points at the project root. `settings.BASE_DIR` is also the host's.
- If a test truly needs FLS's template values (the seven tests), the alternatives are loading by path with `importlib.util.spec_from_file_location` (portable, but the template file may not ship in the installed package) or marking `fls_internal`. The latter is already settled in answers.md.

## Recommendations for the spec
1. Reuse the registered `fls_internal` marker; prefer module-level `pytestmark`, and split mixed modules.
2. Move `config` imports inside the tests or fixtures that need them (or keep them module-level only where `config` is always importable).
3. Replace single-value uses (`MEDIA_ROOT`, `BASE_DIR`) with `settings` or package-relative paths where they can run downstream, instead of marking them.
4. Add an AST guard test (Option A), optionally with ruff TID251, covering `from config`, `import config` and `import_module("config...")` strings. Say in the spec that file-path reads of `config/` are a known gap or add a pattern for them.
5. Confirm the downstream gate's `-m` expression includes `not fls_internal` (it replaces `addopts`' `-m`).

status: ok
