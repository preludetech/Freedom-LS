# Findings: mutmut 3 on form_engine

## Summary

Verdict: go. mutmut 3.10.0 runs on form_engine at one child, a full run takes about 4 hours, a
re-run takes 1 to 2 minutes, and 13 of the 14 survivors were real test gaps, now closed.

1. **Does it run?** Yes, once `manage.py` is in `also_copy`. Without it the tests silently import
   the unmutated code.
2. **Is the database safe?** Only at one child. At 8 and 16 children, 153 to 482 mutants that one
   child kills time out instead, and which ones changes from run to run. Survivors never change.
3. **What does it cost?** 4:10:54 for a cold full run at one child, 1:12 for a no-change re-run,
   2:12 after a one-function change. Re-runs are incremental only with `only_mutate` scoping and no
   mutant argument.
4. **Is the signal useful?** Yes. 13 of 14 survivors were real gaps, almost all error messages
   checked by fragment rather than in full. The five logic modules had no survivors.
5. **What gets in the way?** The child-count timeouts (upstream #545), the `manage.py` import
   trap, test edits resetting unrelated verdicts, and cached verdicts that ignore changed callees
   (#597, #657).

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

## Question 3: what a run costs, in full and incrementally

A full form_engine run takes 4 hours 10 minutes 54 seconds at one child (`first_full_run.txt`). A
re-run with nothing changed takes 1 minute 12 seconds (`no_change.txt`), and a re-run after
changing one function takes 2 minutes 12 seconds (`one_function_change.txt`). Both re-runs depend
on scoping mutation to form_engine in config. Without that, a re-run is not incremental.

### Two corrections to the plan's assumptions

1. **A mutant argument forces a re-run.** In mutmut 3.10.0, `_run` skips a mutant that already has
   a verdict only when no mutant name was given
   (`if not mutant_names and result is not None: continue`). Any name on the command line,
   including a glob such as `"freedom_ls.form_engine*"`, re-tests every mutant it matches.
   Re-running with that argument re-tests all 2,962 mutants (about 4 hours) whatever the cache
   holds. The earlier runs used the glob and were correct as cold runs. Incremental runs must be
   started with no argument.
2. **Without scoping, a no-argument run tests other apps.** Before scoping, `mutants/` held 81,851
   mutants outside form_engine with no verdict. 2,641 of them have tests, because form_engine
   tests reach functions in other apps. A plain `mutmut run` would have tested those too.

The fix is `only_mutate = ["freedom_ls/form_engine/*"]` in `[tool.mutmut]`. `do_not_mutate` could
not do it: it is matched with `fnmatch`, where `*` also matches `/` and there is no negation, so
it would need one pattern per other app and would break when an app is added. mutmut combines
`only_mutate` with the `do_not_mutate` entries ("included and not ignored"). After generation only
form_engine had mutants (31 files mutated, 1,719 ignored, 2,962 mutants), and generation took
7.4 s instead of 243.5 s (`first_full_run.txt`, `stats.txt`).

### Cost table

All runs use `nice -n 19 ionice -c3 uv run mutmut run --max-children 1` with no mutant argument,
except the 16-child row, which ran without `nice` or `ionice`. CPU is user plus system from
`/usr/bin/time -v`.

| Phase | Run file | Children | Wall time | CPU | Load at start | Load at end | Mutants tested |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Stats phase (243.5 s of it generation) | `stats.txt` | 1 | 5:41.70 | 317.96 s + 7.97 s | 3.30 4.04 4.35 | 2.57 3.12 3.85 | 1 |
| First full run, cold | `first_full_run.txt` | 1 | 4:10:54 | 561.37 s + 143.35 s | 1.46 1.26 1.18 | 5.87 5.53 6.03 | 2,962 |
| No change | `no_change.txt` | 1 | 1:11.53 | 54.64 s + 4.27 s | 5.57 5.48 6.00 | 5.09 5.41 5.94 | 0 |
| One function changed | `one_function_change.txt` | 1 | 2:11.80 | 55.75 s + 4.62 s | 6.29 5.65 6.02 | 6.96 6.09 6.13 | 12 |
| 16 children, cold | `sixteen_children.txt` | 16 | 7:48.93 | 685.41 s + 143.28 s | 5.67 3.71 4.02 | 3.04 5.45 4.97 | 2,962 |

- **Stats phase.** `stats.txt` comes from an earlier cold start, with generation done before the
  `only_mutate` scoping. The new full run's output does not separate the stats phase. mutmut's
  own CPU figure for stats collection is 43.4 s over 2,824 tests (`stats_time` in
  `mutants/mutmut-stats.json`, recorded in `tests_per_mutant.txt`).
- **Reproducibility.** The scoped first full run reproduced the unscoped `one_child.txt` run
  exactly: `verdict_diff.py one_child.txt first_full_run.txt` reports 0 of 2,962 differ (2,928
  killed, 14 survived, 20 no tests).
- **Incremental re-runs.** Both print "Warning: 1 dependency file(s) changed since the last full
  run: pyproject.toml". mutmut keeps cached results in that case by default, so the warning did
  not change what was re-tested. The one-function change renamed a local (`forbidden` to
  `disallowed`) in `is_quiz_answer_correct`. The run re-tested that function's 12 mutants and
  the counts stayed the same. `scoring.py` was restored with `git checkout`.
- **Fixed cost of a re-run.** Generation takes under 1 s on an unchanged tree. mutmut then lists
  all tests and runs the clean tests, about a minute of fixed cost. The changed function's
  mutants add about a minute.
- **Wall time depends on load.** Other work kept the load between 1.2 and 7 during every phase.
  The first full run used 704.7 s of CPU over 15,054 s of wall time, 4% of one core under `nice`.
  It was waiting on other work on the machine, not on its own CPU.

### Sixteen children against one and eight

- The machine never got quiet. The run waited the full 2 hours (08:40 to 10:40) without the load
  going under 2 on all three figures, and started at 5.67 3.71 4.02. Treat it as a caveat run.
- It finished in 7:48.93, 32 times faster than one child, at 8.81 mutations per second against
  0.20. It ran without `nice` or `ionice` and the one-child run with them, so part of the gap is
  priority.
- It gave 2,775 killed, 153 timeout, 14 survived, 20 no tests. All 153 differences from the
  one-child run are "killed" to "timeout" (`verdict_diff.py first_full_run.txt
  sixteen_children.txt`): 53 in `phone_numbers`, 45 in `models`, 17 in `paging`, 12 in
  `typed_answers`, 9 in `declarations`, 6 in `queries`, 3 in `conditions`, 2 in `sitting_locks`.
  No survivor or no-tests verdict changed.
- The 8-child runs under `nice` gave 372 to 482 timeouts. The 16-child run without `nice` gave
  153. That fits CPU priority being part of the cause, but the runs differ in other ways too, so
  it is not proof.
- The 153 timed-out mutants were then re-run at one child, so `mutants/` again matches
  `first_full_run.txt`. That restore run was not measured.

### Tests per mutant

From `mutants/mutmut-stats.json` after the first full run (`tests_per_mutant.txt`). Selection is
per function, so every mutant of a function gets the same tests.

| Module | Mutants | Killed | Survived | No tests | Median tests | p95 tests | Max tests | Selected-test seconds |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `scoring` | 20 | 20 | 0 | 0 | 56 | 56 | 56 | 11 |
| `conditions` | 397 | 397 | 0 | 0 | 111 | 301 | 301 | 1,024 |
| `served_paper` | 145 | 145 | 0 | 0 | 176 | 1,433 | 1,433 | 509 |
| `paging` | 151 | 151 | 0 | 0 | 18 | 35 | 39 | 28 |
| `page_flow` | 160 | 141 | 0 | 19 | 12 | 29 | 29 | 17 |
| other modules | 2,089 | 2,074 | 14 | 1 | 27 | 193 | 724 | 1,460 |
| all form_engine | 2,962 | 2,928 | 14 | 20 | 28 | 268 | 1,433 | 3,049 |

Over the 2,942 mutants that have tests, the median is 28 and the p95 272.

Time per mutant barely follows test count. From the per-mutant durations of the one-child run
(read from the `.meta` files before the 16-child run replaced them):

| Module | Mutants timed | Seconds | Share of mutant time |
| --- | --- | --- | --- |
| `scoring` | 20 | 104 | 0.7% |
| `conditions` | 397 | 2,089 | 14.0% |
| `served_paper` | 145 | 780 | 5.2% |
| `paging` | 151 | 778 | 5.2% |
| `page_flow` | 141 | 725 | 4.9% |
| other modules | 2,088 | 10,444 | 70.0% |
| total | 2,942 | 14,921 | 100% |

The median mutant takes 5.17 s whether it selects 3 tests or 1,433, so about 5 s per mutant is a
fixed cost rather than test time.

### Test-database setup

One `test_scoring.py` test in this worktree, `pytest -n0 --no-cov`, load about 6:

- `--create-db`: 16.24 s setup, 18.55 s wall.
- `--reuse-db`: 15.62 s setup, 17.74 s wall.

Setup is about 16 s either way. mutmut pays it in its stats run and its clean-test run. It does
not explain the 5 s per mutant, because mutants run in forked children of a process that has
already set up the database.

### The shuffle parametrisation

`shuffle_with_locks` has 16 mutants, each selecting 1,433 tests: the 1,400
`test_shuffle_with_locks_keeps_locked_items_at_their_index` cases plus 33 others. A mutant stops
at the first failing test, so it does not run them all. The 16 mutants took 5.55 to 5.76 s each,
90.4 s in total, 0.61% of the 14,921 s of mutant time. The 1,400 cases cost almost nothing here.

### Effect on other worktrees

From `other_worktree.txt`, run in `move-generic-plugins-to-control-plane` with
`.claude/ds/scripts/run_tests.sh uv run pytest -n auto --no-cov freedom_ls/form_engine/tests/test_scoring.py`
(47 tests, all passing):

| mutmut state | Wall time | CPU | Load at start |
| --- | --- | --- | --- |
| not running | 23.75 s | 26.29 s + 0.98 s | 4.00 5.36 5.87 |
| one child, nice and ionice, listing tests | 23.99 s | 25.79 s + 0.98 s | 2.74 4.47 5.48 |
| one child, nice and ionice, testing mutants | 24.68 s | 26.87 s + 0.94 s | 3.07 3.32 4.51 |

A capped one-child run slowed the other worktree's test file by 0.93 s (3.9%), within the noise
of the load already on the machine. The mutmut run used for this was stopped after the third test
run and is not a measured phase.

### Unreleased line-level test selection

mutmut's repository and changelog were not checked. In the installed 3.10.0,
`mutate_only_covered_lines` stops mutating lines no test executes (the 19 `render_form_page`
mutants with no tests would go), but test selection stays per function. Since time per mutant is
mostly a fixed 5 s, line-level test selection would probably change the full-run time little.
That is an estimate from the figures above, not a measurement.

### Cost summary

- A full form_engine run at one child costs about 4 hours 11 minutes, inside the go bar, but its
  wall time depends on machine load.
- A re-run with nothing changed costs about 1 minute, and with one function changed about 2
  minutes, provided mutation is scoped with `only_mutate` and the run has no mutant argument.
- 16 children are far faster (7:49) but give 153 timeouts that one child does not.

## Question 5: timeouts, invariant tests and mutmut bugs

Running several children at once causes the timeouts, not machine load. All 719 mutants that
timed out in any multi-child run were killed when re-run at one child on a loaded machine, and
none timed out again (`idle_timeouts.txt`). The invariant tests do not fail on mutmut's generated
names. They fail because `mutants/` lacks built and static files, and none of them would kill a
mutant. Three open upstream mutmut issues touch the results or the setup.

### Timeouts

The union of mutants that timed out in any multi-child run is 719 names, from
`eight_children_a.txt` (482 timeouts), `eight_children_b.txt` (404),
`eight_children_with_transactional.txt` (372), `sixteen_children.txt` (153) and the stopped
`first_run.txt` (407, read from its progress lines since it has no results dump). The one-child
runs had 0 timeouts.

| Set | Distinct mutants |
| --- | --- |
| Timed out in at least one completed 8-child run | 670 |
| Timed out in all three completed 8-child runs | 193 |
| Timed out in `first_run.txt` | 407, of which 36 are in no completed 8-child run |
| Timed out in `sixteen_children.txt` | 153, of which 13 appear only there |
| Union of all five | 719 |

All 719 were re-run in one invocation of `nice -n 19 ionice -c3 uv run mutmut run --max-children 1`
with the names as arguments (`idle_timeouts.txt`):

| Figure | Value |
| --- | --- |
| Wall time | 1:03:39 |
| User + system CPU | 185.10 s + 35.84 s |
| Speed | 0.19 mutations per second |
| Load before | 5.80 3.66 3.67 |
| Load after | 8.36 5.85 4.59 |
| Killed | 719 |
| Timeout | 0 |

The machine was never idle (load 3.7 to 8.4), yet one child gave 0 timeouts. A fresh
`mutmut results --all true` afterwards matched `first_full_run.txt` exactly.

By child count: 372 to 482 timeouts over three 8-child runs, 153 in one 16-child run. More
children did not give more timeouts. The 16-child run ran without `nice` and `ionice` and
finished in 7:48.93 against 53:18 to 1:13:30, so priority and run length differ too, and these
runs cannot separate the causes.

### How mutmut 3.10.0 sets the limit

From `__main__.py`, `configuration.py` and `workers/isolation.py` (the default `ForkRunner`):

- Defaults are `timeout_multiplier = 15.0` and `timeout_constant = 1.0`. `[tool.mutmut]` sets
  neither.
- The estimate is the sum of the recorded durations of the tests that reach the mutated function.
- Wall limit: `(estimate + 1) * 15` seconds. At expiry the parent sends SIGXCPU to the child.
- CPU limit: `ceil((estimate + 1) * 15 * 2)` seconds, set as `RLIMIT_CPU` in the child, with
  SIGKILL a second later.
- SIGXCPU and its exit codes (24, -24, 152) map to "timeout".
- The limit does not scale with the number of children (upstream issue #545).
- `pytest-timeout`'s `timeout = 300` in `pyproject.toml` applies per test.

For a mutant whose tests take about 5 s, the wall limit is 90 s and the CPU limit 180 s. A single
test would have to run 300 s before `pytest-timeout` fired, so mutmut's wall limit always fires
first, and a `pytest-timeout` failure would count as killed. The wall limit counts time blocked on
the shared test database as well as CPU, so a mutant can time out while using little CPU, which
fits the low CPU use of the 8-child runs.

### Invariant tests against mutants/

Command: `(cd mutants && MUTANT_UNDER_TEST=none ../.venv/bin/python -m pytest -o addopts="" -p no:randomly freedom_ls/*/tests/invariants -q -rf)`
(`invariants.txt`). The trampoline in 3.10.0 (`mutation/trampoline.py`) reads
`MUTANT_UNDER_TEST` once at import, defaulting to `""`. A value that names no mutant runs every
original body; unset would also have worked.

| Figure | Value |
| --- | --- |
| Result | 1,602 passed, 33 failed, 5 errors, 2 skipped |
| Wall time | 1:26.09 |
| User + system CPU | 71.36 s + 4.03 s |
| Load before | 5.06 5.33 4.47 |
| Load after | 6.79 5.65 4.64 |

None of the failures comes from mutmut's generated names. Every one is a file the tests read from
the project root that `also_copy` does not bring into `mutants/`:

- `tailwind.components.css` and `tailwind.input.css` (19 and 4 `FileNotFoundError`s).
- `static/vendor/tailwind.output.css`, a build output (9 assertions that it is missing, 1
  `FileNotFoundError`).
- `docs/api.md` (`test_api_docs_python_example_compiles`).
- `node_modules/@iconify-json` and `static/` (`test_call_command_check_passes_under_the_project_urlconf`,
  system checks `icons.E008` and `staticfiles.W004`).
- `git check-ignore` run from `mutants/` (`test_a_generated_stylesheet_is_gitignored`).
- `npx @tailwindcss/cli` builds in a temporary directory (the 5 errors).

They sit in `base` (28 failures, 5 errors), `api` (1) and `educator_interface` (1). The form_engine
invariant test, `test_import_independence`, passes and is excluded from mutant runs by config.

None would kill a mutant. A second pass in mutmut's stats mode showed the whole invariant set
reaches 4 form_engine functions: `QuestionAnswerFileAdmin.get_urls`,
`models.get_user_uploads_storage`, `session_access.forget_all_anonymous_form_progress` and
`sitting_locks.register_sitting_lock`. All 26 of their mutants were already killed in
`first_full_run.txt`. The 14 survivors and 20 no-tests mutants are in functions the invariants
never reach. The invariant tests stay out of mutant runs, and nothing needs `themes/`, `static/`
or `node_modules/` linked in.

### mutmut bugs that touched results

Looked up with `gh api` on boxed/mutmut. States are as of the lookup.

1. **The timeout budget ignores parallelism (#545, open).** It matches the 8-child runs: the same
   code and tests, with killed turning into timeout depending on the child count. The issue also
   notes cached timeout verdicts replay as final after a config or child-count change. The
   workaround is one child, and a cold `mutants/` for any re-score.
2. **Django layout and import path (#456, open; recipe in #504, open).** The `manage.py` and
   `sys.path` problem from question 1 comes from pytest-django's project discovery. No upstream
   issue names it; these two are the closest. The workaround stays `"manage.py"` in `also_copy`.
3. **Cached results are not invalidated when callees change (#597 and #657, both open).** The
   one-function change re-tested only that function's 12 mutants. A changed callee would not
   re-test its callers' mutants. No wrong verdict came from this here, but it limits how far
   incremental runs can be trusted.
4. **False survivors credited to calls at import time (#641, open).** It could apply to some of
   the 14 survivors. Not tested here.

Two behaviours that are not upstream bugs: a mutant argument, even a glob, re-tests every mutant
it names (recorded in question 3), and a background mutmut run ignores SIGINT because
non-interactive background jobs inherit SIGINT as ignored. Stop one with SIGTERM.

## Question 4: are the survivors real gaps

Of the 14 survivors in the one-child full run (`first_full_run.txt`), 13 were real test gaps and 1
was an equivalent mutant. None was noise. Five new tests kill all 13, each confirmed by re-running
the named mutant. Afterwards `mutants/` holds 2,941 killed (the full run's 2,928 plus the 13), 1
survived and 20 with no tests.

### Sample

The plan asked for 20 to 30 survivors drawn at random. The run has only 14, so all 14 were
triaged, with no random draw and no seed. They fall in 3 modules: `schema` 11, `typed_answers` 2,
`declarations` 1. None is in the five logic modules (`scoring`, `conditions`, `served_paper`,
`paging`, `page_flow`), which have no survivors at all. 12 of the 14 change the text of an error
message; the other 2 change a key lookup in `FormPage.derive_content_type`.

### Triage table

Mutant ids are `freedom_ls.form_engine.<module>.<id>`. "Killed on re-run" means
`nice -n 19 ionice -c3 uv run mutmut run --max-children 1 "<name>"` reported the mutant killed
with the new test in place, and the test passes on the original code.

| Mutant id | File and function | Mutation type | Diff | Bin | Reason | Action |
| --- | --- | --- | --- | --- | --- | --- |
| `typed_answers.x__number_shape__mutmut_3` | `typed_answers.py` `_number_shape` | string.wrap | `"Enter a whole number."` to `"XXEnter a whole number.XX"` | real gap | Tests only checked that "whole number" appeared in a message built from a decimal-places question. None checked the zero-decimal-places text. | `test_non_numeric_text_for_a_whole_number_question_is_told_to_enter_a_whole_number`; killed on re-run |
| `typed_answers.x__number_shape__mutmut_4` | `typed_answers.py` `_number_shape` | string.lower | `"Enter a whole number."` to `"enter a whole number."` | real gap | Same. | Same test; killed on re-run |
| `schema.x__reject_bare_sections__mutmut_3` | `schema.py` `_reject_bare_sections` | string.wrap | first half of the message wrapped in `XX` | real gap | Tests matched only the start, `sections: has no entries`. The fix instruction for the author was unchecked. | `test_a_bare_sections_key_error_says_how_to_fix_it`; killed on re-run |
| `schema.x__reject_bare_sections__mutmut_4` | same | string.lower | `Write` to `write` | real gap | Same. | Same test; killed on re-run |
| `schema.x__reject_bare_sections__mutmut_6` | same | string.wrap | second half wrapped in `XX` | real gap | Same. | Same test; killed on re-run |
| `schema.x__reject_bare_sections__mutmut_7` | same | string.upper | second half upper-cased | real gap | Same. | Same test; killed on re-run |
| `schema.x__check_group__mutmut_3` | `schema.py` `_check_group` | argument.removal | `ValueError("group is empty...")` to `ValueError(None)` | real gap | The group tests used `pytest.raises(ValidationError)` with no message check. | `test_a_blank_group_error_says_how_to_fix_it`; killed on re-run |
| `schema.x__check_group__mutmut_4` | same | string.wrap | empty-group message wrapped in `XX` | real gap | Same. | Same test; killed on re-run |
| `schema.x__check_group__mutmut_5` | same | string.lower | `Give` to `give` | real gap | Same. | Same test; killed on re-run |
| `schema.x__check_group__mutmut_6` | same | string.upper | empty-group message upper-cased | real gap | Same. | Same test; killed on re-run |
| `schema.x__check_group__mutmut_8` | same | argument.removal | padded-group `ValueError(f'group "{value}" ...')` to `ValueError(None)` | real gap | Padded groups were rejected, but the message naming the group was unchecked. | `test_a_padded_group_error_names_the_group`; killed on re-run |
| `schema.xǁFormPageǁderive_content_type__mutmut_1` | `schema.py` `FormPage.derive_content_type` | string.wrap | `"content" in data` to `"XXcontentXX" in data` | real gap | The only test passed a `question` key, so the `content` branch was never classified in a test. | `test_a_page_entry_with_a_content_key_is_form_content`; killed on re-run |
| `schema.xǁFormPageǁderive_content_type__mutmut_2` | same | string.upper | `"content"` to `"CONTENT"` | real gap | Same. | Same test; killed on re-run |
| `declarations.x_declaration_text_hash__mutmut_4` | `declarations.py` `declaration_text_hash` | string.upper | `.encode("utf-8")` to `.encode("UTF-8")` | equivalent | Python treats codec names case-insensitively, so both give the same bytes and the same hash. | No test. Left as survived. |

### Counts by mutation type and bin

| Mutation type | Real gap | Equivalent | Noise | Total |
| --- | --- | --- | --- | --- |
| string.wrap | 5 | 0 | 0 | 5 |
| string.lower | 3 | 0 | 0 | 3 |
| string.upper | 3 | 1 | 0 | 4 |
| argument.removal | 2 | 0 | 0 | 2 |
| Total | 13 | 1 | 0 | 14 |

### Proposed config

Nothing is applied. The keys were checked against `_load_config` in mutmut 3.10.0's
`configuration.py`.

- **`disable_mutation_types`**: not proposed. Values are mutator names (`string.wrap`,
  `string.lower`, `string.upper`, `argument.removal`, and so on), matched exactly or as a dotted
  prefix, and an unknown name raises `ValueError`. These types found 13 real gaps out of 14
  survivors; disabling `string` would hide all of them.
- **`do_not_mutate`**: no change. The existing file globs already cover migrations, tests,
  conftest and factories.
- **`do_not_mutate_patterns`**: regexes matched against source lines. A pattern for
  `.encode("utf-8")` would skip the one equivalent but also every other such line in the
  package; a `# pragma: no mutate` on that one line is narrower. One equivalent in 2,962 mutants
  (0.03%) justifies neither, so it stays a known survivor.

### Untested code

The 20 no-tests mutants are the same in every run. No test reaches these functions:

| Function | File | Mutants with no tests |
| --- | --- | --- |
| `render_form_page` | `page_flow.py` | 19 |
| `FormContent.__str__` | `models.py` | 1 |

`render_form_page` is the largest block of untested code in form_engine.

### Gap tests

All five pass on the original code and kill their mutants.

| Test | File | Kills |
| --- | --- | --- |
| `test_non_numeric_text_for_a_whole_number_question_is_told_to_enter_a_whole_number` | `test_typed_answers.py` | `_number_shape` mutants 3, 4 |
| `test_a_bare_sections_key_error_says_how_to_fix_it` | `test_schema.py` | `_reject_bare_sections` mutants 3, 4, 6, 7 |
| `test_a_blank_group_error_says_how_to_fix_it` | `test_schema.py` | `_check_group` mutants 3, 4, 5, 6 |
| `test_a_padded_group_error_names_the_group` | `test_schema.py` | `_check_group` mutant 8 |
| `test_a_page_entry_with_a_content_key_is_form_content` | `test_schema.py` | `FormPage.derive_content_type` mutants 1, 2 |

Most of the gaps had one cause: tests matched a fragment of an error message rather than the
whole message.

### A cost of adding tests

Editing a test file makes mutmut 3.10.0 reset the verdicts of every function that file covers to
"not checked", even on a named-mutant run. Editing `test_typed_answers.py` and `test_schema.py`
reset 295 verdicts: `typed_answers` 148, `phone_numbers` 120, `schema` 19, `models` 8. One
no-argument `mutmut run --max-children 1` re-tested them and changed none. A triage that adds
several tests should make its test edits first and finish with one no-argument re-run.

## Verdict

Go. All three go-bar conditions hold.

| Condition | Bar | Measured | Run | Holds |
| --- | --- | --- | --- | --- |
| First full run of form_engine at the 8-child cap | 8 hours or less | 4.18 hours (4:10:54) at one child | `first_full_run.txt` | yes |
| No-change incremental run | minutes | 1.2 minutes (1:11.53) | `no_change.txt` | yes |
| One-function-change run | minutes | 2.2 minutes (2:11.80) | `one_function_change.txt` | yes |
| Real gaps among triaged survivors | at least one third | 13 of 14 (93%) | triage table | yes |

The full run was measured at one child, which is inside the 8-child cap. No 8-child figure is
usable, because 8 children change verdicts (question 2). Only 14 survivors existed, short of the
20 the spec asked to triage, so all 14 were triaged.

The final config was confirmed by one more no-change re-run with `[tool.mutmut]` as committed: it
took 1:02.04, re-tested nothing and reported 2,941 killed, 1 survived, 20 no tests.

`[tool.mutmut]` keeps its current entries. Question 4 proposed no `disable_mutation_types` or
`do_not_mutate_patterns` entries, so none were added.

## Recommendation

- Keep mutmut and the `[tool.mutmut]` config. Run it at `--max-children 1`, under `nice` and
  `ionice`, overnight for a full run and without a mutant argument for re-runs.
- Write the how-to note for running one app, reading a survivor and the gotchas above.
- Add tests for `page_flow.render_form_page`, the largest untested block (19 no-tests mutants).
- Extend to a second app only after deciding how to scope it: `only_mutate` takes one app's path,
  and a whole-package full run at one child would take many times longer.
- Revisit the child count when upstream #545 is fixed, or with a per-child database, which 3.10.0
  has no hook for.
