# Research: known complaints (marking config-reaching tests `fls_internal`)

Source: repo evidence plus general pytest experience. No web search was run, so there are no URLs. The pytest marker and `-m` behaviour below is standard documented pytest behaviour (https://docs.pytest.org/en/stable/how-to/mark.html).

## 1. Confirmed: `fls_internal` tests DO run in FLS's own repo

- `pyproject.toml:97` `addopts = "--strict-markers -m 'not ci_only and not weasyprint and not dev_tooling' ..."`. `fls_internal` is not in the exclusion expression.
- `pyproject.toml:101` registers it: "fls_internal: marks tests that only pass under FLS's own settings, theme, branding or demo content (not portable to a concrete downstream)".
- `.github/workflows/tests.yml:25-26,119,198`: `UNIT_MARKERS: not playwright`, `BROWSER_MARKERS: playwright`, so CI unit shards run `-m "not playwright"`. That includes `fls_internal`.
- `claude_plugins/fls-dev/skills/testing/SKILL.md:109`: "`uv run pytest` runs `not ci_only and not weasyprint and not dev_tooling` ... It includes `playwright` and `fls_internal`: that is FLS regression testing."
- SKILL.md:131 gives the downstream run: `-m "not playwright and not fls_internal and not ci_only and not weasyprint and not dev_tooling"`. Exclusion is opt-in on the downstream side only.
- Tier selection (`[tool.test_tiers] markers = "not ci_only and not weasyprint"`, pyproject:135) also keeps `fls_internal`.
- Result: marking cannot silently drop these tests in FLS's own run. The "never runs anywhere" failure mode does not apply, as long as nobody adds `fls_internal` to the exclusions in `addopts`, `UNIT_MARKERS` or the tiers.
- Sharding: CI uses `-m "not playwright"` as the marker filter for the unit shards. A new default exclusion would drop the tests from CI too.

## 2. Marker-based exclusion: common complaints

- **Silent loss of coverage downstream.** The excluded tests no longer guard the concrete project's `settings_prod`. Today they only do so by accident, passing while the project's file matches FLS's. They check lines like `TRUSTED_PROXY_IP_HEADER` and the env override. First-Class-LMS needs the opposite (`X-Real-IP`), so the check was already wrong for it.
  - What is lost: a concrete project's prod settings are no longer checked for a trusted-proxy header, secure cookies and the like.
  - Mitigation: the project owns its own settings tests, or FLS later adds a portable contract check that takes the settings module as input.
  - Spec should say plainly that this protection moves to the downstream project.
- **Marker drift.** A new test that does `from config import ...` or `importlib.import_module("config.*")` gets no marker and fails again downstream. Nothing enforces the marker. Mitigations: an invariant test that greps portable test files for top-level `config` imports and requires `fls_internal`, or a conftest hook.
- **Known extra candidate.** `freedom_ls/base/tests/components/test_panel_reference_base.py:109` does `importlib.import_module("config.urls")` and reloads it. It is not in answers.md's list, and the "every test with the same fault" scope covers it. Check whether it is already marked.
- **Collection-time imports still run.** `-m` and `--deselect` filter after collection. A module-level `from config import settings_base` (accounts `test_views.py:30`, `test_forms.py:23`, `test_allauth_pages.py:28`, `test_actions.py:17`) still executes in a downstream project and can raise at collection. A collection error fails the whole run, not just that test. In a concrete project `config` resolves to the project's package, so the import may fail if the name is missing (`settings_base`). Fix: move the import inside the test or fixture, or use `pytest.importorskip`. A file-level `pytestmark` marks tests but does not stop the import.
- **File-level vs per-test mark.** SKILL.md:134 says to prefer per-test marks in mixed files and to "reach for `fls_internal` last". It prefers de-branding or pinning the input first. This spec chose marking by decision (answers.md). The skill's guidance is the counter-argument, and the spec should record why marking wins here.
- **Typos and unregistered markers.** `--strict-markers` is on (pyproject:97), so a typo fails loudly. That is good, but a downstream project with its own `pyproject.toml` must register `fls_internal` itself or its strict run errors.

## 3. Vendored/upstream suites run downstream: common complaints

- **Growing `--deselect` lists.** First-Class-LMS already carries three `--deselect` lines in `addopts` for this fault (see idea.md). Each is a node ID, so renaming or moving the test silently breaks the deselect and the test returns. Pytest does not error on a deselect that matches nothing.
- **Stale deselects.** After the upstream fix, the lines linger and hide tests that now work. The idea says the project drops them once FLS ships. The spec should list this as a follow-up in First-Class-LMS: remove the three deselects and run `-m "not fls_internal"`.
- **Brittle host coupling.** Tests that assert exact values of the host project's settings, brand, theme or demo content fail on every deliberate project choice. They fail for the wrong reason, and the usual fix is a downstream workaround.
- **Marker versus deselect.** The marker is the better fix because the exclusion is declared upstream, next to the test, and survives renames. Downstream needs one `-m` expression instead of per-test IDs.
- **Four other tests.** The idea notes that the other four `config.settings_prod` tests "pass only because the project's file still matches". That is a latent failure, not a current one, and the marker removes it.

## 4. Suggested guards for the spec

- Add an invariant test that no unmarked test module imports top-level `config` (covers drift).
- Keep `fls_internal` out of every default `-m` expression (confirmed true today).
- Document in the testing skill that "reaches `config`" is a valid `fls_internal` reason.

status: ok
