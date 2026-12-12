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
- [x] (user) Review the code and the QA report
- [x] (user) Decide what to do about the inactivity warning breaking the desktop course layout: no trigger reproduced it (every attempt is in `spec_dd/2. in progress/user-manual-bugs-render-2026-12-09-manual-render-4-upstream/bug_2_reproduction.md`), so no fix was made and three passing guard tests stay in `test_presence_flow.py`. Close it as not reproducible, or name the exact steps or setup that showed it so a new failing test can be written

## 4. Documentation and pull request

- [x] (cmd) Run `/sdd:document` to run the project's documentation hooks
- [x] (cmd) Run `/sdd:make_pr_quickly` to open the pull request

## 5. Cleanup

- [ ] (cmd) Run `/sdd:finish_worktree` to close out the worktree, land it on main and remove the worktree
- [x] (cmd) Refresh the manual flow set-a-deadline-policy (affected by freedom_ls/deadlines/admin.py)
- [x] (cmd) Refresh the manual flow give-extra-attempts roles table, by text (affected by freedom_ls/educator_interface/panels/learner/extra_attempts_actions.py)
