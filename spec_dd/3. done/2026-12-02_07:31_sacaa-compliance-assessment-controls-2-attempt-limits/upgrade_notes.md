---
requires_migrations: true
requires_template_review: true
changed_template_paths:
  - freedom_ls/learner_interface/templates/learner_interface/course_form.html
  - freedom_ls/learner_interface/templates/learner_interface/course_form_complete.html
  - freedom_ls/learner_interface/templates/learner_interface/partials/attempt_decision.html
requires_settings_change: false
changed_settings: []
requires_package_upgrade: false
changed_packages: []
requires_npm_install: false
changed_npm_packages: []
requires_tailwind_rebuild: false
---

# Upgrade notes: sacaa-compliance-assessment-controls-2-attempt-limits

## Breaking changes

`freedom_ls.learner_interface.utils.form_start_page_buttons` takes a new required keyword argument,
`decision` (an `AttemptDecision` from `freedom_ls.learner_progress.attempts`, or `None` for a form
that is not an attempt-limited quiz). Code that calls it directly must pass it.

A "Try Again" button dict it returns can now carry `"wait": True`. A template override of
`course_form.html` that ignores that key renders an enabled Try Again link that the server refuses
until the wait ends.

## Manual steps

- Run `manage.py migrate`. It applies `freedom_ls_form_engine` migrations
  `0023_form_max_attempts` and `0024_form_retry_wait_minutes`, which add `Form.max_attempts` and
  `Form.retry_wait_minutes`. Both default to "no limit", so existing quizzes behave as before.
- If you override `learner_interface/course_form.html` or
  `learner_interface/course_form_complete.html`, re-apply your changes on top of the new versions.
  Both now include `learner_interface/partials/attempt_decision.html` (the attempt count, the
  "No attempts left" callout and the wait countdown), and both render a disabled retry button
  through its `attempt-retry-button` partial while the learner waits. The results page hides
  Retry quiz once every attempt is used.
- If you override `learner_interface/js/alpine-components.js`, carry over the new
  `attemptCountdown` component; the partial above depends on it.

Quiz content can now set `max_attempts` and `retry_wait_minutes` in a form's front matter. No
action is needed unless you want to use them.
