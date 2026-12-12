---
requires_migrations: true
requires_template_review: true
changed_template_paths:
  - freedom_ls/educator_interface/templates/educator_interface/panels/learner_courses.html
  - freedom_ls/educator_interface/templates/educator_interface/data-table-cells/deactivate_registration.html
requires_settings_change: false
changed_settings: []
requires_package_upgrade: true
changed_packages:
  - django-panel-framework==0.9.0
requires_npm_install: false
changed_npm_packages: []
requires_tailwind_rebuild: true
---

# Upgrade notes: organisation-configuration-through-educator-interface

Organisation logos, the organisation bio and every messaging setting below the Site level move
out of the Django admin and into the educator interface: an Organisation settings page
(Profile and Settings tabs), a Messaging settings panel on the cohort and learner Settings tabs,
and a Messaging settings row action on course registrations.

## Breaking changes

- **Admin pages removed.** These admin URLs no longer exist:
  `/admin/freedom_ls_messaging_policy/organisationmessagingconfig/`,
  `/admin/freedom_ls_messaging_policy/cohortmessagingconfig/`,
  `/admin/freedom_ls_messaging_policy/learnermessagingconfig/`,
  `/admin/freedom_ls_messaging_policy/learnercourseregistrationmessagingconfig/` and
  `/admin/freedom_ls_messaging_policy/cohortcourseregistrationmessagingconfig/`. The
  `OrganisationAdmin` form no longer shows `logo`, `logo_on_dark`, `profile_logo` or `bio`.
  Remove any links, bookmarks, docs or code (for example `reverse("admin:freedom_ls_messaging_policy_cohortmessagingconfig_changelist")`)
  that point at them. `SiteMessagingConfig` stays in the admin.
- **New permission `freedom_ls_organisations.change_organisation_settings`.** The base
  `organisation_admin` and `site_admin` roles in `freedom_ls/role_based_permissions/roles.py` now
  grant it. A project whose own role config replaces either role must add this permission to it,
  or that role's users lose access to the Organisation settings page and the Messaging settings
  panels.
- **`learner_courses.html` context changed.** `details` in
  `educator_interface/panels/learner_courses.html` now yields three-item tuples
  `(detail, sharers, individual_registration_pk)` instead of two. An override that still unpacks
  `{% for detail, sharers in details %}` breaks.

## Manual steps

1. `uv sync` to pick up `django-panel-framework` 0.9.0 (pinned to commit `85ffef28f420f6d4b2fabeba30a48d48f32bfd25`).
2. `uv run manage.py migrate`. It applies
   `freedom_ls_organisations.0003_alter_organisation_options` (the
   `change_organisation_settings` permission), `freedom_ls_organisations.0004_shorten_logo_help_text`
   and `freedom_ls_messaging_policy.0005_organisation_offered_educator_roles`
   (`OrganisationMessagingConfig.offered_educator_roles`, which lets an organisation choose the
   educator roles its learners can message).
3. `uv run manage.py sync_role_permissions` so existing role assignments gain
   `change_organisation_settings`.
4. Rebuild Tailwind (`npm run tailwind_build`): the new organisation settings and messaging
   settings templates use utility classes your bundle may not hold yet.
5. If you override `educator_interface/panels/learner_courses.html` or
   `educator_interface/data-table-cells/deactivate_registration.html`, re-apply your changes on
   top of the new versions. Both now include
   `educator_interface/partials/contributed_row_actions.html`, which renders the Messaging
   settings row action.
6. If you run `manage.py check` with `freedom_ls_messaging_policy.W001` silenced, note that it now
   also covers organisation-level offered educator roles.
