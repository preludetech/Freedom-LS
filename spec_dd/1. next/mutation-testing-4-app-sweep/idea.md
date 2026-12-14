# A weekly sweep mutation-tests one app at a time

Spec 4 of 4 in the Mutation testing effort. Read the "Mutation testing" section of
`spec_dd/1. next/roadmap.md` first: it holds the build order, what this spec depends on and may
run beside, the decisions already taken and the assumptions every idea in the effort makes.

## What

About once a week, a cold full mutmut run of the next app on the sweep list starts overnight on
`main`. A record keeps, for each app, the date of its last sweep, its mutant count, its survivors
and its "no tests" mutants. Small gaps are fixed as a hotfix. Larger gaps become an idea.

## Why

Per-spec runs in `mutation-testing-3-changed-files-per-spec` only reach code a branch touches. Most
of `freedom_ls` was written before mutation testing and will not be touched soon. A whole-package
run would take about 60 hours at one child. One app per night fits the machine and works through
the package in a few months.

## What is settled

- The norm is "A sweep, one app at a time" in `docs/how tos/mutation-testing.md`.
- The sweep order starts with the apps densest in logic: `course_access`, `registration_rules`,
  `deadlines`, `learner_progress`, `role_based_permissions`, `messaging_policy`, `revision`,
  `course_applications`, `site_aware_models`. The large UI-heavy apps come last:
  `educator_interface`, `content_engine`, `learner_interface`. The order can be changed by editing
  the list.
- `qa_helpers`, `dev_tools`, `google_tag`, `meta_pixel` and `tiktok_pixel` are never swept.
- `form_engine` was swept by the spike and rejoins the list after the last app.
- Sweeps run on `main`, cold, at one child, through the script `mutation-testing-2-scoped-runs`
  delivers.
- Survivors are triaged with the three bins in the how-to. There is no score gate.

## Open until the spec

- Whether a sweep is started by hand or by a scheduled task, and what a sweep does when the
  machine is busy.
- Where the sweep list and the record live: a file in the repo, or `docs/how tos/`.
- Whether an app with more than one night's worth of mutants is split across nights.

## Out of scope

- Running mutmut in CI or in the normal test runs, a mutation-score threshold, and more than one
  child.
- django-panel-framework and the control_plane_plugins scripts.

## Resources

- `spec_dd/2. in progress/mutation-testing/findings.md` (about 5 seconds a mutant at one child,
  and the 2,962 mutants form_engine produced from about 6,300 lines).
- `docs/how tos/mutation-testing.md` ("When to run it").
