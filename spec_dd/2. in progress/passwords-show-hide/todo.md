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
- [x] (user) Decide whether `ShowHidePasswordFormMixin.__init__` in `freedom_ls/accounts/forms.py` may keep `*args: Any, **kwargs: Any` (mypy rejected `object` there; the project rules say no `Any`), then retype it or leave it
- [x] (user) Decide whether the sign-in submit browser test is strong enough: it answers the login POST with a 204 instead of holding it (holding it hung the page), so it proves the input is masked after submit, not at the moment the request leaves; keep it or ask for a different check
- [x] (user) Decide whether a mouse click on the show/hide button should keep focus (and the caret) in the password input so typing continues, as the QA checklist expects, or move focus to the button as it does now; if keep, fix it test first (failing browser test, then the fix) — QA bug: clicking the button moves focus off the input
- [ ] (user) Decide whether reset-a-password needs /user-docs:document_flow (shares config/settings_base.py)
- [ ] (user) Decide whether open-a-course needs /user-docs:document_flow (shares config/settings_base.py)
- [ ] (user) Decide whether add-media-to-a-topic needs /user-docs:document_flow (shares config/settings_base.py)

## 4. Documentation and pull request

- [ ] (cmd) Run `/sdd:document` to run the project's documentation hooks
- [x] (cmd) Refresh the manual flow create-an-account (affected by freedom_ls/base/templates/account/signup.html)
- [ ] (cmd) Add a `showHidePassword` row (file `base`) to the component table in `claude_plugins/fls-dev/skills/alpine-js/SKILL.md`, from the spec's "Documentation and downstream" section
- [ ] (cmd) Run `/sdd:make_pr_quickly` to open the pull request

## 5. Cleanup

- [ ] (cmd) Run `/sdd:finish_worktree` to close out the worktree, land it on main and remove the worktree
