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

# Upgrade notes: user-manual-cloud-parity

## Breaking changes

None.

One behaviour change in development seeding: every `qa_*` command in
`freedom_ls/qa_helpers/management/commands/` now writes to the site named by `FORCE_SITE_NAME`
when no site is passed, and falls back to `DemoDev` only when `FORCE_SITE_NAME` is unset. Its
default organisation is that site's default organisation. A project that sets `FORCE_SITE_NAME`
and relied on these seeds writing to `DemoDev` must now pass the site explicitly. Production code
is unaffected.

## Manual steps

No action needed.

Optional, for a project that builds its user manual with the `user-docs` plugin: its
`.claude/user-docs/config.md` can take a new `## Project data` section with three keys,
`Baseline seed`, `After seed` and `Persona map`. They let inherited flows run on the project's own
data and personas. `claude_plugins/user-docs/resources/config_keys.md` describes them. A config
without the section keeps working unchanged.
