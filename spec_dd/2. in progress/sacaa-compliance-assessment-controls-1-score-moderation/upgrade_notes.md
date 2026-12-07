---
requires_migrations: true
requires_template_review: true
changed_template_paths:
  - freedom_ls/learner_interface/templates/learner_interface/course_form_complete.html
  - freedom_ls/learner_interface/templates/learner_interface/partials/exam_previous_attempts.html
  - freedom_ls/learner_interface/templates/learner_interface/partials/exam_score_ring.html
  - freedom_ls/educator_interface/templates/educator_interface/panels/quiz_attempt_paper_region.html
  - freedom_ls/educator_interface/templates/educator_interface/partials/quiz_attempt_verdict.html
  - freedom_ls/educator_interface/templates/educator_interface/partials/learner_course_quiz_latest.html
  - freedom_ls/educator_interface/templates/educator_interface/quick_views/quiz_attempt.html
  - freedom_ls/educator_interface/templates/educator_interface/panels/cohort_report_body_region.html
  - freedom_ls/reports/templates/reports/report.html
  - freedom_ls/reports/templates/reports/partials/contents.html
  - freedom_ls/reports/templates/reports/partials/learner_detail.html
  - freedom_ls/reports/templates/reports/partials/quiz_result_cell.html
requires_settings_change: false
changed_settings: []
requires_package_upgrade: false
changed_packages: []
requires_npm_install: false
changed_npm_packages: []
requires_tailwind_rebuild: true
---

# Upgrade notes: sacaa-compliance-assessment-controls-1-score-moderation

Adds mark moderation: a mark moderator can award or remove the mark for one question in a
completed quiz attempt, with a reason. The moderated mark becomes the effective mark everywhere a
quiz result is read: the learner's results page, the educator attempt review and course pages, and
the cohort report screen and PDF. The system mark is never changed.

## Breaking changes

- A quiz result is now read through `FormProgress.effective_scores()`, not straight from
  `FormProgress.scores`. Downstream code that reads `scores["score"]` or `scores["max_score"]` for a
  quiz still gets the system's figures and ignores any mark moderation. Call `effective_scores()`,
  `quiz_percentage()` or `passed()` to get the moderated result.
- `attempt_numbers` and `attempt_number_of` moved from `freedom_ls.reports.gather` to
  `freedom_ls.learner_progress.attempt_numbers`, and `completed_sitting_ids_of` moved from
  `freedom_ls.reports.indexes` to the same module. Update any imports.
- Any role granting `freedom_ls_learner_management.view_cohort` at organisation level now admits
  its holder to that organisation (`organisations_accessible_to` in
  `freedom_ls/learner_management/queries.py`). A site-level role granting `view_cohort` admits its
  holder to every organisation on the site. A downstream role that granted `view_cohort` at
  organisation level without `view_organisation` used to block entry and no longer does.
- The cohort report screen cache key schema moved to version 9, so cached report screens are
  rebuilt on first view after deploy.

## Manual steps

- Run `manage.py migrate`. It adds `form_engine.0032_mark_moderation` (the `MarkModeration` model
  and the `moderate_quiz_marks` permission) and
  `role_based_permissions.0006_alter_objectroleassignment_options` (the `assign_mark_moderator`
  permission).
- Run `manage.py sync_role_permissions` so existing organisation-admin role assignments gain the
  new `assign_mark_moderator` permission.
- No existing role holds `freedom_ls_form_engine.moderate_quiz_marks`. Until a site assigns the
  `mark_moderator` role, or a downstream role adds that permission and `sync_role_permissions` is
  run, only superusers can moderate marks.
- If you override any template listed in `changed_template_paths`, re-apply your changes to the new
  version. The learner results page, the previous-attempts list and the score ring show a
  "Moderated" badge. The educator quiz verdict, attempt quick view and report cells show the
  system figures beside a moderated result. The cohort report PDF gains a "Moderation record"
  section.
- Rebuild Tailwind. The new templates use classes a downstream bundle may not yet include.
