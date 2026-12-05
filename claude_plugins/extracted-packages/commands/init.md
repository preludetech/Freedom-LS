---
description: Initialise the xpkg (extracted-packages) plugin for a project
allowed-tools: Read, Write, Edit, Bash, Glob
---

# Initialize the xpkg Plugin

Set up the `xpkg` Claude Code plugin for this project. `xpkg` pairs a worktree of each extracted
package with a host branch, links it into the host environment, and releases it when the host work
finishes. Its plugin directory is `extracted-packages`; every other identifier is `xpkg`.

## Two rules that override every step below

**Nothing is written before Step 0 finishes.** Step 0 performs every check that can abort this
command. If Step 0 returns STOP, print the reason and the fix and end. The project is byte-for-byte
untouched, so re-running after the fix is always safe and always starts from a clean state. No step
after Step 0 may abort: from Step 1 onward, a problem is *reported as an outstanding action*, never
raised as a bail-out.

**Nothing is force-deleted.** No step may pass `-f` to `git rm`, `-f`/`-r` to `rm`, or `--force` to
any command. `xpkg:init` deletes nothing, but the rule stands for any future edit.

## Scope

`xpkg:init` is **plugin-bootstrap only.** It merges only **its own** `enabledPlugins` key and
permissions, and creates or extends only its own `.claude/xpkg/config.md` and `config.local.md`.
Into the shared project-root `claude.sh` it adds **only its own** `--plugin-dir` line; it never
touches another plugin's.

One step reaches outside that: Step 5 adds this plugin's finish hook to `.claude/sdd/config.md`,
and only when that file exists and its `## Finish Hooks` list is empty. It never overwrites a
value, never adds to a non-empty list and never touches another key.

The generic, plugin-neutral artifacts (the `claude.sh` skeleton, the `SessionStart` hook, and the
`.claude/settings.local.json` line in `.gitignore`) are created by whatever initialised the
project's shared Claude Code setup. This command requires `claude.sh` and `.claude/settings.json` to
exist (Step 0) and otherwise reports on them.

## Hard requirements: do not regress

- **`.claude/xpkg/config.md` / `config.local.md`**: create when absent, otherwise extend. Keep
  every `###` package section and every value already there.
- **`.gitignore`**: append only `.claude/xpkg/config.local.md`. Never remove or reorder a line.
- **`.claude/settings.json`**: merge, don't replace. Add `Skill(xpkg:*)` and the script entries of
  Step 1 if missing, and `"xpkg": true` to `enabledPlugins` (only this key, never another plugin's). **"Missing"
  means no byte-identical string is already in the list**, never "no entry semantically covers
  this". A redundant allow entry is harmless; removing one is a permission change this command is
  not entitled to make. **Never touch the `hooks` section**; `xpkg` does not own the
  `SessionStart` hook. Mutate the file's own parsed object and write it back, never rebuild it from
  a template.

## The `PLUGINS_ROOT` rule

This section is shared with every other plugin's init, except the directory name in step 4 and any
legacy variable name a plugin's own migration still accepts. Edit all copies together.

`PLUGINS_ROOT` is the relative path **from the project root** to the checkout that holds
`claude_plugins/`. It is baked into `claude.sh` and every wrapper script so they can find the plugin
directory at runtime. Resolve it in this order, stopping at the first step that yields a value.
**Never prompt the user. Never guess a project-specific path.**

1. **The launcher wins.** If `claude.sh` exists at the project root and contains a line matching
   `^PLUGINS_ROOT="(.*)"$`, the captured value is `PLUGINS_ROOT`.
2. **A wrapper script is the second source.** Otherwise, if any `.sh` under `.claude/*/scripts/`
   contains a line matching `^PLUGINS_ROOT="(.*)"$` whose value is not the literal
   `__PLUGINS_ROOT__`, and every such line agrees, use that value. If two disagree, **STOP** and
   print both, because a project cannot have two plugin roots.
3. **Otherwise the value is `.`**, the project root itself holding `./claude_plugins/`. This is the
   only default and the only candidate any init offers. **No init names a second candidate or an
   example path**: a hint present in one init and absent from another is how two inits come to bake
   different values into the same project.
4. **Validate before use.** Confirm `<PLUGINS_ROOT>/claude_plugins/extracted-packages/` exists, relative to
   the project root. If it does not, **STOP** without writing anything:

   > Cannot find `claude_plugins/extracted-packages/` under `PLUGINS_ROOT="<value>"`. Set `PLUGINS_ROOT` in
   > `claude.sh` to the relative path from the project root to the checkout that holds
   > `claude_plugins/`, then re-run this command. Nothing has been changed.

5. **Record it.** Every later step uses this one value. No step re-derives or substitutes it.

## Step 0: Preflight (read everything, write nothing)

Use only `Read`, `Glob`, and read-only `Bash`. Do not create, modify, move, delete, or `chmod`
anything in this step or before it completes.

| # | Check | Verdict |
|---|---|---|
| P1 | `claude.sh` exists at the project root | **STOP** -> "`/xpkg:init` adds its `--plugin-dir` line to an existing launcher and never creates one. Create the launcher and `.claude/settings.json` with whatever initialises this project's shared Claude Code setup, then re-run `/xpkg:init`. Nothing has been changed." |
| P2 | `.claude/settings.json` exists | **STOP** -> same message. The base settings file is shared; this command will not create a partial one. |
| P3 | It parses as JSON | **STOP** -> "hand-fix the JSON, then re-run. Nothing has been changed." |
| P3b | Every `--plugin-dir` argument in `claude.sh` has a path containing the segment `/claude_plugins/` | **STOP** -> "the launcher still points at a plugin directory outside `claude_plugins/`, and `/xpkg:init` cannot repair it. Fix the launcher first, then re-run `/xpkg:init`. Nothing has been changed." |
| P4 | Resolve `PLUGINS_ROOT` by the rule above, including its step-4 validation | **STOP** if invalid |
| P5 | Classify `claude.sh` per rule **L0** of `${CLAUDE_PLUGIN_ROOT}/resources/launcher_editing.md` | **STOP** if it has zero, or more than one, non-comment line invoking `claude` (P1 already stopped on an absent file) |
| P8 | `git status --porcelain --` on `claude.sh`, `.claude/settings.json`, `.gitignore` and `.claude/xpkg/` | **WARN** if dirty |

P1-P3b are STOPs so this command never writes one file and *then* discovers it cannot finish.

**P3b exists because P1 and P2 are not sufficient.** A project that predates the `claude_plugins/`
layout already *has* a `claude.sh` and a `.claude/settings.json`, so file-existence checks pass and
this command would add its own `--plugin-dir` line to a launcher still pointing at a plugin
directory that no longer exists. With `<MAY_CREATE>` false it skips L4 and cannot retire that
argument, so the launcher would stay broken. Only checking the arguments themselves catches this.

## Step 1: Merge the `xpkg` permissions and enabledPlugins key

1. Add `"Skill(xpkg:*)"` to `permissions.allow` if absent (never duplicate).
2. For each of `start_package_worktree.sh`, `pin_package.sh` and `packages.py` under
   `<PLUGINS_ROOT>/claude_plugins/extracted-packages/scripts/` (no `./` prefix when `PLUGINS_ROOT`
   is `.`), add the allow entries that are absent. A `.sh` gets three: `Bash(<path>:*)`,
   `Bash(bash <path>:*)` and `Bash(./<path>:*)`. `packages.py` gets one:
   `Bash(python3 <path>:*)`.
3. Add `"xpkg": true` to `enabledPlugins`. Do not add or remove another plugin's key.
4. Do not touch `hooks`.
5. Write the mutated object back and report what changed.

## Step 2: Create or extend the config

1. If `.claude/xpkg/config.md` does not exist, copy `${CLAUDE_PLUGIN_ROOT}/templates/config.md`.
   If it exists without a `## Packages` section, append that section from the template.
2. If `.claude/xpkg/config.local.md` does not exist, copy
   `${CLAUDE_PLUGIN_ROOT}/templates/config.local.md`.
3. If `.claude/xpkg/config.local.md` is not listed in `.gitignore`, append it.

Done when both files exist, `config.md` holds `## Packages`, and `.gitignore` lists the local file.

## Step 3: Ensure the `xpkg` `--plugin-dir` line

Follow `${CLAUDE_PLUGIN_ROOT}/resources/launcher_editing.md`, using the P5 classification and the
resolved `PLUGINS_ROOT`. With `<MAY_CREATE>` false this runs L2, L3, L5 and L7 only. It normalises
the launcher shape, guarantees `PLUGINS_ROOT` exists before any line expands it, and ensures exactly
one `extracted-packages` `--plugin-dir` line. It never creates the launcher, retires another plugin's
argument, or touches the sentinel. Write the launcher as **one atomic file replacement** rather than
a sequence of in-place edits.

## Step 4: Validate the setup

1. `xpkg` is in `enabledPlugins`, and `.claude/settings.json` is valid JSON.
2. `Skill(xpkg:*)` and every script entry of Step 1 are in `permissions.allow`.
3. `<PLUGINS_ROOT>/claude_plugins/extracted-packages/` exists.
4. `claude.sh` contains exactly **one** `--plugin-dir` line whose final path segment is
   `extracted-packages`, and that line expands `$PLUGINS_ROOT` only if a `PLUGINS_ROOT=` assignment exists
   in the file.
5. Every `--plugin-dir` path in `claude.sh` resolves to a directory that exists.
6. `hooks` in `.claude/settings.json` is unchanged from before this command ran.
7. `python3 <PLUGINS_ROOT>/claude_plugins/extracted-packages/scripts/packages.py list` exits 0.
8. Report every issue found.

## Step 5: Add the finish hook

If `.claude/sdd/config.md` exists and has a `## Finish Hooks` section whose list is empty, add the
bullet `- Package release: xpkg:finish_packages`. It is a skill name, not a path. A non-empty list
stays exactly as it is. If the file exists without that section, list "add
`- Package release: xpkg:finish_packages` to the list of skills the project runs before a branch
lands" as an outstanding action. If the file does not exist, do nothing: the project runs
`/xpkg:finish_packages` by hand.

## Step 6: Summary and outstanding actions

Print what was done, then the outstanding actions: every Step 0 WARN, anything Step 4 flagged,
Step 5's action, and:

- when `packages.py list` printed nothing: "register each extracted package: follow
  'Registering a package' in `Skill(xpkg:extracted-packages)`";
- for each package with no `Repo` in either config file: "set `Repo` for `<package>` in
  `.claude/xpkg/config.local.md`";
- "set `UV_NO_SYNC=1` for this project's worktrees: see 'Keeping the link' in
  `Skill(xpkg:extracted-packages)`".
