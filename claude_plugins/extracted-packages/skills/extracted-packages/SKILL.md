---
name: extracted-packages
description: Extracted packages, the libraries this project installs from their own git repos and lists in `.claude/xpkg/config.md`. Use when a spec, plan or change touches code that lives in one, when a rebase conflicts on a package pin in `pyproject.toml` or `uv.lock`, when an import resolves to the wrong copy of a package, and when extracting or registering a new package.
allowed-tools: Read, Grep, Glob, Bash
---

# Extracted packages

The **host** is this project. A **package** is a library the host installs from its own git repo.
Each one is a `### <distribution name>` section under `## Packages` in `.claude/xpkg/config.md`;
`config.local.md` overrides it key by key and holds the machine's `Repo` path.

A package's `Repo` is a bare repo whose worktrees sit inside it: `<Repo>/<Main branch>` is its
main worktree. The **paired worktree** of a host branch is `<Repo>/<host branch>`, on a package
branch of the same name. The **pin** is the git ref in the host's `pyproject.toml` requirement,
with the commit `uv.lock` records for it.

## Which copy a host worktree runs

- A host worktree with a paired worktree runs it, installed editable. Edits there are live in the
  host.
- Every other host worktree runs the locked copy in its environment. That includes a batch or
  scratch worktree on another branch name, and any machine without the `Repo`.

Check which one is in use:

```
uv run --no-sync python -c "import <module>; print(<module>.__file__)"
```

A path inside `<Repo>` is the paired worktree. A `site-packages` path is the locked copy.

## Changing package code

Package code changes only in the paired worktree, on its branch. The package's main worktree and
`site-packages` are never edited.

1. **Start.** The first time the host branch needs a package change, run
   `/xpkg:start_package <package>`. It creates the paired worktree and links it. The branch is the
   one origin already holds, or a new one cut from the package's main branch.
2. **Work.** Edit and test in the paired worktree with the package's own `Tests` command, and
   commit there by the package repo's conventions. Run the host's tests from the host worktree.
3. **Sync the pin.** Run `/xpkg:sync_pin` after committing package work and before any of these:
   pushing the host branch, running the host's tests in another worktree, or handing work to an
   agent in another worktree. It pushes the package branch and pins the host to that commit, so
   every copy of the host branch that runs the locked copy gets the same package code.
4. **Finish.** `/xpkg:finish_packages` releases the package and pins the host to the release. It
   runs before the host branch lands; a project that wires it as a finish hook runs it for you.
   The host branch never lands while a pin is a commit or a branch, or a paired worktree remains:
   `check_package_pins.py --landing` fails on both.

## Keeping the link

`uv run` syncs the environment first, which replaces an editable link with the locked copy.
`UV_NO_SYNC=1` stops that, and must be set in every host worktree that has a paired worktree.

- Scope it to the host with direnv: put `export UV_NO_SYNC=1` in an `.envrc` in the directory that
  holds the host's worktrees, then run `direnv allow` there. Set in a global shell profile it
  would stop `uv run` syncing in every other uv project.
- A session launched outside that directory tree needs `"env": {"UV_NO_SYNC": "1"}` in the
  worktree's untracked `.claude/settings.local.json`.
- A new dependency arrives only through `uv sync`, which also drops the link. Re-link afterwards:
  `/xpkg:start_package <package>` is safe to run again.
- For a one-off run against a package directory: `uv run --with-editable "<dir>" <command>`.

## A rebase that conflicts on a pin

The host's main branch moved to a newer release of the package while this branch pins a commit.

1. Resolve `pyproject.toml` to main's pin. Regenerate `uv.lock` with `uv lock`; never merge it by
   hand.
2. Finish the host rebase.
3. In the paired worktree, rebase the package branch onto the package's main branch and run the
   package's `Tests`.
4. Run `/xpkg:sync_pin`.

## Registering a package

Add a `### <distribution name>` section under `## Packages` in `.claude/xpkg/config.md`, with one
`- <Key>: <value>` bullet per key. The name is the one `pyproject.toml` and `uv.lock` use.

- `Repo`: absolute path to the bare repo. Machine-specific, so it goes in `config.local.md`.
- `Main branch`: the branch releases are cut from. Blank means `main`.
- `Setup`: run once in a new package worktree, to install its dependencies.
- `Tests`: runs the package's own tests from a package worktree.
- `Release guide`: a file in the package repo that says how to cut a release.
- `Link worktree`: links one named worktree into every host branch, in place of the paired
  worktree. Set it to the main branch only while a package is first being extracted and has no
  release the host can pin; remove the key once it has one.

The host requirement must be a direct git reference, `"<name> @ git+<url>@<ref>"`, in
`pyproject.toml`: the pin scripts rewrite that `<ref>`.
