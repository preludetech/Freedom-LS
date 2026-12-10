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
- [x] (user) Decide where to fix the 3 failing tests in `tests/test_user_docs_fls_wiring.py` (they fail on `main` too): the user-docs plugin in control_plane_plugins has template keys "Document pages command" and "Example organisation" that `.claude/user-docs/config.md` lacks. Either fill them in FLS's config with `/sdd:hotfix` on `main`, or drop them from the plugin on control_plane_plugins `main`; then the full suite runs green on this branch
- [x] (user) Decide what to do about QA bug: changelist cells split mid-word below lg now that unfold 0.112 renders tables instead of cards (B1 in `qa_report.md`). Choose: let wide changelists scroll sideways (scope or drop the `overflow-wrap: anywhere` rule on `#result_list td/th` in `site_aware_models/css/admin.css`), rebuild cards in FLS CSS, or keep the current wrapping (TDD: failing test first, then fix)
- [ ] (user) Decide what to do about QA bug: the admin sidebar cuts off four long model names ('Cohort/Learner course registration deadline/messaging configs') with no way to read the last word (B3 in `qa_report.md`). It is unfold's own sidebar styling; choose: let the labels wrap, add a title tooltip, or keep it (TDD: failing test first, then fix)

## 4. Documentation and pull request

- [x] (cmd) Run `/sdd:document` to run the project's documentation hooks
- [ ] (user) Decide whether force-delete-a-user needs /user-docs:document_flow (shares freedom_ls/accounts/admin.py)
- [ ] (user) Decide whether set-a-deadline-policy needs /user-docs:document_flow (shares freedom_ls/deadlines/admin.py)
- [ ] (user) Decide whether inactivity-auto-exit needs /user-docs:document_flow (shares freedom_ls/learner_progress/admin.py)
- [x] (cmd) Run `/sdd:make_pr_quickly` to open the pull request
- [x] (cmd) Code review 323: guard `test_qa_create_admin_render_seed.py` with `app_not_installed` so collection survives without `freedom_ls.api`
- [x] (cmd) Code review 323: `UserAdmin.lookup_allowed` refuses password lookups
- [x] (cmd) Code review 323: `UserAdmin.add_view` wrapped in `sensitive_post_parameters`

## 5. Cleanup

- [x] (cmd) Run `/sdd:finish_worktree` to close out the worktree, land it on main and remove the worktree
