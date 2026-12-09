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
- [x] (user) Run Tests 8.1 and 8.2 of 3. frontend_qa.md (full two-flow /user-docs:render_manual renders with all project-data keys blank, then all set), skipped in the QA run at your choice; record the results in qa_report.md, or drop them

## 4. Documentation and pull request

- [x] (cmd) Run `/sdd:document` to run the project's documentation hooks
- [x] (cmd) Run `/sdd:make_pr_quickly` to open the pull request
- [x] (cmd) PR 318 review: question access seed deactivates the personas' StaffMember rows in other organisations
- [x] (cmd) PR 318 review: seeds no longer use the fixed demodev organisation slug, and the scan catches them
- [ ] (cmd) PR 318 review: audit log and profile picture seeds look up --organisation-slug on the default seed site only
- [ ] (cmd) PR 318 review: force-delete seed reports the organisation /educator/ opens on
- [ ] (cmd) PR 318 review: persona map and Personas parse rules drop a trailing comment

## 5. Cleanup

- [ ] (cmd) Run `/sdd:finish_worktree` to close out the worktree, land it on main and remove the worktree
