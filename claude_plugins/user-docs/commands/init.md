---
description: Initialise the user-docs plugin for a project
allowed-tools: Read, Write, Edit, Bash, Glob
---

# Initialize the user-docs Plugin

Set up the `user-docs` Claude Code plugin for this project. `user-docs` writes a task-based user
manual by driving the app in a browser. It reads every project value from
`.claude/user-docs/config.md`, which this command creates with blank values.

## Two rules that override every step below

**Nothing is written before Step 0 finishes.** Step 0 performs every check that can abort this
command. If Step 0 returns STOP, print the reason and the fix and end. The project is byte-for-byte
untouched, so re-running after the fix is always safe and always starts from a clean state. No step
after Step 0 may abort: from Step 1 onward, a problem is *reported as an outstanding action*, never
raised as a bail-out.

**Nothing is force-deleted.** No step may pass `-f` to `git rm`, `-f`/`-r` to `rm`, or `--force` to
any command. `user-docs:init` deletes nothing, but the rule stands for any future edit.

## Scope

`user-docs:init` is **plugin-bootstrap only.** It merges only **its own** `enabledPlugins` key and
permissions. Into the shared project-root `claude.sh` it adds **only its own** `--plugin-dir` line;
it never touches another plugin's. It creates `.claude/user-docs/` and nothing else under `.claude/`.

The generic, plugin-neutral artifacts (the `claude.sh` skeleton, the `SessionStart` hook, and the
`.claude/settings.local.json` line in `.gitignore`) are created by whatever initialised the
project's shared Claude Code setup. This command requires `claude.sh` and `.claude/settings.json` to
exist (Step 0) and otherwise reports on them.

## Hard requirements: do not regress

- **`.claude/settings.json`**: merge, don't replace. Add `Skill(user-docs:*)` and each script entry
  (Step 1) if missing and `"user-docs": true` to `enabledPlugins` (only this key, never another
  plugin's). **"Missing" means no byte-identical string is already in the list**, never "no entry
  semantically covers this". A redundant allow entry is harmless; removing one is a permission
  change this command is not entitled to make. **Never touch the `hooks` section**; `user-docs`
  does not own the `SessionStart` hook. Mutate the file's own parsed object and write it back, never
  rebuild it from a template.
- **`.claude/user-docs/config.md`**: never overwrite a value. Step 3 only adds keys that are absent.

## The `PLUGINS_ROOT` rule

`PLUGINS_ROOT` is the relative path **from the project root** to the checkout that holds
the `claude_plugins` directory. It is baked into `claude.sh` and every wrapper script so they can find the plugin
directory at runtime. Resolve it in this order, stopping at the first step that yields a value.
**Never prompt the user. Never guess a project-specific path.**

1. **The launcher wins.** If `claude.sh` exists at the project root and contains a line matching
   `^PLUGINS_ROOT="(.*)"$`, the captured value is `PLUGINS_ROOT`.
2. **A wrapper script is the second source.** Otherwise, if any `.sh` under `.claude/*/scripts/`
   contains a line matching `^PLUGINS_ROOT="(.*)"$` whose value is not the literal
   `__PLUGINS_ROOT__`, and every such line agrees, use that value. If two disagree, **STOP** and
   print both, because a project cannot have two plugin roots.
3. **Otherwise the value is `.`**, the project root itself holding the `claude_plugins` directory. This is the
   only default and the only candidate offered. **Name no second candidate and no example path.**
4. **Validate before use.** Confirm `<PLUGINS_ROOT>/claude_plugins/user-docs/` exists, relative to
   the project root. If it does not, **STOP** without writing anything:

   > Cannot find `claude_plugins/user-docs/` under `PLUGINS_ROOT="<value>"`. Set `PLUGINS_ROOT` in
   > `claude.sh` to the relative path from the project root to the checkout that holds
   > `claude_plugins`, then re-run this command. Nothing has been changed.

5. **Record it.** Every later step uses this one value. No step re-derives or substitutes it.

## Step 0: Preflight (read everything, write nothing)

Use only `Read`, `Glob`, and read-only `Bash`. Do not create, modify, move, delete, or `chmod`
anything in this step or before it completes.

| # | Check | Verdict |
|---|---|---|
| P1 | `claude.sh` exists at the project root | **STOP** -> "`/user-docs:init` adds its `--plugin-dir` line to an existing launcher and never creates one. Create the launcher and `.claude/settings.json` with whatever initialises this project's shared Claude Code setup, then re-run `/user-docs:init`. Nothing has been changed." |
| P2 | `.claude/settings.json` exists | **STOP** -> same message. The base settings file is shared; this command will not create a partial one. |
| P3 | It parses as JSON | **STOP** -> "hand-fix the JSON, then re-run. Nothing has been changed." |
| P3b | Every `--plugin-dir` argument in `claude.sh` has a path containing the segment `claude_plugins` | **STOP** -> "the launcher still points at a plugin directory outside `claude_plugins`, and `/user-docs:init` cannot repair it. Fix the launcher first, then re-run `/user-docs:init`. Nothing has been changed." |
| P4 | Resolve `PLUGINS_ROOT` by the rule above, including its step-4 validation | **STOP** if invalid |
| P5 | Classify `claude.sh` per rule **L0** of `${CLAUDE_PLUGIN_ROOT}/resources/launcher_editing.md` | **STOP** if it has zero, or more than one, non-comment line invoking `claude` (P1 already stopped on an absent file) |
| P6 | `${CLAUDE_PLUGIN_ROOT}/templates/config.md` exists, and `.claude/user-docs/config.md`, if present, is readable | **STOP** if not |
| P7 | `.gitignore` is readable, if present | **WARN** if not |
| P8 | `git status --porcelain --` on `claude.sh`, `.claude/settings.json` and `.gitignore` | **WARN** if dirty |

P1-P3b are STOPs so this command never writes one file and *then* discovers it cannot finish.

**P3b exists because P1 and P2 are not sufficient.** A project that predates the `claude_plugins`
layout already *has* a `claude.sh` and a `.claude/settings.json`, so file-existence checks pass and
this command would add its own `--plugin-dir` line to a launcher still pointing at a plugin
directory that no longer exists. With `<MAY_CREATE>` false it skips L4 and cannot retire that
argument, so the launcher would stay broken. Only checking the arguments themselves catches this.

## Step 1: Merge the settings

1. Add `"Skill(user-docs:*)"` to `permissions.allow` if absent (never duplicate).
2. Add `"user-docs": true` to `enabledPlugins`. Do not add or remove another plugin's key.
3. For every `.sh` under `${CLAUDE_PLUGIN_ROOT}/scripts/`, add these three entries to
   `permissions.allow` when no byte-identical entry exists:

   ```
   Bash(<path>:*)
   Bash(bash <path>:*)
   Bash(./<path>:*)
   ```

   `<path>` is `<PLUGINS_ROOT>/claude_plugins/user-docs/scripts/<name>.sh`. When `PLUGINS_ROOT` is
   `.`, write `<path>` as `claude_plugins/user-docs/scripts/<name>.sh`, with no `./` prefix on
   `<path>` itself; the third form then reads `Bash(./claude_plugins/user-docs/scripts/<name>.sh:*)`.
4. Never touch `hooks`.
5. Write the mutated object back and report what changed.

## Step 2: Ensure the `user-docs` `--plugin-dir` line

Follow `${CLAUDE_PLUGIN_ROOT}/resources/launcher_editing.md`, using the P5 classification and the
resolved `PLUGINS_ROOT`. With `<MAY_CREATE>` false this runs L2, L3, L5 and L7 only. It normalises
the launcher shape, guarantees `PLUGINS_ROOT` exists before any line expands it, and ensures exactly
one `user-docs` `--plugin-dir` line. It never creates the launcher, retires another plugin's
argument, or touches the sentinel. Write the launcher as **one atomic file replacement** rather than
a sequence of in-place edits.

## Step 3: Config

1. When `.claude/user-docs/config.md` is absent, copy `${CLAUDE_PLUGIN_ROOT}/templates/config.md` to
   it, creating the directory.
2. When it is present, add each key the template has and the file lacks, with its help line, under
   the matching `##` section. Change nothing else: no existing value, no existing line, no order.
3. Create an empty `.claude/user-docs/config.local.md` when absent.
4. Add the line `.claude/user-docs/config.local.md` to `.gitignore` when no line there lists it.

## Step 4: Flow map

Read `Flow map` from `.claude/user-docs/config.md`, with `config.local.md` winning. When the file it
names does not exist, create it with one heading line that points at
`${CLAUDE_PLUGIN_ROOT}/resources/flow_map.md`, and no flow sections. An existing flow map is never
changed.

## Step 5: Validate the setup

1. `user-docs` is in `enabledPlugins`, and `.claude/settings.json` is valid JSON.
2. `Skill(user-docs:*)` is in `permissions.allow`, and all three entries for each script are too.
3. `<PLUGINS_ROOT>/claude_plugins/user-docs/` exists.
4. `claude.sh` contains exactly **one** `--plugin-dir` line whose final path segment is
   `user-docs`, and that line expands `$PLUGINS_ROOT` only if a `PLUGINS_ROOT=` assignment exists
   in the file.
5. Every `--plugin-dir` path in `claude.sh` resolves to a directory that exists.
6. `hooks` in `.claude/settings.json` is unchanged from before this command ran.
7. `.claude/user-docs/config.md` holds every key of the template, and the flow map file exists.
8. `.gitignore` lists `.claude/user-docs/config.local.md`.
9. Report every issue found.

## Step 6: Summary and outstanding actions

Print what was done, then the outstanding actions:

- every Step 0 WARN, and anything Step 5 flagged;
- every blank key in `.claude/user-docs/config.md`, by name. Say that the project's own config step
  fills them, and that it must also add a `permissions.allow` entry for the `Playwright MCP` prefix
  so the browser tools run without a prompt.
