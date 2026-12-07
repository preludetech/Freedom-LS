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

# Upgrade notes: move-generic-plugins-to-control-plane

This change touches only the Claude Code tooling. No Django app code, model, template, setting or
package changed, so the running application needs no action.

## Breaking changes

FLS no longer ships the `ds` (`claude_plugins/django-stack`), `sdd`, `plugin-base` and
`productivity` Claude plugins. They now live in the control_plane_plugins checkout, under
`plugins/django-stack`, `plugins/sdd` and `plugins/plugin-base`; `productivity` was folded into
the `writing` plugin there (`/productivity:answer` is now `/writing:answer`). The FLS submodule
still carries `fls-dev`, `extracted-packages` and `user-docs`.

A downstream project that loads any of the four from the FLS submodule
(`submodules/Freedom-LS/claude_plugins/{django-stack,sdd,productivity,plugin-base}`), or whose
`.claude/` config, wrapper scripts or permissions point there, stops finding them once it pulls
this change.

## Manual steps

Only for a downstream project that uses the FLS Claude tooling:

1. In `claude.sh`, load `writing`, `drawio`, `django-stack`, `sdd` and `plugin-base` from
   `$CONTROL_PLANE_PLUGINS` (default `/home/sheena/workspace/control_plane_plugins/plugins`), and
   keep loading `fls-dev` from the FLS submodule. FLS's own `claude.sh` is the model: it also exits
   with a message naming the plugin when one is missing.
2. Repoint the path-valued keys in `.claude/sdd/config.md` (`Plugin directory`, `Rebase command`,
   `Test runner`, `Comment standard`, `Diff scoping`) and in `.claude/fls-dev/config.md`
   (`sdd directory`, `ds directory`) to absolute paths under the control-plane checkout. Claude
   Code does not expand variables in these values.
3. Rewrite `.claude/settings.json` permissions that name `claude_plugins/sdd/...` or
   `claude_plugins/plugin-base/...` to the same scripts under the control-plane checkout.
4. Regenerate `.claude/ds/scripts/*.sh` from
   `plugins/django-stack/templates/wrapper_scripts/` in the control-plane checkout.
5. Restart Claude Code through `./claude.sh` and check that `/plugin` lists `ds`, `sdd`,
   `plugin-base` and `writing` with no "path escapes" or "dependency not installed" error.

First-Class-LMS has these changes on its `move-generic-plugins-to-control-plane` branch.
