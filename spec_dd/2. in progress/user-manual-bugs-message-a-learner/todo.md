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

## 4. Documentation and pull request

- [x] (cmd) Run `/sdd:document` to run the project's documentation hooks
- [ ] (user) Decide whether message-a-learner needs /user-docs:document_flow (shares freedom_ls/base/templates/partials/header_bar.html)
- [ ] (user) Decide whether configure-messaging needs /user-docs:document_flow (shares freedom_ls/comms/templates/comms/partials/messages_button.html)
- [ ] (user) Decide whether read-a-learners-conversations needs /user-docs:document_flow (shares freedom_ls/base/templates/partials/header_bar_user_menu.html)
- [ ] (user) Decide whether open-the-admin-panel needs /user-docs:document_flow (shares freedom_ls/base/templates/partials/header_bar_user_menu.html)
- [ ] (user) Decide whether force-delete-a-user needs /user-docs:document_flow (shares freedom_ls/base/templates/partials/header_bar_user_menu.html)
- [ ] (user) Decide whether inactivity-auto-exit needs /user-docs:document_flow (shares freedom_ls/base/templates/partials/header_bar_user_menu.html)
- [ ] (user) Decide whether navigate-to-educator-interface needs /user-docs:document_flow (shares freedom_ls/base/templates/partials/header_bar_user_menu.html)
- [ ] (user) Decide whether quiz-disturbance needs /user-docs:document_flow (shares freedom_ls/base/templates/partials/header_bar_user_menu.html)
- [x] (cmd) In `claude_plugins/fls-dev/skills/alpine-js/SKILL.md`, update the `dropdownMenu`, `notificationBell` and `messagesPanel` rows, and add one line saying header menus live in the top layer as `popover="manual"` driven by Alpine `open` (spec: Documentation and downstream)
- [ ] (cmd) Run `/sdd:make_pr_quickly` to open the pull request

## 5. Cleanup

- [ ] (cmd) Run `/sdd:finish_worktree` to close out the worktree, land it on main and remove the worktree
