# Research: mutation testing for FLS

Researched 2026-12-07. The mutmut details come from its README and docs (read in full). The GitHub
issue and PR titles and dates were summarised by a fetch model, not copied verbatim, so check them
before relying on them. Nothing here has been tried against FLS yet.

## 1. Hypothesis is not a mutation tester

Hypothesis does property-based testing: it generates inputs to find cases where a test fails. It
makes tests stronger, but it does not measure how strong they are. Mutation testing does the
measuring: it changes the source (`<` becomes `<=`, `True` becomes `False`, a string becomes
`"XXfooXX"`) and checks whether any test fails. A change no test catches is a "surviving mutant",
and it shows a place where the tests would let a real bug through.

The two fit together. Mutation testing finds weak spots, and Hypothesis is one way to fix a weak
spot in pure logic (scoring, shuffling, date arithmetic).

The Python mutation tools:

| Tool | Notes |
|---|---|
| **mutmut 3** | Actively maintained. Uses pytest, runs only the tests that reach the mutated line, supports incremental runs and has a TUI to browse surviving mutants. The default choice. |
| cosmic-ray | Session database, can stop and resume, has an HTTP distributor for running workers on several machines. More setup, and no incremental or diff mode. |
| mutmut 2 | Older execution model. It can mutate module-level code, which mutmut 3 cannot. |

## 2. How mutmut 3 works

- It copies the source into `mutants/` and rewrites each function so a switch picks the original
  or a mutant at runtime. Mutants are not written to disk one at a time.
- **Stats phase:** it runs the suite once and records which tests call each function, and on
  Python 3.12+ which lines each test runs (through `sys.monitoring`). Each mutant then runs only
  the tests that reach its line. A mutant on a line no test runs is reported as "no tests"
  without running anything. That "no tests" list is a free list of code nothing tests.
- **Incremental:** "Between runs, mutmut only re-tests mutants in functions whose source
  changed." A changed test file or `conftest.py` counts as a dependency change. You can stop a
  run and it carries on where it stopped.
- **Subsets:** `mutmut run "freedom_ls.form_engine*"` mutates one app or module.
- **Process model:** on Linux it forks a child for each mutant from a warmed-up parent. The fork
  inherits open database connections and threads. A `forkserver` mode exists for code that
  breaks under fork.
- **Relevant config** (`[tool.mutmut]`): `source_paths`, `only_mutate` / `do_not_mutate`
  (globs), `also_copy` (conftest, settings), `pytest_add_cli_args`,
  `pytest_add_cli_args_test_selection`, `pytest_add_cli_args_stats_run` and
  `pytest_add_cli_args_clean_run` (these two can take `-n auto`), `mutate_only_covered_lines`,
  `disable_mutation_types`, `do_not_mutate_patterns`, `max_stack_depth`, `type_check_command`
  (mypy or pyrefly; drops mutants that fail type checking), timeout settings.
- **Suppressing mutants:** `# pragma: no mutate`, `# pragma: no mutate block` on a `def` or
  `class`, and `# pragma: no mutate start` / `end` for a region.

## 3. Limits that matter for FLS

- **It mutates code inside functions only.** Class bodies, module-level code, Django field
  declarations, `Meta`, URLconfs, settings, templates, cotton components, Alpine JS and migrations
  are not mutated. Much FLS behaviour lives in templates and declarative class attributes, so a
  mutation score only describes the Python function logic.
- **Django is not an officially supported setup.** The issues list includes import-path problems
  with Django app layouts (#456), the copy-to-`mutants/` step breaking editable installs (#486),
  and a community "working recipe" for Django (#504). Expect a spike to get it running.
- **Database and parallel mutants.** Each forked mutant child shares the one test database. With
  pytest-django's transaction-per-test this may work. With `transaction=True` tests (every
  Playwright test, and some others) concurrent children would truncate each other's data. "Support
  parallel tests with external database" (#474) is open. This is the biggest technical risk, and
  the first thing a spike should test.
- **Timeouts under load.** Per-mutant timeouts don't account for parallelism (#545, open), so a
  machine running at full load reports spurious timeouts. That's a risk with several worktrees
  active.
- **Name-mangling.** mutmut adds generated names such as `x_foo__mutmut_orig` to modules. FLS's
  invariant tests that walk modules or `dir()` (templates, registries, import contracts) may trip
  on them. They should be excluded from the mutation run, or filtered with
  `mutmut.is_mutmut_generated_name`.
- **Equivalent mutants.** Some mutants change nothing observable (`x * 1` versus `x / 1` on a
  value that is always 1). Deciding equivalence is undecidable, so there is always a manual
  residue. Guides warn that above about 90% you are mostly writing tests for equivalent mutants.
  This is a heuristic, not a measured figure.

## 4. Cost, against what FLS has today

From `faster-test-runs/research_test_timings.md`: 19.5k tests, 120k lines of app code, 55 to 65s
of test-database setup per pytest process, about 0.36s per DB test, and a GitHub Actions unit job
that already hits its 15-minute cap.

- A typical mutator produces somewhere between one mutant per line and one per few lines of
  logic. Across the codebase that's tens of thousands of mutants.
- Line-level test selection is what makes this feasible. If a mutant reaches 10 to 50 tests at
  0.36s each, it costs 4 to 18s. 20k mutants then come to 20 to 100 CPU-hours for one full
  baseline. This is an order-of-magnitude estimate, not a measurement.
- After the baseline, incremental runs only cost what changed.
- The stats phase is roughly one full-suite run with tracing on, so it's slower than a normal run.

Conclusion: running everything is a one-off, sharded batch job at best. It cannot sit in the
inner loop or on the per-branch test run.

## 5. What industry practice says

- **Google** (Petrović et al., "Practical Mutation Testing at Scale"): mutate only the lines
  changed in a code review, show a few surviving mutants as review comments, suppress low-value
  ones (logging, `assert`, timing), and never gate on a score. Developers rated the results
  useful 80% of the time once noisy mutants were suppressed, up from 20%.
- **Diff-scoped plus nightly full runs** is the common pattern (Mull, cargo-mutants, mutant). Diff
  runs miss mutants in code reached only indirectly, so a periodic full or per-app run catches
  those.
- **Use a score as a trend, not a gate.** A hard threshold pushes people into writing tests for
  equivalent mutants.
- **Start where logic is dense.** Pure, branchy domain code gives a lot of signal per CPU-hour.
  Views and glue code give little.

## 6. Does it meet the two stated goals?

**"Fix tests that need fixing"**: yes. That's what it does. A surviving mutant points at a
function and a line where an assertion is missing or too loose (a test that checks
`status_code == 200` but not the content, or a test that never exercises the boundary).

**"Remove tests that don't help"**: only partly, and not directly.

- mutmut reports per mutant, not per test. It stops at the first failing test, so it doesn't
  produce a test-by-mutant kill matrix. "Test X killed nothing unique" isn't in its output.
- A test that kills no mutants might still guard templates, permissions in URLconfs or
  migrations, which mutmut never mutates. Deleting it on mutation evidence alone is unsafe.
- Cheaper tools answer the redundancy question better: coverage with per-test contexts
  (`--cov-context=test`, which shows tests whose covered lines are a strict subset of another
  test's), the existing `rank_test_costs.py` for cost, and review of large parametrised tests
  (see the faster-test-runs timings). Mutation results can then confirm a candidate: if removing
  test X leaves the set of killed mutants in its module unchanged, X is redundant for that code.

## Sources

- mutmut docs and README: https://mutmut.readthedocs.io , https://github.com/boxed/mutmut
- mutmut issues: https://github.com/boxed/mutmut/issues?q=django ,
  https://github.com/boxed/mutmut/issues?q=xdist
- PyPI: https://pypi.org/project/mutmut/
- Cosmic Ray: https://pypi.org/project/cosmic-ray
- Petrović et al., Practical Mutation Testing at Scale: https://arxiv.org/pdf/2102.11378
- Google's mutation testing paper: https://web.eecs.umich.edu/~weimerw/2022-481W/readings/mutation-google.pdf
- MuRS, mutant suppression: https://arxiv.org/html/2306.09130v1
- mutant, incremental mode: https://github.com/mbj/mutant/blob/main/docs/incremental.md
- cargo-mutants, diff-scoped runs: https://mutants.rs/in-diff.html
- Mull, incremental mode: https://mull.readthedocs.io/en/0.26.0/IncrementalMutationTesting.html
