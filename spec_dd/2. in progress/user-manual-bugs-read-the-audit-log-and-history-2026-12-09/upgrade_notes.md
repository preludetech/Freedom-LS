---
requires_migrations: false
requires_template_review: true
changed_template_paths:
  - freedom_ls/educator_interface/templates/educator_interface/data-table-cells/audit_target.html
  - freedom_ls/educator_interface/templates/educator_interface/partials/audit_row_detail.html
  - freedom_ls/educator_interface/templates/educator_interface/partials/audit_target_person.html
requires_settings_change: false
changed_settings: []
requires_package_upgrade: true
changed_packages:
  - django-panel-framework==2f243ba48f5f3278cadc9d34ad80569f8b25c762  # git pin; replaced by the package's release tag when it ships
requires_npm_install: false
changed_npm_packages: []
requires_tailwind_rebuild: true
---

# Upgrade notes: user-manual-bugs-read-the-audit-log-and-history-2026-12-09

The Audit log and History tables now name the person an entry is about. A Target that is not
itself a person reads as its label, then "for", then the entry's person subjects under their
current names (linked to their learner page when the viewer may open it). Course-application
entries (`application.*`) now carry the applicant's `User` as a subject, so they show on that
person's History too.

## Breaking changes

None. No model, setting or URL changed, and no migration was added.

## Manual steps

- Upgrade `django-panel-framework` to the version FLS pins in `pyproject.toml` (`uv sync`). FLS uses
  its new `DataTable.prepare_export_rows` hook to export the Target column as it reads on screen.
- If your project overrides `educator_interface/data-table-cells/audit_target.html` or
  `educator_interface/partials/audit_row_detail.html`, re-apply your changes to the new versions.
  `audit_target.html` now loads `educator_tags` and renders the "for" group through the new
  `audit_target_parts` filter and the new partial `educator_interface/partials/audit_target_person.html`;
  `audit_row_detail.html` passes `all_people=True` to it so a folded run lists every person.
- Rebuild Tailwind (`npm run tailwind_build`): the Target cell uses utility classes the bundle may
  not hold yet.
