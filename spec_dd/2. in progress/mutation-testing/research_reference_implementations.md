# Research: reference implementations of mutmut 3 on Django

Researched 2026-12-07. Everything here was read through a fetch model that summarises pages, so
quotes are short and issue titles, dates and statuses should be re-checked on GitHub before they
go into the spec. Nothing was run against FLS.

## Summary

- Latest mutmut on PyPI is **3.10.0** (released 2026-12-02), `requires-python >=3.10`, with
  classifiers for 3.10 to 3.15. Python 3.13 is supported (3.14 support arrived in 3.4.0, 3.15 in
  3.8.0). Source: https://pypi.org/project/mutmut/ and
  https://github.com/boxed/mutmut/blob/main/HISTORY.rst
- I found **one** public Django recipe (issue #504) and no complete public `[tool.mutmut]` block
  from a Django plus pytest-django repo. The search turned up nothing else. Treat #504 as the only
  real reference, and expect the spike to work out the rest.
- The #504 recipe does **not** use pytest-django. FLS uses pytest-django, so the recipe's
  conftest bootstrap probably does not apply as written.
- Config key names changed in 3.6.0. Older examples (the #456 thread, the #504 snippet's
  `paths_to_mutate`) use deprecated names.

## Version and config history (HISTORY.rst)

| Version | Relevant change |
|---|---|
| 3.4.0 | Python 3.14. Adds `pytest_add_cli_args`, `mutate_only_covered_lines`. |
| 3.5.0 | `type_check_command` filtering. |
| 3.6.0 | `paths_to_mutate` renamed `source_paths`. `tests_dir` deprecated for `pytest_add_cli_args_test_selection`. Adds `only_mutate`, `do_not_mutate_patterns`. |
| 3.7.0 | Per-function source hashing and cross-call dependency tracking. Adds `cache_invalidation_exclude`, `use_git_change_detection`. `runner` ignored. |
| 3.8.0 | `process_isolation` config with a `forkserver` strategy. Python 3.15. |
| 3.9.0 | `spawn` isolation mode. Adds `mutants_dir`, `disable_mutation_types`, `preload_modules`. |
| 3.10.0 | Adds `pytest_add_cli_args_clean_run` and `pytest_add_cli_args_stats_run`. |
| unreleased | `sys.monitoring` line-level test selection on Python 3.12+. |

The unreleased entry matters: `research_mutation_testing.md` section 2 says line-level selection
applies on 3.12+. Confirm which released version actually contains it before relying on it.

The docs (https://mutmut.readthedocs.io/en/latest/) describe these options:

- `source_paths = [ "src/" ]`
- `also_copy`: "extra files the full test suite needs", for example `iommi/snapshots/` and
  `conftest.py`
- `pytest_add_cli_args_test_selection = ["-m", "not fail", "-k", "test_include"]`,
  `pytest_add_cli_args = ["-p", "no:some_plugin"]`, plus `_clean_run` and `_stats_run`
- `do_not_mutate`, with a pattern such as `*__tests.py`; `only_mutate` beside it;
  `do_not_mutate_patterns` takes regexes on source lines
- `mutate_only_covered_lines=true` (default false; uses coverage.py)
- `mutants_dir` (default `mutants/`), `forkserver_warmup` (`"collect"`, `"import"` or `"none"`)

The docs do not mention Django, `PYTHONPATH` or `DJANGO_SETTINGS_MODULE`. The docs page did not
list `hot_fork_warmup` or `max_children` (the latter exists as a `--max-children` CLI flag per
#545).

## Issue #504: "Using mutmut with Django: a working recipe (conftest + pyproject)"

https://github.com/boxed/mutmut/issues/504. Open. Opened 2026-04-20 by willianantunes. Its title
also says it "closes the gap in #456".

The author's approach, as summarised (the fetch could not give verbatim text):

- **Problem.** Django's test setup assumes `manage.py test`, whereas mutmut calls `pytest.main()`,
  sometimes several times per process. Narrowing the mutate paths also breaks type checking of
  imports between modules.
- **Root `conftest.py`.** Calls `django.setup()` and creates the test database with
  `keepdb=True`. It guards against repeated setup by checking Django's `_TestState` class, not a
  module-level flag, because pytest re-imports conftests between runs. It does not use
  pytest-django.
- **`[tool.mutmut]`** (key names as the author wrote them, so pre-3.6):

```toml
[tool.mutmut]
paths_to_mutate = ["onsen"]   # whole app, so the type checker resolves imports
also_copy = ["conftest.py"]   # ship the conftest into mutants/
pytest_add_cli_args_test_selection = [ ... ]   # limit collection to one test file
type_check_command = ...      # pyrefly check --output-format=json
debug = false                 # true to diagnose bootstrap failures
```

- **Run command.** `mutmut run <glob for the target module>`: the whole tree is generated but
  only that module's mutants run.
- **`--noinput`.** The kept test database needs `--noinput` on `manage.py test` or it prompts and
  hangs in CI or Docker.
- **Result.** A ~600-line service module: 157 mutants, 103 killed, 27 caught by the type checker,
  27 survived (82.8% effective). Survivors were mostly logger-argument mutants. FLS has a "no
  logging" convention, so this noise may be smaller here.

Maintainer replies:

- Otto-AA (collaborator): no built-in one-time bootstrap hook exists yet. Renamed
  `paths_to_mutate` to `source_paths` and added `only_mutate` (PR #505, main branch only at the
  time). Suggested linking to the issue from the docs rather than adding a Django section.
- nicklafleur (collaborator): pointed to PR #510 and its `hot_fork_warmup=import` setting as a
  possible alternative to the conftest approach. Not verified whether #510 has merged; the
  3.8.0 and 3.10.0 changelog entries mention `forkserver` and `forkserver_warmup`, which look like
  the released form.

What this means for FLS: the recipe's `keepdb=True` plus own-conftest bootstrap is a way around
pytest-django. With pytest-django already present, the first thing to try is plain
`DJANGO_SETTINGS_MODULE` in the pytest config that gets copied into `mutants/`, then add
`also_copy` for whatever is missing. The spike must test this; no public source shows it working.

## Issue #456: "Mutation testing doesn't work with Django app structure - import path issues ?"

https://github.com/boxed/mutmut/issues/456. Open, opened 2025-12-23 by arihantdaga. mutmut 3.4.0,
Python 3.11, Django 4.2. Title was edited from a narrower original.

- Layout: source in `kiosk/services/`, tests in `kiosk/tests/`.
- Failure 1: relative `paths_to_mutate` and `tests_dir` gave "file or directory not found",
  because pytest runs inside `mutants/` where `kiosk/tests/` was not copied.
- Failure 2: `tests_dir=../kiosk/tests/...` ran tests (64 passed) but mutmut stopped because the
  selected tests covered no mutated code. Adding `__init__.py` files via `also_copy` did not help.
- Otto-AA's answer (2025-12-23): `paths_to_mutate` must cover all source needed, not only the
  file to mutate; use `paths_to_mutate=kiosk/` with `tests_dir` empty; run
  `mutmut run kiosk.services.kiosk_payment_service*`. mutmut copies source and tests into
  `mutants/` and runs pytest in that copy. He referred to #414.
- No confirmed fix from the reporter. For FLS the same advice reads: `source_paths` should be
  the whole `freedom_ls/` (not just `form_engine`), and narrow with the run glob
  `mutmut run "freedom_ls.form_engine*"`.

## Issue #486: "mutmut v3 copies source to temp dir, breaking editable-install imports"

https://github.com/boxed/mutmut/issues/486. Open, opened 2026-03-29 by dirkenglund. mutmut 3.5.0,
Python 3.11, `src/` layout.

- Reporter: after `pip install -e .`, `ModuleNotFoundError: No module named 'my_project'`. Fears
  the editable install's `.pth` points at the original `src/`, so original unmutated code could
  be imported and give false "survived" results.
- Reporter ran `mutmut run --paths-to-mutate ...`, a mutmut 2 style flag. boxed asked whether
  plain `mutmut run` behaves differently. Otto-AA (2026-04-04) could not reproduce and asked for
  a minimal repo. No resolution.
- A later comment (raschmitt, 2026-05-08) reports a separate crash in `copy_src_dir` on GitHub
  Actions: a systemd socket file raised `FileNotFoundError`. Workaround: pin `mutmut==2.5.1`.
  Otto-AA pointed to a `filter-is-file` fix (PR #517), status not verified.
- Risk for FLS: if `freedom_ls` is installed editable (check `uv pip show`), imports could resolve
  to the original tree. The spike should verify that a deliberately broken mutant is killed,
  proving `mutants/` is the code under test. FLS's `copy_src_dir` also sees many files (worktrees,
  media, sockets), so non-regular files in the copied tree are worth checking.

## Issue #474: "Support parallel tests with external database"

https://github.com/boxed/mutmut/issues/474. Open, label `enhancement`. Opened 2026-02-28 by
Otto-AA; comments to 2026-09-03.

- Otto-AA wants xdist-like parallelism for integration tests on a shared Postgres, where each
  worker needs its own database. Obstacle: mutmut does not run session fixtures once per worker.
  Proposal: persistent worker processes that each set up fixtures, then fork per mutant.
- nicklafleur (2026-04-27): working on new forking strategies in draft PR #510, built on a
  `MutantRunner` abstraction, which "could fairly easily add a new run mode" for this case.
  2026-09-03: rebasing, aiming to merge the first part.
- willianantunes-jsm (community): batched worker approach, N long-lived workers each running many
  mutants. Reported about 2 hours down to about 14 minutes on a 938-mutant project, with verdicts
  matching fork-per-mutant. Shared a gist (URL not captured) and offered to port it after #510
  lands.
- For FLS this is directly relevant to the database-safety question, and it is the closest thing
  to a worked per-worker-database design. It is not released.

## Issue #545: "Per-mutant timeout budget is parallelism-blind ..."

https://github.com/boxed/mutmut/issues/545. Open, opened 2026-07-31 by JonasPammerWork. No
maintainer reply captured.

- The per-mutant timeout comes from a solo-run estimate, but `mutmut run` defaults to one child
  per core, so children contend for database and CPU.
- Their Django/Postgres suite on a 6-core runner: default run produced **616 timeout verdicts**
  attributed to contention. With `--max-children 2`: 366 timeouts, about 96.7% of scored mutants
  killed (so 2 children still timed out a lot).
- Cached timeout verdicts are replayed as final results when a run resumes, even if child count
  changed.
- Suggested: scale deadline by child count, re-measure baseline at configured parallelism, expose
  the timeout multiplier (linked to closed #492), or document lower parallelism for DB-bound
  suites.
- Matches the answers file: the spike caps at about half the cores. It should also clear cached
  timeout results when comparing runs at different widths.

## Other public examples

- `sjktools/repoutils` PR #170 (https://github.com/sjktools/repoutils/pull/170): not Django, but
  a real mutmut 3 setup with useful facts. It states mutmut 3.x "copies only src/, tests/,
  pyproject.toml, and uv.lock into mutants/ by default and runs pytest with cwd=mutants/", so
  anything else a test reads (here `.github/`, `README.md`, `justfile`) goes in `also_copy`. Its
  `pytest_add_cli_args = ["-n", "0"]` exists because pyproject sets `addopts = "-n auto"` and
  mutmut collects stats in-process through a pytest plugin. It uses
  `pytest_add_cli_args_test_selection` to skip one test that runs `uv build`.
  FLS implication: check FLS's `addopts` (xdist `-n`, `--reuse-db`, coverage) and neutralise
  anything that conflicts with in-process stats collection.
- `endavis/pyproject-template` issue #839
  (https://github.com/endavis/pyproject-template/issues/839): documents the 3.7.0 key
  deprecations (`paths_to_mutate`, `tests_dir`, `runner`). Useful only for key names.
- pytest-gremlins Django cookbook (https://pytest-gremlins.readthedocs.io/en/latest/cookbook/django/):
  a different tool, so not a mutmut reference. Only shows `DJANGO_SETTINGS_MODULE` under
  `[tool.pytest.ini_options]`.
- pytest-django settings precedence (https://pytest-django.readthedocs.io/en/stable/configuring_django.html):
  `--ds` option, then `DJANGO_SETTINGS_MODULE` env var, then ini file. This is why copying
  `pyproject.toml` (copied by default since 3.2.3) into `mutants/` should carry the settings
  module across, if FLS sets it in `[tool.pytest.ini_options]`. Check where FLS sets it.

## Gaps and what the spike has to establish

1. No public pytest-django plus mutmut 3 `[tool.mutmut]` block was found. Starting point from
   the evidence, to be tested, not a known-good config:
   - `source_paths = ["freedom_ls/"]` (whole package, per Otto-AA in #456), plus `config/` if
     the settings module must import from `mutants/`.
   - `also_copy` for the root conftest, any `conftest.py` files outside copied dirs, and files
     tests read at runtime (fixtures, templates if tests render them).
   - `pytest_add_cli_args_test_selection` to select form_engine tests and exclude playwright,
     invariant and `transaction=True` tests by marker or `--ignore`.
   - `do_not_mutate` for migrations, `tests`, `conftest` and anything Playwright.
   - Run: `mutmut run "freedom_ls.form_engine*" --max-children N`.
2. Whether the editable install shadows `mutants/` (#486) and whether pytest runs with the
   `mutants/` root first on `sys.path`.
3. Whether released 3.10.0 includes the `sys.monitoring` line-level selection (HISTORY lists it
   as unreleased).
4. Whether `forkserver_warmup`/`process_isolation = forkserver` (3.8.0+) gives a safe route
   around forked database connections; the docs page fetched only named `forkserver_warmup`.

## Sources

- https://github.com/boxed/mutmut/issues/504
- https://github.com/boxed/mutmut/issues/456
- https://github.com/boxed/mutmut/issues/486
- https://github.com/boxed/mutmut/issues/474
- https://github.com/boxed/mutmut/issues/545
- https://github.com/boxed/mutmut/blob/main/HISTORY.rst
- https://mutmut.readthedocs.io/en/latest/
- https://pypi.org/project/mutmut/
- https://github.com/sjktools/repoutils/pull/170
- https://github.com/endavis/pyproject-template/issues/839
- https://pytest-django.readthedocs.io/en/stable/configuring_django.html
- https://pytest-gremlins.readthedocs.io/en/latest/cookbook/django/

status: ok
