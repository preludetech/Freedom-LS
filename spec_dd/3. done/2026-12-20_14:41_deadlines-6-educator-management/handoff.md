# Handoff: deadlines-6-educator-management

## do_qa

- **Files:** `freedom_ls/educator_interface/panels/cohort/deadline_actions.py` (`current_learners_through`, now requires cohort membership, commit 8faaed646); `freedom_ls/qa_helpers/management/commands/qa_create_retired_course_deadlines_scenario.py` (new seed: retired course "Loading Bay Safety", lerato.mabena with an extension, musa.khoza paused before retirement).
- **Bugs left open:** none. B1 (cohort dialogs counted a learner who had left the cohort) is fixed and re-checked.
- **Test data:** `qa_create_educator_deadlines_scenario` re-seeded at the start. Through the UI: hugo.lambert and zodwa.mthembu added to Night Shift Induction Cohort, thabo.nkosi's course restarted and his new individual registration deactivated, many extensions and pauses on L1 to L3. Re-running `qa_create_retired_course_deadlines_scenario` resets demodev's password, which ends any open admin session.
- **Gotchas:** the selection bar hides search and paging, and selection resets on search, so a bulk mix across list pages needs a search that shows them together (`learners-q=k` shows L2 and L7). Fresh browser contexts open the debug toolbar over the page; click `#djHideToolBarButton`. Removing a cohort_admin's only role gives a 404, not the 403 dialog; swap to cohort_viewer to reach the 403.
- **Tests:** `tests: passed · targeted d085b24ed..HEAD: 3051 passed, 0 failed`
- **Next:** finish the worktree. Out of scope and noted in qa_report.md: History WHEN and cohort REGISTERED times render in UTC with no zone.
- qa-base: 3e874c65513de8e9b8f3184f995ed6a8c6d04cd5 <!-- pragma: allowlist secret -->
