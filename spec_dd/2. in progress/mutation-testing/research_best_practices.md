# Research: best practices for running the mutmut 3 spike

Researched 2026-12-07. This extends `research_mutation_testing.md` and does not repeat it. Web content was read through a fetch model, so treat specifics as summaries and verify against the installed mutmut (`mutmut run --help`) before relying on them. Things I could not confirm are marked **unverified**. Nothing has been run against FLS.

## 1. Measuring cost reliably

Sources for this section are mostly general practice, not mutmut docs. The mutmut docs say nothing about benchmarking.

- **Record three numbers per phase, not one.** Wall time, CPU time (user + sys, summed over children) and peak concurrency. `/usr/bin/time -v` gives user, sys, wall and max RSS for the process tree it waits on. For forked children, run the whole `mutmut run` under it so children are counted. Cross-check with cgroup accounting: `systemd-run --user --scope -p CPUAccounting=yes ...` then read the scope's `CPUUsageNSec`, which also catches orphaned grandchildren.
- **CPU time is the stable figure; wall time is not.** Wall time depends on how many other worktrees are running tests. CPU time is nearly independent of load (apart from cache and SMT effects), so CPU-hours is the number to extrapolate from, and wall time is the number to compare against the 8h overnight bar. Report both, plus the core count used, and the machine load average at start and end (`uptime`, or `/proc/loadavg` sampled each minute).
- **Control parallelism explicitly.**
  - mutmut 3 runs mutants in parallel and forks one child per mutant (docs: https://mutmut.readthedocs.io/en/latest/). A `--max-children N` option on `mutmut run` is, from my memory of the CLI, how the worker count is capped (default is the CPU count). The docs page I read does not mention it, so **unverified**: check `mutmut run --help`. If it is absent, cap with `taskset -c 0-N` or a cgroup (`systemd-run --user --scope -p AllowedCPUs=0-7 -p CPUQuota=800%`), which works whatever mutmut does.
  - Use `nice -n 19` and `ionice -c3` for the capped run so interactive worktrees win under contention. A hard CPU cap (`taskset` or `CPUQuota`) is more reproducible than nice, since nice only matters when the machine is saturated, which makes timings depend on neighbours.
  - The spike's answer-file asks for "about half the cores, plus one full-width run". Do the full-width run on a quiet machine, and record whether it was.
- **Separate the phases, as the idea does.** Stats phase, first full run, no-change rerun, one-function-change rerun. For the stats and clean runs, `pytest_add_cli_args_stats_run` / `pytest_add_cli_args_clean_run` can carry `-n auto`; the docs say the per-mutant runs leave xdist out so the clean run can spread over xdist workers (https://mutmut.readthedocs.io/en/latest/). So the per-phase parallel model differs: the stats run is xdist-parallel only if you configure it, and the mutant phase is parallel through forks. Record which.
- **Derive the cost model, not just the total.** Mutant count, tests per mutant (`mutmut tests-for-mutant <name>` lists the tests a mutant gets), seconds per mutant, and the distribution (median and p95, since a few mutants that reach hundreds of tests dominate). A first full run can be extrapolated from a sample: run one or two modules, then scale by mutant count. Use `max_stack_depth` (counts only frames in `source_paths`) to cut tests per mutant; the README says a lower value is faster but leaves more survivors (https://github.com/boxed/mutmut). Treat it as a cost lever to measure, not a default.
- **Warm-start effects.** mutmut forks from a warmed-up parent, so the 55 to 65s of test-database setup is paid once per run, not per mutant. Report the setup separately, otherwise short runs look far more expensive per mutant than long ones.

## 2. Configuring mutmut 3 for a subset

From https://mutmut.readthedocs.io/en/latest/ and https://github.com/boxed/mutmut:

- `source_paths`: directories mutated. The Django recipe (below) found that narrowing it to one file breaks type-check filtering of import-touching mutants, so keep a whole tree there and narrow elsewhere.
- `only_mutate`: globs limiting which files are mutated (for example `freedom_ls/form_engine/*.py`). This is on main only; the issue #504 thread says `paths_to_mutate` was renamed `source_paths`, with `only_mutate` added, on the main branch, so check that the PyPI release you install has it. **Unverified** which release.
- `do_not_mutate`: globs excluded (migrations, `tests/`, `admin.py`, `apps.py`, `urls.py`, `models.py` if you want logic-only).
- Command-line selection: `mutmut run "freedom_ls.form_engine*"` runs only matching mutants. In the Django recipe all files are still generated and copied, but only the target's mutants execute.
- `pytest_add_cli_args_test_selection`: `-m`, `-k` or path args that limit which tests are collected. The Django recipe needed this, because without it collection fails on unrelated files that import Django helpers at module scope. For FLS pass the `freedom_ls/form_engine/tests` path and `-m "not playwright"` (use FLS's real marker names), which also matches the settled decision to exclude Playwright.
- `mutate_only_covered_lines = true`: skips lines coverage.py does not report as run. Cheap, and avoids reporting "no tests" noise, but it hides the free "untested code" list from section 2 of the existing research. Run once without it to get that list.
- `also_copy`: the root `conftest.py`, `config/` (settings), and anything the test environment imports that is not under `source_paths`. This is where the import problems of #456/#486/#504 are fixed.
- `type_check_command` (mypy or pyrefly with JSON output): drops mutants that fail type checking before running tests, which is cheaper. The #504 recipe went 157 mutants to 27 type-caught, 103 killed, 27 survived. A maintainer warned that type-caught mutants can still be real test gaps, so it is a speed lever, not a signal-neutral one. FLS requires type hints on all functions, so it should drop many mutants; measure the share.
- Incremental runs: stopping and restarting resumes; deleting `mutants/` starts over (docs). A changed test file or conftest counts as a dependency change, so keep the one-function-change measurement from touching shared conftests. `on_dependency_change` (`warn` default, `rerun`, `ignore`) and `cache_invalidation_files` control this.

## 3. `disable_mutation_types` and `do_not_mutate_patterns`

Valid names (docs): `argument.keyword`, `argument.removal`, `assignment`, `assignment.augmented`, `if_expression`, `keyword`, `lambda`, `match`, `name`, `number`, `operator`, `operator.unary`, `string.lower`, `string.method.swap`, `string.upper`, `string.wrap`. A group name disables every child, so `"string"` disables all string types.

The spike should start with nothing disabled on form_engine, triage, and then decide. The idea already asks for this data. Priors from other practice, to test and not to assume:

- **Strings are the usual first suspect.** `string.wrap` (`"XXfooXX"`), `string.lower` and `string.upper` mutate messages, log text and dictionary keys. They kill only if tests assert on exact text. Good candidates to disable if survivors are dominated by error messages and labels, but NOT where strings are behavioural keys (condition operators, question types, slugs). Check before disabling the group; `string.method.swap` may be more meaningful.
- **`argument.removal` and `argument.keyword`** often produce survivors on optional keyword arguments such as `ordering`, `related_name`-like calls, `select_related` arguments. In Django code these are frequently real gaps (a missing `select_related` is a query-count, not a result, change) and frequently noise. Triage them as a group.
- Google's experience: they suppressed whole classes of low-value mutants (logging calls, `assert`-like statements, timing, and similar) and review usefulness rose from about 20% to 80% (Petrović et al., https://arxiv.org/pdf/2102.11378; the figures are as quoted in the existing research, since the PDF would not parse through the fetcher). That is the model for `do_not_mutate_patterns`.
- **`do_not_mutate_patterns`** (regexes matched against source lines; the docs examples are `'logger\.\w+'` and `'raise \w+'`). Reasonable seeds: logging calls, `raise` lines only if messages are the survivors, `__repr__`/`__str__` bodies, `# type:`/`TYPE_CHECKING` blocks. FLS says "don't add logging unless asked", so a logger pattern may be unnecessary in form_engine; the #504 author saw logger-argument mutants always survive and accepted them. For FLS, grep first to see whether the pattern matches anything.
- **Per-line and per-block pragmas** (`# pragma: no mutate`) are the right tool for single equivalent mutants found in triage. Keep these as a small, justified list and note each in the findings, so suppressions are reviewable. Do not add them to silence a real gap.

## 4. Triage: how practitioners sort survivors, and typical proportions

- **Sort into three bins, as the idea does.** Real gap (a missing assertion or boundary), equivalent mutant, noise (kills only through brittle text or implementation-detail assertions). Practitioners add a fourth in practice: "unreachable or dead code", which points at a code fix rather than a test fix. The ICSE 2014 study reports that surprisingly few equivalent mutants come from dead code; its largest single cause was mutants that cannot even be killed by weak mutation (https://discovery.ucl.ac.uk/id/eprint/1508140/1/icse14-xy.pdf, as summarised by search).
- **Proportions are not standard.** I found no single consensus number for the share of survivors that are equivalent:
  - LLMorpheus (JavaScript, LLM-generated mutants): of 517 manually reviewed survivors in one project, 78% not equivalent, 20% equivalent, 2% unknown; another project had about 1% equivalent. Equivalents were notably more frequent than with the conventional StrykerJS mutator (https://arxiv.org/pdf/2404.09952).
  - A study of manually created equivalent mutants found people identified equivalents correctly only about 35% of the time (https://arxiv.org/pdf/2404.09241). That is about human judgment accuracy, not the base rate, but it means your own triage will be wrong some of the time.
  - Cost per mutant: prior work is cited as estimating 5 to 15 (minutes) to analyse one equivalent mutant (https://homes.cs.washington.edu/~rjust/publ/equi_mutants_ems_issta_2024.pdf, summary only; units unconfirmed). So 20 to 30 mutants is a bounded afternoon, but 200 is not.
  - Implication for the "at least a third real gaps" bar in `answers.md`: that is plausible for survivor lists on untouched code, but the measure depends on sampling. Pick the 20 to 30 survivors by a stated rule (for example random within each file, stratified by mutation type), not by what looks interesting, and record the rule. Otherwise the ratio cannot be trusted. Also count the triaged sample by bin per mutation type, which is what feeds `disable_mutation_types`.
- **Triage method that works at this size:**
  1. `mutmut browse` (TUI) to see the diff for each surviving mutant; `r` retests, `f` retests the function, `m` the module (docs). `mutmut apply <mutant>` writes it to disk if you want to run a test by hand.
  2. For each, ask: is there any input, reachable through the public function, that gives a different output? If yes, try to write the one-line test that distinguishes them. If you can, it is a real gap and you have the fix. If you cannot after a few minutes, mark it equivalent or noise.
  3. Check the tests that reach it (`mutmut tests-for-mutant`). If a surviving mutant is reached by dozens of tests and none catches it, that is a stronger signal of assertions that are too loose than a mutant reached by one test.
  4. Mutants hidden behind a surviving removal mutant are not shown by default (press `s` in browse); decide whether to include them.
- **Do not chase the score.** The existing research already records "above about 90% you write tests for equivalent mutants" as a heuristic. For the spike, report per-type survivor counts and the bin split, not a headline percentage.
- **Fixing gaps feeds the re-run.** `answers.md` says each real gap gets a test fix on this branch, then the mutant must be confirmed killed. Because test files count as a dependency change, the re-run re-tests the affected functions; budget for it in the cost model.

## 5. Timeouts

- mutmut kills a mutant after `(duration_of_original_tests + timeout_constant) * timeout_multiplier` seconds, defaults 1.0 and 15.0, marked unstable and subject to change in any minor version (docs). Timeouts do not account for parallelism or machine load (#545 per existing research), so with other worktrees running, tests slow down and mutants flip to "timeout" for reasons unrelated to the mutation.
- Why a timeout is sometimes the correct result: mutating a loop condition or increment can produce an infinite loop, so a timeout counts as detected (killed) in most tools. The risk is only the false positives from load.
- Practice for the spike:
  1. Run the measured run on a quiet machine, or under a hard CPU cap so children are not starved, then compare timeout counts between the capped and the full-width run. A large difference in the count is evidence of load-induced false timeouts.
  2. Re-run just the timed-out mutants alone (browse `r`, or re-run the function) on an idle machine. Those that still time out are genuine hangs; those that now pass or are killed were load artifacts.
  3. Raise `timeout_multiplier` (say 30 to 50) for the load-sensitive run, or lower parallelism, rather than accepting noisy results. Record the setting, since it is unstable across versions. Pin the mutmut version in the dev dependency for the same reason.
  4. Check a mutant's multiplier basis: the duration used is the clean-run duration of the original tests for that mutant. A test with a heavy DB setup in the first use can inflate the baseline; the warm parent should avoid it.

## 6. Database-backed tests under forked parallel mutants

State of the art, in short: there is no merged, official solution.

- **The problem** (mutmut issue #474, https://github.com/boxed/mutmut/issues/474): parallel forked mutants that share one database interfere, for example one test deletes rows while another reads them. pytest-xdist avoids this with a per-worker database via a session fixture; mutmut has no equivalent. The issue's workarounds, none merged:
  - give each fork a unique ID from a pool of N free IDs, so each uses `test_db_{id}` (proposed; the author thought this straightforward but it does not cover per-worker setup);
  - a community prototype with N persistent forked workers, each doing setup once, then running a batch of mutants by setting `MUTANT_UNDER_TEST` and calling `pytest.main()`. Caveats: no live connection in the parent at fork time, a watchdog for stalled workers, `os._exit` on exceptions;
  - a maintainer-side `MutantRunner` abstraction (PR #510) that could host a new isolation mode. Not merged when the thread was read.
- **The Django recipe** (#504, https://github.com/boxed/mutmut/issues/504): root `conftest.py` sets `DJANGO_SETTINGS_MODULE`, calls `django.setup()`, and creates the test database once, guarding against repeats across mutmut's multiple `pytest.main()` calls by checking Django's `_TestState.saved_data` (an implementation detail, so fragile across Django versions; FLS is on Django 6). `keepdb=True` makes `setup_databases()` reuse the existing DB, and a later `manage.py test` run then prompts to drop it, which can hang, hence `--noinput`. Also `also_copy = ["conftest.py"]` and the pytest selection narrowing described above. The author did not address parallel children.
- **pytest-django mechanisms** (https://pytest-django.readthedocs.io/en/latest/database.html):
  - `django_db_modify_db_settings` (session-scoped) lets a conftest alter `DATABASES` just before the test databases are configured. By default it requests `django_db_modify_db_settings_parallel_suffix`, which requests the xdist and tox suffix fixtures, so under xdist each worker's DB gets a `_gw0`, `_gw1`... suffix.
  - Because the suffix fixtures key off xdist's worker id, a mutmut child (no xdist) gets no suffix. An override of `django_db_modify_db_settings` that appends a per-child suffix would give each child its own database. The suffix needs a stable per-child identity: `os.getpid()` is unique but creates a new database per mutant, which is the 55 to 65s setup cost per mutant, so unusable. A pool of N slot IDs (as proposed in #474) is the viable version, but nothing in mutmut provides the slot ID, **unverified**: check whether mutmut 3 sets an env var identifying the child slot. A fallback is to derive a slot from a file-lock pool created in the conftest (try `flock` on `slot_0 ... slot_N-1`, hold for the child's life).
  - `--reuse-db` / `--create-db`: keeps the test DB after the run; reuse does not detect schema changes. For a per-slot pool, create the N slot databases once (a one-off `--create-db` pass per suffix or a template database clone, `CREATE DATABASE ... TEMPLATE ...`, which is fast in PostgreSQL), then run with reuse.
  - Per-child databases require that the parent not hold a live connection at fork, or that the child closes inherited connections (`connections.close_all()` in the child) and reconnects to its own database name. Forked children sharing one inherited socket will corrupt the protocol stream, which is a known fork hazard rather than something unique to mutmut, and is why mutmut's `forkserver` exists.
- **Options in the order I would test them** (the idea's list; with the practical cost of each):
  1. **One child at a time** (cap at 1): trivially safe, but wall time is `CPU time`. Use it as the correctness baseline: compare the set of killed/survived mutants with the parallel run. Any difference is evidence of cross-talk.
  2. **Plain `django_db` tests only** at full parallelism, with `transaction=True` tests excluded via `-m`/`-k`. Plain tests run in a rolled-back transaction, and uncommitted rows are not visible to other connections, so concurrent children mostly do not see each other's data. Remaining risks: sequences, locks (unique-constraint waits between children that insert the same key; the second blocks until the first's transaction ends, which can look like a timeout), and tests that commit via `on_commit` or run raw SQL. Locks are the one most likely to show up as spurious timeouts, so correlate timeouts with DB-heavy tests.
  3. **`forkserver` process isolation**: a clean parent forks a server, which imports pytest once, then forks a worker per mutant (docs). Avoids inheriting a connection, but each child still needs its own database to be parallel-safe, so this solves the connection hazard, not the shared-data one.
  4. **Per-child database pool** via the `django_db_modify_db_settings` override above. The most robust, with the highest effort. Only worth building if the cheaper options fail the correctness comparison.
- **How to prove the database is safe, not just assume it.** Run the same module three ways (1 child; N children, plain tests only; N children, all tests including `transaction=True`) and diff the per-mutant results. Run the N-way case twice and diff again, since flaky cross-talk is nondeterministic. A result that differs between repeated parallel runs is the signature of interference. Also run the unmutated suite at the same parallelism (a `mutmut run` with no mutants surviving, or the clean-run phase) and require it to be green; the clean run in mutmut fails the run if the original tests fail, which is itself an early canary.

## 7. Summary of recommended spike method

1. Pin mutmut; read `mutmut run --help` for `--max-children` and the installed config keys; confirm `only_mutate` exists in that version.
2. Get it running per the #504 recipe, narrowed to form_engine with test selection and `-m` excluding Playwright.
3. Prove database safety by the 3-way comparison before any cost run.
4. Cost runs under a CPU cap with `/usr/bin/time -v` or a cgroup scope, recording wall, CPU, concurrency and load average; one full-width run on a quiet machine.
5. Rerun timed-out mutants alone; keep the multiplier recorded.
6. Triage a stated, stratified sample; bin per mutation type; derive `disable_mutation_types` and `do_not_mutate_patterns` from the bins.

## Sources

- mutmut docs: https://mutmut.readthedocs.io/en/latest/
- mutmut README: https://github.com/boxed/mutmut
- mutmut issue 504 (Django recipe): https://github.com/boxed/mutmut/issues/504
- mutmut issue 474 (parallel tests, external database): https://github.com/boxed/mutmut/issues/474
- pytest-django database docs: https://pytest-django.readthedocs.io/en/latest/database.html
- Petrović et al., Practical Mutation Testing at Scale: https://arxiv.org/pdf/2102.11378 (PDF did not parse; numbers via existing research)
- LLMorpheus: https://arxiv.org/pdf/2404.09952
- Manually created equivalent mutants: https://arxiv.org/pdf/2404.09241
- Equivalent mutants study (ISSTA 2024): https://homes.cs.washington.edu/~rjust/publ/equi_mutants_ems_issta_2024.pdf
- Prevalence of equivalent mutants (ICSE 2014): https://discovery.ucl.ac.uk/id/eprint/1508140/1/icse14-xy.pdf

Unverified, to check in the spike: `--max-children` existence; `only_mutate` in the released version; a per-child slot identifier from mutmut; the 5 to 15 minute triage-cost units; the `time -v` / cgroup commands are general Linux practice, not from mutmut sources.

status: ok
