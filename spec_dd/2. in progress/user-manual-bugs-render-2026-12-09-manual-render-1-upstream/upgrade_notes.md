---
requires_migrations: false
requires_template_review: true
changed_template_paths:
  - freedom_ls/educator_interface/templates/educator_interface/partials/learner_badges.html
  - freedom_ls/educator_interface/templates/educator_interface/panels/cohort_needs_attention_region.html
  - freedom_ls/educator_interface/templates/educator_interface/panels/cohort_report_body_region.html
  - freedom_ls/educator_interface/templates/educator_interface/panels/dashboard_region.html
  - freedom_ls/educator_interface/templates/educator_interface/panels/learner_course_figures.html
  - freedom_ls/educator_interface/templates/educator_interface/panels/learner_courses.html
  - freedom_ls/educator_interface/templates/educator_interface/quick_views/learner_course.html
  - freedom_ls/educator_interface/templates/educator_interface/data-table-cells/learner_courses.html
  - freedom_ls/educator_interface/templates/educator_interface/data-table-cells/staff_member.html
  - freedom_ls/educator_interface/templates/educator_interface/panels/history.html
requires_settings_change: false
changed_settings: []
requires_package_upgrade: true
changed_packages:
  - django-panel-framework==c7943f194df76cd9de0fab133fde960ae959a6f2  # git pin; replaced by the package's release tag when it ships
requires_npm_install: false
changed_npm_packages: []
requires_tailwind_rebuild: true
---

# Upgrade notes: user-manual-bugs-render-2026-12-09-manual-render-1-upstream

Three educator-interface fixes:

- A person cell in a data table keeps room for a two-word name and a ~30-character email, so the
  Learners tables no longer cut them short. A cohort's Learners tab loses its Cohorts column.
- A learner with any recorded activity (an opened topic, a failed quiz sitting) reads
  **In progress** at 0%. **Not started** now means nothing recorded at all.
- A cohort admin can open the History tab of a learner in their cohort. They see only the entries
  about the cohorts they administer, on screen and in the export.

## Breaking changes

- **`progress_status` takes a second argument.**
  `freedom_ls.reports.statuses.progress_status(completion_percentage, has_any_progress)`. The same
  argument is added to `progress_status_badge` and `flags_beside_status` in
  `freedom_ls/educator_interface/panels/common/report.py`, and to the template tags of the same
  names in `educator_tags`: `{% progress_status_badge completion has_any_progress as badge %}` and
  `{% flags_beside_status completion has_any_progress flags as shown_flags %}`. A call with the old
  arguments raises.
- **`educator_interface/partials/learner_badges.html` needs `has_any_progress` in its context.**
  Every FLS template that includes it now passes
  `has_any_progress=<object>.has_any_progress`. An override that includes the partial, or an
  override of the partial itself, must do the same.
- **Report dataclasses gained a required `has_any_progress` field:** `LearnerSummary`,
  `SummaryRow`, `LearnerRow` and `LearnerCourseDetail` in `freedom_ls/reports/report_data.py`, and
  the `FlaggedLearnerLike` protocol gained the property. Code that builds these by hand, or
  implements the protocol, must supply it.
- **A cohort admin now reads a learner's History.** `LearnerHistoryPanel.has_permission` also
  passes when the viewer holds `freedom_ls_audit_log.view_auditlogentry` on the learner (through a
  cohort the learner belongs to). The base `cohort_admin` role already grants it. A project that
  wants learner History kept to organisation and site admins must take that permission out of its
  own cohort-level roles, which also removes the cohort History tab for them.

## Manual steps

1. `uv sync` to pick up the `django-panel-framework` version FLS pins in `pyproject.toml`. Its
   `panel-person-link` component now carries a minimum width (`[td_&]:min-w-84`) when it sits in a
   table cell and has a second line.
2. Rebuild the CSS: `uv run manage.py write_panel_framework_css`, then `npm run tailwind_build`.
   The package's new class and FLS's `max-w-56` and `[td_&]:min-w-0!` must be in your bundle.
3. If you render `<c-panel-person-link>` with an email in your own data-table cell, check that
   table still fits its card. To opt a cell out of the width floor, add `[td_&]:min-w-0!` to the
   component's `class`, as `educator_interface/data-table-cells/staff_member.html` does.
4. If you override any template listed in `changed_template_paths`, re-apply your changes to the
   new versions. `educator_interface/panels/history.html` is new: the learner and cohort History
   tabs render through it, and it shows the line "Showing entries about the cohorts you
   administer." to a viewer whose History is filtered.
5. Nothing to do for the cached report screens: `SCHEMA_VERSION` in
   `freedom_ls/reports/screen_cache.py` was bumped, so old cache entries are ignored.
