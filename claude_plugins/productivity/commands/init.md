---
description: Initialise the productivity plugin for a project
allowed-tools: Read, Write, Edit, Bash, Glob
---

# Initialize the productivity Plugin

`productivity` provides generic writing and working skills. Its only project setup is one
permission entry.

1. If `.claude/settings.json` is absent, create it holding `{}`. If it exists and does not parse as
   JSON, name the parse error and stop: the user fixes the JSON and re-runs.
2. Add `Skill(productivity:*)` to `permissions.allow` when no identical string is in the list.
   Change the file's own parsed object and write it back. Every other key and entry stays as it is.
3. Report whether the entry was added or already there.
