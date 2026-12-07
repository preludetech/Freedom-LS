---
requires_migrations: false
requires_template_review: false
changed_template_paths: []
requires_settings_change: false
changed_settings: []
requires_package_upgrade: true
changed_packages:
  - django-panel-framework @ git+https://github.com/preludetech/django-panel-framework.git@v0.6.0
requires_npm_install: false
changed_npm_packages: []
requires_tailwind_rebuild: false
---

# Upgrade notes: extract_panels_framework-6-claude-plugin

`django-panel-framework` `v0.6.0` ships a Claude Code plugin, `panel-framework`, that holds the
generic rules for building panels, tables, actions, filters, quick views and dialogs. FLS's
`fls-dev:panel-framework` skill now covers only the FLS specifics over that plugin. The package's
Python code, templates and CSS are unchanged, so a Django project has nothing to do beyond the
package upgrade.

## Breaking changes

None for the running site.

For a project that loads FLS's Claude Code plugins from `claude_plugins/`:
`fls-dev:panel-framework` no longer holds the generic panel-framework rules. Without the
`panel-framework` plugin loaded, an agent building a panel sees only the FLS delta.

## Manual steps

1. Run `uv lock` and `uv sync` to pick up `django-panel-framework` `v0.6.0`. The package arrives
   through `freedom_ls`, so the project's `pyproject.toml` needs no entry.
2. Only for a project that loads FLS's Claude Code plugins from `claude_plugins/`, once its FLS
   copy holds `plugin-base` (steps 7 and 8 of the `extract_panels_framework-5-package-and-install`
   upgrade notes):
   - Load the `panel-framework` plugin from a checkout of the package: add
     `--plugin-dir "<package checkout>/claude_plugins/panel-framework"` to the line that starts
     Claude Code, the way FLS's `claude.sh` does. Without a local checkout, install it through the
     marketplace route in the package's README and run its init steps by hand.
   - Run `/panel-framework:init`. It writes `.claude/panel-framework/config.md`; fill in the
     manage, test and Tailwind commands and the host skills it asks for.
   - Optionally create a `## Rule Files` section in `.claude/sdd/config.local.md` so
     `sdd:capture-feedback` and `/sdd:do_qa` layout reviews read the plugin's generic checklist. A
     local section replaces the committed one rather than merging with it, so copy every line from
     `.claude/sdd/config.md` and add
     `- Panel-framework pages, generic look and behaviour: <package checkout>/claude_plugins/panel-framework/resources/visual_checklist.md`.
   - Optionally re-run `/sdd:init` to add the allow entries for the new `sdd` script
     `scripts/copy_local_config.sh`, which `/sdd:start` now runs to copy
     `.claude/settings.local.json` and each `.claude/<plugin>/config.local.md` into a new worktree.
     Without the entries, Claude Code asks permission the first time it runs.
