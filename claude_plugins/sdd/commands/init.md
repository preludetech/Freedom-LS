---
description: Initialise the spec-driven-development (sdd) plugin for a project
allowed-tools: Read, Write, Edit, Bash, Glob, Skill
---

# Initialize the sdd Plugin

Run `/plugin-base:init ${CLAUDE_PLUGIN_ROOT}` with the `Skill` tool. It merges this plugin's
`templates/` into the project.

`${CLAUDE_PLUGIN_ROOT}/resources/config_keys.md` says what each key in `.claude/sdd/config.md`
means. Point the user at it for the values still blank.
