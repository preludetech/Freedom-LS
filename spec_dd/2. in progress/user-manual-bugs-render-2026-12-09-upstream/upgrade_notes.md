---
requires_migrations: false
requires_template_review: true
changed_template_paths:
  - freedom_ls/educator_interface/templates/educator_interface/data-table-cells/staff_roles.html
  - freedom_ls/educator_interface/templates/educator_interface/data-table-cells/staff_role_actions.html
  - freedom_ls/educator_interface/templates/educator_interface/partials/staff_card.html
  - freedom_ls/educator_interface/templates/educator_interface/partials/staff_role_buttons.html
requires_settings_change: false
changed_settings: []
requires_package_upgrade: false
changed_packages: []
requires_npm_install: false
changed_npm_packages: []
requires_tailwind_rebuild: true
---

# Upgrade notes: user-manual-bugs-render-2026-12-09-upstream

## Breaking changes

`educator_interface/partials/staff_role_buttons.html` now takes a `button_layout` context
variable and passes it to `<c-data-table-actions :layout="button_layout">`. It used to hard-code
`layout="line"`. FLS's own includes pass it: `staff_role_actions.html` passes `"stack"` and
`staff_card.html` passes `"line"`. A project that overrides either of those templates and
includes `staff_role_buttons.html` without `with button_layout="..."` loses that layout. Add the
variable to the include.

Nothing else is renamed or removed.

## Manual steps

1. **Review template overrides.** If your project overrides any template listed in
   `changed_template_paths`, re-apply your changes on top of the new version:
   - `staff_roles.html`: the scope line wraps to at most two lines (`line-clamp-2` in place of
     `block truncate`), the role list is capped at `max-w-3xs`, and each role's `<li>` is
     `min-h-22` (was `min-h-12`).
   - `staff_role_actions.html`: each role's buttons stack, and its `<li>` is `min-h-22` (was
     `min-h-12`). The two columns' `<li>` heights must stay equal, or each role's buttons stop
     lining up with that role.
   - `staff_card.html` and `staff_role_buttons.html`: see Breaking changes.
2. **Rebuild Tailwind.** The templates use `line-clamp-2`, `max-w-3xs` and `min-h-22`. Rebuild
   your CSS bundle so it includes them.

No migrations, settings or package changes.
