# Findings: mutmut 3 on form_engine

## Question 1: does it run

Yes, with one config addition the plan did not list: `"manage.py"` in `also_copy`. No
application code was edited.

### The manage.py workaround

The first cold run took 3:56 and reported 0.00 mutations per second, with all 2,963 mutants
marked "no tests". The stats phase had passed 2,824 tests, but `mutmut-stats.json` held hits for
only 5 functions, all in `freedom_ls/tests/`, and none for form_engine. The tests had imported the
unmutated `freedom_ls` from the worktree root.

The cause is pytest-django's `django_find_project`. It walks up from the test paths to the first
`manage.py` and puts that directory first on `sys.path`. `mutants/` had no `manage.py`, so it found
the worktree root. mutmut's own "no hits match" guard did not fire, because the 5
`freedom_ls.tests` hits matched mutant keys.

With `manage.py` copied, a cold start recorded hits for 409 functions and mutants were killed.

### Config keys against mutmut 3.10.0

Checked against `_load_config` and `Config` in mutmut 3.10.0's `configuration.py`.

- All five keys the plan uses exist under the same names: `source_paths`, `do_not_mutate`,
  `also_copy`, `pytest_add_cli_args`, `pytest_add_cli_args_test_selection`. No renames.
- `do_not_mutate` patterns must end in `*` or `.py`, or mutmut warns. All four entries do.
- mutmut adds `tests/`, `setup.cfg`, `pyproject.toml`, `uv.lock` and the other lock files to
  `also_copy` itself.
- `also_copy` uses `shutil.copy2` for single files, so `.git` and `manage.py` copy with no
  workaround. A missing path is skipped silently.
- Other 3.10.0 keys later questions may use: `disable_mutation_types`, `process_isolation`,
  `forkserver_warmup`, `pytest_add_cli_args_clean_run`, `pytest_add_cli_args_stats_run`,
  `timeout_multiplier`, `timeout_constant`, `max_stack_depth`, `mutate_only_covered_lines`.

### What gets mutated

- `source_paths = ["freedom_ls/"]` mutates all 740 files (1,010 ignored). Generation took 58 s.
  The `"freedom_ls.form_engine*"` argument only selects which mutants run.
- `factories.py` is test support code, so it is left unmutated.
- `freedom_ls/tests/*` (shared test helpers) is not matched by `freedom_ls/*/tests/*`, so those
  helpers are mutated. They are not form_engine mutants and the form_engine selection never runs
  them.

### themes/, static/ and node_modules/

No selected test needs them. All 2,824 selected tests passed in the stats phase with no links in
`mutants/`.

### First run

From `first_run.txt`. Command:
`nice -n 19 ionice -c3 uv run mutmut run --max-children 8 "freedom_ls.form_engine*"`, cold start.
The run was stopped with SIGINT before the end, so it is not a measured full run.

| Figure | Value |
| --- | --- |
| Wall time | 31:54.60 |
| User + system CPU | 777.62 s + 147.77 s |
| Average CPU | 48% of one core |
| Load before | 3.97 6.08 5.82 |
| Load after | 3.73 4.54 4.65 |
| form_engine mutants | 2,962 |
| Killed | 2,144 |
| Timeout | 407 |
| Survived | 14 |
| No tests | 20 |
| Not checked (stopped) | 377 |
| Stats phase, mutmut CPU time | 56.4 s over 2,824 tests |

407 timeouts out of 2,585 checked mutants is high. At least some come from load:
`shuffle_with_locks` mutant 1 timed out in the 8-child run and was killed when run alone.
`conditions.x_served_path` alone had 92 timeouts. Question 5 counts how many come from load.

### Proof that mutants/ is the code under test

From `mutants/`, with `../.venv/bin/python`:

```
/home/sheena/workspace/lms/freedom-ls-worktrees/mutation-testing/mutants/freedom_ls/form_engine/scoring.py
test_db_mutation_testing
```

This check alone is not enough. It passed in a clean interpreter while the pytest session still
imported the wrong copy. The trampoline hit count in `mutmut-stats.json` (409 functions with
`manage.py` copied, 5 without) is the check that shows the test session uses the mutated copy.

### Known-bad mutant

`freedom_ls.form_engine.scoring.x_is_quiz_answer_correct__mutmut_6` flips `o.correct is False` to
`o.correct is True` in `forbidden`, so an incorrect option no longer disqualifies an answer.
`mutmut show` prints exactly that diff. `mutmut run` on that name reports it killed, and
`mutmut results` lists it as `killed`.

All 12 non-timeout `scoring.py` mutants were killed. The other 8, in `evaluate_quiz_answers`,
timed out under load.

### PEP 695 generics and slotted dataclasses

- `shuffle_with_locks[T]`: 16 mutants, all timed out in the 8-child run. Mutant 1 run alone was
  killed (`free_positions = None`), so the timeouts are not an import or collection error.
- `_drawn_units[T]`: 17 mutants, not checked in the stopped run. Run alone with
  `mutmut run "freedom_ls.form_engine.served_paper.x__drawn_units*"`, all 17 were killed.
- `page_flow.py`: 160 mutants. `page_at`, `resolve_page`, `off_path_landing`, `submit_page` and
  `page_context` were killed, with 1 timeout each in `off_path_landing` and `submit_page`.
  `render_form_page` has 19 mutants with no tests. No collection or import error.
- `CurrentPage` and `PageSubmission` (frozen, slotted) import and run.
- mutmut skips `@property` methods, because they break the trampoline signature (a comment in
  `mutmut/mutation/file_mutation.py` says so). `CurrentPage.questions`, `position`,
  `total_pages` and `PageSubmission.accepted` get no mutants.
- No function with a PEP 695 signature was skipped or broken.

### Hygiene with mutants/ present

- `git status --porcelain` shows only `.gitignore`, `pyproject.toml` and `uv.lock`. Nothing under
  `mutants/`.
- `uv run mypy .` reports `Success: no issues found in 1657 source files`. With the `"mutants/"`
  exclude removed it checked 3,306 files and reported 150,947 errors in 474 files, so the exclude
  is needed.
- `pytest --collect-only -q --no-cov` collects 19,697 of 21,099 (1,402 deselected) with
  `mutants/` present, and the same count with it moved away.
- `generate_app_map.py --check` exits 0 with no changes.
- The pre-commit `mypy` hook type-checks `mutants/` and fails with thousands of errors whenever
  the `"mutants/"` exclude is not in the committed `pyproject.toml`. pre-commit stashes unstaged
  changes before it runs, so a commit made while the exclude is still an unstaged edit fails.
- Full default suite through `run_tests.sh`: 19,694 passed, 2 skipped, 1 failed in 34:01 with `mutants/` present. The one failure,
  `test_an_append_does_not_reset_the_expiry_to_the_full_window` in referral_tracking, was a
  clock-tick flake unrelated to `mutants/`; it is fixed on this branch.

### Dependency note

`uv add --dev mutmut==3.10.0` bumped `click` from 8.3.2 and added libcst, linkify-it-py,
mdit-py-plugins, pyyaml-ft, setproctitle and textual. The environment sets `UV_NO_SYNC=1`, so
`uv run` does not install them. Run `uv sync --all-extras` once after pulling.
