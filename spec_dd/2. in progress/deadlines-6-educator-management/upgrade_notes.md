---
requires_migrations: true
requires_template_review: true
changed_template_paths:
  - freedom_ls/educator_interface/templates/educator_interface/panels/learner_courses.html
  - freedom_ls/educator_interface/templates/educator_interface/panels/learner_course_figures.html
  - freedom_ls/educator_interface/templates/educator_interface/panels/learner_registrations.html
  - freedom_ls/educator_interface/templates/educator_interface/partials/learner_badges.html
  - freedom_ls/educator_interface/templates/educator_interface/quick_views/learner.html
  - panel_framework/partials/bulk_confirmation_form.html
  - panel_framework/partials/bulk_picker.html
requires_settings_change: true
changed_settings:
  - FREEDOMLS_PERMISSIONS_MODULES  # optional: only if a site replaces the roles; grant the two new permissions
  - NOTIFICATION_CATEGORIES  # optional: only if overridden; opt in to deadline.revoked
  - WEBHOOK_EVENT_TYPES  # optional: only if overridden; opt in to deadline.revoked
requires_package_upgrade: true
changed_packages:
  - django-panel-framework==db4c3f7c1941b31c2bec8f626a7e01494fdca182  # git pin; replaced by the package's release tag when it ships
requires_npm_install: false
changed_npm_packages: []
requires_tailwind_rebuild: true
---

# Upgrade notes: deadlines-6-educator-management

## Breaking changes

None for a project that uses FLS as shipped. Check these if you override FLS code:

- **An override of `educator_interface/panels/learner_courses.html` fails until updated.** Each row
  in `details` has a seventh value, `deadline_summary`. Add it to both `{% for detail, course, … %}`
  loops; a loop that unpacks six values raises an error.
- **Reasons are optional.** `pause_course`, `resume_course` and `extend_deadline` in
  `freedom_ls/deadlines/actions.py` accept a missing or empty `reason`. They no longer raise
  `DeadlineActionError` for one, so code that relied on that refusal must check the reason itself.
  A learner pausing their own course must still give a reason.
- **Revoked extensions stay in the table.** Code of yours that sums `DeadlineExtension.days` must
  leave out rows whose `revoked_at` is set. FLS's own deadline resolver already does.

## Manual steps

1. `uv sync` to pick up the new django-panel-framework commit. It stops a bulk action's picker
   losing text typed just before Confirm.
2. Run `manage.py migrate`. It applies `freedom_ls_deadlines.0012_deadline_permissions`,
   `freedom_ls_deadlines.0013_optional_reasons` and `freedom_ls_deadlines.0014_extension_revocation`.
3. Rebuild Tailwind (`npm run tailwind_build`). The new templates use classes your bundle may not
   hold yet.
4. If a site replaces the roles through `FREEDOMLS_PERMISSIONS_MODULES`, grant the two new
   permissions in your roles module. `freedom_ls_deadlines.view_deadlines` shows deadlines and pause
   state. `freedom_ls_deadlines.change_deadlines` allows overrides, extensions, revoking, pausing
   and resuming. `BASE_ROLES` gives both to `site_admin`, `organisation_admin` and `cohort_admin`,
   and only the first to `cohort_viewer`. Without them, nobody on that site sees deadlines in the
   educator interface.
5. If a role of yours holds `freedom_ls_audit_log.view_auditlogentry` but not `change_deadlines`,
   decide whether that is right. The deadline panels hide reasons from that role, but History and
   the audit log show them, and a reason can name an illness.
6. If you override `NOTIFICATION_CATEGORIES`, add `deadline.revoked` from
   `freedom_ls.base.notification_categories.FLS_NOTIFICATION_CATEGORIES`. Left out, learners are not
   told when an extension is revoked.
7. If you override `WEBHOOK_EVENT_TYPES`, add `("deadline.revoked", "Deadline extension revoked")`
   to offer the new event. A receiver that tracks extensions should handle it. Its payload has the
   same fields as `deadline.extended`.
8. If you shadow a template listed above, re-apply your changes to the new version:
   - `panels/learner_registrations.html` gains the Extend deadline, Pause course and Resume course
     buttons.
   - `panels/learner_courses.html`, `panels/learner_course_figures.html`,
     `partials/learner_badges.html` and `quick_views/learner.html` gain the Paused badge or the
     deadline summary.
   - `panel_framework/partials/bulk_picker.html` and
     `panel_framework/partials/bulk_confirmation_form.html`: an old override still loses typed text.
     The package's `CHANGELOG.md` names the attributes to copy.
