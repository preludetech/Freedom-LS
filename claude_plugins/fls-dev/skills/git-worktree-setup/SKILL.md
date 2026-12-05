---
name: git-worktree-setup
description: The FLS per-worktree install step, the per-branch database convention and the paired panel framework package worktree. Use alongside sdd:git-worktree-setup when creating a worktree in the FreedomLS repo, and when editing django-panel-framework alongside FLS.
allowed-tools: Read, Grep, Glob
---

# Git worktree setup (FreedomLS overlay)

Read `Skill(sdd:git-worktree-setup)` first for the worktree/bare-repo mechanics. This overlay adds **only** the per-worktree setup step and the per-branch database convention.

## Per-worktree setup step

FLS binds the `sdd` **Setup script** (declared in `.claude/sdd/config.md`) to `.claude/fls-dev/scripts/install_dev.sh`, an `fls-dev`-owned script that creates the per-branch database, runs migrations, and loads demo data. `sdd` runs the Setup script from inside the new worktree (see `Skill(sdd:git-worktree-setup)`); run it the same way yourself after a fresh clone.

## Per-branch databases

Each worktree gets its own database `db_<sanitized_branch>` (e.g. `db_main`, `db_feature_auth_flow`), plus `test_db_<branch>` and `test_db_<branch>_gwN` test databases. `settings_dev.py` derives the name from the current git branch, and `install_dev.sh` creates it. Both databases are owned by the `fls_dev` role, not `pguser`.

`dev_db_init.sh` — run by setup and by every rebase — writes a worktree stamp on `db_<branch>`: a `COMMENT ON DATABASE` recording which repository and worktree created it. `uv run python -m dev_db.stale_dbs` reads these stamps to list this repository's per-branch databases whose worktree is gone.

A batch worktree under `.claude/worktrees/` gets `db_<sanitized_branch>` and `test_db_<sanitized_branch>` for its batch branch from `install_dev.sh`, like any worktree, and `dev_db_delete.sh` drops them. `uv run python -m dev_db.stale_dbs` lists any a crashed worker left behind.

## Panel framework package worktree

`rebuild_after_rebase.sh` sources `link_panel_framework.sh`, which links the package's `main` worktree into the FLS worktree. The package's `DEVELOPING_WITH_A_HOST.md` explains the setup for any host project. The rules below are FLS's version of it.

- Package work happens on the package's `main` branch. Commit in the `main` worktree, cut tags from `main`, and never create a package branch named after an FLS spec.
- Every FLS worktree links `$PANEL_FRAMEWORK_REPO/main` when that worktree exists. `PANEL_FRAMEWORK_REPO` is the `django-panel-framework.git` bare repo. The script takes it from the environment, else from the `- Package repo:` line under `## Panel Framework` in `.claude/fls-dev/config.local.md` (this machine only, untracked), else from the same line in `.claude/fls-dev/config.md`. `PANEL_FRAMEWORK_DIR` overrides the whole path. With none of these, the locked tag stays in use.
- Create the package's `main` worktree once, by hand: `git -C "$PANEL_FRAMEWORK_REPO" worktree add main main`. The next `rebuild_after_rebase.sh` links it.
- `UV_NO_SYNC=1` must be set for every FLS worktree. Without it a plain `uv run`, the pre-commit hook's included, uninstalls the editable copy and restores the locked one.
  - Scope it to FLS with direnv, never a global shell profile, which would stop `uv run` syncing in every other uv project. Put `export UV_NO_SYNC=1` in an `.envrc` in the directory that holds the FLS bare repo and its worktrees, then run `direnv allow` there. That one file covers every worktree, sits outside them all, so git never tracks it, and needs direnv's zsh hook (`eval "$(direnv hook zsh)"`).
  - Claude Code inherits it when launched from inside a worktree. For sessions launched another way (an IDE), also add `"env": {"UV_NO_SYNC": "1"}` to that worktree's untracked `.claude/settings.local.json`.
  - Check the link: `uv run --no-sync python -c "import panel_framework; print(panel_framework.__file__)"` prints a path inside the package worktree, not `.venv/…/site-packages`. If a session without the variable has reverted it, run `rebuild_after_rebase.sh` to re-link.
- A new package dependency arrives only through `uv sync`. Run `rebuild_after_rebase.sh` afterwards to re-link.
- A framework change FLS needs goes one way: edit, test and commit in the package's `main` worktree, tag it on `main`, then bump the pin and run `uv lock` in the same FLS change, and run the FLS suite.
- `prepare_landing.sh`, the pre-test rebuild, runs `rebuild_after_rebase.sh` and then fails a landing while the linked package worktree is not at the commit `uv.lock` records or has uncommitted changes; it prints both commits and the next step.
- For a one-off run against a package directory, use `uv run --with-editable "<dir>" <cmd>`.
