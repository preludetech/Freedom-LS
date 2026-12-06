---
description: Initialise the user-docs plugin for a project
allowed-tools: Read, Write, Edit, Bash, Glob, Skill
---

# Initialize the user-docs Plugin

Run `/plugin-base:init ${CLAUDE_PLUGIN_ROOT}` with the `Skill` tool. It merges this plugin's
`templates/` into the project, then follows `resources/init_steps.md`.

`${CLAUDE_PLUGIN_ROOT}/templates/config.md` says what each key in `.claude/user-docs/config.md`
means. Point the user at it for the values still blank.
