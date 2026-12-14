# Each spec mutation-tests the logic it changed

Spec 3 of 4 in the Mutation testing effort. Read the "Mutation testing" section of
`spec_dd/1. next/roadmap.md` first: it holds the build order, what this spec depends on and may
run beside, the decisions already taken and the assumptions every idea in the effort makes.

## What

When an SDD run finishes `implement_plan`, a project hook runs mutmut on the non-test,
non-migration `.py` files the branch changed in `freedom_ls/`. It writes the survivors and the
"no tests" mutants to a review list in the spec directory, and adds a todo item to triage them.
Each real gap gets a test on the branch before the review. When no such file changed, the hook
does nothing.

## Why

The spike found 13 real test gaps among 14 survivors in form_engine, nearly all in code whose
tests checked an error message by a fragment. Gaps like those are cheapest to close while the
spec that wrote the code is still open. A full app run is too slow for every spec (about 4 hours
for form_engine, cold), but a branch usually changes a handful of modules, which costs minutes to
an hour.

## What is settled

- The norm is "Each spec, on the logic it changed" in `docs/how tos/mutation-testing.md`.
- It runs once per spec, after `implement_plan` and before the review.
- Views, admin, `qa_helpers` and `dev_tools` are left out of the changed set.
- Survivors go in one of three bins: real gap, equivalent or noise, as in the how-to. Each real
  gap gets a test on the branch. Equivalents and noise are listed in the spec's todo with a reason.
- There is no score gate: the review list never fails a run.
- The `sdd` plugin stays generic. The hook and its FLS values sit in `.claude/sdd/config.md` and
  `fls-dev`.
- It targets files through the script `mutation-testing-2-scoped-runs` delivers.

## Open until the spec

- A time budget or mutant cap per spec, and what happens to a branch that exceeds it.
- Whether a new worktree can seed its cache from the main worktree's `mutants/`, so a spec only
  pays for the functions it changed.
- Which SDD step owns the triage: `implement_plan`'s last batch, a step of its own, or the
  review.
- Whether the run blocks the SDD run or goes on in the background while QA proceeds.

## Out of scope

- Running mutmut in CI or in the normal test runs, a mutation-score threshold, and more than one
  child.
- Whole-app runs, which belong to `mutation-testing-4-app-sweep`.

## Resources

- `spec_dd/2. in progress/mutation-testing/findings.md` (cost per mutant, incremental re-run
  costs, and the triage table under Question 4).
- `docs/how tos/mutation-testing.md` ("When to run it", and "Read and fix a survivor" for the
  three bins).
