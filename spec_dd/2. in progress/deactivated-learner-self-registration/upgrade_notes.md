---
requires_migrations: false
requires_template_review: true
changed_template_paths:
  - freedom_ls/educator_interface/templates/educator_interface/modal/deactivate_learner_confirmation.html
requires_settings_change: false
changed_settings: []
requires_package_upgrade: false
changed_packages: []
requires_npm_install: false
changed_npm_packages: []
requires_tailwind_rebuild: false
---

# Upgrade notes: deactivated-learner-self-registration

## Breaking changes

- `freedom_ls.learner_management.utils.ensure_learner` no longer reactivates a deactivated
  Learner. It is now a plain get-or-create: a missing row is created active, and an existing row
  keeps its `is_active` value. Project code that called `ensure_learner` expecting it to switch a
  learner back on must call `freedom_ls.learner_management.learner_actions.reactivate_learner`
  instead.
- `freedom_ls.learner_management.learner_actions.self_register` now raises
  `freedom_ls.learner_management.queries.LearnerDeactivatedError` (a `ValueError` subclass) when
  the user's Learner in that organisation is deactivated, and writes nothing. It no longer writes a
  `learner.reactivated` audit entry. FLS's own enrol view catches the error and shows its message as
  a warning toast. Project code that calls `self_register` directly must catch the error.
- The `deactivate_learner_confirmation.html` dialog no longer receives `on_default_organisation` in
  its context. An override that branches on it always takes the false branch.

## Manual steps

- If the project overrides
  `freedom_ls/educator_interface/templates/educator_interface/modal/deactivate_learner_confirmation.html`,
  remove any sentence telling staff that self-registering reactivates the learner. It is no longer
  true.
- Otherwise no action needed.
