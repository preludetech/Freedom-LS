---
description: Initialise the xpkg (extracted-packages) plugin for a project
allowed-tools: Read, Write, Edit, Bash, Glob
---

# Initialize the xpkg Plugin

Set up this project's `xpkg` configuration: the plugin's permission entries and its
`.claude/xpkg/` config files. Every step adds what is missing and keeps what is there, so a second
run changes nothing.

`<plugin>` is `${CLAUDE_PLUGIN_ROOT}`, written relative to the project root when it lies inside the
project (no `./` prefix), otherwise absolute.

## Step 1: Merge the permissions

`<settings>` is `.claude/settings.json` when `<plugin>` is relative. An absolute `<plugin>` is
machine-specific, so its script entries go in `.claude/settings.local.json`, and only
`Skill(xpkg:*)` goes in `.claude/settings.json`.

1. If a settings file is absent, create it holding `{}`. If one exists and does not parse as JSON,
   name the file and the parse error and stop: the user fixes the JSON and re-runs.
2. Add each of these to `permissions.allow` when no identical string is in the list:
   - `Skill(xpkg:*)`
   - for `start_package_worktree.sh` and `pin_package.sh`, with `<path>` = `<plugin>/scripts/<name>`:
     `Bash(<path>:*)`, `Bash(bash <path>:*)` and `Bash(./<path>:*)` (skip the `./` form when
     `<path>` is absolute)
   - `Bash(python3 <plugin>/scripts/packages.py:*)`
3. Change the file's own parsed object and write it back. Every other key and entry stays as it is.

## Step 2: Create or extend the config

1. If `.claude/xpkg/config.md` does not exist, copy `${CLAUDE_PLUGIN_ROOT}/templates/config.md`.
   If it exists without a `## Packages` section, append that section from the template.
2. If `.claude/xpkg/config.local.md` does not exist, copy
   `${CLAUDE_PLUGIN_ROOT}/templates/config.local.md`.
3. If `.claude/xpkg/config.local.md` is not listed in `.gitignore`, append it.

Done when both files exist, `config.md` holds `## Packages`, and `.gitignore` lists the local file.

## Step 3: Add the finish hook

If `.claude/sdd/config.md` exists and has a `## Finish Hooks` section whose list is empty, add the
bullet `- Package release: xpkg:finish_packages`. It is a skill name, not a path. A non-empty list
stays exactly as it is. If the file exists without that section, list "add
`- Package release: xpkg:finish_packages` to the list of skills the project runs before a branch
lands" as an outstanding action. If the file does not exist, do nothing: the project runs
`/xpkg:finish_packages` by hand.

## Step 4: Check and report

Run `python3 <plugin>/scripts/packages.py list`. Print what each step added, then the outstanding
actions: Step 3's, a non-zero exit from `packages.py list` with its output, and:

- when `packages.py list` printed nothing: "register each extracted package: follow
  'Registering a package' in `Skill(xpkg:extracted-packages)`";
- for each package with no `Repo` in either config file: "set `Repo` for `<package>` in
  `.claude/xpkg/config.local.md`";
- "set `UV_NO_SYNC=1` for this project's worktrees: see 'Keeping the link' in
  `Skill(xpkg:extracted-packages)`".
