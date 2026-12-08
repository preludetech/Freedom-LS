# Move the generic plugins into control_plane_plugins

## What

Move four generic plugins out of `claude_plugins/` and into the `control_plane_plugins` repo
(`/home/sheena/workspace/control_plane_plugins/plugins`): `django-stack` (`ds`), `sdd`,
`productivity` and `plugin-base`. FLS then loads them from there, the way `claude.sh` already
loads `writing` and `drawio` through `CONTROL_PLANE_PLUGINS`. FLS-specific plugins stay in this
repo: `fls-dev`, `user-docs`, `extracted-packages`, `fls-content` and `turn-progress`.

## Why

These plugins are written for any Django project. FLS is only one place they're used. When they
live inside FLS:

- every change to them goes through FLS's branches, specs and worktrees, even when it has nothing
  to do with FLS
- every other project (First-Class-LMS today) takes them in through FLS, so a plugin fix waits on
  FLS
- each feature worktree holds its own copy, so fixing a plugin on `main` doesn't reach a worktree
  until it rebases

One home outside the product repo fixes all three.

## What is settled

- The four plugins listed above move. The rest stay.
- They go into `control_plane_plugins/plugins/`, listed in its `.claude-plugin/marketplace.json`.
- Their git history comes with them.
- `claude.sh` in FLS loads them from `$CONTROL_PLANE_PLUGINS`, like `writing` and `drawio`.
- When the move is done, `claude_plugins/` in FLS no longer has a copy of them. Two copies drift
  apart.
- The plugins stay generic. FLS names, paths and values stay in `fls-dev` or in FLS's
  `.claude/<plugin>/config.md`.

## Open until the spec

- **Scripts FLS runs without Claude.** `.pre-commit-config.yaml` and `.github/workflows/tests.yml`
  run `ds` scripts (`generate_app_map.py`, `check_test_mirroring.py`), and `CLAUDE.md` points
  at `django-stack/scripts/install_pre_commit_hook.sh`. CI can't see a sibling checkout. Options:
  move those scripts into FLS, package them, or check the plugin repo out in CI.
- **The `.claude/ds/scripts/*.sh` wrappers** and the other `.claude/` files that point at
  `claude_plugins/...` paths: how they find the plugin once it moves.
- **Tests.** About 25 files under `tests/` cover plugin scripts. They need an owner: they move
  with the plugins, or they stay in FLS and test the installed copy. `pyproject.toml` ruff
  exemptions for `claude_plugins/sdd/scripts/*` go with whichever is chosen.
- **`productivity` and `writing` overlap.** `writing` in `control_plane_plugins` already has
  `unslop` and `writing-for-agents`, and the two copies differ. Decide whether `productivity`
  merges into `writing` or stays a separate plugin.
- **How a plugin reaches other people.** `control_plane_plugins` is private. FLS is meant to be
  installed into other projects. Decide whether these plugins remain available to someone who
  only has FLS, and how.
- **Downstream projects.** First-Class-LMS's `claude.sh` loads `ds`, `sdd` and `plugin-base`
  from FLS's `claude_plugins/`. How it loads them after the move, and how
  `/fls-dev:update_concrete_projects` handles the change.
- **Worktrees open during the move.** Feature branches still carry the old folders until they
  rebase. How the cutover works so a running worktree doesn't load two copies or a broken path.
- **References in plugin docs.** `sdd` and `ds` commands and resources name `claude_plugins/...`
  paths, and so does `fls-dev/resources/plan_review_plugin_portability.md`. They need to name
  `${CLAUDE_PLUGIN_ROOT}` or the plugin by name instead.
- Whether this is one spec or two: move the scripts FLS depends on first, then the plugins.

## Out of scope

- Changing what any of the four plugins does.
- Moving `fls-dev`, `user-docs`, `extracted-packages`, `fls-content` or `turn-progress`.
- Rewriting the archived specs in `spec_dd/3. done/` that mention the old paths.

## Resources

- `claude.sh` lists every `--plugin-dir` FLS loads today.
- `/home/sheena/workspace/control_plane_plugins/README.md` explains the marketplace layout and
  how to add a plugin.
- `Skill(plugin-base:plugin-writing)` gives the plugin structure rules.
- `grep -rl "claude_plugins/\(django-stack\|sdd\|productivity\|plugin-base\)" . | grep -v "spec_dd/3. done"`
  finds every reference to the old paths.
