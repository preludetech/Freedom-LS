---
requires_migrations: false
requires_template_review: false
changed_template_paths: []
requires_settings_change: false
changed_settings: []
requires_package_upgrade: false
changed_packages: []
requires_npm_install: false
changed_npm_packages: []
requires_tailwind_rebuild: false
---

# Upgrade notes: new-plugin-user-docs

## Breaking changes

None. This change adds the `user-docs` Claude Code plugin and the FLS user manual under
`docs/user_manual/`. No Django code, template, setting, migration or package changed.

## Manual steps

No action needed to keep a downstream project working.

Optional, to keep a user manual for the project: run `/user-docs:init`, then `/fls-dev:init`
again. `/fls-dev:init` fills `.claude/user-docs/config.md` with the FLS values (in a concrete
project, the `Upstream name`, `Upstream path` and `Bug classification` keys point at FreedomLS) and
appends `User manual: user-docs:update_user_manual` to `## Documentation Hooks` in
`.claude/sdd/config.md`. Then add the project's flows to `.claude/user-docs/flows.md` and run
`/user-docs:document_flow <flow>` for each.
