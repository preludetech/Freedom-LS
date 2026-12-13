# Answers

Recorded 2026-12-13, after `/sdd:spec_from_idea`.

- **Scope.** All three bugs stay in this one spec. It is not cut.
- **Bug 2.** Any recorded activity (a quiz sitting, an opened item) moves a learner to In progress even at 0%, everywhere the progress status shows.
- **Bug 3.** A cohort admin sees a learner's History tab, filtered to entries about cohorts they administer, with a line saying it is filtered. This reverses the 2026-11-13 decision (`spec_dd/3. done/2026-11-13_08:06_educator-interface-13-staff-roles/todo.md` l.24).
- **Bug 1.** Fix it in `django-panel-framework`, through the paired package worktree, if the fix is something other tables need. Fix it in FLS's Learners table only if it is specific to that table. Every table with a person column renders the package's `panel-avatar-chip`, and the Staff table already needed its own patch for the same squeeze, so the fix goes in the package.
- **Review defaults.** Keep the review's applied cuts and assumed defaults: the dataclasses that carry `has_any_progress`, the `SCHEMA_VERSION` bump, the History scope worked out once per panel, the scope line behind a flag only `LearnerHistoryPanel` sets, a move out of the admin's cohort staying visible, no change to `reports/partials/learner_detail.html`, and no new index on `subjects`.
