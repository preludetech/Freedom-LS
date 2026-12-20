# Handoff: user-manual-bugs-render-2026-12-16

## review_pr

- **Files:** `freedom_ls/educator_interface/panels/audit_log/data_tables.py` (`_with_actor_sort_name`, `AuditLogEntryTable.filter_queryset`): Who sorts on the live name; `freedom_ls/qa_helpers/seeded_courses.py` (`_save_question_versions`, `organisations.add`); `qa_create_report_cohort.py` (`_emails_taken_in`); `qa_create_deadlines_seed.py` (`@transaction.atomic` command).
- **Decisions:** seeded courses add Your Brand and keep other organisations a seed gave them. The deadlines seed runs in one transaction. `ensure_your_brand_organisation` still calls `ensure_demo_organisations` (spec A7); only its docstring changed.
- **Declined:** deleting seed pages, questions and options a spec no longer lists (would delete learner answers); `.@domain` for names with no Latin letters (the name pool is all Latin).
- **Open findings:** none. Round 1 fix commit: c73a5125c. Round 2 found no new defects.
- **Tests:** tests: passed · summary: targeted: 3939 passed, 0 failed (RESULT PASS)
- **Next:** `/sdd:do_qa` re-check: sort History and Audit log on Who after renaming a user.

## do_qa

- **Files:** `qa_report.md` (second run, all 10 tests pass); `freedom_ls/qa_helpers/management/commands/qa_create_attempt_review_scenario.py` (`_build_forms_before_the_sittings`: forms built with the clock 40 days back so versions predate attempts, commit a04fc51a3).
- **Decisions:** the plan's test 7 "entirely numeric" wording is a plan slip (base validators have no NumericPasswordValidator; the password is refused as "too common"). `.claude/user-docs/flows.md` `take-a-quiz` (new from main) now starts on `stock-counting`.
- **Gotchas:** test 10's DB drop/create/migrate leaves no DemoDev site; every seed fails until the site, demodev superuser and the four organisations exist (made through sdd:qa-data-helper without create_demo_data). Re-running seeds logs the admin browser session out. The reset page's last submit button is the stage's Cancel. A database seeded before a04fc51a3 keeps its old version dates.
- **Open bugs:** none.
- **Test data:** dev DB is the test 10 database: DemoDev site only, seeded courses, test 10 seeds run twice, plus qa_create_attempt_review_scenario. Not loaded: demo_content and the tests 1–9 seeds.
- **Tests:** tests: passed · summary: targeted: 1062 passed, 0 failed (RESULT PASS)
- **Next:** finish the worktree.
- qa-base: 3e874c65513de8e9b8f3184f995ed6a8c6d04cd5
