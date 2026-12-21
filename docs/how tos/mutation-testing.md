# Mutation testing with mutmut

Mutation testing finds tests that pass without checking what they should. mutmut makes one small
change to the code (a **mutant**), runs the tests that reach it, and records whether any failed.
A mutant no test catches is a **survivor**, and each survivor is a candidate test gap.

It is set up for one app, `freedom_ls/form_engine`, and is run by hand. It is not part of the
normal test runs or CI, and there is no score to meet: the survivors are a review list.

## When to run it

A cold run costs about 5 seconds a mutant, about 4 hours for form_engine, and about 60 hours for
the whole package. So no run covers everything, and none is a gate.

- **Each spec, on the logic it changed.** When a branch changes non-test, non-migration `.py`
  files in `freedom_ls/`, run mutmut on just those files once, after `implement_plan` and before
  the review. Leave out views, admin, `qa_helpers` and `dev_tools`. Sort the survivors into the
  three bins below: write a test for each real gap on the branch, and list the equivalents in the
  spec's todo. Skip the run when no such file changed. Until the script can target files
  (`<Spec root>/1_next/mutation-testing-2-scoped-runs/idea.md`), this means pointing `[tool.mutmut]`
  at the files by hand, as described under "Pointing it at another app".
- **A sweep, one app at a time.** About once a week, start a cold full run of the next app on the
  sweep list overnight on `main`. Fix small gaps as a hotfix and turn larger ones into an idea.
  The list and the record of past sweeps come with
  `<Spec root>/1_next/mutation-testing-4-app-sweep/idea.md`.
- **Never** in CI or the normal test runs, never with more than one child, and never against a
  mutation-score threshold.

## Run it

Install the dev dependency group, which holds mutmut, once after pulling:

```
uv sync --group dev
```

Start every run with the script, from any directory:

```
scripts/mutation_test.sh
```

| Run | Time on form_engine |
| --- | --- |
| First full run, with no `mutants/` directory | about 4 hours 10 minutes |
| Re-run with nothing changed | 1 to 2 minutes |
| Re-run after changing one function | about 2 minutes |

A first run is an overnight job. mutmut keeps its copy of the code and every verdict in
`mutants/`, which git ignores, so later runs test only the mutants whose function changed.

Then list the results. Run `mutmut results`, `browse` and `show` from the repo root: unlike the
script, they read `mutants/` from the current directory.

```
uv run mutmut results
```

A healthy form_engine run reports 1 survivor (the known equivalent below) and 20 mutants with no
tests: 19 in `render_form_page` and 1 in `FormContent.__str__`, which no test reaches.

## Read and fix a survivor

```
uv run mutmut browse
```

`mutmut browse` opens a terminal viewer: modules and functions on the left, the selected mutant's
diff on the right, and the available keys along the bottom. Do not use its retest keys (`r`, `f`
and `m`): they start `mutmut run` without the script, which runs one child per CPU and brings
back the false timeouts described under "One child only". Retest with the script instead, as
shown below. To see one diff without the viewer:

```
uv run mutmut show freedom_ls.form_engine.schema.x__check_group__mutmut_3
```

Sort each survivor into one of three bins:

- **Real gap.** The change breaks behaviour and no test noticed. Write a test that passes on the
  real code and would fail on the mutant. On form_engine, 13 of the first 14 survivors were real
  gaps, and 12 of those were error messages that tests checked by a fragment instead of in full.
- **Equivalent.** The change cannot alter behaviour, so no test can catch it. Leave it as a
  survivor. The one known case is `declarations.x_declaration_text_hash__mutmut_4`, which
  changes `.encode("utf-8")` to `.encode("UTF-8")`.
- **Noise.** The change is real but not worth a test. None has turned up so far.

Confirm a fix by re-running the mutant by name. It should now report killed:

```
scripts/mutation_test.sh "freedom_ls.form_engine.schema.x__check_group__mutmut_3"
```

When fixing several survivors, write all the tests first, then finish with one
`scripts/mutation_test.sh` with no argument. Editing a test file resets the verdict of every
function that file covers, and the no-argument run re-tests them in one pass.

## One child only

The script runs mutmut with `--max-children 1`, under `nice`, and `ionice` on Linux. Do not raise the child
count. With 8 children a run finishes in about an hour, but about 400 mutants that one child kills
are reported as timeouts instead, and which ones changes from run to run. Two causes are likely.
Upstream bug [boxed/mutmut#545](https://github.com/boxed/mutmut/issues/545) makes the per-mutant
time limit ignore how many children are running. And every child uses the same test database,
because mutmut 3.10 gives no hook to point each child at its own.

## Gotchas

- **A mutant name on the command line always re-tests.** Any name or glob re-tests every mutant
  it matches, whatever `mutants/` already holds. `scripts/mutation_test.sh "freedom_ls.form_engine*"`
  is a full 4-hour run. Start incremental runs with no argument.
- **A changed function does not re-test its callers.** mutmut re-tests the mutants of the
  function you edited, not of the functions that call it (upstream #597 and #657). After a change
  to widely used code, delete `mutants/` and do a full run.
- **Start cold after a config change.** Old verdicts, timeouts included, are replayed as final.
  After editing `[tool.mutmut]`, run `rm -rf mutants/` first.
- **Start cold after editing a non-Python file, or deleting or renaming a module.** mutmut never
  re-copies a file that `mutants/` already holds, except `.py` files. An edited template or YAML
  file stays at its old version in the copy, and a deleted or renamed module or test file stays
  in it and is still collected. Run `rm -rf mutants/` first.
- **Stopping a background run.** A run started in the background ignores Ctrl-C and SIGINT. Stop
  it with `kill <pid>` (SIGTERM).
- **The mypy exclude must stay.** `mutants/` is excluded from mypy in `pyproject.toml`. Without
  the exclude, mypy and the pre-commit hook report about 150,000 errors from the generated code.
- **Its own test database.** A mutmut run uses a test database with the suffix `_mutmut`, so it
  does not collide with a normal `uv run pytest` in the same worktree.
- **Playwright, migration and invariant tests are left out** of mutant runs by
  `pytest_add_cli_args` in `[tool.mutmut]`.

## Pointing it at another app

Only form_engine has been measured. Until the script takes a target
(`<Spec root>/1_next/mutation-testing-2-scoped-runs/idea.md`), try another app by changing these `[tool.mutmut]` entries in
`pyproject.toml` to the new app's paths, delete `mutants/`, and run the script:

- `only_mutate`
- the three `--ignore=` paths in `pytest_add_cli_args`
- `pytest_add_cli_args_test_selection`

`source_paths` stays `freedom_ls/`: the whole package is copied because a narrower path breaks its
imports. Expect the run time to scale with the mutant count, at about 5 seconds a mutant with one
child (form_engine has 2,962).
