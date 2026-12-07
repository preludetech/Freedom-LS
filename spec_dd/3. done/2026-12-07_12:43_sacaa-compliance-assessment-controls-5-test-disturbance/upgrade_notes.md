---
requires_migrations: true
requires_template_review: true
changed_template_paths:
  - freedom_ls/learner_interface/templates/learner_interface/course_form.html
  - freedom_ls/learner_interface/templates/learner_interface/course_form_page.html
  - freedom_ls/learner_interface/templates/learner_interface/course_form_complete.html
  - freedom_ls/educator_interface/templates/educator_interface/panels/quiz_attempt_paper_region.html
  - freedom_ls/reports/templates/reports/partials/learner_detail.html
requires_settings_change: false
changed_settings: []
requires_package_upgrade: false
changed_packages: []
requires_npm_install: false
changed_npm_packages: []
requires_tailwind_rebuild: false
---

# Upgrade notes: sacaa-compliance-assessment-controls-5-test-disturbance

Quizzes gain a `disturbance` front-matter key (`none`, the default, `auto_fail` or `auto_mark`).
Under a presence timeout, a sitting the learner leaves without submitting (signing out, an auto
exit, or being away past the timeout) is completed as a fail or marked with the saved answers.

## Breaking changes

None for code. One behaviour change for content: a quiz with `submit_on_exit: true` under a
presence timeout now also ends when the learner signs out and when the housekeeping sweep finds
them away past the timeout, not only when they press exit.

## Manual steps

- Run `manage.py migrate`. Three migrations: `freedom_ls_form_engine` `0027_form_disturbance` and
  `0028_formprogress_disturbance_kind_and_more`, and `freedom_ls_learner_progress`
  `0008_course_form_attempt_last_interaction`.
- Schedule `manage.py fls_run_housekeeping` if you don't already. It now runs the away-sitting
  sweep (`freedom_ls.learner_interface.disturbance.complete_disturbed_sittings`); without it, an
  abandoned sitting under a disturbance rule stays open until the learner's next request.
- If you override any of the templates listed in `changed_template_paths`, re-apply your changes:
  - `course_form.html` shows a disturbance callout before the quiz starts (`disturbance_rule`,
    `disturbance_duration` in the context).
  - `course_form_page.html` has a new branch in the exit dialog text for a disturbance rule.
  - `course_form_complete.html` includes the new partial
    `learner_interface/partials/disturbance_note.html` when `form_progress.disturbance_kind` is set.
  - `quiz_attempt_paper_region.html` shows a "not counted" callout when `disturbed_fail` is true.
  - `reports/partials/learner_detail.html` appends the disturbance kind and time to the reason cell.
- Sittings already open at upgrade, or started while no rule applied, carry no interaction stamp.
  The sweep skips them until their learner interacts with the quiz again, so one whose learner never
  returns stays open.
- The `deployment` app now imports `learner_interface` (for the sweep). If your project has
  import-linter contracts of its own over FLS apps, allow that edge.
