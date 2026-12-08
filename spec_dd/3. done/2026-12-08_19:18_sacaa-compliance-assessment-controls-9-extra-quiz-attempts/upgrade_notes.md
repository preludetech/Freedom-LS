---
requires_migrations: true
requires_template_review: true
changed_template_paths:
  - freedom_ls/educator_interface/templates/educator_interface/partials/learner_course_quiz_card.html
requires_settings_change: false
changed_settings: []
requires_package_upgrade: false
changed_packages: []
requires_npm_install: false
changed_npm_packages: []
requires_tailwind_rebuild: true
---

# Upgrade notes: sacaa-compliance-assessment-controls-9-extra-quiz-attempts

Adds extra quiz attempts. An educator can give a learner extra attempts at a capped quiz in one
course run, with a reason. They can also end the retry wait before the next attempt. They can
revoke extra attempts the learner has not used. Each give or revoke is stored as an
`ExtraAttemptEntry` row and written to the audit log. The learner course page gains an Extra
attempts panel and an Actions column on Quiz results.

## Breaking changes

- `decide_attempt` in `freedom_ls/learner_progress/attempts.py` takes a new optional `extra`
  argument (an `ExtraAttempts`). Downstream code that calls it without `extra` still gets the old
  answer, which ignores any extra attempts a learner was given. Load them with
  `load_extra_attempts(course_progress, collection_item)` (one placement) or
  `load_extra_attempts_for(course_progress_ids)` (many runs, one query) and pass the result.
- Two new audit actions, `extra_attempts.given` and `extra_attempts.revoked`, are registered in
  `FLS_AUDIT_ACTIONS`. A downstream project that registers an action with either name through
  `AUDIT_LOG_EXTRA_ACTIONS` must rename its own.
- The cohort report screen cache moved to `SCHEMA_VERSION = 10` in
  `freedom_ls/reports/screen_cache.py`, so cached report screens are rebuilt on first view after
  deploy.

## Manual steps

- Run `manage.py migrate`. It adds `learner_progress.0010_extraattemptentry` (the
  `ExtraAttemptEntry` model).
- No permission is added. Giving and revoking extra attempts uses the existing
  `CHANGE_LEARNER_REGISTRATION` capability on the learner's organisation, so anyone who can change
  a learner's registration can give and revoke extra attempts.
- If you override
  `educator_interface/partials/learner_course_quiz_card.html`, re-apply your changes to the new
  version: it now includes `educator_interface/partials/learner_course_quiz_actions.html` in an
  item footer, which carries the Give extra attempts trigger.
- Rebuild Tailwind. The new and changed educator templates use classes a downstream bundle may not
  yet include.
