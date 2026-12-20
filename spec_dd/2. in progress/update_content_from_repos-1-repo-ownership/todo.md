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

## 4. Documentation and pull request

- [x] (cmd) Run `/sdd:document` to run the project's documentation hooks
- [ ] (user) Document add-a-content-repo (the admin's Content repos add, change and delete pages, /admin/freedom_ls_content_engine/contentrepo/) with /user-docs:document_flow
- [x] (cmd) Add **content repo**, **owner** and **repo-scoped save** to `claude_plugins/fls-dev/skills/domain-glossary/SKILL.md`, from the spec's Terminology and "Documentation and downstream" sections
- [ ] (cmd) Run `/sdd:make_pr_quickly` to open the pull request

## 5. Review

- [ ] (cmd) Run `/sdd:review_pr` to review the pull request with `/review`, fix the findings and review again
- [ ] (user) Review the code
- [ ] (cmd) Run `/sdd:do_qa` to re-check after the review fixes

## 6. Cleanup

- [ ] (user) Approve finishing the worktree
- [ ] (cmd) Run `/sdd:finish_worktree` to close out the worktree, land it on main and remove the worktree
