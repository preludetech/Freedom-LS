---
requires_migrations: false
requires_template_review: true
changed_template_paths:
  - freedom_ls/educator_interface/templates/educator_interface/panels/learner_courses.html
  - freedom_ls/educator_interface/templates/educator_interface/panels/cohort_report_body_region.html
  - freedom_ls/reports/templates/reports/partials/course_summary_table.html
requires_settings_change: false
changed_settings: []
requires_package_upgrade: false
changed_packages: []
requires_npm_install: false
changed_npm_packages: []
requires_tailwind_rebuild: false
---

# Upgrade notes: user-manual-bugs-render-2026-12-09-manual-render-2-upstream

## Breaking changes

A project that overrides `educator_interface/panels/learner_courses.html` must update its loops.
`LearnerCoursesPanel` now puts six-field rows in `details`, not three-item tuples. Each row is
`detail, course, sharers, individual_registration_pk, restartable, has_actions`. An override that
still unpacks `detail, sharers, individual_registration_pk` fails to render. Two template checks
also changed:

- The Restart course button shows only when `restartable` is true. It is false on a retired course.
- The actions cell and the card footer show only when `has_actions` is true.

`LearnerRestart.get_row_queryset` now leaves out retired courses, so restarting a retired course
returns not found.

The report figures change: a retired course's section now counts the items the course held when it
was retired, not "0 of 0". Its learner detail on the Courses tab carries no at-risk flags.
`freedom_ls.reports.screen_cache.SCHEMA_VERSION` went from 10 to 11, so cached report entries
are rebuilt after deploy. No action is needed for that.

## Manual steps

- If you override `educator_interface/panels/learner_courses.html`, change both `{% for %}` loops to
  unpack the six fields above. Gate the Restart course button on `restartable` and the actions cell
  and card footer on `has_actions`. To show the Retired badge on the row, add
  `{% course_retired_badge course as retired %}`.
- If you override `educator_interface/panels/cohort_report_body_region.html` or
  `reports/partials/course_summary_table.html`, carry over the new "Progress as of" line. It
  renders when `section.retired_at` is set. The PDF template also adds a Retired chip to the
  course heading.
