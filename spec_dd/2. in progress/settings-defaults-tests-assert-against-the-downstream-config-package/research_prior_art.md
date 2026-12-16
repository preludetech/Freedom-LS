# Research: prior art for settings-defaults tests that reach the downstream `config` package

Topic: `prior_art`. Repo-only search (specs, docs, fls-dev plugin, First-Class-LMS `pyproject.toml`, roadmap).

## Summary

- No earlier spec, idea, plan or QA note considered this fault. Nothing was tried and failed.
- The settled fix (mark `fls_internal`) has one in-repo precedent: the first test in `freedom_ls/mail/tests/test_settings_defaults.py`.
- The only prior attempt is the downstream workaround: three `--deselect` lines in First-Class-LMS `pyproject.toml`, written as a stopgap until this spec lands.
- First-Class-LMS also deselects a fourth test in a different app (icons). It is the same class of fault but outside this spec's `config` scope.
- The docs say "reach for `fls_internal` last" and mention no rule for tests that read the project's own `config` package. This spec can fill that gap.

## 1. Which spec introduced `fls_internal`

`spec_dd/3. done/2026-07-09_09:37_fls-test-portability-part1/1. spec.md` (Part 2 is `2026-08-24_06:31_fls-test-portability-part-2/`).

- Registers the marker: "`fls_internal` = **new**; only valid under FLS's own ..." (section 4a). Line 67 notes "No `@pytest.mark.fls_internal` marker exists anywhere".
- Section 5 sets the rule: "De-brand where the test is really a contract test in disguise; reach for `fls_internal` only when the test genuinely depends on FLS's own brand/demo/repo state."
- Its fix priority order: (1) pin the input with `override_settings`, (2) assert the contract, (3) mark `fls_internal` "only when the test genuinely cannot run outside FLS's own repo/demo/brand state".
- Its worked examples are ambient-config coupling (default `FREEDOM_LS_ICON_SET`, shipped logo, `demo_content/` on disk). It never mentions `config.settings_*` or `sys.modules["config"]` shadowing.
- Fit with this spec: a test that imports FLS's `settings_prod` template is the "genuinely cannot run outside FLS's own repo" case. A project owns its own `config`, so FLS's file cannot be loaded by that name there. This is a new third kind of dependency in the taxonomy, not brand or demo coupling.
- Treat step 1 of that order as ruled out here. `override_settings` cannot pin which `config` package `importlib` resolves.

## 2. Which spec added `deployment/tests/test_settings_defaults.py`

`spec_dd/3. done/2026-07-17_09:57_support-concrete-project-deployment-1-prod-settings/` (`2. plan.md` line ~304: "New file `freedom_ls/deployment/tests/test_settings_defaults.py` (pure unit tests, no DB ...)").

- Its coverage list is pure functions and constants: `require_secret_key`, `database_ssl_options`, `build_logging_config`, `SECURE_PROXY_SSL_HEADER`, `CONN_*`.
- It planned no test that imports `config.settings_prod`. Those seven tests arrived in later specs, which grew the file. Plan 2 (health module) and plan 3 (background tasks) say they "mirror its plain-`pytest` style" and add tests to it.
- `spec_dd/3. done/2026-07-19_07:52_more-deploy-preparation/1. spec.md:119-122` names `test_prod_settings_uses_database_task_backend`. It says the test "reloads `config.settings_prod` with only `HOST_DOMAIN`/`SECRET_KEY` monkeypatched" and so needs `WEBHOOK_ENCRYPTION_SALT`. That spec saw the reload but treated it only as an env-var matter. It did not consider the downstream shadowing, and it did not consider `fls_internal`.
- `spec_dd/3. done/2026-08-30_16:11_prepare-to-deploy/1. spec.md:52-54` made `TRUSTED_PROXY_IP_HEADER` hold a plain HTTP header name, fed from `TRUSTED_CLIENT_IP_HEADER`. That change is what the First-Class-LMS deselects now trip over. The spec did not weigh downstream effects on the test file.
- The origin of `test_prod_settings_sets_trusted_proxy_ip_header` and the two sibling env tests is that prepare-to-deploy change. I did not trace the exact commit.

## 3. `freedom_ls/mail/tests/test_settings_defaults.py` (precedent inside FLS)

Current file:

```
# A downstream project's own settings_prod may keep SMTP as its default, so only
# FLS's settings make this promise.
@pytest.mark.fls_internal
def test_prod_settings_queue_email_when_no_backend_is_set(...)
```

- The author already hit this fault for the "default value" test and marked it `fls_internal`, with the right reason.
- The second test, `test_prod_settings_let_a_deployment_send_through_smtp_directly` (line 30), imports `config.settings_prod` the same way and is unmarked. It sets `EMAIL_BACKEND` via env, so it passes while the project's `settings_prod` reads `EMAIL_BACKEND` from env too.
- Reuse the existing comment style when marking. The idea file counts the second mail import among "every test with the same fault" (answers.md).
- No spec directory for the mail work records why only one of the two was marked. I did not find the originating spec. The earlier grep hits for `test_settings_defaults` all come from the deployment specs above.

## 4. The seven deployment tests (current `freedom_ls/deployment/tests/test_settings_defaults.py`)

Tests that import `config.settings_prod`, with line numbers: 222 `uses_database_task_backend`, 234 `logging_has_no_rotating_file_handler`, 249 `load_raises_when_webhook_salt_unset`, 277 `sets_trusted_proxy_ip_header`, 290 `trusted_proxy_ip_header_is_overridable_by_env`, 307 `blank_trusted_client_ip_header_env_falls_back_to_default`, 338 `uses_database_cache_backend`. That is seven, which matches the idea.

The file has no `fls_internal` anywhere. Its other tests use `settings_defaults` constants and functions, which are portable. File-level `pytestmark` would wrongly drop those, so the testing docs' scoping rule applies: "In a mixed file, mark the individual `fls_internal` tests instead."

## 5. Docs and plugin guidance

`claude_plugins/fls-dev/skills/testing/SKILL.md` (lines ~100-134) and `claude_plugins/fls-dev/resources/testing.md` (lines 28-34, 69):

- `fls_internal` = "only valid under FLS's own settings/theme/branding/demo content."
- "**Reach for `fls_internal` last.** Every portable test is integration signal for a downstream. ... de-brand it first (pin the input or assert the contract)."
- "Prefer a file-level `pytestmark` only for wholly brand-coupled files; mark individual tests in mixed files."
- Demo content rule: "A file that reads `demo_content/` ... gets `pytestmark = pytest.mark.fls_internal`."
- The skill and resources say nothing about tests that import the project's top-level `config` package or read `config/settings_*.py`. A short rule there would be the doc side of this fix. I made no edit.
- The downstream filter string is identical in three places: SKILL.md:131, `concrete_spec_integration.md:124` and the First-Class-LMS `addopts`. It reads `-m "not playwright and not fls_internal and not ci_only and not weasyprint and not dev_tooling"`.
- `claude_plugins/fls-dev/resources/concrete_spec_integration.md:121` says the set "deselects FLS's browser tests, brand/demo-coupled tests, and slow-only tests". It describes nothing for a failing cell, so there is no documented procedure for downstream deselects. This is why First-Class-LMS invented the `for_freedom_ls/` notes convention.
- `docs/` has no mentions of `fls_internal` or `deselect`. No upgrade notes cover this. The earlier specs' `upgrade_notes.md` files do mention `settings_prod` but only for env vars.

## 6. First-Class-LMS `pyproject.toml` (the workaround)

`/home/sheena/workspace/first_class/First-Class-LMS.git/main/pyproject.toml` lines 120-157.

- `addopts` carries the standard `-m` filter plus four `--deselect` lines: the three `trusted_proxy_ip_header` tests in `deployment/tests/test_settings_defaults.py`, and `icons/tests/test_backend.py::TestDefaultIconBackendRender::test_svg_has_intrinsic_width_and_height`.
- Comment: "The deselects below are not marker-driven because the tests aren't marked fls_internal upstream (that's the fix recorded in spec_dd/for_freedom_ls/settings-defaults-tests-assert-against-the-downstream-config-package/)."
- Its explanation: Django "binds `sys.modules["config"]` to" the project's package, so the tests check the project's own `settings_prod`. They "only passed while our file matched FLS's template in this region." The project now pins `TRUSTED_PROXY_IP_HEADER = "X-Real-IP"` on purpose (plan section 5, EDGE-11), so the first two fail outright.
- The third is deselected even though it passes: "it verifies nothing", because the env value it sets equals the project's pinned literal.
- The project already named the intended upstream fix as the `fls_internal` marker, which matches answers.md.
- The `spec_dd/for_freedom_ls/...` directory it cites does not exist in the project (glob found nothing), so the note lives only in the comment.
- After this spec lands, the project drops three of the four deselects. The icons deselect stays, tracked by `spec_dd/for_freedom_ls/icon-intrinsic-size-test-assumes-the-default-icon-set/` per the project's comment.
- The four other `config.settings_prod` imports "pass only because the file still matches", so they carry no deselect and no signal of the fault today.

## 7. Roadmap and collisions

`spec_dd/1. next/roadmap.md`:

- Line 17: Bug `settings-defaults-tests-assert-against-the-downstream-config-package` (Tooling and operations).
- Line 145: "**in progress** — Settings-defaults tests check FLS's production settings template, not a concrete project's own `config.settings_prod`."
- A search of `spec_dd/1. next/` and `spec_dd/2. in progress/` turned up no other spec touching the same test files or the `fls_internal` taxonomy.
- Possibly related, not collisions: `icon-intrinsic-size-test-assumes-the-default-icon-set` (First-Class-LMS side; I found no FLS copy in this checkout) is the same ambient-config class under a different app.

## 8. Implications for the spec

- No previous attempt to undo or avoid repeating. The path is clear.
- Use per-test `@pytest.mark.fls_internal` in the mixed deployment file, with a short comment like the mail precedent.
- For the four accounts test files that do `from config import settings_base` and for `freedom_ls/base/tests/test_context_processors.py`, apply the same rule per test or per file depending on whether every test is affected.
- The idea's alternative (load by path) has no precedent here. The taxonomy docs favour marking when a test needs FLS's own repo state, and answers.md already chose that route.
- Consider adding one sentence to the `fls_internal` definition in the testing skill: tests that import or read the project's `config` package belong in the internal set. Also decide whether to add an invariant test that flags unmarked imports of `config.settings_*`. The `freedom_ls/base/tests/invariants/` directory exists as a home for such a check. This is a suggestion; nothing in the repo asks for it.

status: ok
