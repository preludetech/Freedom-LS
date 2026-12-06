---
description: Initialise a plugin for this project from its templates
argument-hint: <plugin name or directory>
allowed-tools: Read, Write, Edit, Bash, Glob
---

# Initialise a plugin

Set up the plugin named in `$ARGUMENTS` for this project. Every step adds what is missing and
keeps what is there, so a second run changes nothing.

1. **Find the plugin.** `<plugin>` is `$ARGUMENTS` when it is a directory. Otherwise it is the
   directory beside `${CLAUDE_PLUGIN_ROOT}` whose `.claude-plugin/plugin.json` has that `name`.
   With no match, list the names found there and stop. Inside the project, write `<plugin>`
   relative to the project root with no `./` prefix, in every command and in every file you edit.
2. **Checks.** If `<plugin>/resources/init_checks.md` exists, follow it before anything is
   written. It says which results stop the init.
3. **Merge.** Run:

   ```
   python3 ${CLAUDE_PLUGIN_ROOT}/scripts/init_plugin.py <plugin>
   ```

   It merges the plugin's `templates/` into `.claude/settings.json`, `.claude/<name>/config.md`,
   `.claude/<name>/config.local.md`, `.claude/<name>/scripts/` and `.gitignore`, and prints each
   addition. A non-zero exit
   means `.claude/settings.json` is not valid JSON and nothing was written: show the error and
   stop, so the user can fix the file and run this again.
4. **Extra steps.** If `<plugin>/resources/init_steps.md` exists, follow it. In that file
   `<plugin>` means the same directory as here.
5. **Project conventions.** If the project already lists its plugins somewhere, such as a script
   that starts Claude Code with each plugin, add this plugin there the same way the others are
   added. If it lists them nowhere, skip this step and say nothing about it.
6. **Report** what the script added, what the extra steps did, then every outstanding action.
   When a config file was created or gained a key, say where it is so the user can set its values.
