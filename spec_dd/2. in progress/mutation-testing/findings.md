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

## Question 2: is a parallel run safe for the database

One child is the only setup that gave stable verdicts, and it fits the go bar: a full form_engine
run took 4 hours 15 minutes 45 seconds (`one_child.txt`). Eight children finished in about an
hour, but every 8-child run turned several hundred mutants that one child kills into timeouts,
and which mutants changed between repeats. No survivor and no "no tests" verdict ever changed.

### Connections

From a `psql` call on 127.0.0.1:6543 as the dev user, before any run:

| Figure | Value |
| --- | --- |
| `max_connections` | 120 |
| `superuser_reserved_connections` | 3 |
| Rows in `pg_stat_activity` | 6 (5 background processes, 1 for the query itself) |

Each child holds one connection, so 8 children need 8 and 16 children need 16. Both are far under
120. Connection limits are not the constraint.

### The runs

Every run started from a cold `mutants/` and ran
`nice -n 19 ionice -c3 uv run mutmut run --max-children N "freedom_ls.form_engine*"`. All 2,962
form_engine mutants were checked in each.

| Run file | Children | Tests | Wall time | User + system CPU | Load before | Load after | Killed | Timeout | Survived | No tests |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `one_child.txt` | 1 | all selected | 4:15:45 | 831.98 s + 186.29 s | 1.47 2.02 3.14 | 6.56 5.94 5.09 | 2,928 | 0 | 14 | 20 |
| `eight_children_a.txt` | 8 | five transaction tests deselected | 1:13:30 | 909.02 s + 165.17 s | 6.55 5.95 5.10 | 2.03 3.14 3.38 | 2,446 | 482 | 14 | 20 |
| `eight_children_b.txt` | 8 | five transaction tests deselected | 56:58 | 809.05 s + 159.19 s | 1.71 3.03 3.35 | 1.56 2.72 3.44 | 2,524 | 404 | 14 | 20 |
| `eight_children_with_transactional.txt` | 8 | all selected | 53:18 | 805.99 s + 163.38 s | 2.02 2.78 3.45 | 0.95 0.91 1.11 | 2,556 | 372 | 14 | 20 |

The load average after the one-child run (6.56) came from other work on the machine. The run used
95% of one core during the stats phase and far less during the mutant phase.

### Verdict diffs

From `verdict_diff.py`, which prints every mutant whose status differs between two
`mutmut results --all true` dumps.

| Pair | Mutants that differ | Kind of difference |
| --- | --- | --- |
| one child vs 8 children, run a | 482 | all killed to timeout |
| one child vs 8 children, run b | 404 | all killed to timeout |
| 8 children run a vs run b | 366 | 144 killed to timeout, 222 timeout to killed |
| one child vs 8 children with the five tests included | 372 | all killed to timeout |
| 8 children run a vs with the five tests included | 432 | 161 killed to timeout, 271 timeout to killed |

The plan counts any difference as interference, so no 8-child setup is correct. The differences
are only between "killed" and "timeout". The 14 survivors are the same mutants in all four runs,
and the 20 "no tests" mutants never change. A timeout still counts as caught, so the 8-child score
is not wrong, but which mutants time out changes from run to run, and the timeout counts are not
usable as a result. The name lists come from re-running `verdict_diff.py` on any two run files.

Including the five `transaction=True` tests added nothing beyond that noise. The run with them had
the fewest timeouts (372, against 482 and 404 without them), and no mutant changed to or from
"survived". Deselecting them does not buy correctness and would drop real tests, so setup 2 is not
chosen.

The 8-child timeouts are concentrated in `models` (167, 114 and 86 in the three runs),
`conditions` (109, 113, 110) and `phone_numbers` (65, 55, 66). The cause was not isolated. Total
CPU time is about the same at 1 and 8 children (about 1,020 s against 970 to 1,075 s), and the
load average around each 8-child run was between 0.9 and 6.6, so CPU contention does not explain
it. The children share one test database, which is the likely factor, but that is not proven.

### Walking the ladder

1. One child is correct (the reference, 0 timeouts) and inside the go bar, so the ladder stops
   here. `forkserver` isolation and a per-child database pool were not tried. mutmut 3.10.0 has no
   per-child hook: `ForkRunner.submit` forks and calls `set_mutant_under_test` then `run_tests`
   with no user hook in between, `ForkServerRunner` and `SpawnRunner` have none either, and the
   config has no such key. A database pool would need a patched mutmut.
2. The estimate, made before committing to the 4-hour run. From `stats.txt`: 5:41.70 in total, of
   which mutant generation was 243.5 s and the stats phase about 64 s. From `sample.txt`: 50
   mutants picked systematically across the sorted names of every form_engine module (seeded
   offset), run at one child, gave 0.20 mutations per second. That extrapolates to
   2,962 / 0.20 = 14,810 s, about 4.1 hours. The real run took 4:15:45 including generation and
   stats, about 4:10 for the mutant phase, so the estimate was within 3%.

### Chosen setup

One child, with all selected tests and no deselects. `[tool.mutmut]` keeps its config, with a
comment saying to run with `--max-children 1` and why. The child count is a command-line option,
not a config key.

### Cost note for later questions

The 8-child runs were 3.5 to 4.3 times faster than one child, but their timeouts make their
numbers unusable until the cause is found. The go bar's "full run at 8 children" condition is
read against the one-child time of 4:15:45, which is inside 8 hours, and is a one-child measure.
Mutant generation takes about 4 minutes on every cold start.
