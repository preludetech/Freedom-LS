# Prior art: Audit log Target does not name the learner

Paths are relative to the repo root; spec folders sit under `spec_dd/3. done/`.

## Short answer

Nothing earlier tried to show the learner on an entry whose target is not a person. Every earlier
decision about the Target column is compatible with the fix. The fix is a new rule layered on the
Target cell and the CSV. Four places need care (see "What the fix could contradict or trip on").

## What earlier specs decided

1. **Audit log foundation** (`2026-10-29_08:48_educator-interface-11-audit-log/1. spec.md`, ll. 57, 96,
   300-311): an entry is findable through `subjects`, a list of `app.model:pk` keys with a GIN index
   that always includes the target's key. The base `AuditLogEntryTable` has When/Who/What. The
   `TargetedAuditLogEntryTable` adds Target (`target_label`) "for tables whose rows are about
   different objects". The learner History tab uses the plain table, so it has no Target column
   because the learner is implicit.
2. **Cohort History Target column (QA finding B3)**
   (`.../educator-interface-11-audit-log/qa_report.md` ll. 61, 156; `todo.md` l. 21): two "Added to
   cohort / Cohort A" rows were indistinguishable, so the user decided to add a Target naming the
   learner. This is the closest precedent. The reasoning is the same as ours: a row that does not
   name whose entry it is cannot be read. It was fixed by showing the Target column, not by changing
   `subjects`.
3. **Design pass** (`2026-11-08_09:13_design_educator_interface_audit_log/1. spec.md` ll. 53-55,
   120-146; `2. plan.md` ll. 467-501; `research_prior_art.md` l. 16): Target shows `target_label`,
   with an avatar only when the target is a `User`, `Learner` or `OrganisationMember` (now
   `StaffMember`). One helper resolves user pks per page, keyed on `target_content_type_id`, one
   query per model type, no `is_active` filter, and a deleted row gets the deleted-user circle. "Any
   other target shows its label with no avatar" is the rule that produced this bug. Decision 6 there:
   "one name per column across the model, the screen and the CSV". That supports the answer that the
   CSV Target gets the same text as the table. The export is built from `ExportColumn("Target",
   "target_label")`.
4. **Extra quiz attempts** (`2026-12-08_19:18_sacaa-compliance-assessment-controls-9-extra-quiz-attempts/1. spec.md`
   l. 126-128): `record_entry(..., target=course_progress, target_label="<quiz title>, extra
   attempts", subjects=[learner], ...)`. The learner is already in `subjects` on purpose, so the
   learner's History tab shows it. Target on the learner's course run is by design. Nothing there
   weighed the organisation log.
5. **Mark moderation** (`2026-12-08_08:11_sacaa-compliance-assessment-controls-1-score-moderation/1. spec.md`
   ll. 156-158): `target=sitting` (the `FormProgress`), `target_label="<form title>, attempt N"`,
   `subjects=[learner]`. Same pattern as 4. Its QA (`qa_report.md`) and the extra-attempts
   `3. frontend_qa.md` test 10 (l. 136-146) check the learner's History tab only, not the org log
   Target.
6. **Question viewed**: `freedom_ls/audit_log/README.md` l. 113: the learner is a subject for
   `attempt_review` only. `freedom_ls/educator_interface/panels/learner/quiz_attempt.py` ll. 613-615
   writes `subjects=[learner]`.

## What the code does now

- `freedom_ls/educator_interface/panels/audit_log/data_tables.py`: `_attach_people` (l. 60) sets
  `target_is_person`, `target_user_pk` and pictures from the target only. `_PERSON_TARGETS` is
  `User, Learner, StaffMember`. `get_export_columns` has `ExportColumn("Target", "target_label")`
  (l. 195). `TargetedAuditLogEntryTable` Target column sorts on `target_label` (l. 248).
- `freedom_ls/educator_interface/templates/educator_interface/data-table-cells/audit_target.html`
  branches on `object.target_is_person`. The card partial `audit_log_card_targeted.html` includes
  the same cell.
- Subject keys are built by `subject_key` in `freedom_ls/audit_log/writer.py`.
- Git history for these paths could not be listed: this run had no shell tool. Run
  `git log --oneline -- freedom_ls/audit_log freedom_ls/educator_interface/panels/audit_log` if the
  planner wants the commit trail. The spec docs above hold the decisions.

## What the fix could contradict or trip on

1. **Not every learner-subject entry has the learner in `subjects`.** README table
   (`freedom_ls/audit_log/README.md` ll. 93-116): `application.approved` and `.rejected` have
   target = application and subject = the course only, no learner. `role.assigned` has the object
   the role is on. So "course application transitions" cannot be fixed from `subjects` alone.
   Those rows would need a new subject written at write time, or the planner should limit the rule.
   Entries already written would stay unfixed, and that contradicts the answer's "entries already
   written are fixed too". `question.viewed` has the learner only for `attempt_review`. `preview`
   and `cohort_report` have none, which is correct.
2. **Entries about a learner whose target is already a person** (`learner.*`, `cohort_membership.*`,
   `course.paused`) already name the learner via the target. `cohort_membership.moved` has
   learner + both cohorts in subjects. The rule must not show the learner twice, and must pick the
   learner among several subjects (cohorts, courses, users).
3. **Deleted learners.** Subject keys outlive the row, but the name is only in `target_label` for
   learner targets. A subject-only learner whose row is force deleted has no stored label.
   `_attach_people` already has a deleted-user circle fallback. The same fallback is needed here,
   with no label to show.
4. **Sorting and export.** Target sorts on `target_label` (a stored column). A learner name resolved
   from `subjects` cannot be sorted on in the database. The CSV Target is built from a plain
   attribute, so it needs a resolver callable like `_export_when` and a prefetch (the export
   queryset uses `select_related` for the actor).
5. **No Target column on the learner History tab** (decision 1). Showing the learner there would be
   redundant; the rule should apply to `TargetedAuditLogEntryTable` only.
6. **Stored-label rule**: README l. 33-35 says labels are stored at write time so they survive
   deletion or renaming. The answer chose not to write the learner name into `target_label`, so
   renames show the current name. That is a deliberate departure from the stored-label principle for
   the learner chip, which already holds for person targets (the chip follows the live user).
7. **Query budget**: `test_the_history_tab_renders_within_a_query_budget` (research_codebase.md l. 80
   in the design spec). Resolving the learner per page must stay at one query per model type.

## Feedback rules and skills

- `claude_plugins/fls-dev/skills/educator-interface/SKILL.md` ll. 125-130 describes sort and filter
  on Audit log and History tables, and names `target_label` as a sort key. It says nothing about
  how a Target reads. Update it with the new rule.
- `.claude/sdd/config.md` and `.claude/agent-memory/sdd-qa-data-helper/reference_audit_log_history_command.md`:
  no feedback rule about audit row wording. The memory note records that the cohort History tab shows
  per-object rows and that the History seed command runs once because entries are append-only.
- The QA reports for the audit specs list a mobile card finding that the What label and Target run
  together in a bold line (`2026-10-29_.../qa_report.md` l. 159), and a 768px When wrap (design spec
  `qa_report.md` B2, fixed in 4d7419c71). Adding a learner chip beside the object label touches both
  the card (`audit_log_card_targeted.html`) and the 1280px width limit
  (`playwright/test_audit_log_flow.py` l. 90: "The Target column ran past the card's edge"). Check
  both widths.

## Elsewhere (brief)

- Moodle's standard log has a related user (`relateduserid`) separate from the acting user and shows it
  as an "Affected user" column in the Logs report. Its docs: https://docs.moodle.org/405/en/Logs_report.
  Events with no related user show "-" (e.g. MDL-66447, https://tracker-old.moodle.org/browse/MDL-66447).
  The lesson is the one we are applying: name the affected person in a column of their own, derived
  from a field separate from the object. Moodle's third-party Extended log search adds an "Affected
  User" filter and complaints that it is slow on large sites
  (https://moodle.org/plugins/report_extendedlog). That is a sign the filter, not the column, is the
  costly part, and our spec covers only the column.
- I found no public Canvas or Open edX issue where an audit entry failed to name the affected user.
  I did not search them beyond the Moodle results above, so treat that as "not found", not "does not
  exist".

Sources:
- https://docs.moodle.org/405/en/Logs_report
- https://tracker-old.moodle.org/browse/MDL-66447
- https://moodle.org/plugins/report_extendedlog

status: ok
