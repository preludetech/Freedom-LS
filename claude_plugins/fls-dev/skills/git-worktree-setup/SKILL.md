---
name: git-worktree-setup
description: The FLS per-worktree install step, the per-branch database convention and where extracted package worktrees are linked. Use alongside sdd:git-worktree-setup when creating a worktree in the FreedomLS repo.
allowed-tools: Read, Grep, Glob
---

# Git worktree setup (FreedomLS overlay)

Read `Skill(sdd:git-worktree-setup)` first for the worktree/bare-repo mechanics. This overlay adds **only** the per-worktree setup step, the per-branch database convention and the package link step.

## Per-worktree setup step

FLS binds the `sdd` **Setup script** (declared in `.claude/sdd/config.md`) to `.claude/fls-dev/scripts/install_dev.sh`, an `fls-dev`-owned script that creates the per-branch database, runs migrations, and loads demo data. `sdd` runs the Setup script from inside the new worktree (see `Skill(sdd:git-worktree-setup)`); run it the same way yourself after a fresh clone.

## Per-branch databases

Each worktree gets its own database `db_<sanitized prefix_branch>` (e.g. `db_fls_main`, `db_fls_feature_auth_flow`), plus `test_db_<prefix>_<branch>` and `test_db_<prefix>_<branch>_gwN` test databases. The prefix names the project, so FLS and a concrete project that both have `main` checked out never share a database: FLS uses `fls`, First Class `fcls`. `settings_dev.py` sets it as `DB_PREFIX` and derives the name from it and the current git branch; with no branch checked out the name is `db_<prefix>`. Every wrapper in `.claude/fls-dev/scripts/` exports the same `DB_PREFIX` for the plugin scripts, and `dev_db_init.sh` and `dev_db_delete.sh` refuse to run without it. `install_dev.sh` creates the databases. Both are owned by the `fls_dev` role, not `pguser`.

`dev_db_init.sh` — run by setup and by every rebase — writes a worktree stamp on `db_<prefix>_<branch>`: a `COMMENT ON DATABASE` recording which repository and worktree created it. `uv run python -m dev_db.stale_dbs` reads these stamps to list this repository's per-branch databases whose worktree is gone, or whose name is not the one `DB_PREFIX` and the worktree's branch give.

A batch worktree under `.claude/worktrees/` gets `db_<prefix>_<branch>` and `test_db_<prefix>_<branch>` for its batch branch from `install_dev.sh`, like any worktree, and `dev_db_delete.sh` drops them. `uv run python -m dev_db.stale_dbs` lists any a crashed worker left behind.

## Extracted package worktrees

`rebuild_after_rebase.sh` sources the `xpkg` plugin's `link_packages.sh` after `uv sync`. It links the package worktree paired with this branch, for each package in `.claude/xpkg/config.md`; a branch with no paired worktree runs the locked release. `prepare_landing.sh`, the pre-test rebuild, then runs `check_package_pins.py --landing`, which fails a landing while a package is pinned to a commit, a paired worktree remains, or a linked worktree is not at the commit `uv.lock` records.

Read `Skill(xpkg:extracted-packages)` before changing code that lives in a package: it covers creating the paired worktree, keeping the link with `UV_NO_SYNC=1`, syncing the pin and the release at finish.

`npm run tailwind_build` writes the linked panel framework worktree's absolute path into the gitignored `tailwind.panel_framework.css`. Run `rebuild_after_rebase.sh` after a paired worktree is created or removed, so the CSS build reads the copy Python imports.
