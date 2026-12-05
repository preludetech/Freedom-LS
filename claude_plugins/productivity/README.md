# productivity plugin

Generic writing and working skills for Claude Code: answer a question and change nothing, strip AI
tells from prose, and write the documents agents read. The plugin carries nothing specific to a project.

Manifest name: `productivity`. Namespace: `/productivity:*`, `Skill(productivity:*)`.

## What's inside (counted from disk)

### Skills (3)

| Skill | Invoked by | What it does |
|---|---|---|
| `answer` | user only, `/productivity:answer <question>` | Answers the question and does nothing else: no edits, no tests, no side effects |
| `unslop` | by description | Cuts AI tells from any writing |
| `writing-for-agents` | by description | Guides writing skills, `CLAUDE.md` files and other documents an agent consumes; `SKILL-MECHANICS.md` covers skill frontmatter, invocation choice and router skills |

### Commands (1)

`init` wires this plugin into a project.

Depends on no other plugin.

## Loading

Run `/productivity:init`. It adds the `Skill(productivity:*)` permission to
`.claude/settings.json`.
