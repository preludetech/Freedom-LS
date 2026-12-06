---
description: Push each paired package branch and pin this project to its commit
allowed-tools: Bash, Read
---

Makes the locked copy of each package match its paired worktree, so every copy of this branch that
runs the locked copy, the remote test run included, gets the same package code.

`<scripts>` is `${CLAUDE_PLUGIN_ROOT}/scripts`. When it lies inside the project, write it relative to
the project root with no `./` prefix, so it matches the project's allow entries.

## Step 1: Find the paired worktrees

For each name `python3 <scripts>/packages.py list` prints, `python3 <scripts>/packages.py worktree
<package>` prints its paired directory. A package is **paired** when that directory exists and its
`Link worktree` key is blank. A package with `Link worktree` set is skipped: its release is cut by
`/xpkg:finish_packages`.

No paired package: report `changed: none` and stop.

## Step 2: For each paired package

1. **Commit.** `git -C <worktree> status --porcelain` must print nothing. If it prints anything,
   commit that work in the package worktree first, by the package repo's conventions.
2. **Compare.** `<sha>` is `git -C <worktree> rev-parse HEAD`. When `uv.lock` already records
   `<sha>` for the package, it is in sync: go to the next package.
3. **Fetch.** When `git -C <worktree> ls-remote origin refs/heads/<branch>` prints the branch, run
   `git -C <worktree> fetch origin refs/heads/<branch>`. `<remote>` is the commit
   `git -C <worktree> rev-parse FETCH_HEAD` prints.
4. **Push.** The push is `git -C <worktree> push origin HEAD:refs/heads/<branch>`. Which form it
   takes depends on what origin holds:

   | Origin's branch | Do |
   |---|---|
   | Absent, or `git -C <worktree> merge-base --is-ancestor <remote> HEAD` exits 0 | Push. |
   | Otherwise, and `git -C <worktree> cherry HEAD <remote>` prints no line starting `+` | Origin holds only earlier copies of this worktree's commits, from before a rebase. Push with `--force-with-lease=refs/heads/<branch>:<remote>`. |
   | Otherwise | Origin holds work this worktree lacks. `git -C <worktree> rebase <remote>`, resolve conflicts, run the package's `Tests` until they pass, take `<sha>` again, then push. |

   Only this branch is ever forced; the package's main branch never is.
5. **Pin.** `<scripts>/pin_package.sh <package> <sha>`.

## Step 3: Commit the pins

When Step 2 pinned anything, commit `pyproject.toml` and `uv.lock`, and nothing else, with the
subject `Pin <package> to <short sha>` (one subject naming each package when several moved).

## Step 4: Verify

Run the check with the project environment's own interpreter, since `uv run` would re-sync first:

```
.venv/bin/python <scripts>/check_package_pins.py
```

Done when it exits 0. Report each package as `<package>: pinned to <short sha>` or
`<package>: in sync`.
