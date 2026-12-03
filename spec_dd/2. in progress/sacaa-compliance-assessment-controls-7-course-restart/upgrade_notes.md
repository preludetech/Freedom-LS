---
requires_migrations: true
requires_template_review: true
changed_template_paths:
  - freedom_ls/educator_interface/templates/educator_interface/panels/learner_courses.html
  - freedom_ls/educator_interface/templates/educator_interface/panels/learner_registrations.html
  - freedom_ls/educator_interface/templates/educator_interface/panels/cohort_report_body_region.html
  - freedom_ls/reports/templates/reports/partials/course_summary_table.html
  - freedom_ls/reports/templates/reports/partials/learner_detail.html
requires_settings_change: false
changed_settings: []
requires_package_upgrade: false
changed_packages: []
requires_npm_install: false
changed_npm_packages: []
requires_tailwind_rebuild: false
---

# Upgrade notes: sacaa-compliance-assessment-controls-7-course-restart

Staff can now restart a learner's course. A restart closes the learner's current run (an
individual or cohort registration) and creates a new individual `LearnerCourseRegistration` with
`start_reason="restarted"` and a fresh `CourseProgress`. The earlier run stays readable but frozen.

## Breaking changes

- **A learner can hold several individual registrations for one course.** The
  `unique_learner_course_registration` constraint on `LearnerCourseRegistration` is now conditional:
  `(site, learner, course)` is unique only among rows with `superseded_at IS NULL`. Code that does
  `LearnerCourseRegistration.objects.get(learner=..., course=...)`, or assumes one
  `CourseProgress` per learner and course, can now hit `MultipleObjectsReturned` or read an earlier
  run. Filter on `superseded_at__isnull=True` for the current individual registration, and skip
  earlier `CourseProgress` rows with `freedom_ls.learner_progress.queries.earlier_run_expression()`
  (a `Q` matching earlier runs, for `.exclude()` on a `CourseProgress` queryset) or
  `is_earlier_run(record)`.
- **A registration id is a run id**, not a stable learner-and-course key. Webhook consumers and API
  clients that key on `registration_id` see a new id after a restart.
- **Earlier runs are read-only.** Writing to an earlier run's `CourseProgress` through
  `freedom_ls.learner_progress.queries.update_current_run` or `require_current_run` raises
  `EarlierRunError`. Downstream code that writes progress should go through these helpers.

## Manual steps

- Run `manage.py migrate`. It applies `freedom_ls_learner_management`
  `0013_registration_runs` (new run fields on `LearnerCourseRegistration`: `start_reason`,
  `started_by`, `restart_reason`, `previous_learner_registration`, `previous_cohort_registration`,
  `superseded_at`; the conditional unique constraint above; a check constraint tying the previous-run
  links to `start_reason`) and `freedom_ls_form_engine` `0025_alter_formprogress_completion_reason`
  (adds the `CompletionReason.COURSE_RESTARTED` choice, `"course_restarted"`, which marks a quiz
  sitting left open when its run was restarted). Existing rows default to `start_reason="registered"`.
- If you override any template listed in `changed_template_paths`, re-apply your changes on top of
  the new versions. `learner_courses.html` gains a Restart course action per current run, a row and
  section per earlier run, and run numbers; the new dialog is
  `educator_interface/modal/restart_course_confirmation.html`. The two reports partials and
  `cohort_report_body_region.html` add a "Staff restart" badge; `learner_registrations.html` hides
  Deactivate on an earlier run.
- Webhook consumers: a new event, `registration.restarted`, carries `previous_registration_id`,
  `previous_registration_kind`, `previous_course_progress_id`, `registration_id`,
  `course_progress_id`, `reason` and `actor_id`. Subscribe to it if you track registrations.
- API clients: the learner course registration endpoint adds `start_reason`, `superseded_at`,
  `previous_learner_registration_id` and `previous_cohort_registration_id`; the course progress
  endpoint adds `is_current_run`, `start_reason`, `previous_registration_id` and
  `previous_registration_kind`.
- Downstream apps can receive `freedom_ls.learner_management.signals.registration_restarted`. It is
  sent synchronously inside the restart's transaction with `learner`, `course`,
  `previous_registration`, `registration`, `actor` and `reason`; a receiver that raises rolls the
  restart back.
- New audit action `registration.restarted` and new learner notification category
  `course.restarted`. No action needed unless you filter or restyle these lists.
