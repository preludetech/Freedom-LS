# Research: known complaints about mutation testing and mutmut 3

Researched 2026-12-07. Issue numbers, titles and states come from the GitHub issue list and from each
issue page, read through a fetch model (summaries, not verbatim). The issue list showed 371 issues in
total, with 55 open. States are as of today. Titles are paraphrased unless quoted. Nothing here has
been tried against FLS. Check an issue's page before building on it.

Base URL for every issue: `https://github.com/boxed/mutmut/issues/<number>`.

## 1. Summary: what hurts most for FLS

1. **Parallel children share one test database, and the per-mutant timeout ignores parallelism**
   (#474 open, #545 open). Run with few children (the reporter of #545 used `--max-children 2` on
   6 cores). The spec already caps the spike at about half the cores, and this supports a lower cap.
2. **Django is not a supported setup** (#456, #486, #503, #504, all open). #504 has the one working
   recipe. It needs a bootstrap guard in the root `conftest.py`, `source_paths` for the whole package,
   and a CLI glob.
3. **False survivors and false kills** from the way mutmut records which tests reach a function
   (#641 open, #632 open, #511 fixed on main, #626 fixed, #597 open, #555 open). Treat a surviving
   mutant as a candidate to confirm by hand, and use a cold `mutants/` for any measured number.
4. **Process leaks and memory** (#584 open, #642 fixed).
5. **Equivalent mutants and noise**: a standing manual residue, with logger mutants the
   most consistent noise in the Django recipe (#504).

## 2. mutmut 3 issues by theme

### 2.1 Django and the `mutants/` copy

| # | State | Problem | Workaround |
|---|---|---|---|
| 456 | Open (Dec 23, 2025) | "Mutation testing doesn't work with Django app structure". A relative `tests_dir` fails (pytest runs inside `mutants/`). With `../` the tests pass but mutmut reports no tests cover any mutant. Reporter used mutmut 3.4.0, Django 4.2. Only reply asked for a minimal repro. | Suggested by collaborator Otto-AA, not confirmed by the reporter: point `paths_to_mutate` (now `source_paths`) at the whole package, leave `tests_dir` empty, run `mutmut run <module>*`. |
| 486 | Open (Mar 29, 2026) | "mutmut v3 copies source to temp dir, breaking editable-install imports". The editable-install `.pth` still points at the original `src/`, so the mutated copy may never be imported, or the original is, giving false survivors. The reporter's pip and `mutmut.__version__` disagreed (2.4.5 vs 3.5.0), and Otto-AA could not reproduce it. | None official. The reporter mutated files in place by hand. A separate crash in the same thread (`FileNotFoundError` in `copy_src_dir` from a systemd socket file on CI) was worked around by pinning mutmut 2.5.1. PR #517 is proposed for it. |
| 503 | Open (Apr 20, 2026) | No example for running Django `TestCase` tests. | See #504. |
| 504 | Open (Apr 20, 2026) | "Using mutmut with Django: a working recipe". The causes: Django is not configured at collection, mutmut calls `pytest.main()` several times per process (so a naive `setup_databases()` reruns each time), and narrowing the source path breaks type checking. | The recipe: (a) a root `conftest.py`, copied with `also_copy`, that calls `django.setup()`, guards on Django's `_TestState.saved_data`, and calls `setup_test_environment()` plus `DiscoverRunner(keepdb=True).setup_databases()`. It does not use pytest-django. (b) `[tool.mutmut]` with the whole package as `source_paths`, `only_mutate` for the target, `pytest_add_cli_args_test_selection` set to the one matching test file, and `also_copy` including the conftest. (c) `mutmut run "<module>*"`. Reported result on a ~600-line module: 157 mutants, 103 killed, 27 type-check-rejected, 27 survived (all logger arguments or a no-op `dict.pop`). A maintainer notes PR #505 (renaming `paths_to_mutate` to `source_paths`, adding `only_mutate`) was on main and unreleased when the thread was written. PR #510 (`hot_fork_warmup=import`) was pointed to as another way to avoid repeated conftest execution. |
| 673 | Open (Dec 3, 2026) | `also_copy` raises `FileNotFoundError` for files in directories not yet in `mutants/`. | Not stated. Relevant to copying a root `conftest.py` and `config/`. |
| 582 | Open (Sep 13, 2026) | Crash on tests with fixture directories containing broken symlinks. | Not stated. |
| 485 | Open (Mar 29, 2026) | `mutmut run` fails during the initial test run. Title only; not read. | Unknown. |

FLS note: FLS's tests are pytest-django, with conftests under many apps. The recipe in #504
deliberately avoids pytest-django, so expect the spike to adapt it rather than copy it.

### 2.2 Databases, fork safety, parallelism

- **#474** (open, enhancement, Feb 28, 2026): "Support parallel tests with external database".
  mutmut forks a child per mutant, so pytest-xdist's per-worker database fixtures do not apply.
  Tests that share one database interfere (one deletes what another reads). The reporter could not run
  mutmut at all. A maintainer says a `MutantRunner` abstraction (draft PR #510) will allow new run
  modes. Workaround from a commenter: N long-lived forked workers, each sets `MUTANT_UNDER_TEST`
  and calls `pytest.main()` for its batch, and verdicts are merged back (about 57 min to 6 min in
  their case). The thread does not confirm per-worker isolated databases. Cautions: the parent must
  hold no live connections when it forks, add a watchdog, flush stdio, and `os._exit` on exceptions.
  This bears directly on the FLS question of one database per child. No such feature exists in
  released mutmut as far as these pages show.
- **#578** (closed Sep 12, 2026): fork-per-mutant inherits dead state. A fork keeps only the
  calling thread, so a parent's thread pool arrives dead in the child, and async tests that await
  work on it time out. In the reporter's example 4 of 8 mutants timed out and two survivors went
  unreported. Fixed by the fork-safe runners PR #566. A fresh interpreter per mutant gave correct
  verdicts. Relevant to any inherited DB connection or thread.
- **#601** (closed Nov 28, 2026): exceptions in forked workers wrongly counted as killed.
- **#662, #652** (closed): `forkserver` dropped pytest output on failure, and the forkserver
  runner did not run fastest-first. Both fixed, so `forkserver` is a working fallback on main.
- **#584** (open, Sep 24, 2026, PR #655 open): process pools started by tests (joblib/loky,
  `multiprocessing`, `ProcessPoolExecutor`) outlive every mutant, because forked children end with
  `os._exit()` and share mutmut's process group. The reporter exhausted 120 GB RAM over about
  15,800 mutants. Workaround: a pytest plugin (`mutmut_procguard`, not published on the page) that
  puts each forked test in its own process group and kills it at the end.
- **#670** (open, Dec 2, 2026): the wall-timeout checker may send SIGXCPU to an unrelated process.
  Worth knowing on a shared machine with several worktrees.
- **#622, #618, #446** (closed): macOS-only segfaults and flakes (setproctitle after fork,
  `getproxies()`). Not relevant on Linux.
- **#457** (closed Jan 1, 2026): segfaults on Python 3.14.

### 2.3 Timeouts under load

- **#545** (open, Jul 31, 2026): "Per-mutant timeout budget is parallelism-blind". The timeout is
  derived from a solo-run estimate, but children default to one per core and compete for the CPU
  and a shared database on a database-bound Django suite. The reporter saw about 616 mutants get
  timeout verdicts in about 20 minutes on 6 cores. With `--max-children 2`, about 96.7% of the
  scored mutants were killed. Cached timeout verdicts are also replayed as final after the child count
  changes. Workaround: low `--max-children`, and start from a cold `mutants/` when re-scoring after
  a parallelism change. No maintainer response is visible.
- **#544** (closed Aug 9, 2026): stats recorded teardown duration per test (missing `call.when`
  filter), which starved the per-mutant timeout budget. Fixed.
- **#518** (closed Oct 9, 2026): `timeout_checker` used the wrong mutant name for lookups. Fixed.
- **#492** is referenced from #545 as a closed related issue (timeout multiplier). Not read.

### 2.4 Stale caches, wrong verdicts, false survivors and kills

- **#626** (closed Nov 28, 2026, PR #635): "Editing a test doesn't invalidate cached results".
  Change detection ignored test files, so a weakened test still showed old kills. Fixed on main.
  The reporter's affected version was 3.8.0. Workarounds before the fix: `cache_invalidation_files`
  with `on_dependency_change = "rerun"` for test globs (both `tests/*.py` and `tests/**/*.py`), or
  `rm -rf mutants`. A commenter noted `conftest.py` changes had the same blind spot, and that
  adding a new test did not reset survived verdicts. The thread does not confirm whether #635
  covers that. **#627** (closed): `**` in `cache_invalidation_files` missed top-level files.
- **#597** (open, Oct 12, 2026; PRs #617 and #657 open): changing a callee does not re-test
  mutants in its callers, although the 3.7.0 changelog claims cross-call tracking. Observed on 3.8.0.
  Workaround: cold run. This weakens the "incremental after a one-function change" measurement.
- **#555** (open, Aug 23, 2026): `mutate_only_covered_lines` applies line numbers measured on the
  generated copy to the pristine source. Re-runs can silently drop mutants (822 vs 834 on a
  ~40-file project). Workaround: `rm -rf mutants` before each run. Deleting only
  `mutmut-stats.json` is not enough. The maintainer has no immediate fix.
- **#641** (open, Nov 18, 2026): functions called at import time are credited to the first test, and
  in worker processes the module is imported before `MUTANT_UNDER_TEST` is set, so import-time code
  always runs the original. About 380 false survivors in an 18,000-line project. Workaround: a
  custom pytest plugin that clears mutmut's internal `_stats` at `pytest_collection_finish` (relies
  on internals). FLS relevance: Django modules that build tables or registries at import time.
- **#632** (open, Nov 8, 2026): a mutant recorded KILLED while the full suite passes under it
  (one case remained on 3.8.1, in humanize, probably equivalent). Suspected cause: recorded stats
  outlive the code. Mitigation: confirm any KILLED you rely on by re-running the suite under the
  mutant.
- **#631** (open, Nov 8, 2026): intermittent clean-test failure (humanize, 3.8.1). Suggests the
  clean run itself can be flaky. Detail not read.
- **#511** (closed Aug 17, 2026; final change in PR #661, Dec 2, 2026): the trampoline re-read
  `MUTANT_UNDER_TEST` from `os.environ`, so tests using `patch.dict(os.environ, ..., clear=True)`
  made mutants falsely survive (97.0% down to 85.7%, 15 false survivors). Fixed by keeping the
  active mutant in a module global. This only helps on a mutmut release that includes PR #661. Check
  the release before assuming it. Before the fix: copy `MUTANT_UNDER_TEST` into the patched env. The
  FLS test suite should be searched for `os.environ` patching with `clear=True`.
- **#541** (open, Jul 29, 2026): "Could not find mutant for type error". Title only.
- **#647** (open, Nov 19, 2026): forced-failure control accepts pytest INTERNAL_ERROR and keeps
  mutating. Title only.
- **#535** (open, Jul 9, 2026): request to rerun the full suite on surviving mutants. This is the
  maintainers' acknowledgement that line-level selection can give false survivors, and it is also the
  fix to ask for.

### 2.5 Python version, stats and `sys.monitoring`

I found no open issue specifically about `sys.monitoring` line stats on Python 3.12 or 3.13. The
related issues are:

- **#528** (closed Sep 12, 2026): `mutate_only_covered_lines` crashes with C-extension dependencies.
- **#596** (closed Nov 28, 2026): stats collection crashes on Python 3.11 during GC.
- **#556** (closed Sep 7, 2026): stats phase exits with code 4.
- **#615** (closed Oct 28, 2026): pytest 9.2 raised an `AttributeError` about `_nodeid` during stats.
  The fix version was not verified. Pin and check pytest and mutmut versions together.
- **#519** (closed May 21, 2026): `mutmut results` crashed on Python 3.13 with Pony ORM.
- **#457** (closed): Python 3.14 segfaults.

Most reports come from 3.11 to 3.13. FLS is on Python 3.13, which is the same range.

### 2.6 Name mangling and introspection

- **#498** (closed Apr 16, 2026): `NameError` because trampoline name mangling broke classes with a
  leading underscore. Fixed.
- No issue found about invariant tests that walk `dir()` or module contents tripping on
  `x_foo__mutmut_orig`-style names. The research file's suggested handling, excluding invariant tests
  or filtering with `mutmut.is_mutmut_generated_name`, is still untested. The spike should check
  whether that helper exists in the installed version.
- **#624** (closed Nov 28, 2026) and **#665** (open, Dec 2, 2026): `mutmut apply` writes to the
  wrong function (shared name) or replaces the first `@overload` stub. Only matters if `apply` is used.

### 2.7 Memory

- **#642** (closed Nov 28, 2026, PR #645): "Generating mutants" hung forever when a worker was killed
  (e.g. out of memory). The default `--max-children` is `os.cpu_count()` and ignores memory limits. After
  the fix it fails instead of hanging. The page does not confirm that the default count now respects
  memory. In a 2 GB container, 2 workers worked and 4 did not (about 1 GB per worker on the
  reporter's largest files).
- **#584**: leaked process pools, see 2.2.
- **#538** (closed Jul 30, 2026): `mutmut browse` was very slow and used a lot of memory.

### 2.8 Mutation noise and type checking

- **#577** (closed Nov 28, 2026): string case-flip mutants are equivalent for case-insensitive
  consumers. **#609** (closed): `\u` escapes can produce equivalent mutations. **#602** (closed):
  removing `not` dropped parentheses.
- **#667** (open, Dec 2, 2026): `type_check_command` ignores mypy's exit status. **#663** (open):
  `type_check_command` crashes on module-level `@overload` functions. **#660, #638** (closed). Anyone
  using `type_check_command` to drop mutants must check these. A maintainer also notes that filtering
  type-invalid mutants can drop useful ones (#504 thread).
- **#480** (closed Aug 9, 2026): `@dataclass` methods produced zero mutants. Fixed.
- Logger-argument mutants are the one consistent acceptable survivor in the Django recipe (#504).
  Planned feature #47 would filter logger calls by regex (state not verified).

### 2.9 Config and version churn

- **#608** (open, Oct 20, 2026): `Config.ensure_loaded()`, `get()` and `reset()` appear to have been
  removed. Code that touches mutmut's config object from conftests breaks between releases.
- **#610** (closed Oct 20, 2026): 3.2.0 did not pick up paths to mutate.
- #504's thread says `paths_to_mutate` was renamed to `source_paths` with `only_mutate`. Pin the
  mutmut version and read the config reference for that version.

## 3. General complaints about mutation testing

These come from a web search and are thinner than the issue evidence. I did not find sources on
flaky tests specifically, so that part is reasoning, flagged as such.

- **Run time.** One mutant means running every test that covers the changed code, so cost is
  mutants times tests. Timeouts are a related problem because some mutants hang.
  (Cornell survey, arXiv 2601.19088.)
- **Equivalent mutants.** The most-cited problem. Equivalence is undecidable and no tool removes all of
  them, so a manual residue remains. They inflate the survivor count and the triage cost.
  (arXiv 2404.09241; Cornell survey.)
- **Noise beyond equivalence.** An industrial study argues many non-equivalent mutants are still not
  useful. In Python, a `del` mutant is killable but needs a test that inspects the runtime. Invalid
  mutants that would not compile are another source. (UMass industrial paper; Cornell survey.) The
  Google approach was to suppress low-value mutants (see `research_mutation_testing.md` section 5).
- **Tool reliability.** One comparison of Python tools reports mutmut as inconclusive due to
  incomplete mutation results. The mutmut issue list above shows the same pattern (stale caches,
  false verdicts).
- **Flaky tests (reasoning, not sourced).** A flaky test can fail under a mutant and make it
  "killed" for no reason (false kill), or fail the clean run (see #631). A test that depends on timing
  can time out under load (see #545), which looks like a kill or a timeout verdict. Mitigation: confirm
  the clean run is green more than once, re-run kills that matter, and keep the load low during
  measurement.

## 4. Implications for the spike's five questions

1. **Runs at all:** follow #504. Expect `also_copy` problems (#673). Verify the editable install by
   printing `module.__file__` from inside a mutant run (#486).
2. **Database:** run one child at a time first. Then raise it and compare verdicts. A shared database
   with many children is the known failure (#474, #545). `forkserver` is now fixed on main (#662, #652),
   but still shares the database. A database per child is not offered by mutmut, so a conftest that
   derives a database name from the child process would need to be built (the #474 commenter's
   approach is a model, but not confirmed to do this).
3. **Cost:** cold-start every measured run. Incremental after a one-function change is affected by #597
   (callers not re-tested) and #626 (test edits).
4. **Signal:** expect false survivors from #641 and #511-style environment patching. Treat KILLED from
   a single run as unconfirmed (#632).
5. **Gets in the way:** timeouts under load (#545, #670). Name-mangling versus invariant tests has no
   issue and has to be tested.

## Sources

- mutmut issues index: https://github.com/boxed/mutmut/issues
- Filtered lists used: https://github.com/boxed/mutmut/issues?q=is%3Aissue+django ,
  https://github.com/boxed/mutmut/issues?q=is%3Aissue+xdist+OR+fork+OR+parallel ,
  https://github.com/boxed/mutmut/issues?q=is%3Aissue+monitoring+OR+coverage+OR+memory+OR+mangl+OR+introspection+OR+cache
- Individual issues read: https://github.com/boxed/mutmut/issues/456 ,
  https://github.com/boxed/mutmut/issues/474 , https://github.com/boxed/mutmut/issues/486 ,
  https://github.com/boxed/mutmut/issues/504 , https://github.com/boxed/mutmut/issues/511 ,
  https://github.com/boxed/mutmut/issues/545 , https://github.com/boxed/mutmut/issues/555 ,
  https://github.com/boxed/mutmut/issues/578 , https://github.com/boxed/mutmut/issues/584 ,
  https://github.com/boxed/mutmut/issues/597 , https://github.com/boxed/mutmut/issues/626 ,
  https://github.com/boxed/mutmut/issues/632 , https://github.com/boxed/mutmut/issues/641 ,
  https://github.com/boxed/mutmut/issues/642
- Seen in lists only (title and state, not opened): #47, #480, #485, #498, #503, #511 neighbours, #518,
  #519, #528, #538, #541, #544, #556, #577, #582, #596, #601, #602, #608, #609, #610, #615, #618, #622,
  #624, #627, #631, #647, #652, #662, #663, #665, #667, #670, #673.
- General: https://www.cs.cornell.edu/~dgeisler/mutation/testing/2021/11/08/mutation-testing3.html ,
  https://arxiv.org/html/2601.19088v1 , https://arxiv.org/pdf/2404.09241 ,
  https://people.cs.umass.edu:443/~rjust/publ/industrial_mutation_icst_2018.pdf

status: ok
