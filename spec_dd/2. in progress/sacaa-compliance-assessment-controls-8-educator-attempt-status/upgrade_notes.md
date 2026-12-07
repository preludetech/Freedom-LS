---
requires_migrations: false
requires_template_review: true
changed_template_paths:
  - freedom_ls/educator_interface/templates/educator_interface/data-table-cells/learner_courses.html
  - freedom_ls/educator_interface/templates/educator_interface/partials/learner_course_quiz_card.html
requires_settings_change: false
changed_settings: []
requires_package_upgrade: false
changed_packages: []
requires_npm_install: false
changed_npm_packages: []
requires_tailwind_rebuild: false
---

# Upgrade notes: sacaa-compliance-assessment-controls-8-educator-attempt-status

## Breaking changes

None.

## Manual steps

- If your project overrides either of these templates, re-apply your changes on top of the new
  versions:
  - `freedom_ls/educator_interface/templates/educator_interface/data-table-cells/learner_courses.html`
    now shows each course's at-risk flags as badges under the course title.
  - `freedom_ls/educator_interface/templates/educator_interface/partials/learner_course_quiz_card.html`
    now renders the Attempts row through the new partial
    `educator_interface/partials/attempt_status_lines.html` instead of a bare count.
- A new at-risk rule, `NoAttemptsLeftRule` (id `no_attempts_left`), is appended to `AT_RISK_RULES`
  in `freedom_ls/reports/at_risk.py`. A project that builds its own rule list from that one picks it
  up; a project that replaces the list outright does not, and can add it by hand.
- `QuizResult` in `freedom_ls/reports/report_data.py` gains an `attempt_status` field that defaults
  to `None`, so code that builds `QuizResult` objects keeps working.
- The cohort report's screen cache `SCHEMA_VERSION` in `freedom_ls/reports/screen_cache.py` goes from
  7 to 8. Cached report screens are rebuilt on first view after deploy; no action needed.
