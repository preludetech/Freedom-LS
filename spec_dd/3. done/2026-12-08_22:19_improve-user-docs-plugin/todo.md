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
- [ ] (user) Review the code and the QA report
- [x] (user) Check the role claims a run took from code without trying them in the browser: the two Organisation staff viewer rows on `docs/user_manual/educator/navigate-to-the-educator-interface.md` ("Yes, and only the **Staff** page has anything to show", from the `organisations_accessible_to` docstring) and the Site admin and Organisation admin `No` rows on `educator/view-quiz-questions.md`; correct the guide and pages if one is wrong
- [x] (user) Decide whether to file an idea for `qa_create_quiz_declaration_scenario`, which printed a `LearnerCourseRegistration.DoesNotExist` traceback on its first run and completed on a second; then file it under `spec_dd/1. next/` or drop this item
- [x] (user) Decide whether manual screenshots may show the debug toolbar's collapsed DjDT tab (92 images this branch retook show it, because `Screenshot prep` in `.claude/user-docs/config.md` collapses the toolbar to its tab, while the QA plan says no debug toolbar); if not, change that value to hide the toolbar entirely and re-run `/user-docs:render_manual` for the affected flows (QA bug B1 in qa_report.md)

## 4. Documentation and pull request

- [x] (cmd) Run `/sdd:document` to run the project's documentation hooks
- [x] (cmd) Update `claude_plugins/user-docs/README.md` so its resource and script descriptions cover shared pages, linked steps, roles tables, the `--role-table-audience` flag and the two new config keys `Role table audiences` and `Permission sources guide` (spec section "Documentation and downstream")
- [x] (cmd) Add `user_manual_permission_sources` to the resources list in `claude_plugins/fls-dev/README.md`, beside `user_manual_page_sources` (spec requirement 25)
- [x] (cmd) Run `/sdd:make_pr_quickly` to open the pull request
- [x] (review) check_manual.py reports "has no ends_on" only for bare linked steps to task pages
- [x] (review) page_standard "Who this is for" keeps a requirement sentence on pages with no roles table
- [x] (review) The permission guide gives roles that can't do the task a `No` row
- [x] (review) flows.md give-a-staff-role gets a Uses line
- [x] (review) Linked steps in review-a-disturbed-quiz-attempt and review-a-quiz-attempt become bare linked steps, and the checker flags a shared-page link that isn't one
- [x] (review) Roles-table cells use the four allowed forms
- [x] (review) The ends_on match strips quotes and compares casefolded whole words
- [x] (review) check_manual.sh rejects a flag as the first argument
- [x] (review) Test helpers stop repeating the flow-section and index-append loops

## 5. Cleanup

- [x] (cmd) Run `/sdd:finish_worktree` to close out the worktree, land it on main and remove the worktree
