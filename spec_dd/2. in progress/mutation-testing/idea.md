# Mutation testing spike: mutmut on form_engine

## What

Get mutmut 3 running against one FLS app, `freedom_ls/form_engine`, and find out whether
mutation testing can work here and what it costs. The output is a short findings report with
measured numbers, a go or no-go decision, and working mutmut config if the answer is go.

## Why

We want to find tests that pass without checking what they should: a missing assertion, an
assertion that's too loose, or a boundary that's never exercised. Mutation testing finds them by
changing the code and seeing whether any test fails. It's slow, and we've just spent a lot of work
making the test suite faster, so we need to measure before committing to it.

Background, tool choice and cost estimates are in `research_mutation_testing.md`, in this
directory.

## Why form_engine

It has dense, branchy, mostly pure logic in plain functions: `scoring.py`, `conditions.py`,
`served_paper.py`, `paging.py` and `page_flow.py`. mutmut 3 only mutates code inside functions,
so this app gives the most signal for each CPU-hour. Its tests include large parametrised cases
(`test_served_paper.py`), which also lets us see the cost side.

## Questions the spike must answer

1. **Does it run at all?** mutmut copies the source into `mutants/`. Do the Django app layout,
   `config/`, the conftests and the editable install still import from there? mutmut issues #456,
   #486 and #504 describe problems and a community recipe.
2. **Is the database safe?** mutmut forks a child for each mutant from a warmed-up parent, and
   the children share one test database. Check whether results stay correct when mutants run in
   parallel, with ordinary `django_db` tests and with `transaction=True` tests. If they don't,
   find what works: excluding transaction tests, `forkserver`, one child at a time, or one
   database per child.
3. **What does it cost?** Measure the stats phase, the first full run of the app, a second run
   with no changes (incremental), and a run after a one-function change. Record the mutant count,
   the average number of tests per mutant, wall time, CPU time, and the effect on other worktrees
   running at the same time.
4. **Is the signal useful?** Triage 20 to 30 surviving mutants and sort them into: real test gap,
   equivalent mutant, or noise worth suppressing. List the mutation types that are mostly noise,
   to go into `disable_mutation_types`.
5. **What gets in the way?** Do invariant tests that walk modules or `dir()` break on mutmut's
   generated names? Do the per-mutant timeouts give false results on a loaded machine?

## Settled

- The tool is mutmut 3. Cosmic Ray and mutmut 2 are fallbacks only if mutmut 3 can't be made to
  work.
- Playwright tests are excluded from mutant runs. Invariant tests are excluded unless the spike
  shows they're useful.
- mutmut is a dev dependency only. `mutants/` goes in `.gitignore`.
- The normal test runs, the test-tier config and CI don't change.
- No mutation-score threshold. Surviving mutants are a review list, not a gate.

## Deliverables

- `findings.md` in this directory: answers to the five questions, measured numbers, and the
  triaged mutants.
- If the answer is go: `[tool.mutmut]` config in `pyproject.toml`, and a short note on how to run
  it for one app.
- A recommendation for what comes next. For example: per-app runs on demand, a nightly GitHub
  Actions job sharded by app, or a run limited to the functions a branch changed.
- Real test gaps found during triage go on the todo list as test fixes.

## Out of scope

- Mutating any app other than form_engine.
- CI or nightly jobs.
- Adding Hypothesis property-based tests. That's a possible follow-up for gaps the spike finds.
- Deleting tests. Mutation results can't show a test is redundant on their own; see section 6 of
  the research.
