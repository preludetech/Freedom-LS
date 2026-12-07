# Research: prior art for mutation testing

Researched 2026-12-07. Web pages were read through a fetch model, so numbers are summaries; check them before quoting.

## 1. In this repo

Mutation testing has never been run in FLS. Nothing in `docs/`, `pyproject.toml` (no `mutmut`, `cosmic-ray` or `hypothesis`; only `pytest-xdist` and a `--dist loadfile` note) or the code mentions it. What exists is planning text only:

- `spec_dd/3. done/2026-04-28_07:25_testing-best-practice/` (`idea.md` lines 75-83, `research_tooling.md` sections 3 and the ranking table, rows 10, 17, 21): the earlier plan. It chose `mutmut` over `cosmic-ray` ("slower setup, slightly worse detection rate"; cosmic-ray on the "skip" list). It said to run mutmut "quarterly, manual, on scoring + validators only. Not in CI", and rated the value "Low" for the whole codebase. It proposed Hypothesis for scoring strategies and deadline arithmetic, "evaluate after a month". Neither was ever installed.
- `2026-04-29_09:05_testing-best-practice-phase-2-tooling-quick-wins/1. spec.md` line 62: explicitly deferred `hypothesis` and `mutmut` to "later, smaller specs". No such spec was written until this one.
- `2026-11-23_05:56_faster-test-runs-6-prune-slow-tests/research_best_practices.md` line 42: suggested mutmut or hand-mutation only on the module of a specific test removal, because "full mutation testing on this size of suite is too slow". It was not done.
- `2026-10-10_08:57_user-communication-3-messaging-policy/research_educator_and_peer_queries.md` line 100 and `2026-11-21_11:09_sacaa-compliance-2-shuffle/research_best_practices.md` line 254: both noted FLS has no Hypothesis dependency and used a deterministic factory-built scenario matrix or seeded loop instead. So property-style tests exist without Hypothesis.
- `spec_dd/1. next/roadmap.md` lines 19 and 419: this spec is the only roadmap entry on the topic (priority not set).
- `faster-test-runs` outcomes (specs 1, 3, 4, 6, 8, 10, 5 in `3. done/`, plus `1. next/faster-test-runs/research_test_timings.md`): the suite was made faster by a fast password hasher, a permission-matrix test, Playwright consolidation, pruning slow tests, a narrower targeted tier, failed-only reruns and full-suite-on-GitHub-Actions. The timings that matter for mutation cost (quoted in `research_mutation_testing.md`): 19.5k tests, 55 to 65s database setup per pytest process, about 0.36s per DB test, and a unit CI job near its 15-minute cap. Those specs reduce per-test cost, which is the multiplier mutation testing pays per mutant. Open follow-ups (`faster-test-runs-2-reuse-test-database`, `-9-machine-wide-test-run-limit`) are relevant to the half-the-cores cap in `answers.md`.

Lesson from the repo history: three earlier specs each judged mutation testing "too slow / later / small subset only". The subset-first, manual, no-CI stance in this spike matches that, and nothing in the repo contradicts it.

## 2. Elsewhere: reported experiences

None of these is a large Django codebase. No Django-scale mutmut 3 write-up with run times turned up in this search.

| Source | Project and tool | Reported cost | Result and what was hard |
|---|---|---|---|
| Ned Batchelder, 2019 (mutmut 1/2 era) https://nedbatchelder.com/blog/201903/mutmut | `templite` (26 tests, under 1s) and `edx-lint` (~10s suite) | templite: 154 mutants in ~1 minute. edx-lint: 513 mutants in ~43 minutes | templite: 8 survivors, 4 real gaps (one a substring-match error-message assertion that needed anchoring), 3 false positives, 1 uncovered Python 2 line. edx-lint: 165 of 513 survived, not reviewed. Equivalent mutants (`>` to `>=` in `elif`) were reported as gaps and hard to suppress. Verdict: useful as an occasional expensive check, not routine. |
| Mike Crowe, dev.to, "The tests that would not notice" https://dev.to/drmikecrowe/the-tests-that-would-not-notice-4mi6 | FastAPI backend plus SvelteKit frontend, ~3,400 lines, mutmut 3.8 and StrykerJS | Backend sweep ~6 min (once ~35 min when other jobs overlapped, cause unknown). ~1,760 backend mutants | Backend detection 65% to 82% (survivors 613 to 319) after ~4 hours active work. Real finds: wrong-object read, a greedy regex breaking 123 of 354 pages, a leaked auth-override fixture causing order-dependent failures, a test that could never fail. Pain: copied test tree needed every runtime-read file listed, a dangling symlink crashed the copy, forked workers crashed on macOS (383 false "segfault" mutants), ~170 timeouts counted as detected and never examined, no threshold set. |
| mutmut issue #504, Django recipe https://github.com/boxed/mutmut/issues/504 | Django 5.2, Python 3.14, pyrefly; one ~600-line service module | No measured times; scoping by glob "takes minutes instead of hours" (qualitative) | 157 mutants: 103 killed, 27 rejected by the type checker (`type_check_command` drops ~15-20%), 27 survived (logger arguments, a no-op `dict.pop`). Recipe: root `conftest.py` that calls `django.setup()`, `setup_test_environment()` and `setup_databases(keepdb=True)` through `DiscoverRunner`, guarded by `_TestState`; no pytest-django; `also_copy` the conftest; one test file per target through `pytest_add_cli_args_test_selection`. Caveats: conftest re-runs several times per process (maintainer surprised; PR #510 `hot_fork_warmup=import` may help), config keys were being renamed (`paths_to_mutate` to `source_paths`, `only_mutate`, PR #505), keepdb leaves a test DB that blocks later `manage.py test` without `--noinput`. This recipe does not use pytest-django, which FLS does, so it needs adapting. |
| mutmut issues listing (django filter) https://github.com/boxed/mutmut/issues?q=django | Maintainer tracker | n/a | Open: #456 (Django app import paths), #486 (copy to temp dir breaks editable installs), #503 (no `TestCase` example), #504 (recipe), #545 (timeout budget ignores parallelism), PR #657 (re-test cached mutants whose tests also run changed functions). Confirms none of the Django problems are fixed upstream. |
| pytest-gremlins Django cookbook https://pytest-gremlins.readthedocs.io/en/latest/cookbook/django/ | A different, newer tool | no numbers | Advice: in-memory SQLite, flush DB after each test or `transaction=True`, module-scoped `django_db_setup`, exclude migrations, run comparison/boolean operators first. Not usable as is: FLS uses PostgreSQL 17. |
| Tessl "mutmut pitfalls" https://tessl.io/registry/testland/mutmut-mutation/files/references/mutmut-pitfalls.md | Generic guide | "10-60 min on medium codebases" (unsourced) | Don't run full mutation per PR; schedule weekly and scope per PR; don't use `pragma: no mutate` as an escape hatch; don't mutate third-party code; no unrealistic score gates. |
| Other general guides found, not read in depth: Codecov https://about.codecov.io/blog/getting-started-with-mutation-testing-in-python-with-mutmut/ ; Poka https://medium.com/poka-techblog/hunting-mutants-with-mutmut-5f575b625598 (403 on fetch) ; cosmic-ray docs https://cosmic-ray.readthedocs.io/en/stable/how-tos/implementation.html | | | Cosmic Ray's own docs say its default local, one-at-a-time mode is too slow for many real cases, and offer a Celery/RabbitMQ distributor, which is heavier to set up. |

## 3. Searches that found nothing

- No report of mutmut 3 with pytest-django and a shared PostgreSQL test database running mutants in parallel, good or bad. The search found only inference: pytest-django isolates databases per xdist worker by name suffix, which does not apply to mutmut's fork-per-mutant model. Question 2 of the idea is genuinely unanswered in public sources.
- No abandonment story for cosmic-ray on a Django project.
- No published run time for mutmut on a Django codebase of 100k+ lines.

## 4. What this means for the spike

- Scale evidence is thin. Published costs are small projects (hundreds to ~1,800 mutants, minutes to under an hour). The 8-hour overnight bar in `answers.md` has no public precedent to check it against, so the spike's own measurements are the only evidence.
- Expected yield matches the idea's "one third are real gaps" bar loosely: Ned found about half of 8 survivors were real gaps, and Crowe found several real bugs but also many logger and equivalent survivors. Plan on logging-argument mutants being the main noise class (candidate for `disable_mutation_types` or `do_not_mutate_patterns`).
- Known traps to test early: copy-to-`mutants/` import problems (#456, #486), conftest re-running, test files read at runtime missing from the copy (`also_copy`), timeouts on a loaded machine counted as kills (Crowe's ~170 unexamined timeouts, #545), and survivors from substring-matching assertions.
- Type-check filtering (`type_check_command`) cut ~15-20% of mutants in the Django recipe; worth measuring, noting that it can hide real gaps.
- The recipe's `keepdb=True` approach avoids the per-process database setup (55 to 65s here), which matters for FLS because of the forked-child cost model.

## Sources

- https://nedbatchelder.com/blog/201903/mutmut
- https://dev.to/drmikecrowe/the-tests-that-would-not-notice-4mi6
- https://github.com/boxed/mutmut/issues/504
- https://github.com/boxed/mutmut/issues?q=django
- https://pytest-gremlins.readthedocs.io/en/latest/cookbook/django/
- https://tessl.io/registry/testland/mutmut-mutation/files/references/mutmut-pitfalls.md
- https://about.codecov.io/blog/getting-started-with-mutation-testing-in-python-with-mutmut/
- https://cosmic-ray.readthedocs.io/en/stable/how-tos/implementation.html

status: ok
