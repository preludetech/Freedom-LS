# Research: codebase (settings-defaults-tests-assert-against-the-downstream-config-package)

Paths are relative to the FLS worktree root unless absolute. Line numbers as of this branch.

## 1. Inventory of tests that reach the top-level `config` package

Scope note: a concrete project's `testpaths` (First-Class-LMS) are `["tests", "apps", "submodules/Freedom-LS/freedom_ls"]`, so only `freedom_ls/` (plus anything under it) is shipped. FLS's own root `tests/` and `claude_plugins/fls-content` are not run by a concrete project (the project's own `tests/` is a different directory). Root `tests/` hits are listed at the end for completeness only.

### A. Reads `config.settings_prod` by dotted name (the seven + mail). All in-scope, all need the marker

`freedom_ls/deployment/tests/test_settings_defaults.py` (no `pytestmark`, no `fls_internal` anywhere in the file). Every hit is `prod = importlib.reload(importlib.import_module("config.settings_prod"))`, with env set to `HOST_DOMAIN=example.test`, `SECRET_KEY`, `WEBHOOK_ENCRYPTION_SALT`. Module-level imports (top of file) are `settings_defaults`, not `config`.

| line | test | what it asserts from config | depends on concrete project's choices? |
|---|---|---|---|
| 229 | `test_prod_settings_uses_database_task_backend` | `prod.TASKS["default"]["BACKEND"] == "django_tasks_db.DatabaseBackend"` | yes (project may choose another task backend) |
| 241 | `test_prod_settings_logging_has_no_rotating_file_handler` | `prod.LOGGING` has no `RotatingFileHandler` | yes (project's logging) |
| 260 | `test_prod_settings_load_raises_when_webhook_salt_unset` | reload raises `ImproperlyConfigured` when `WEBHOOK_ENCRYPTION_SALT` unset | yes (project may not wire SALT_KEY the same) |
| 284 | `test_prod_settings_sets_trusted_proxy_ip_header` | `TRUSTED_PROXY_IP_HEADER == "CF-Connecting-IP"` and `ALLAUTH_TRUSTED_CLIENT_IP_HEADER == TRUSTED_PROXY_IP_HEADER` | yes; fails in First-Class-LMS (`X-Real-IP`) |
| 301 | `test_prod_settings_trusted_proxy_ip_header_is_overridable_by_env` | env `TRUSTED_CLIENT_IP_HEADER=X-Real-IP` gives both settings `X-Real-IP` | yes; passes in First-Class-LMS only by coincidence |
| 315 | `test_prod_settings_blank_trusted_client_ip_header_env_falls_back_to_default` | blank env gives `settings_defaults.TRUSTED_CLIENT_IP_HEADER` | yes; fails in First-Class-LMS |
| 345 | `test_prod_settings_uses_database_cache_backend` | `prod.CACHES == settings_defaults.DATABASE_CACHES` | yes |

Other tests in that file do NOT reach `config` (they use `settings_defaults` and `override_settings`): `test_conn_health_checks_constant_is_true`, `test_conn_max_age_...`, `test_database_tasks_default_backend_path_is_importable`, `test_forwarded_https_header_...`, `test_missing_forwarded_header_...`, `test_database_caches_...`, `test_production_task_default_raises_no_task_backend_warning`, `test_non_health_path_still_redirected_to_https` etc. (`import_string` at lines 215/321 is on `settings_defaults` backend paths, not `config`.) Lines 1 to 195 of the file were not read in full; a grep for `config`/`import_module` found no other hit there.

`freedom_ls/mail/tests/test_settings_defaults.py` (no `pytestmark`):
- line 14 `@pytest.mark.fls_internal` on `test_prod_settings_queue_email_when_no_backend_is_set` (import at line 24). Already marked; comment above it: "A downstream project's own settings_prod may keep SMTP as its default, so only FLS's settings make this promise."
- line 39 `test_prod_settings_let_a_deployment_send_through_smtp_directly`: same `importlib.reload(importlib.import_module("config.settings_prod"))`; sets `EMAIL_BACKEND` env to the SMTP backend and asserts `prod.EMAIL_BACKEND` equals it. NOT marked. Depends on the project's `settings_prod` honouring the `EMAIL_BACKEND` env var.
- Other tests in the file (`test_email_timeout_default_is_a_positive_int`, `test_email_timeout_is_well_inside_the_worker_task_ceiling`) do not reach `config`.

### B. `from config import settings_base` (accounts). In scope

All four modules import at module level (so merely collecting them under a concrete project imports whatever `config` is bound to; `settings_base` exists in both). Only ONE test per module uses the name; the rest of each module does not touch `config`.

| file | line | test using it | use |
|---|---|---|---|
| `freedom_ls/accounts/tests/test_views.py` | import 30; use 846 | `test_login_failed_limit_is_stated_rather_than_inherited` (line 840) | `limits = settings_base.ACCOUNT_RATE_LIMITS`; asserts `limits["login_failed"] == "10/m/ip,5/5m/key"` (`LOGIN_FAILED_LIMIT`, line 827). Docstring: "Reads settings_base directly: the suite runs under settings_dev, which sets ACCOUNT_RATE_LIMITS to False and so carries no limits at all." Depends on the project's `settings_base` value. |
| `freedom_ls/accounts/tests/test_allauth_pages.py` | import 28; use 234 | `test_password_reset_names_the_email_address_when_the_password_is_too_similar` (line 235) | decorator `@override_settings(AUTH_PASSWORD_VALIDATORS=settings_base.AUTH_PASSWORD_VALIDATORS)` |
| `freedom_ls/accounts/tests/test_forms.py` | import 23; use 818 | `test_signup_names_the_email_address_when_the_password_is_too_similar` (line 820) | same decorator (plus `@pytest.mark.django_db(transaction=True)`) |
| `freedom_ls/accounts/tests/panels/personal_details/test_actions.py` | import 17; use 746 | `test_a_password_too_similar_to_the_email_address_names_the_email_address` (line 747) | same decorator |

Also in `test_allauth_pages.py` line 106: `*import_module(settings.ROOT_URLCONF).urlpatterns` (resolves via settings, not a literal `config`; not a hit by itself).

None of the four modules carry `fls_internal`. `test_views.py` has `@pytest.mark.ci_only` elsewhere (line 857) but not on these tests.

### C. `settings_base` constant imports in already-marked demo-content tests (no action; already `fls_internal`)

- `freedom_ls/content_engine/tests/demo_content/test_form_link.py:15` `from config.settings_base import BASE_DIR`; module `pytestmark = pytest.mark.fls_internal` (line 17).
- `freedom_ls/content_engine/tests/demo_content/test_picture_titles.py:13` same; `pytestmark` line 15.

### D. `freedom_ls/deployment/tests/test_storage.py`: unmarked, reaches `config`

- Line 17: `from config.settings_base import MEDIA_ROOT as WORKING_TREE_MEDIA_ROOT` (module level). No `pytestmark` in `freedom_ls/deployment/tests` (grep found none).
- Used only at lines 553, 566, 579: `assert not saved_path.is_relative_to(WORKING_TREE_MEDIA_ROOT)` in three tests (names not read; they sit near those lines in a large file of 700+ lines). It asserts the test did not write into the working-tree media dir; it depends on the project's `MEDIA_ROOT`, but a wrong value makes the assertion vacuous rather than failing. Not in the answers.md list; it is a further hit under the "every FLS test that reaches `config`" scope. `settings.MEDIA_ROOT` from `django.conf` is a one-value alternative (the conftest at `freedom_ls/conftest.py:84-92` already redirects `MEDIA_ROOT` per test, so reading `settings` inside a test would see the redirected value; the module constant is captured before that).

### E. `freedom_ls/base/tests/test_context_processors.py`: unmarked

- Lines 75 to 88, class `TestDebugBranchNotInProdSettings`:
  - `test_not_in_base_settings_source` (line 76): `Path(settings.BASE_DIR) / "config" / "settings_base.py"` `.read_text()`, asserts `"debug_branch_info" not in content`.
  - `test_not_in_prod_settings_source` (line 83): same for `settings_prod.py`.
- Reads the concrete project's files (whatever `BASE_DIR` is). The assertion checks the project's own settings text, not FLS's. Rest of the module (`get_text_color` tests, `TestDebugBranchInfo`) does not touch `config`.

### F. `config.urls` through `ROOT_URLCONF` / reload. Unmarked. Reaches the project's URLconf

`freedom_ls/base/tests/components/test_panel_reference_base.py` (module `pytestmark = pytest.mark.django_db`, line 21, no `fls_internal`):
- `test_component_reference_does_not_resolve_without_debug` (line 66): `settings.ROOT_URLCONF = "config.urls"` (line 71).
- `_dev_server_urls` (helper, line 81): `importlib.import_module("config.urls")` (109), `settings.ROOT_URLCONF = "config.urls"` (115), reload. Used by fixture `debug_dev_server_urls`.
- `test_dev_server_urls_fixture_keeps_modules_first_imported_inside_it` (line 138): `monkeypatch.delitem(sys.modules, "config.urls")` then `_dev_server_urls`.
- `test_dev_server_route_returns_200_for_staff` (152), `test_dev_server_route_loads_the_panel_framework_alpine_components` (161), `test_dev_server_route_redirects_anonymous_to_admin_login` (173): use `debug_dev_server_urls`.
- `test_the_reference_page_fills_the_title_and_content_blocks` (31) and `test_the_reference_page_loads_the_panel_framework_alpine_components` (43) do not touch `config`.
- It asserts that the reference route mounts only under `DEBUG` in `config.urls`. In a concrete project `config.urls` is the project's own and may not mount that route at all. Not in the answers.md list.

`freedom_ls/blog/tests/conftest.py`: `_reload_urlconf()` (line 14) does `importlib.reload(importlib.import_module("config.urls"))`; fixture `blog_url_prefix` (line 20) calls it. Only user: `freedom_ls/blog/tests/test_views.py:636-639` (the test whose signature contains `blog_url_prefix`, name not read). Conftest has `collect_ignore_glob = ignore_tests_unless_installed("freedom_ls.blog")`. Not marked. Depends on the project's `config.urls` including the blog URLs and honouring `BLOG_URL_PREFIX`.

`freedom_ls/base/tests/error_pages_urls.py` (docstring line 6): says importing the demo project's `config.urls` would kill the test, so it uses its own URLconf; not a hit.

### G. Subprocess / pytester tests that load `config.settings_dev`

- `freedom_ls/base/tests/invariants/test_conftest_fixture_scope.py`: settings_probe file `from config.settings_dev import *` (line 30), `DJANGO_SETTINGS_MODULE=settings_probe` (39); module `pytestmark = pytest.mark.fls_internal` (line 20). Already marked.
- `freedom_ls/course_applications/tests/invariants/test_collection_safety.py`: `from config.settings_dev import *` at lines 27 and 63; `DJANGO_SETTINGS_MODULE` set at 32 and 70; `PYTHONPATH=REPO_ROOT` (the FLS root via `parents[4]`). Tests `test_collection_survives_without_course_applications` and `test_appconfig_path_install_is_recognised_by_guards`. NOT marked. In a concrete project the subprocess gets `PYTHONPATH` of the submodule root, so `config` there resolves to FLS's own `config/` (the submodule's), not the project's. Report it as a hit; whether it is faulty is unclear (it works against FLS's config by PYTHONPATH precedence, and `config.settings_dev` always exists in FLS).

### H. Other unmarked files that touch `config` only in comments or docstrings (no fault)

- `freedom_ls/base/tests/invariants/test_settings_theme_wiring.py` docstring only; reads `django.conf.settings`.
- `freedom_ls/base/tests/invariants/test_dev_tooling_disabled_in_tests.py` docstring only; reads `settings`.
- `freedom_ls/learner_interface/tests/views/test_course_self_pause.py:216` is a parametrize name `"config"`, not the package.
- `freedom_ls/course_access/tests/test_checks.py:200` `override_settings(COURSE_ACCESS_BACKEND="config.access.MyBackend")` is a string handed to a check, never imported. Not a hit.

### I. Already `fls_internal` and reaching `config`

- `freedom_ls/base/tests/invariants/test_panel_framework_public_imports.py`: `pytestmark` line 21; `SCANNED_DIRS = (REPO_ROOT / "freedom_ls", REPO_ROOT / "config")` (line 24).
- `freedom_ls/base/tests/invariants/test_conftest_fixture_scope.py` (see G), the two `demo_content` files in C, and `freedom_ls/mail/tests/test_settings_defaults.py::test_prod_settings_queue_email_when_no_backend_is_set`.

### J. FLS root `tests/` (NOT shipped to a concrete project; for completeness)

- `tests/test_password_hashers.py:29` parametrized over `"config.settings_base"`, `"config.settings_dev"` via `importlib.import_module`; unmarked.
- `tests/test_settings_dev.py:26-27,40` `from config import settings_dev`; loads a pristine copy by `settings_dev.__file__`; unmarked.
- `tests/test_entrypoints.py:21-26,45,60` imports `config.asgi`/`config.wsgi` and `DJANGO_SETTINGS_MODULE`; unmarked.
- `tests/test_conftest.py`, `tests/test_panel_framework_references.py` (line 17 `"config"` in a list), `tests/test_security_workflow.py:101`; not read in detail.
- `tests/test_dev_icon_settings.py` and `tests/test_fls_test_tiers.py` carry `fls_internal`.
- These sit under FLS root `tests/`, which First-Class-LMS does not list in its `testpaths` for the submodule (its own `tests` is its own directory). Still, FLS's own default run includes `fls_internal`, so marking them costs nothing. Not marked today and out of the shipped surface; the spec could choose to leave or list them.

### K. Other test directories shipped to concrete projects

- `freedom_ls/contrib/conformance/` (`test_app_labels.py`, `test_conformance_meta.py`, `test_timestamped_models.py` all `fls_internal`; `test_theme.py` has no `config` import).
- `claude_plugins/fls-content/validate/tests/test_validator.py` (two `fls_internal` tests, lines 1824 and 1835) is not under a concrete project's testpaths.
- `freedom_ls/icons/tests/standalone_*` run with their own ini; no `config`.

## 2. How `fls_internal` is defined, used and excluded

Registered in `pyproject.toml` `[tool.pytest.ini_options]` `markers` (line 101):
`"fls_internal: marks tests that only pass under FLS's own settings, theme, branding or demo content (not portable to a concrete downstream)"`.
No `pytest.ini`; no marker registration in a conftest. `addopts` (line 97): `--strict-markers -m 'not ci_only and not weasyprint and not dev_tooling' --disable-socket --allow-hosts=127.0.0.1,::1 ... --dist loadfile`. So FLS's own default run INCLUDES `fls_internal` and `playwright`.

Uses (decorator vs module-level `pytestmark`):
- Decorator on one test: `freedom_ls/mail/tests/test_settings_defaults.py:14`; `freedom_ls/content_engine/tests/test_course_icon.py:190`; `freedom_ls/content_engine/tests/test_validate.py:2099`; `claude_plugins/fls-content/validate/tests/test_validator.py:1824,1835`.
- `pytestmark = pytest.mark.fls_internal`: `freedom_ls/api/tests/invariants/test_api_docs.py`; `freedom_ls/base/tests/invariants/` (`test_conftest_fixture_scope`, `test_panel_form_buttons`, `test_panel_framework_css_copies`, `test_panel_framework_public_imports`, `test_panel_framework_tailwind`, `test_panel_template_rules`, `test_shell_blocks`, `test_stylesheet_boundary`); every `tests/demo_content/*.py` under `blog`, `content_engine`, `learner_interface`; `freedom_ls/contrib/conformance/tests/*` three files; `tests/test_dev_icon_settings.py`.
- List form: `pytestmark = [pytest.mark.fls_internal, pytest.mark.dev_tooling]` in `freedom_ls/qa_helpers/tests/...` (several), `tests/test_fls_test_tiers.py`; `[pytest.mark.fls_internal, pytest.mark.django_db]` in `qa_helpers/.../test_qa_create_hr_attributes_scenario.py`; list in `learner_interface/tests/demo_content/test_course_card.py:17`.

Exclusion: the `-m` expression given to a concrete project. From `claude_plugins/fls-dev/skills/testing/SKILL.md` line 128-132:

```bash
uv run pytest -m "not playwright and not fls_internal and not ci_only and not weasyprint and not dev_tooling" -n auto --dist loadfile
```
Same string in `claude_plugins/fls-dev/resources/concrete_spec_integration.md:124`. No script builds it.

Taxonomy rules, quoted from `claude_plugins/fls-dev/skills/testing/SKILL.md` lines 96-105:
- "FreedomLS ships to downstream projects, so markers control which tests are *portable*. `pyproject.toml` registers them:"
- "**Unmarked (default) = portable** — contract/unit tests; the downstream-valuable set."
- "**`fls_internal`** — only valid under FLS's own settings/theme/branding/demo content."
- (also `playwright`, `ci_only`, `dev_tooling`, `weasyprint`)

Line 109: "`uv run pytest` runs `not ci_only and not weasyprint and not dev_tooling` ... It includes `playwright` and `fls_internal`: that is FLS regression testing."

Line 134 (the rule that this spec leans on): "**Reach for `fls_internal` last.** Every portable test is integration signal for a downstream. Before marking a test `fls_internal`, de-brand it first (pin the input or assert the contract). Only mark it when it genuinely depends on FLS's own repo/brand/demo state (e.g. it reads `demo_content/`). Prefer a file-level `pytestmark = pytest.mark.fls_internal` only for wholly brand-coupled files; mark individual tests in mixed files."

`claude_plugins/fls-dev/resources/testing.md` lines 28-34 repeat it: "Reach-for-`fls_internal`-last rule ... ask whether it genuinely depends on FLS's own repo/brand/demo state, or whether it's a contract test wearing a brand-literal disguise." and "Scoping the marker: prefer a file-level `pytestmark` only when *every* test in the file is brand/demo-coupled ... In a mixed file, mark the individual `fls_internal` tests instead." Line 69: "Demo content. A file that reads `demo_content/`, which the packaged distribution excludes, gets `pytestmark = pytest.mark.fls_internal`."

Other mentions: `claude_plugins/fls-dev/resources/playwright-testing.md:7,9`. The current taxonomy has no sentence about `config`/settings-module tests or a shared-name collision. Note the tension: the rule says de-brand first; the answers.md decision is to mark. The SKILL.md bullet "only valid under FLS's own settings" already covers a settings-template test.

## 3. Existing guard/invariant tests relevant to marker rules

- No test or lint enforces marker usage. `--strict-markers` only checks that marker names are registered. A grep for `fls_internal`/`get_closest_marker`/`iter_markers` found no scanning guard; `tests/test_fls_test_tiers.py` just carries the markers.
- `claude_plugins/fls-dev/scripts/check_test_partition.py` (SKILL.md line 119) checks CI groups, not markers.
- Nearest sibling guards that scan source with `ast` live under `invariants/` dirs: `freedom_ls/base/tests/invariants/test_panel_framework_public_imports.py` (fls_internal; `REPO_ROOT = FREEDOM_LS_PACKAGE_DIR.parent`, `SCANNED_DIRS = (REPO_ROOT / "freedom_ls", REPO_ROOT / "config")`, per-module `importlib.import_module`), and ast-based ones in `educator_interface/tests/invariants/test_boundaries.py`, `comms/tests/invariants/test_boundaries.py`, `icons/tests/invariants/test_import_guard.py`, `learner_progress/tests/invariants/test_extra_attempts_rules.py`, `learner_management/tests/invariants/test_registration_lookups.py`, `educator_interface/tests/invariants/test_bulk_run_scoping.py`. `freedom_ls/icons/tests/invariants/test_import_guard.py:84` has a `("from freedom_ls.icons import config\n", False)` parametrized case, a pattern for testing a guard's matcher on source snippets.
- A new "no unmarked test imports top-level `config`" guard would go under `freedom_ls/base/tests/invariants/` (the cross-cutting home; the existing cross-cutting guards there are `fls_internal`). `test_organisation/mirroring_exemptions.txt` lists cross-cutting subpackages (referenced in testing.md line 40); a new file in an existing `invariants/` needs no new entry, a new subpackage would. The guard must itself be `fls_internal` or read only FLS's tree (it scans `freedom_ls/**/tests/`; under a concrete project the submodule path would still resolve from `__file__`).
- The scan must catch: `import config`, `from config ...`, `import_module("config...")`, `"config.urls"` strings, and `/ "config"` path reads. Counter-examples that look similar but are not hits: `freedom_ls.<app>.config` (`from freedom_ls.accounts.config import config` appears in dozens of tests), `override_settings(COURSE_ACCESS_BACKEND="config.access.MyBackend")`, a parametrize id `"config"`, git `run_git(repo, "config", ...)` in `freedom_ls/accounts/tests/_git_helpers.py`.

## 4. Accounts tests: what each reads from `config`

Each of the four reads exactly one value, `settings_base.AUTH_PASSWORD_VALIDATORS` (three tests, via `@override_settings(AUTH_PASSWORD_VALIDATORS=...)`) or `settings_base.ACCOUNT_RATE_LIMITS` (`test_views.py::test_login_failed_limit_is_stated_rather_than_inherited`).

Facts relevant to an alternative to marking:
- Why they read `settings_base`: `config/settings_dev.py:29` sets `AUTH_PASSWORD_VALIDATORS = []`, so under FLS's test settings (`settings_dev`) `django.conf.settings.AUTH_PASSWORD_VALIDATORS` is empty; the tests re-enable the validators. `settings_dev` also sets `ACCOUNT_RATE_LIMITS` to `False` (per the docstring at `test_views.py:843`). So `django.conf.settings` would NOT carry the value under FLS's own run.
- `config/settings_base.py:262` defines the `AUTH_PASSWORD_VALIDATORS` list (first entry `UserAttributeSimilarityValidator` with `OPTIONS`; rest not read here).
- The tests care that the validators include a similarity check against the email address; a literal list written in the test (e.g. just `UserAttributeSimilarityValidator` with `user_attributes`) would be an in-test equivalent. For `ACCOUNT_RATE_LIMITS` the test asserts a stated literal in `settings_base`, so it checks the config file itself (a settings-template test of the same family as the seven).
- The `DEFAULT` of both values lives only in `config/settings_base.py`; there is no `freedom_ls/*/settings_defaults.py` holding them (compare `freedom_ls.deployment.settings_defaults`, `freedom_ls.mail.settings_defaults`, which already hold shared production defaults).

## 5. Docs that would need updating

- `claude_plugins/fls-dev/skills/testing/SKILL.md` lines 96-134 (taxonomy and the "reach for `fls_internal` last" paragraph): the natural place for a one-line rule that a test reaching the top-level `config` package is `fls_internal`.
- `claude_plugins/fls-dev/resources/testing.md` lines 28-34 (Markers) and 62-69 (De-branding techniques; line 69 is the demo-content bullet, a settings-module bullet would sit beside it).
- `claude_plugins/fls-dev/resources/concrete_spec_integration.md` line ~124 repeats the downstream filter; no list of marked tests.
- Nothing lists the individual `fls_internal` tests by name (only the demo-content convention and `test_organisation/mirroring_exemptions.txt`).
- Upgrade notes: there is no `docs/` upgrade-notes file. `upgrade_notes.md` is authored per spec at `<spec-dir>/upgrade_notes.md` by `/fls-dev:update_upgrade_notes` (`claude_plugins/fls-dev/commands/update_upgrade_notes.md`, schema starting line 16). The concrete-project action here is "remove the three (and any other) `--deselect` lines from your `pyproject.toml` `addopts`". `claude_plugins/fls-dev/commands/concrete/update_fls.md` and `commands/update_concrete_projects.md` are the downstream-update flows that read it.
- First-Class-LMS `pyproject.toml` comment (below) points at `spec_dd/for_freedom_ls/settings-defaults-tests-assert-against-the-downstream-config-package/`; that is the downstream's copy of the request.

## 6. Concrete project: /home/sheena/workspace/first_class/First-Class-LMS.git/main

`pyproject.toml` lines 106-165 (`[tool.pytest.ini_options]`): `DJANGO_SETTINGS_MODULE = "config.settings_dev"`, `testpaths = ["tests", "apps", "submodules/Freedom-LS/freedom_ls"]`. The submodule is at `submodules/Freedom-LS`, installed editable via `[tool.uv.sources] freedom_ls = { path = "submodules/Freedom-LS", editable = true }`.

Marker expression is in `addopts` (lines 153-157), so a bare `uv run pytest` applies it:

```
addopts = """--strict-markers -m 'not playwright and not fls_internal and not ci_only and not weasyprint and not dev_tooling' \
--deselect submodules/Freedom-LS/freedom_ls/deployment/tests/test_settings_defaults.py::test_prod_settings_sets_trusted_proxy_ip_header \
--deselect submodules/Freedom-LS/freedom_ls/deployment/tests/test_settings_defaults.py::test_prod_settings_blank_trusted_client_ip_header_env_falls_back_to_default \
--deselect submodules/Freedom-LS/freedom_ls/deployment/tests/test_settings_defaults.py::test_prod_settings_trusted_proxy_ip_header_is_overridable_by_env \
--deselect submodules/Freedom-LS/freedom_ls/icons/tests/test_backend.py::TestDefaultIconBackendRender::test_svg_has_intrinsic_width_and_height"""
```

The comment above it (lines 126-141), quoted in part:
"The deselects below are not marker-driven because the tests aren't marked fls_internal upstream (that's the fix recorded in spec_dd/for_freedom_ls/settings-defaults-tests-assert-against-the-downstream-config-package/). They exercise FLS's own config/settings_prod.py template via importlib.import_module("config.settings_prod"), but our own config/ package shadows FLS's on the import path -- Django binds sys.modules["config"] to ours when it boots config.settings_dev -- so the import resolves to this project's file and the tests have always been asserting against it. They only passed while our file matched FLS's template in this region. config/settings_prod.py now pins TRUSTED_PROXY_IP_HEADER = "X-Real-IP" deliberately (plan §5, EDGE-11) ... so the first two now fail outright. The third is deselected too even though it currently passes: it asserts an env override this project no longer has, and it only passes because the value it sets happens to equal our pinned literal -- it verifies nothing."

The fourth deselect (`icons/tests/test_backend.py::TestDefaultIconBackendRender::test_svg_has_intrinsic_width_and_height`) is a different fault (heroicons 24px assumption vs the project's phosphor set), recorded downstream under `spec_dd/for_freedom_ls/icon-intrinsic-size-test-assumes-the-default-icon-set/`; not part of this spec. The marker list in the project's `pyproject.toml` (lines 158-165) registers the same markers plus `needs_fls_host`; its `dev_tooling` description differs slightly from FLS's.

CI: `.github/workflows/build-and-push.yml:176-187`: `uv run pytest -c pyproject.toml ${{ matrix.paths }}`. The comment says `-c pyproject.toml` is load-bearing so pytest does not pick up FLS's own `pyproject.toml` `addopts`. So the deselect and marker filter come only from the project's `addopts`.

Observation: once these tests carry `fls_internal`, the project's `-m` already excludes them and the three `--deselect` lines become redundant; the project drops them itself ("Once FLS ships the fix, the project drops those deselects", per idea.md).

## Summary of unmarked in-scope hits beyond the "known starting points"

1. `freedom_ls/deployment/tests/test_storage.py` (3 tests, `WORKING_TREE_MEDIA_ROOT`, line 17).
2. `freedom_ls/base/tests/components/test_panel_reference_base.py` (`config.urls` via `ROOT_URLCONF` and reload; 5 tests directly, via helper/fixture).
3. `freedom_ls/blog/tests/conftest.py` fixture `blog_url_prefix` and its one test in `freedom_ls/blog/tests/test_views.py` (~line 636).
4. `freedom_ls/course_applications/tests/invariants/test_collection_safety.py` (two tests; subprocess `from config.settings_dev import *`; PYTHONPATH points at FLS root so it likely resolves to FLS's `config`).
5. Root `tests/` (not shipped): `test_password_hashers.py`, `test_settings_dev.py`, `test_entrypoints.py`.

status: ok
