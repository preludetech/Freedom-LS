---
description: Initialise the django-stack (ds) plugin for a project
allowed-tools: Read, Write, Edit, Bash, Glob
---

# Initialize the django-stack (ds) Plugin

Set up the `ds` Claude Code plugin for this project. `ds` is a portable Django-stack plugin with
no product-specific knowledge and no dependency on another plugin. This command sets up the
project's `ds` configuration: its permissions, the `.claude/ds/` config and its wrapper scripts.

## Two rules that override every step below

**The only stop is a `.claude/settings.json` that exists and does not parse as JSON** (Step 0).
Everything else this command can fix, it fixes; what it cannot, it reports as an outstanding action
and carries on.

**Nothing is force-deleted.** No step may pass `-f` to `git rm`, `-f`/`-r` to `rm`, or `--force` to
any command. If a deletion is refused, the file stays and the refusal is reported.

## Scope

`ds:init` sets up the `ds` configuration of an existing project: `ds` permissions, the
`.claude/ds/` config dir, the `ds` wrapper scripts and its `.gitignore` lines. It does NOT scaffold
Django project structure (`config/`, `pyproject.toml`, Tailwind config, a `CLAUDE.md` skeleton);
those come from the project template.

## Hard requirements — do not regress

- **`.claude/settings.json`**: merge, don't replace. Add missing `allow`/`deny` entries. Start from
  the file's own parsed object, change only `permissions.allow` and `permissions.deny`, and write
  that object back. Every other key, `hooks` included, is copied through untouched. Never remove
  an existing entry. **"Missing" means no byte-identical string is already in the list**, never
  "no entry semantically covers this". Two overlapping entries (`Bash(npm run tailwind_build)` and
  `Bash(npm run tailwind_build:*)`) both stay; removing one is a permission change this command
  is not entitled to make.
- **`.claude/ds/config.md`** — create when absent, otherwise extend: add any key the template defines
  but the file lacks, preserving every existing value, comment, and ordering. Never re-prompt for
  options the file already has.
- **`.gitignore`** — create it if absent; otherwise add missing entries only, never removing or
  reordering existing lines. Place a new entry next to its siblings if a `# Claude` block already
  exists, otherwise append at the end.
- **Wrapper scripts** — install a template only when the destination does not exist. An existing
  script is never overwritten or regenerated; it is migrated in place per Step 4.
- **`deny`**: `Read(.env)` / `Read(.env.*)` stay in `deny` even when a project hook covers the
  same ground.

## Where the plugin lives

`<plugin>` is `${CLAUDE_PLUGIN_ROOT}`, written relative to the project root when it lies inside the
project (no `./` prefix), otherwise absolute.

The wrapper scripts find the plugin as `<project root>/<PLUGINS_ROOT>/claude_plugins/django-stack`.
`PLUGINS_ROOT` is `<plugin>` with the trailing `claude_plugins/django-stack` removed, or `.` when
nothing is left. When `<plugin>` does not end in `claude_plugins/django-stack`, use `.`, and list
"set `PLUGIN_DIR` in each `.claude/ds/scripts/*.sh` to this plugin's directory" as an outstanding
action.

## Step 0: Read

1. Read `.claude/settings.json` if present and parse it as JSON. If it does not parse, name the
   parse error and stop: the user fixes the JSON and re-runs. Nothing has been changed.
2. Glob `.claude/ds/scripts/*.sh` and classify each per Step A of
   `${CLAUDE_PLUGIN_ROOT}/resources/wrapper_script_migration.md`.
3. If `${CLAUDE_PLUGIN_ROOT}/scripts/hooks/*.sh` are missing or not executable, record a warning
   for the summary. They live in the plugin, so this command does not fix them.

## Step 1: Merge permissions into `.claude/settings.json`

1. Read `${CLAUDE_PLUGIN_ROOT}/templates/settings.json` for the recommended `ds` baseline.
2. If `.claude/settings.json` exists:
   - Add any missing `allow` rule and any missing `deny` rule. Never duplicate, never remove.
   - Write the mutated object back.
3. If `.claude/settings.json` doesn't exist, create it from the template.
4. **Repoint stale script literals.** For every entry in `permissions.allow` and `permissions.deny`
   matching `Bash(.claude/<dir>/scripts/<basename>.sh<separator>*)` — where `<dir>` is exactly one
   path segment (`[^/]+`), `<separator>` is a single `:` or a single space, and `<basename>` is one of
   this plugin's template names in `${CLAUDE_PLUGIN_ROOT}/templates/wrapper_scripts/`:
   - **First, the liveness guard:** `<dir>` must name a plugin that no longer exists by the test in
     item 5. A `<dir>` matching a currently-installed plugin's name, this plugin's own included, is
     **never** rewritten: a literal already pointing at the right directory keeps its separator
     untouched. Skipping this guard churns `.claude/settings.json` on every run. Only a dead plugin's
     directory is rewritten.
   - Otherwise rewrite it to `Bash(.claude/ds/scripts/<basename>.sh:*)`, normalising a space
     separator to `:`;
   - if the rewritten entry now duplicates one already in the list, keep one and drop the duplicate;
   - otherwise keep it even though `Bash(.claude/ds/scripts/*.sh:*)` subsumes it — a redundant allow
     entry is harmless, and removing one is a permission change this command is not entitled to make.
   - **Never rewrite a literal whose basename is not one of this plugin's template names.** Those
     belong to other plugins, whose inits carry the mirror-image rule.
5. **Report-only.** A plugin name "no longer exists" when no directory beside
   `${CLAUDE_PLUGIN_ROOT}` declares that `name` in its `.claude-plugin/plugin.json`. List
   every `Skill(<old>:*)` or `mcp__plugin_<old>_*` entry naming such a plugin —
   but **not** a bare `mcp__<name>__*`, which is a directly-configured MCP server rather than a
   plugin-namespaced one and has nothing to do with any plugin — and point the user at `Skill(sdd:update-claude-project-settings)`. Do not
   remove them — narrowing permissions is the user's decision.

   Also report every literal Step 1 item 4 repointed **to a different directory** where the original
   path still exists on disk (skip this when the rewrite only normalised a separator within the same
   directory — there is nothing to port to, the paths name the same file):

   > Repointed `<old literal>` → `<new literal>`, but `<old path>` still exists. If you customised it,
   > port your changes into `.claude/ds/scripts/<name>.sh` — the permission now points there.
6. Report what was added or changed.

## Step 2: Create or extend `.claude/ds/config.md`

1. Ensure `.claude/ds/` exists.
2. If `.claude/ds/config.md` does not exist, copy `${CLAUDE_PLUGIN_ROOT}/templates/config.md`
   verbatim.
3. If it exists, add any section or key the template defines but the file lacks, using the template's
   default. Preserve every existing value, comment, and ordering.
4. **Do not prompt for these values.** Tell the user in the summary where the file is and that they
   should review the base URL, the dev credentials, the Alpine CSP-build flag, and the two admin
   flags. The defaults assume plain Django admin with no django-guardian and no dev login, which is
   wrong for any project that has them.

## Step 3: Update `.gitignore`

1. If `.gitignore` does not exist at the project root, create it.
2. If `.claude/ds/config.local.md` is not listed, add it.
3. If `.claude/settings.local.json` is not listed, add it.
4. If `.ds-work/` is not listed, add it. The full-run record lives there.

Place each new entry next to its siblings if a `# Claude` block already exists; otherwise append.

## Step 4: Wrapper scripts — install missing, then migrate existing

1. Ensure `.claude/ds/scripts/` exists.
2. For each template in `${CLAUDE_PLUGIN_ROOT}/templates/wrapper_scripts/`: if
   a script of that name does not yet exist under `.claude/ds/scripts/`, copy it there, replace
   `__PLUGINS_ROOT__` with `PLUGINS_ROOT`, and `chmod +x`. Never overwrite an existing file.
3. For **every** `.sh` now under `.claude/ds/scripts/`, apply
   `${CLAUDE_PLUGIN_ROOT}/resources/wrapper_script_migration.md` — including the ones just created
   (where every rule is a no-op) and any a previous run or another plugin left behind. That
   procedure decides on its own which files it may touch.

## Step 5: Validate the setup

Run these checks and report results. A failure here is reported, never fixed silently.

1. `.claude/settings.json` is valid JSON.
2. Every wrapper script under `.claude/ds/scripts/` is executable and passes `bash -n`.
3. Every wrapper under `.claude/ds/scripts/` classified6. Every wrapper under `.claude/ds/scripts/` classified **Managed** by Step A of the migration
   resource declares `PLUGINS_ROOT`
   with a value (no `__PLUGINS_ROOT__`, no `FLS_PATH`), and its `PLUGIN_DIR` resolves
   to a directory that exists. Files classified User-authored are exempt and listed as untouched.

   Header comments are checked separately and are **not** a hard failure: migration rules 2 and 3 only
   fire when the file carries a recognisable header line or prose block, so a hand-written wrapper can
   legitimately have neither. If a Managed file's header does not name the `django-stack (ds)` plugin
   and `ds:init`, report it as an outstanding action ("no recognisable header line to migrate — fix by
   hand if you want it to track the template"), not as a validation failure with no remedy.
4. `.claude/ds/config.md` has a `## Project Settings`9. `.claude/ds/config.md` has a `## Project Settings` section with a `Dev base URL` key, a
   `## Dev Credentials` section with `Admin email` and `Admin password` keys (blank values are
   valid), an `## Alpine.js` section with a `CSP build` value, and an `## Admin` section with both
   `Admin theme` and `Object permissions (django-guardian)` values.
5. `.claude/ds/config.md` has a `## Rebase Scripts` section with a `Rebuild script` key (a blank
   value is valid).
6. Report every issue found.

## Step 6: Summary and outstanding actions

Print what was done, then the outstanding actions: the Step 0 warning, every file a step declined to
touch and why, and every report-only finding from **Step 1, item 5**. Point the user at
`.claude/ds/config.md` for the base URL, dev credentials, Alpine CSP-build flag, and admin flags.

If `$(git rev-parse --git-path hooks/pre-commit)` is missing, or does not contain
`Installed by django-stack install_pre_commit_hook.sh`, list running
`<plugin>/scripts/install_pre_commit_hook.sh` as an outstanding
action, ideally from the project's per-worktree Setup script. Without it a plain `git commit` does
not run the pre-commit hooks in every worktree, and inside an isolated worktree Claude Code refuses
`uv run git commit`.
