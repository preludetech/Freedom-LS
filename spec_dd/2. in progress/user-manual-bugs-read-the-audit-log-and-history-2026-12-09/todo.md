# SDD Todo

Checklist for taking this spec from idea to merged PR. Commands tick their own item; you tick
`(user)` items. See `commands/README.md` in this plugin.

## 1. Spec

- [x] (cmd) Run `/sdd:spec_from_idea` to research the idea and write the spec
- [ ] (user) Review the spec and edit where needed; after substantial hand edits, run `/sdd:spec_review`

## 2. Plan

- [x] (cmd) Run `/sdd:plan_from_spec` to generate the implementation plan and QA plan
- [ ] (user) Review both plans and edit where needed

## 3. Implementation and QA

- [x] (cmd) Run `/sdd:implement_plan` to execute the implementation plan
- [x] (cmd) Run `/sdd:do_qa` to execute the QA plan
- [ ] (cmd) Run `/sdd:qa_fix` to decide and fix what QA left open
- [ ] (user) Review the code and the QA report
- [ ] (user) Decide whether to hotfix the 4 tests that fail on main too, then run `/sdd:hotfix` on main: `freedom_ls/learner_interface/tests/views/test_course_listing.py::test_all_courses_query_count_holds_with_a_paused_course_among_several` (41 queries against a bound of 40 when run alone, cold caches) and the three `.claude/settings.json` allow-list tests in `tests/test_update_concrete_projects.py`
- [ ] (cmd) QA test 4.3/4.4 (Audit log viewer without `view_learner` reach sees an unlinked chip) could not be set up: no DemoDev role in `config/role_based_permissions/demodev.py` grants the Audit log at organisation level without `view_learner`; the case is covered only by the `audit_viewer_without_learner_reach` unit test

## 4. Documentation and pull request

- [ ] (cmd) Run `/sdd:document` to run the project's documentation hooks
- [ ] (cmd) Run `/sdd:document`: in `freedom_ls/audit_log/README.md`, add the Target rule (a non-person target names its person subjects, "for" then the person under their current name), the applicant `User` as a subject in the `application.*` rows, and the missing `conversation.viewed` row in the action table (spec, "Documentation and downstream")
- [ ] (cmd) Run `/sdd:document`: in `claude_plugins/fls-dev/skills/educator-interface/SKILL.md`, near lines 125 to 130, add one line stating the Target rule and that Target sorts on `target_label` only (spec, "Documentation and downstream")
- [ ] (cmd) Run `/sdd:document`: in the paired `django-panel-framework` worktree, describe the `DataTable.prepare_export_rows` hook in `docs/reference.md` ("Tables and filters") and in `claude_plugins/panel-framework/skills/tables-and-filters/SKILL.md`, before the package release (spec, "Documentation and downstream")
- [ ] (cmd) Run `/sdd:make_pr_quickly` to open the pull request

## 5. Cleanup

- [ ] (cmd) Run `/sdd:finish_worktree` to close out the worktree, land it on main and remove the worktree
