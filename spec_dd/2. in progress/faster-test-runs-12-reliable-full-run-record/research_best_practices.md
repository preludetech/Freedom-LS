# Best practices: a runner that records "full suite passed at commit X"

Grounded in `full_run_record.py` (verbs `start`, `write`, `resolve`; one `.ds-work/full_run_record_<branch>.txt` per branch; plain `write_text`). Sources are well-known public docs cited from background knowledge, not fetched this session.

## 1. Key the record on content, not just the commit SHA

- CI caches (Bazel, Nx, Turborepo, GitHub Actions `hashFiles`) key on a hash of the inputs, not the commit. A commit SHA changes on rebase, amend or an empty commit. A tree hash (`git rev-parse HEAD^{tree}`) changes only when content changes.
- Practical rule: record both. Keep the SHA for humans and for the selector's `sha..HEAD` range. Add the tree hash as the identity of what was tested. A later checkpoint that finds the same tree as the recorded one can skip with no selector call at all, even after a rebase. This also covers the existing "recorded commit no longer resolves" case: the tree hash still matches after a rebase.
- Dirty-tree detection: `git status --porcelain --untracked-files=no` is the standard check and what the script does. Add `--ignore-submodules=none` only if submodules matter. Untracked files can change test behaviour, so name that trade-off in the spec. The current choice (ignore them) is defensible, but a test that reads an untracked file is not covered.
- A stronger option for "what was tested" is to snapshot the tree up front: `git stash create` or `git write-tree` on a temporary index. That gives a tree hash that includes uncommitted edits, so a dirty start does not have to mean "record nothing". This is optional and bigger than the decision taken.
- Refs: https://git-scm.com/docs/git-status ; https://git-scm.com/docs/git-rev-parse ; https://docs.github.com/en/actions/reference/workflows-and-actions/expressions#hashfiles ; https://bazel.build/remote/caching

## 2. Atomic writes of the state file

- Write to a temp file in the same directory, `flush` + `os.fsync`, then `os.replace(tmp, final)`. `os.replace` is atomic on POSIX within one filesystem. A reader sees the old file or the new one, never a half-written one.
- Use `tempfile.NamedTemporaryFile(dir=path.parent, delete=False)` or a `.tmp.<pid>` name. Clean the temp file up on exception.
- The current `path.write_text` truncates and then writes. A crash or a concurrent `read` can see an empty file. `read()` already rejects anything that is not a full SHA, so the harm is small (it resolves to a full run). `os.replace` is still cheap and removes the window.
- Two writers on one branch: last writer wins with `os.replace`, which is fine here because both wrote a verified-tested value. If the value ever gets more than one field, take a lock (`fcntl.flock` on a sibling lockfile) around read-modify-write.
- Ref: https://docs.python.org/3/library/os.html#os.replace ; https://docs.python.org/3/library/tempfile.html

## 3. Recording as a side effect of the runner

- Put the write in the script that owns the exit status, not in prose steps. The runner already knows the verdict, so it should call the record logic itself after the pytest subprocess returns. This answers the open question: the test runner (`run_tests.py`) writes it, by importing or calling `full_run_record.py`'s `start` and `write` functions. It does not need a wrapper the agent calls.
- Verdict rule: pytest exit code 0 means pass. Exit 5 (no tests collected) is not a pass for this purpose. 1 (failures), 2 (interrupted), 3 (internal error), 4 (usage error) are not passes. Also treat a run that used `-x`, `--lf`, `-k`, `-m`, path arguments, or `--deselect` as not a full run. Record only when the invocation is the full suite, so the record is not forged by a partial run that exited 0. Pytest exit codes: https://docs.pytest.org/en/stable/reference/exit-codes.html
- Take the start snapshot (`start`) in the runner before spawning pytest, hold it in a variable, and compare after. Nothing is carried across processes by an agent.
- Hook choice: `pytest_sessionfinish(session, exitstatus)` is available (https://docs.pytest.org/en/stable/reference/reference.html#pytest.hookspec.pytest_sessionfinish). It is the right place only when the whole run is one pytest process. With pytest-xdist the controller runs it and workers do not, so guard with `not hasattr(config, "workerinput")`. A sessionfinish hook cannot see that the invocation was partial unless it inspects `config.args` and options. It also cannot print after the runner's own summary. Since `run_tests.py` already wraps pytest, a wrapper-level write after `subprocess` returns is simpler and has fewer failure modes. The hook route is better only when people also run bare `pytest`.
- Make the record step never change the test exit code. A record failure (I/O error) should print a reason and leave the runner's exit status equal to pytest's. Catch `OSError` specifically.
- Run the record step in a `finally`-safe path: on Ctrl-C or a crash, the verdict is `incomplete` and nothing is recorded.

## 4. Make "why nothing was recorded" observable

- Exactly one stable, greppable line on stdout (and last, after the pytest summary), for example `full-run-record: recorded <sha7>` or `full-run-record: not recorded: <reason>`. Use a fixed prefix so `implement_plan` and `finish_worktree` can pick it up by `grep`/`startswith`.
- Reasons come from a closed set (verdict not pass, detached HEAD, dirty at start, HEAD moved with test-visible commits, partial invocation, write failed). The existing `write()` strings are already this shape. Keep them as constants so the reports can be tested.
- Persist the last outcome too. Write a small sidecar (`full_run_record_<branch>.last.txt`, or one JSON file with `sha`, `tree`, `at`, `reason`). A later `resolve` that says "no full-run record" can then add "last run on <time> recorded nothing: <reason>". Without it, the line vanishes with the terminal and the 5-of-7 problem comes back. Log files that already capture runner output also carry the line.
- Do not exit non-zero for "not recorded". It is not a test failure, and CI-style tools treat the exit code as the verdict. The line carries the signal.
- Make the line unconditional: print it on every path, including early returns, so a missing line itself means the runner crashed.

## 5. Concurrent commits during a 25-minute run

- A commit SHA read at start and compared at end is the standard compare-and-swap pattern for this (check HEAD still equals the start value immediately before the write). It has a small gap between check and write, but a race there only leaves a stale-but-true record because the record names the start commit, not HEAD. That is safe.
- Decision to implement: when HEAD moved, compute the commits `start..HEAD` and run the test-impact selector on that range. If the selector answers `none`, record the start SHA (it is what was tested, and the later commits touched nothing a test reads). If it answers anything else, or the selector fails or prints no tier, record nothing and say why, including the number of commits and the first escalating path. This matches the selector's existing "unknown means full" rule in `run_selector`.
- Subtleties to cover:
  - Tests read the working tree, not the commit. Another process's edits during the run may have been seen by some tests. The post-run `git status` clean check and the selector's `--working-tree` flag cover uncommitted edits. Keep both checks.
  - A branch switch, rebase, `reset --hard` or amend during the run makes `start..HEAD` not a fast-forward. Check `git merge-base --is-ancestor <start> HEAD`. If false, record nothing and say "history rewritten during the run".
  - Detached HEAD or a branch change at the end: re-resolve the branch name and compare it with the start branch. Record under the start branch only.
  - Record the start SHA, never HEAD at end. That is what satisfies "never record a commit it did not test".
- To make a stronger guarantee, tests can run from a throwaway `git worktree add` at the start SHA. Concurrent commits to the main worktree then cannot affect what is tested at all. This costs a worktree and an environment setup (virtualenv, database), so it is likely too heavy for a 25-minute Django suite. Name it as the rejected alternative.
- Refs: https://git-scm.com/docs/git-merge-base (`--is-ancestor`) ; https://git-scm.com/docs/git-worktree

## Summary for the spec

1. Runner owns start snapshot, pytest exit code, and the write. No agent steps.
2. Record only for a genuine full-suite invocation that exited 0.
3. Store the start SHA, ideally plus its tree hash. Write via temp file + `os.replace`.
4. If HEAD moved, require `start` is an ancestor of HEAD and the selector says `none` on `start..HEAD` with `--working-tree`. Otherwise record nothing.
5. Print one prefixed line on every path, last. Persist the last outcome so later checkpoints can quote it. Never change the exit code.

status: ok
