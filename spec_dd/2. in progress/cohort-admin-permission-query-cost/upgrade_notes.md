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

# Upgrade notes: cohort-admin-permission-query-cost

## Breaking changes

None for settings, templates or models.

One behaviour change in `freedom_ls.learner_management.capabilities.can`: during a GET or HEAD request it now reads a user's site and organisation grants once, and later calls in the same request reuse them. POST and other write requests, and code that runs outside a request (management commands, tasks), still read the grants afresh on every call.

This matters only if your project changes a grant during a GET or HEAD request and then calls `can()` again in that same request. For example, it might call `assign_role`, `deactivate_role` or `set_staff_member_active` from `freedom_ls.learner_management.role_assignment`. That second call returns the answer from before the change. Make grant changes in a POST, as FLS's own staff actions do.

## Manual steps

None. No action needed.
