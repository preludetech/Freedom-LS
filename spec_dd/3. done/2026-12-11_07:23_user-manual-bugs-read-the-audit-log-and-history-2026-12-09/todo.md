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
- [x] (cmd) Run `/sdd:qa_fix` to decide and fix what QA left open
- [ ] (user) Decide whether to fix `claude_plugins/extracted-packages/scripts/start_package_worktree.sh`, whose `uv pip install --no-deps -e` has no `--python`, so it links the package into whatever `VIRTUAL_ENV` names (here main's `.venv`) instead of this worktree's `.venv`
- [ ] (user) Review the code and the QA report
- [x] (cmd) QA test 4.3/4.4 (Audit log viewer without `view_learner` reach sees an unlinked chip) could not be set up: no DemoDev role in `config/role_based_permissions/demodev.py` grants the Audit log at organisation level without `view_learner`; the case is covered only by the `audit_viewer_without_learner_reach` unit test
- [x] (user) Decide what to do about QA bug: short learner name truncates beside '+1 more' in the Audit log Target cell at 1280px and 375px (widen Target, narrow What, or accept it) (TDD: failing test first, then fix)
- [x] (user) Decide what to do about QA bug: avatar initials show '&' for a name starting with '<' (pre-existing, in django-panel-framework's initials filter; fix in the paired package worktree) (TDD: failing test first, then fix)
- [x] (cmd) Code review of PR 321: a person subject key whose pk does not parse (e.g. `learner:None`) no longer 500s the Audit log, History tab and CSV export; it reads as a deleted person
- [x] (cmd) Fix the code-review nits on PR 321: export site_id instead of a lazy Site load, correct the auditor seed comment, type hints on the new tests

## 4. Documentation and pull request

- [x] (cmd) Run `/sdd:document` to run the project's documentation hooks
- [x] (cmd) Run `/sdd:document`: in `freedom_ls/audit_log/README.md`, add the Target rule (a non-person target names its person subjects, "for" then the person under their current name), the applicant `User` as a subject in the `application.*` rows, and the missing `conversation.viewed` row in the action table (spec, "Documentation and downstream")
- [x] (cmd) Run `/sdd:document`: in `claude_plugins/fls-dev/skills/educator-interface/SKILL.md`, near lines 125 to 130, add one line stating the Target rule and that Target sorts on `target_label` only (spec, "Documentation and downstream")
- [x] (cmd) Run `/sdd:document`: in the paired `django-panel-framework` worktree, describe the `DataTable.prepare_export_rows` hook in `docs/reference.md` ("Tables and filters") and in `claude_plugins/panel-framework/skills/tables-and-filters/SKILL.md`, before the package release (spec, "Documentation and downstream")
- [x] (cmd) Run `/sdd:make_pr_quickly` to open the pull request
- [x] (cmd) Refresh the manual flow read-the-audit-log-and-history (affected by freedom_ls/educator_interface/templates/educator_interface/data-table-cells/audit_target.html)
- [ ] (user) Decide whether give-extra-attempts needs /user-docs:document_flow (shares freedom_ls/audit_log/models.py)
- [ ] (user) Decide whether moderate-a-quiz-mark needs /user-docs:document_flow (shares freedom_ls/audit_log/models.py)
- [ ] (user) Decide whether question-bank-access needs /user-docs:document_flow (shares freedom_ls/educator_interface/panels/audit_log/data_tables.py)
- [ ] (user) Decide whether force-delete-a-user needs /user-docs:document_flow (shares freedom_ls/educator_interface/panels/audit_log/data_tables.py)
- [ ] (user) Decide whether retire-content needs /user-docs:document_flow (shares freedom_ls/educator_interface/templatetags/educator_tags.py)

## 5. Cleanup

- [x] (cmd) Run `/sdd:finish_worktree` to close out the worktree, land it on main and remove the worktree
