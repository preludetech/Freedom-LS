# Research: UX patterns (developer experience) for moving generic plugins to control_plane_plugins

Scope: the experience of a developer who edits and uses the plugins after `ds`, `sdd`, `productivity` and `plugin-base` move from `claude_plugins/` into `/home/sheena/workspace/control_plane_plugins/plugins/`, loaded through `claude.sh` with `--plugin-dir`. Settled decisions are in `answers.md` (hard switch, no fallback, merge `productivity` into `writing`, private repo, tests move, update First-Class-LMS). Research here stays inside those.

## Facts from the Claude Code docs that drive the patterns

- `--plugin-dir` loads a plugin for one session, in place, with no install step. It can be repeated. [create plugin](https://code.claude.com/docs/en/plugins/create.md), [loading reference](https://code.claude.com/docs/en/plugins/loading.md)
- Edits to plugin files during a session are picked up with `/reload-plugins`. No restart, no version bump, no rebase. (create.md, "Load a plugin for one session")
- `--plugin-dir` takes ONE plugin root (the folder holding `.claude-plugin/plugin.json`). Pointing it at a marketplace root loads nothing and shows no error. Claude Code v2.1.265+ also accepts a folder of plugins: each immediate subfolder with a manifest loads, everything else is skipped without an error. (create.md, "Load a folder of plugins" and "`--plugin-dir` at a marketplace root")
- A bad or missing plugin path is NOT a hard failure in Claude Code. The docs describe a skipped or empty load, with errors surfacing only in `/plugin` Errors tab, `claude plugin list` (pass `--plugin-dir` before `plugin list`) and `claude plugin validate <path>`. I did not find a documented "path does not exist" message for `--plugin-dir`; treat it as silent until tested. Gap to verify by running `claude --plugin-dir /nonexistent`.
- `${CLAUDE_PLUGIN_ROOT}` points at the plugin root in place for `--plugin-dir`, so scripts and docs can name it rather than `claude_plugins/...`. A component path that escapes the plugin dir is rejected, so a plugin cannot reach `../shared` or the consuming repo by relative path. (loading.md, "Paths that escape the plugin directory")
- `CLAUDE_CODE_PLUGIN_DIRS` (v2.1.280+) is an official env var listing absolute plugin paths, loaded in addition to `--plugin-dir`. Project and local settings cannot set it. (create.md)
- Name conflicts: a `--plugin-dir` plugin silently overrides a same-named installed marketplace plugin; only `--debug` logs it. A leftover `productivity` or `ds` marketplace install would mask or double with the new copy. (loading.md, "Name conflicts")
- Skills and commands are namespaced `/<plugin-name>:<skill>`, so moving `productivity` skills into `writing` changes the invoked name. No alias or redirect mechanism is documented. (create.md, "Decide when to use a plugin")
- Marketplace install of a relative-path plugin from a locally added marketplace also loads in place, but README says to bump `version` or installed copies do not update. `--plugin-dir` avoids that. [loading.md](https://code.claude.com/docs/en/plugins/loading.md)

## 1. Editing a plugin and seeing the change

Pattern A (recommended, matches today's `writing`/`drawio`): edit files in `/home/sheena/workspace/control_plane_plugins/plugins/<name>/`, run `/reload-plugins` in the running session. Every FLS worktree and First-Class-LMS load the same single checkout, so a fix reaches all open sessions on reload, with no rebase. This removes the third "why" in the idea (each worktree held its own copy).

Consequences to design for:
- One shared mutable checkout means a half-edited plugin affects every open session on its next reload or start. Mitigation: edit plugin work on a branch in a control_plane_plugins worktree only when stable-ness matters; otherwise accept it (single developer).
- Which branch of control_plane_plugins is checked out is now global state for all products. Document "keep the plugin checkout on `main`, do plugin work in a worktree" if parallel plugin work is expected.
- Pattern B (marketplace install, `/plugin marketplace add` + version bumps) is worse for development: needs version bump plus `/plugin marketplace update`. Keep it only as the optional route for other machines. README already documents it.

## 2. Missing or misconfigured plugin path

Claude Code itself is quiet (see facts). So the loud failure has to be in `claude.sh`.

Patterns:
- Fail loudly (recommended given "hard switch, no fallback"): before launching, `claude.sh` checks the directory and each plugin's `.claude-plugin/plugin.json`; on a miss it prints which path is missing and what to set, and exits non-zero. Example message shape: `CONTROL_PLANE_PLUGINS=<path> has no plugin 'sdd'. Clone control_plane_plugins and export CONTROL_PLANE_PLUGINS=<clone>/plugins`. Do not fall back to `claude_plugins/` (explicitly ruled out in answers).
- Silent (today's behaviour for `writing`/`drawio`): a wrong path starts Claude with fewer plugins, and the failure shows up later as "unknown command `/sdd:...`" or missing hooks. With sdd/ds being load-bearing (worktrees, hooks, test running), this is a poor failure mode.
- Optional extra: run `claude plugin validate "$CONTROL_PLANE_PLUGINS/<name>"` in a `--check` mode of `claude.sh`, not on every launch (adds startup latency).
- Trap to avoid: pointing at the marketplace root instead of `plugins/` loads nothing with no error. A guard that checks for `plugin.json` per plugin dir catches this.
- Note the same check should live in both FLS and First-Class-LMS `claude.sh`; duplicated bash is a candidate for a small shared snippet, though that conflicts with "no Claude plugins for CI" only if it ran in CI (it does not).

## 3. Configuring the path to the checkout

Options:
1. Hard-coded absolute path in `claude.sh` (today: `CONTROL_PLANE_PLUGINS=/home/sheena/workspace/control_plane_plugins/plugins`). Simple, works on one machine, breaks for anyone else and is committed per-user data in a product repo.
2. Env var with default: `CONTROL_PLANE_PLUGINS="${CONTROL_PLANE_PLUGINS:-$HOME/workspace/control_plane_plugins/plugins}"`. Keeps zero-config on this machine, overridable. This is the idiomatic shell form and a superset of today. Recommended, paired with the fail-loud check so a wrong default is reported.
3. Env var, no default, required: strictest, forces explicit setup; adds friction every new shell unless set in profile.
4. Use the official `CLAUDE_CODE_PLUGIN_DIRS` instead of repeated flags: works where flags cannot be added, but loses per-plugin ordering/clarity and requires v2.1.280+. Not needed for `claude.sh`.
5. Folder-of-plugins form `--plugin-dir "$CONTROL_PLANE_PLUGINS"` (v2.1.265+): one flag loads every plugin in `plugins/`. Less typing but loads plugins a project does not want (e.g. `drawio` everywhere) and ties context cost to everything. Explicit per-plugin flags keep the load list visible and per-project, as today.

Note the idea's current wording ("loads them from `$CONTROL_PLANE_PLUGINS`, like `writing` and `drawio`") fits option 1 or 2 equally; the spec should choose. Tests and scripts that currently resolve `claude_plugins/...` need the same variable, so the variable is also an input to `.claude/ds/scripts/*.sh` wrappers (15+ files under `.claude/` reference `claude_plugins/`, found via grep).

## 4. Surfacing skill and command renames (productivity:* to writing:*)

Claude Code gives no rename alias. Patterns:
- Cutover note at the merge: a short rename table in the control_plane_plugins `writing` README and in the FLS spec/changelog (`productivity:unslop` to `writing:unslop`, etc.), plus a grep of the FLS repo for old names (`grep -r "productivity:"`), updating `CLAUDE.md`, `.claude/*/config.md`, plugin docs and the sdd/ds commands that invoke them.
- Fail visibly, not silently: a stale `Skill(productivity:...)` reference yields an unknown skill at the moment an agent tries it. A repo-wide grep check at the end of the spec (and ideally a test under the moved pytest setup) catches it earlier.
- Optional stub: leave a `productivity` plugin containing only one-line skills that say "renamed to writing:X" for a deprecation window. Rejected by answers ("retire productivity", hard switch), so only mention if a worktree rebases late. Old worktrees keep their own `productivity` copy until they rebase, so they will have both worlds; this self-heals on rebase.
- Name collision hazard: a worktree that still carries `claude_plugins/productivity` but whose `claude.sh` (from main) no longer loads it simply does not load it, which is the hard-switch behaviour decided. Worth one line in the spec so the rebase message is expected.
- Duplicate skill content: `unslop` and `writing-for-agents` differ between the two copies. Decide the winner per skill and record it in the rename table so users know which behaviour survived.

## 5. Config files stay in the consuming project

Pattern (already how the plugins work): `.claude/<plugin>/config.md` lives in the consuming repo, committed, and plugin skills read it from the project working directory, not from `${CLAUDE_PLUGIN_ROOT}`. Moving the plugin does not move the config. Relevant points:
- Plugins cannot reference the project by relative path from the plugin root (escape rule), so they must find config via the project cwd. Existing behaviour; do not regress it when rewriting `claude_plugins/...` references to `${CLAUDE_PLUGIN_ROOT}`.
- Config values that point at plugin paths (`.claude/sdd/config.md`, `.claude/user-docs/config.md`, `.claude/settings.json`, `.claude/ds/scripts/*.sh` all contain `claude_plugins/`) are the UX seam. Those need to resolve the plugin through `$CONTROL_PLANE_PLUGINS` (or `${CLAUDE_PLUGIN_ROOT}` inside plugin text) so a developer is not editing absolute paths per machine. Config that points at plugin-internal paths should be minimized.
- Keeps "plugins stay generic": FLS names and values stay in `fls-dev` and `.claude/<plugin>/config.md` (as the idea already states).
- Wrappers under `.claude/ds/scripts/*.sh` are the stable consumer-side interface; having them call `"$CONTROL_PLANE_PLUGINS/django-stack/scripts/..."` with the same fail-loud check keeps call sites unchanged.

## 6. Committing plugin changes in a different repo

What changes for the developer:
- A plugin edit now shows up as a change in `/home/sheena/workspace/control_plane_plugins`, not in the FLS worktree. `git status` in FLS will not show it; it can be forgotten and left uncommitted while the FLS commit that depends on it lands. Mitigations: a feature that needs both a plugin change and an FLS change is two commits in two repos; note the ordering (plugin first) in the todo list; a `claude.sh --status` or end-of-spec check that runs `git -C "$CONTROL_PLANE_PLUGINS/.." status --short` is cheap.
- Closest in-project precedent: the extracted-packages workflow (`extracted-packages` plugin, `.claude/xpkg/config.md`): a paired worktree in the other repo, a spec branch there, push by the agent. The idea says nothing yet on whether a paired control_plane_plugins worktree is created per FLS spec. For plugin work, the options are: (a) work directly on `main` of control_plane_plugins (fast, matches single-developer use and "fixing a plugin on `main` reaches everything", but every in-progress edit is live everywhere); (b) a worktree per plugin spec (safe, but the shared `claude.sh` path points at the main checkout, so a worktree's changes are only seen by pointing `CONTROL_PLANE_PLUGINS` at that worktree for that session, which the env var default-with-override supports well).
- The sdd workflow (specs under `spec_dd/`, `todo.md` in the worktree, `/sdd:*` commands, feature worktrees) covered plugin changes because the plugin lived in FLS. After the move, plugin changes bypass the FLS spec flow. Decide if control_plane_plugins gets its own lightweight convention (README "Adding a plugin" steps: validate, commit, push; bump `version`) or reuses sdd with a `spec_dd/` folder in that repo. The existing README only describes add-a-plugin steps, not change-an-existing-plugin or spec flow.
- Version bump rule: README says bump `version` or installed copies do not update. That is only relevant for marketplace installs; `--plugin-dir` ignores versions. State plainly in the README which path needs bumps so the rule is not cargo-culted.
- The sdd commands run inside FLS and refer to the CLAUDE.md rule "A bug in code on a feature worktree's branch is fixed on that branch". Plugin bugs found while working in an FLS worktree are now fixed in the control_plane_plugins repo, not on the FLS branch. CLAUDE.md should say that, and the "Plugins" section of CLAUDE.md (currently says "All plugins in `claude_plugins/` are generic except `fls-dev`") needs rewriting to point at the new location.
- Tests move too (answers): a developer needs a pytest invocation in control_plane_plugins (`uv run pytest`), documented in its README, and a note that FLS's `uv run pytest` no longer covers plugin scripts.
- Pre-commit/CI: plugin scripts leave FLS's pre-commit and CI (answers). The developer loses automatic `generate_app_map` and test-mirroring checks on commit; they are called from the plugin only when needed. UX effect: the hook no longer blocks, so the check must be an explicit `/ds:` step.
- `CLAUDE.md` still names `django-stack/scripts/install_pre_commit_hook.sh`; its new location must be reachable via the env var.

## Summary of recommended patterns

1. Keep `--plugin-dir` per plugin from `$CONTROL_PLANE_PLUGINS`; use `/reload-plugins` for live edits.
2. `claude.sh` (FLS and First-Class-LMS): `CONTROL_PLANE_PLUGINS="${CONTROL_PLANE_PLUGINS:-<default>}"` plus a fail-loud check on each `plugin.json`, exit non-zero, no fallback.
3. Publish a rename table (productivity to writing) and grep-check old names; no alias exists in Claude Code.
4. Leave `.claude/<plugin>/config.md` in each project; make wrappers and config reach plugins through the env var or `${CLAUDE_PLUGIN_ROOT}`.
5. Plugin changes are committed in control_plane_plugins; document pairing, test running there, and the CLAUDE.md "bugs on a worktree" rule for plugin code.

## Open questions for the spec

- Does `claude --plugin-dir /nonexistent` print anything? (verify, assumed silent)
- Default path value: `$HOME/workspace/control_plane_plugins/plugins` vs requiring the variable.
- Does control_plane_plugins use sdd specs for its own work, and does a plugin-affecting FLS spec get a paired control_plane_plugins worktree?
- Are old rename-table entries enough, or does a deprecation stub plugin help worktrees that rebase late?

## Sources

- https://code.claude.com/docs/en/plugins/create.md
- https://code.claude.com/docs/en/plugins/loading.md
- https://code.claude.com/docs/en/plugins.md (overview)
- Local: `claude.sh`, `/home/sheena/workspace/control_plane_plugins/README.md`, `.claude/` greps for `claude_plugins/`

status: ok
