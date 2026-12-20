# Handoff: user-manual-bugs-render-2026-12-16

## review_pr

- **Files:** `freedom_ls/educator_interface/panels/audit_log/data_tables.py` (`_with_actor_sort_name`, `AuditLogEntryTable.filter_queryset`): Who sorts on the live name; `freedom_ls/qa_helpers/seeded_courses.py` (`_save_question_versions`, `organisations.add`); `qa_create_report_cohort.py` (`_emails_taken_in`); `qa_create_deadlines_seed.py` (`@transaction.atomic` command).
- **Decisions:** seeded courses add Your Brand and keep other organisations a seed gave them. The deadlines seed runs in one transaction. `ensure_your_brand_organisation` still calls `ensure_demo_organisations` (spec A7); only its docstring changed.
- **Declined:** deleting seed pages, questions and options a spec no longer lists (would delete learner answers); `.@domain` for names with no Latin letters (the name pool is all Latin).
- **Open findings:** none. Round 1 fix commit: c73a5125c. Round 2 found no new defects.
- **Tests:** tests: passed · summary: targeted: 3939 passed, 0 failed (RESULT PASS)
- **Next:** `/sdd:do_qa` re-check: sort History and Audit log on Who after renaming a user.
