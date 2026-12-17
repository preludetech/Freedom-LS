# Research: ux_patterns (developer experience only)

No end-user UI. The "users" are FLS developers and concrete-project developers.

## 1. How a marker and its reason read

Existing FLS convention (`claude_plugins/fls-dev/resources/testing.md` lines 32-34 and `Skill(fls-dev:testing)`):
- "Reach for `fls_internal` last": de-brand or pin the input first; mark only when the test depends on FLS's own repo, brand or demo state.
- "Scoping the marker": file-level `pytestmark = pytest.mark.fls_internal` only when every test in the file is coupled. In a mixed file, mark the individual tests.

Existing examples:
- Per-test with a reason comment above the decorator (the only `config.settings_prod` precedent), `freedom_ls/mail/tests/test_settings_defaults.py:12-14`:
  ```
  # A downstream project's own settings_prod may keep SMTP as its default, so only
  # FLS's settings make this promise.
  @pytest.mark.fls_internal
  def test_prod_settings_queue_email_when_no_backend_is_set(
  ```
  Note: the second test in that file (`test_prod_settings_let_a_deployment_send_through_smtp_directly`, line 30) imports the same `config.settings_prod` and is NOT marked. This is the gap the spec closes.
- Module-level, with the reason in the module docstring: `freedom_ls/blog/tests/demo_content/test_articles.py:3` says "Marked `fls_internal`: it reads `demo_content/`, which only this repo ships." followed by `pytestmark = pytest.mark.fls_internal` (line 17). Invariant files use a bare `pytestmark`.
- Wholly-marked file in `freedom_ls/deployment/tests/test_settings_defaults.py`: `grep fls_internal` finds no marker today. If all seven tests there reach `config.settings_prod`, a module-level `pytestmark` with a docstring reason fits the "every test coupled" rule. If the file has any portable test, mark per test.

Readability pattern to follow: state the reason in terms of the cause ("imports the top-level `config` package, which is the concrete project's own package downstream"), not the effect ("fails downstream"). Put it where the marker is: docstring line for module-level, comment line directly above for per-test.

Marker description (`pyproject.toml` line 101, shown by `pytest --markers`): "marks tests that only pass under FLS's own settings, theme, branding or demo content (not portable to a concrete downstream)". It already covers this case; "settings" is the matching word. No edit is needed, though "or the top-level `config` package" could be added if the spec wants it discoverable. `--strict-markers` is on (addopts), so a typo in the marker name errors at collection.

## 2. What a developer sees when a guard test fails

A guard (an unmarked test that imports or reads top-level `config`) is not in the repo yet. Good failure-message pattern: name the file, the line, the cause and the fix in one assertion message. Sketch:

```
freedom_ls/accounts/tests/test_forms.py:12 imports top-level `config` but the test is not marked `fls_internal`.
In a concrete project `config` is the project's own package, so this test checks the project, not FLS.
Fix: mark it `@pytest.mark.fls_internal` (see Skill(fls-dev:testing), "Scoping the marker"), or stop importing `config`.
```

Collect all offenders into one list and fail once (assert on the full list), so one run shows every fix needed rather than one per run. Existing invariant tests under `freedom_ls/base/tests/invariants/` (themselves `fls_internal`) are the natural home; the guard must itself be `fls_internal` since it scans FLS's source tree.

## 3. How a downstream developer learns a `--deselect` can be dropped

This repo's mechanism is `upgrade_notes.md` in the spec dir, authored by `claude_plugins/fls-dev/commands/update_upgrade_notes.md`. Format (schema, lines 20-46): YAML frontmatter flags (`requires_migrations`, `requires_template_review`, `requires_settings_change` + `changed_settings`, `requires_package_upgrade`, `requires_npm_install`, `requires_tailwind_rebuild`; unused flags `false`, unused lists `[]`), then:
```
# Upgrade notes: <spec-name>
## Breaking changes
<prose, or "None">
## Manual steps
<prose, or "None">
```
Rules: facts only; every name must resolve against the tree (step 4); "no action needed" when nothing to do. No flag fits a test-selection change, so this belongs in prose.

Pattern: put it under "Manual steps", naming each test id verbatim and the file to edit, e.g. "Remove the three `--deselect` lines for `freedom_ls/deployment/tests/test_settings_defaults.py::test_prod_settings_...` from `pyproject.toml` `addopts`; the tests now carry `fls_internal` and your gate's `-m "not ... fls_internal ..."` filter already leaves them out." "Breaking changes: None". Say that leaving the deselects in place is harmless (next section), so the step is optional cleanup. The downstream gate filter is in `claude_plugins/fls-dev/resources/concrete_spec_integration.md:124`: `-m "not playwright and not fls_internal and not ci_only and not weasyprint and not dev_tooling"`.

## 4. pytest behaviour with a stale `--deselect`

Core pytest does not warn or error on a `--deselect` value that matches nothing. In `_pytest/main.py` (`pytest_collection_modifyitems`), it builds `deselect_prefixes = tuple(config.getoption("deselect") or [])`, then deselects items where `colitem.nodeid.startswith(deselect_prefixes)`; the `pytest_deselected` hook fires only if something matched. An unmatched prefix is silently ignored (confirmed by reading source; the docs do not state it). Also note it is a prefix match, so `--deselect file.py::test_a` also deselects `test_ab`.
Consequences for the spec: a project that keeps its three `--deselect` lines after the fix sees no failure and no warning, so only the upgrade note tells it they are dead. Only the third-party `pytest-select` plugin warns on missing ids (and has `--select-fail-on-missing`); it is not core behaviour.

## Sources
- https://raw.githubusercontent.com/pytest-dev/pytest/main/src/_pytest/main.py (deselect logic)
- https://docs.pytest.org/en/9.0.x/example/pythoncollection.html (`--deselect` usage, no mention of unmatched ids)
- https://git.tdem.in/ulope/pytest-select (third-party plugin that does warn on missing ids)
- Repo: `claude_plugins/fls-dev/commands/update_upgrade_notes.md`, `claude_plugins/fls-dev/resources/testing.md`, `pyproject.toml` lines 97-103.

status: ok
