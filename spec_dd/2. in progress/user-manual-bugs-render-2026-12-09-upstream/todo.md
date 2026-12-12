# SDD Todo

Checklist for taking this spec from idea to merged PR. Commands tick their own item; you tick
`(user)` items. See `commands/README.md` in this plugin.

## 1. Spec

- [x] (cmd) Run `/sdd:spec_from_idea` to research the idea and write the spec
- [x] (user) Review the spec and edit where needed; after substantial hand edits, run `/sdd:spec_review`

## 2. Plan

- [x] (cmd) Run `/sdd:plan_from_spec` to generate the implementation plan and QA plan
- [x] (user) Review both plans and edit where needed

## 3. Implementation and QA

- [x] (cmd) Run `/sdd:implement_plan` to execute the implementation plan
- [x] (cmd) Run `/sdd:do_qa` to execute the QA plan
- [x] (cmd) Run `/sdd:qa_fix` to decide and fix what QA left open
- [x] (user) Review the QA report and ask for any further fixes
- [x] (user) Decide what to do about QA bug: Staff member names and emails are cut off at 1280x800 (TDD: failing test first, then fix)
- [x] (user) Decide which Staff table column gives up width at 1280px so short staff names and emails show in full: narrow Roles so long role names truncate, stack the role-action buttons, or accept cut names at 1280 and relax the spec's success criterion; then /sdd:qa_fix makes the fix and seeds realistic names in test_staff_table_layout.py
- [x] (user) Decide whether give-a-staff-role needs /user-docs:document_flow (shares freedom_ls/educator_interface/templates/educator_interface/data-table-cells/staff_roles.html)
- [x] (user) Decide whether give-access-to-quiz-questions needs /user-docs:document_flow (shares freedom_ls/educator_interface/templates/educator_interface/data-table-cells/staff_roles.html)

## 4. Documentation and pull request

- [x] (cmd) Run `/sdd:document` to run the project's documentation hooks
- [x] (cmd) Run `/sdd:make_pr_quickly` to open the pull request

## 5. Review

- [x] (cmd) Run `/sdd:review_pr` to review the pull request with `/review`, fix the findings and review again
- [x] (user) Decide what to do about review finding: "+N more" is cut off when the two named cohorts are long (freedom_ls/educator_interface/templates/educator_interface/data-table-cells/staff_roles.html)
- [x] (user) Review the code
- [x] (cmd) Run `/sdd:do_qa` again, to re-check after the review fixes
- [ ] (cmd) Run `/sdd:qa_fix` to decide and fix what QA left open
- [ ] (user) Decide whether the Staff table's person link keeps its max-w-56 cap, which cuts the admin's own email to 'demodev@email.c…' at 1280 and 1920: widen or drop the cap in staff_member.html (TDD: failing test first, then fix), or accept the cut and take the admin's row out of 3. frontend_qa.md Test 1's 'shows in full' check

## 6. Cleanup

- [ ] (user) Approve finishing the worktree
- [ ] (cmd) Run `/sdd:finish_worktree` to close out the worktree, land it on main and remove the worktree
