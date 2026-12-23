# Mutation testing with mutmut

mutmut makes one small change to the code (a **mutant**), runs the tests that reach it, and records a
**survivor** when none fails. It covers `freedom_ls/form_engine` and runs by hand. Survivors are a
review list: there is no score to meet.

## When to run it

A cold run costs about 5 seconds a mutant: about 4 hours for form_engine and 60 for the whole package.

- **On a branch's changed logic.** When non-test, non-migration `.py` files in `freedom_ls/` change,
  run it on those files once, after `implement_plan` and before review. Leave out views, admin,
  `qa_helpers` and `dev_tools`. Point `[tool.mutmut]` at the files by hand
  ([Pointing it at another app](#pointing-it-at-another-app)). Write a test on the branch for each
  real gap, and list the equivalents in the spec.
- **As a sweep, one app at a time**, about weekly: a cold full run overnight on `main`. Fix small gaps
  as a hotfix and turn larger ones into an idea.

Keep it out of CI and the normal test runs, set no mutation-score threshold, and keep it to one child.

## Run it

```
uv sync --group dev        # once: installs mutmut
scripts/mutation_test.sh   # from any directory
uv run mutmut results      # from the repo root
```

The first full run takes about 4 hours 10 minutes. mutmut keeps its code copy and verdicts in
`mutants/` (git-ignored), so a later run takes 1 to 2 minutes, or about 2 after changing one function.
`results`, `browse` and `show` read `mutants/` from the current directory.

A healthy form_engine run reports 1 survivor (the equivalent below) and 20 mutants with no tests: 19
in `render_form_page` and 1 in `FormContent.__str__`.

## Read and fix a survivor

```
uv run mutmut show freedom_ls.form_engine.schema.x__check_group__mutmut_3
```

`uv run mutmut browse` shows the same diffs in a terminal viewer. Leave its retest keys (`r`, `f`,
`m`) alone: they start `mutmut run` without the script, with one child per CPU.

Sort each survivor into one of three bins:

- **Real gap.** The change breaks behaviour unnoticed. Write a test that passes on the real code and
  fails on the mutant. Error messages checked by a fragment instead of in full are a common one.
- **Equivalent.** The change cannot alter behaviour, so leave it. The known case is
  `declarations.x_declaration_text_hash__mutmut_4`, `.encode("utf-8")` to `.encode("UTF-8")`.
- **Noise.** A real change that is not worth a test.

Confirm a fix by name; it should report killed:

```
scripts/mutation_test.sh "freedom_ls.form_engine.schema.x__check_group__mutmut_3"
```

For several survivors, write all the tests, then run the script with no argument: editing a test file
resets the verdicts of the functions it covers, and one pass re-tests them.

## One child only

The script passes `--max-children 1` and lowers its CPU priority (and I/O priority on Linux). With 8
children a run takes about an hour, but about 400 mutants that one child kills report as timeouts, a
different set each run. Likely causes: the per-mutant time limit ignores the number of running
children ([boxed/mutmut#545](https://github.com/boxed/mutmut/issues/545)), and mutmut 3.10 has no
hook to give each child its own test database.

## Gotchas

- **A mutant name or glob always re-tests** everything it matches:
  `scripts/mutation_test.sh "freedom_ls.form_engine*"` is a full 4-hour run. Start incremental runs
  with no argument.
- **A changed function does not re-test its callers** (upstream #597 and #657). After changing widely
  used code, delete `mutants/`.
- **Delete `mutants/` after editing `[tool.mutmut]`**, or old verdicts, timeouts included, replay.
- **Delete `mutants/` after editing a non-Python file, or deleting or renaming a module.** mutmut
  re-copies only `.py` files, and the old module or test stays in the copy and is still collected.
- **Stop a background run with `kill <pid>`** (SIGTERM). It ignores Ctrl-C and SIGINT.
- **Keep `mutants/` in the mypy exclude** in `pyproject.toml`: without it, mypy and the pre-commit
  hook report about 150,000 errors.
- A mutmut run has its own test database (suffix `_mutmut`), so it can run beside `uv run pytest`.
- `pytest_add_cli_args` in `[tool.mutmut]` leaves Playwright, migration and invariant tests out.

## Pointing it at another app

In `[tool.mutmut]` in `pyproject.toml`, change these to the new paths, delete `mutants/` and run the
script:

- `only_mutate`
- the three `--ignore=` paths in `pytest_add_cli_args`
- `pytest_add_cli_args_test_selection`

`source_paths` stays `freedom_ls/`: a narrower copy breaks the package's imports. Run time scales
with the mutant count (form_engine has 2,962).
