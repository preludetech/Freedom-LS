# Mutation runs target an app or a set of files

Spec 2 of 4 in the Mutation testing effort. Read the "Mutation testing" section of
`spec_dd/1. next/roadmap.md` first: it holds the build order, what this spec depends on and may
run beside, the decisions already taken and the assumptions every idea in the effort makes.

## What

`scripts/mutation_test.sh` takes a target, either one app or a list of source files, and mutates
and tests only that target. Nobody edits `[tool.mutmut]` in `pyproject.toml` to change what is
mutated. Each target keeps its own verdicts, so a run on one target does not throw away another's
warm cache.

## Why

The spike set mutmut up for `freedom_ls/form_engine` only. To point it anywhere else today,
someone edits four `[tool.mutmut]` entries by hand (`only_mutate`, three `--ignore=` paths and
`pytest_add_cli_args_test_selection`), deletes `mutants/` and starts a cold run. A config change
also replays stale verdicts unless `mutants/` is deleted first. That's acceptable for one app tried
once, but not for the per-spec runs in `mutation-testing-3-changed-files-per-spec` or the weekly
sweep in `mutation-testing-4-app-sweep`, which both need a target chosen per run. A cold run costs
about 5 seconds a mutant, so losing a warm cache costs hours.

## What is settled

- A run is always one child, under `nice` and `ionice`, through `scripts/mutation_test.sh`.
- `source_paths` stays `freedom_ls/`: a narrower path breaks the package's imports under
  `mutants/`.
- Migrations, tests, `conftest.py` and `factories.py` are never mutated. Playwright, migration and
  invariant tests never run against mutants.
- With no target, the script keeps today's behaviour: an incremental run of form_engine.
- An incremental run starts with no mutant argument, because any name or glob re-tests every
  mutant it matches.
- A run on one target never resets or reuses another target's verdicts.

## Open until the spec

- Whether each target gets its own `mutants/` directory or the script writes the mutmut config
  for each run.
- How a source file maps to the tests that run against it: the app's `tests/` directory, the
  mirrored test file, or the map the test selector already builds from a diff.
- Whether "a list of files" spans apps in one run, or is split into one run per app.

## Out of scope

- Running mutmut in CI or in the normal test runs, a mutation-score threshold, and more than one
  child.
- django-panel-framework and the control_plane_plugins scripts.

## Resources

- `spec_dd/2. in progress/mutation-testing/findings.md` (the spike's measured costs, and the
  `only_mutate` and mutant-argument traps under Question 3).
- `docs/how tos/mutation-testing.md` ("When to run it" holds the norm this effort implements;
  "Pointing it at another app" holds the manual steps this spec replaces).
