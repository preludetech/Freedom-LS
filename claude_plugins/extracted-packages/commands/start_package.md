---
description: Create the package worktree paired with the current branch and link it into this environment
argument-hint: <package>
allowed-tools: Bash, Read
---

`<package>` is a `###` heading under `## Packages` in `.claude/xpkg/config.md`. With no argument,
run `packages.py list`: one package is the argument; several, ask which.

`<scripts>` is `<PLUGINS_ROOT>/claude_plugins/extracted-packages/scripts`, where `PLUGINS_ROOT` is
the value of the `PLUGINS_ROOT="…"` line in the project's `claude.sh`. When it is `.`, write the
path with no `./` prefix so it matches the project's allow entries.

## Step 1: Create and link

```
<scripts>/start_package_worktree.sh <package>
```

It creates the worktree `<Repo>/<current branch>` on a package branch of the same name, cut from
the package's main branch, runs the package's `Setup` there, and installs it editable here. Run
again, it keeps the worktree and only re-links.

A non-zero exit prints its reason: relay it and stop.

## Step 2: Confirm the link

Find the package's import name from the `[project]` table or the package directory in the new
worktree, then:

```
uv run --no-sync python -c "import <module>; print(<module>.__file__)"
```

Done when the printed path is inside the new worktree. A `site-packages` path means the session
lacks `UV_NO_SYNC=1`: report "Keeping the link" from `Skill(xpkg:extracted-packages)` as the fix.

## Step 3: Report

The worktree path, its branch, and the package's `Tests` command.
