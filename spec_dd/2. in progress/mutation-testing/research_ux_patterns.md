# Research: developer-experience patterns for mutation-testing results

Topic `ux_patterns`. The "user" is a developer reading results. Short, because there is little to
decide.

## 1. mutmut 3's own interfaces

Verified against the mutmut README (https://github.com/boxed/mutmut):

- `mutmut run [pattern]` runs the mutants. A pattern such as `"my_module*"` limits it. It resumes
  where it stopped after an interrupt.
- `mutmut browse` opens a terminal UI. It lists mutants by status (killed, survived, no tests).
  Keys: `r` reruns the selected mutant, `f` retests a function, `m` retests a module, `s` shows
  mutants hidden under a surviving mutant that removes code. It is the intended triage loop: look
  at the diff, write or tighten a test, press `r`, see if it is now killed.
- `mutmut apply <mutant>` writes a mutant into the real source (also possible from browse). The
  README warns to commit the file first. Useful for reproducing a survivor by hand.
- `mutmut tests-for-mutant <name>` lists the tests that run against a mutant. Useful for
  deciding which test to strengthen.
- `mutmut export-cicd-stats` writes stats for CI. `mutmut badge --output mutation-score.json`
  turns them into Shields endpoint JSON. The README gives no format detail, so check the real
  output in the spike.
- Files in `mutants/` (or `mutants_dir`): mutated sources, per-file meta, `mutmut-stats.json`
  (delete to force a new stats phase) and `mutmut-debug.log`.

Not confirmed from the README, from memory of mutmut 3 and to be checked with `mutmut --help` in
the spike: `mutmut results` (prints the non-killed mutants as `module.x_func__mutmut_N: survived`,
`--all true` includes killed ones) and `mutmut show <name>` (prints the diff for one mutant).
Mutant names have the form `<module>.x_<function>__mutmut_<n>` (methods use `xǁClassǁmethod`),
so they group naturally by module and function.

No mutation-testing-elements or Stryker-schema export is documented for mutmut. The
mutation-testing-elements project (https://github.com/stryker-mutator/mutation-testing-elements)
is "a schema for mutation testing results with the web components to visualise it", maintained
under the Stryker org. Its page names no mutmut support. A converter would be custom work, which
is out of scope for a spike; browse plus a hand-written table is enough.

## 2. Recording survivors in a findings document

Common practice, and what suits a 20 to 30 mutant triage:

- One table row per triaged survivor. Suggested fields:
  - mutant id (`module.x_func__mutmut_N`)
  - file and function, with line number
  - mutation type (operator swap, constant change, `and`/`or` swap, string, argument removal,
    return value, etc.)
  - one-line diff (before and after)
  - verdict: real test gap, equivalent mutant, or noise
  - reason for the verdict (one sentence)
  - action: todo item reference for gaps, or candidate `disable_mutation_types` entry for noise
  - once fixed: the test added and a "killed on re-run" tick
- Group by module then function, because fixes land per function. Then add a second small
  table that counts verdicts by mutation type. That is what produces the
  `disable_mutation_types` list and the "at least a third are real gaps" go criterion in
  `answers.md`.
- Show the triage sample selection method (for example random per module) so the real-gap ratio
  is not biased.
- Keep equivalent mutants listed with the reason. A reader will otherwise re-triage them.

## 3. Handing survivors to developers

Patterns seen across tools (PIT, Stryker, Google's mutation testing write-up):

- Review-time: surface only survivors in changed lines, as a comment or report on the pull
  request. Google reports this works because it is a short, actionable list
  (https://research.google/pubs/state-of-mutation-testing-at-google/).
- Report-time: an HTML report (Stryker's mutation-testing-elements, PIT's HTML) with source,
  colour-coded mutants and a per-file score.
- Issue lists: one issue or todo per real gap, never one per survivor. Spec constraint here:
  real gaps go on the todo list (`sdd:protected:update_todo`) as test-fix items.
- Score is a trend signal, not a gate. This matches the settled "no threshold" decision.

For this spike: the findings table plus todo items is the whole hand-off. No HTML report needed.

## 4. A "how to run it for one app" note

Usually a short README section or doc with:

1. Prerequisite (dev dependency installed, `uv sync`).
2. The exact commands, copy-pasteable: stats/first run, run a single module with a pattern,
   `mutmut results`, `mutmut browse`.
3. Resource caps (the `answers.md` half-the-cores limit) and where `mutants/` lands (gitignored).
4. How to read a survivor and fix it: browse, write the test, press `r`.
5. Known gotchas found in the spike (database sharing, invariant tests, timeouts).

Keep to about a page and put it where the spec's deliverables say.

## References

- https://github.com/boxed/mutmut
- https://github.com/stryker-mutator/mutation-testing-elements
- https://research.google/pubs/state-of-mutation-testing-at-google/ (cited from memory, not fetched)

status: ok
