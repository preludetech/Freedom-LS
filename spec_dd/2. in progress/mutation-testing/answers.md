# Answers: mutation-testing

Asked by `/sdd:start` before the spec was written.

- Q: The spike must end in go or no-go, but the idea gives no bar for "go". What should the decision rest on? → A: Stated criteria: go if form_engine's first full run fits an overnight window (about 8h wall time on this machine), incremental runs take minutes, and at least a third of the triaged surviving mutants are real test gaps. (asked up front)
- Q: Triage will turn up real test gaps in form_engine. Should this branch fix them? → A: Fix them here: each real gap gets a todo item and a test fix on this branch, then a re-run confirms the mutant is killed. (asked up front)
- Q: Mutant runs can saturate every core for hours while other worktrees run tests. How much of the machine may the spike use? → A: Capped at about half the cores so other worktrees stay usable, with one measured run at full width for comparison. (asked up front)
- Q: Creating the worktree stopped because the main checkout had two unrelated uncommitted changes. How to proceed? → A: Create the worktree anyway from committed main and leave both changes untouched. (asked up front)
- Q: mutmut 3.10.0 lacks line-level test selection and some false-survivor fixes that are on main only. Which mutmut should the spike pin? → A: PyPI 3.10.0, exact pin; findings say so if the missing feature changes the cost. (asked by spec_from_idea)
- Q: If parallel mutants corrupt each other through the shared test database, how far should the spike go? → A: Build a per-child database pool only if one child, parallel without transaction=True tests, and forkserver all fail to be both correct and inside the go bar. (asked by spec_from_idea)
