---
description: Release each package this branch changed, pin this project to the release and remove the paired worktree
allowed-tools: Bash, Read, Edit, Write, Glob, Grep
---

Inputs from the caller: `mode: hook` when another command runs this before the branch lands. It
needs no other input. In either mode it commits its own work.

Runs on the host branch, before it lands. Pushing a package's main branch and its release tag is
this command's job; it needs no further confirmation when the project's instructions authorise it,
and asks first when they do not.

`<scripts>` is `<PLUGINS_ROOT>/claude_plugins/extracted-packages/scripts`, where `PLUGINS_ROOT` is
the value of the `PLUGINS_ROOT="…"` line in the project's `claude.sh`. When it is `.`, write the
path with no `./` prefix so it matches the project's allow entries.

## Step 1: Find the work to release

For each name `python3 <scripts>/packages.py list` prints, read its keys with
`python3 <scripts>/packages.py get <package> <key>` and its directory with
`python3 <scripts>/packages.py worktree <package>`. `<main>` is the package's main worktree,
`<Repo>/<Main branch>`.

| The package's state | Do |
|---|---|
| No `Repo`, or the directory does not exist | Nothing. |
| `Link worktree` is blank, and the paired branch has commits the main branch lacks (`git -C <Repo> log <Main branch>..<branch>`) | Steps 2 to 6. |
| `Link worktree` is blank, and the paired branch has no such commits | Step 6 only, unless the pin is a commit: then Steps 4 to 6. |
| `Link worktree` is set, and `uv.lock` records the linked worktree's `HEAD` under a release tag | Nothing. |
| `Link worktree` is set, otherwise | Steps 3 to 5, in the linked worktree. |

Nothing to do for any package: end with `status: ok · released: none`.

Any step that fails for a package ends the command with
`status: failed · reason: <package>: <what failed>`. Nothing later runs: a package is never pushed
with failing tests, and the host is never pinned to an unpushed release.

## Step 2: Bring the branch onto the package's main branch

1. `git -C <worktree> status --porcelain` must print nothing; commit what it lists, by the package
   repo's conventions.
2. `git -C <main> status --porcelain` must print nothing. Uncommitted work there is someone
   else's: stop with `status: failed · reason: <package>: main worktree has uncommitted changes`.
3. `git -C <main> pull --ff-only origin <Main branch>`.
4. `git -C <worktree> rebase <Main branch>`. Resolve conflicts in the paired worktree.
5. Run `Tests` in the paired worktree. They pass.
6. `git -C <main> merge --ff-only <branch>`.

## Step 3: Test the main branch

In `<main>`, run `Setup`, then `Tests`. They pass.

## Step 4: Release

Read `<main>/<Release guide>` and follow it to the point where the release commit and its tag
exist locally on the main branch. With no `Release guide`: raise the version in the package's
`pyproject.toml` (a fix raises the patch number, anything else the minor number), add the change to
its changelog when it keeps one, commit, and tag the commit `v<version>`.

Then push both:

```
git -C <main> push origin <Main branch> <tag>
```

Done when `git -C <main> ls-remote origin refs/tags/<tag>` prints the tag.

## Step 5: Pin the host to the release

```
<scripts>/pin_package.sh <package> <tag>
```

Commit `pyproject.toml` and `uv.lock`, and nothing else, with the subject
`Pin <package> to <tag>`.

## Step 6: Remove the paired worktree

Skip this step when `Link worktree` is set.

```
git -C <Repo> worktree remove <worktree>
git -C <Repo> branch -d <branch>
```

Delete the remote branch when `git -C <Repo> ls-remote origin refs/heads/<branch>` prints it:
`git -C <Repo> push origin --delete <branch>`.

## Step 7: Restore the environment and verify

Run `uv sync`, so the environment holds the released copies in place of links to removed
worktrees. Then, with the project environment's own interpreter:

```
.venv/bin/python <scripts>/check_package_pins.py --landing
```

Done when the check exits 0. End with:

```
status: ok · released: <package>@<tag> [<package>@<tag> …]
```
