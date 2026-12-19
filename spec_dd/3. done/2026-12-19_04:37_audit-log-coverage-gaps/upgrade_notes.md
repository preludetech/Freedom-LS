---
requires_migrations: false
requires_template_review: true
changed_template_paths:
  - freedom_ls/educator_interface/templates/educator_interface/data-table-cells/audit_target.html
  - freedom_ls/educator_interface/templates/educator_interface/panels/audit_log_intro.html
requires_settings_change: false
changed_settings: []
requires_package_upgrade: true
changed_packages:
  - django-panel-framework @ git+https://github.com/preludetech/django-panel-framework.git@a0af2d25d8f7c8fa3de57510c6eaea05dcb22a06
requires_npm_install: false
changed_npm_packages: []
requires_tailwind_rebuild: false
---

# Upgrade notes: audit-log-coverage-gaps

## Breaking changes

- Every admin built on `freedom_ls.site_aware_models.admin.SiteAwareModelAdmin`,
  `SiteAwareExportModelAdmin` or `GuardedSiteAwareModelAdmin` now writes audit entries through
  `freedom_ls.audit_log.admin_hooks.AuditedAdminMixin`: `record.created`, `record.changed` and
  `record.deleted` for adds, edits and deletes, and `record.exported` for exports. That includes
  your project's own admins on those bases. An admin of yours that overrides `save_model`,
  `log_addition`, `log_change` or `log_deletions` must call `super()`, or those changes go
  unrecorded.
- An entry stores the names of the changed fields only. It stores old and new values only for the
  fields an admin lists in `audit_value_fields` (empty by default). To record values for one of
  your admins, set `audit_value_fields` on it, and leave out any field that holds personal or secret
  data.

## Manual steps

- Run `uv sync` to pick up the new django-panel-framework pin. It adds
  `DataTable.get_end_note`. If your project shadows the framework's `panel_framework/partials/table_footer.html`,
  `panel_framework/partials/table_empty.html`, `cotton/data-table.html` or
  `panel_framework/panels/_data_table_region_base.html`,
  pass `end_note` through and render it, as the package's `CHANGELOG.md` says.
- If you override `educator_interface/data-table-cells/audit_target.html`, add the "Site-wide"
  label it now renders for an entry with no organisation. The new
  `educator_interface/panels/audit_log_intro.html` is the note above the Audit log that site-level
  admins see.
- Check your own admins on the site-aware bases: add `super()` calls where an override skips them,
  and set `audit_value_fields` where you want values recorded.
