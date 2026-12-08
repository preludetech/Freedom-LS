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

# Upgrade notes: improve-user-docs-plugin

## Breaking changes

None. This change touches no code under `freedom_ls/`, no settings, no packages and no Tailwind
source. It changes the `user-docs` Claude plugin, its tests and the FLS user manual under
`docs/user_manual/`.

## Manual steps

None. No action is needed to keep a downstream project working.

A downstream project that runs the `user-docs` plugin can opt into roles tables on its manual pages
by setting two new keys in its `.claude/user-docs/config.md`: `Role table audiences` (the audience
folders whose task pages get a roles table) and `Permission sources guide` (the file that says which
roles can use each screen). Both are blank by default, and blank means no roles tables. Setting
`Role table audiences` without `Permission sources guide` makes a run stop with
`status: blocked · needs: Permission sources guide`. FLS's own guide,
`claude_plugins/fls-dev/resources/user_manual_permission_sources.md`, is an example to adapt.
