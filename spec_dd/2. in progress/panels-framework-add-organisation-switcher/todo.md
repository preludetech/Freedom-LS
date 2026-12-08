# SDD Todo

Checklist for taking this spec from idea to merged PR. Commands tick their own item; you tick
`(user)` items. See `claude_plugins/sdd/commands/README.md`.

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
- [x] (cmd) Code review: trim organisation slugs to the slug field's max_length in `get_unique_slug`, from `OrganisationCreateForm` and `OrganisationAdmin`
- [x] (cmd) Code review: decorate `scope_create` with `login_required_htmx_to` so an expired session does not swap the login page into the dialog
- [x] (cmd) Code review: in the paired package worktree, turn an `IntegrityError` on scope create into a 422 form error, then `/xpkg:sync_pin`
- [x] (cmd) Code review: set the upgrade notes' `django-panel-framework` pin to the `pyproject.toml` pin
- [x] (cmd) Code review: add the missing type hints to the new qa_helpers and organisation switcher Playwright tests
- [x] (cmd) Code review: fold `_ensure_superuser` into `_ensure_user`
- [x] (cmd) Code review: in the paired package worktree, make `resolve_scope` authorise with one query and load `panel_accessible_scopes` only when read, then `/xpkg:sync_pin`
- [x] (user) Decide where focus goes when the create dialog opened from the switcher closes below 1024px: it now lands on the "Open navigation panel" button, because the navigation sheet has already closed and hidden the switcher, while the spec says it returns to the switcher trigger. Accept it (and update the spec), or ask for the sheet to reopen on close so focus can reach the trigger

## 4. Documentation and pull request

- [x] (cmd) Run `/sdd:document` to run the project's documentation hooks
- [x] (cmd) Refresh the manual flow quiz-attempt-limits (affected by freedom_ls/educator_interface/panels/learner/quiz_attempt.py)
- [x] (cmd) Refresh the manual flow quiz-time-limit (affected by freedom_ls/educator_interface/panels/learner/quiz_attempt.py)
- [x] (cmd) Refresh the manual flow review-a-quiz-attempt (affected by freedom_ls/educator_interface/panels/learner/quiz_attempt.py)
- [ ] (cmd) Document create-an-organisation (the superuser's Create organisation dialog from the switcher, and the empty-site landing) with /user-docs:document_flow
- [x] (cmd) In the paired package worktree, document scoping in `README.md`, `panel_framework/CUSTOMISING.md`, `CHANGELOG.md` and `docs/reference.md`, saying "scope" throughout and naming the switch header `X-Scope-Switch` without the old name; then run `/xpkg:sync_pin` (spec: Documentation and downstream, first bullet)
- [x] (cmd) In the paired package worktree, update the `panel-framework` plugin skills for `ScopeConfig`, the scope switcher and the create dialog, and add `#scope-switcher` to the reserved ids in `claude_plugins/panel-framework/skills/host-contract/SKILL.md`; check `grep -rni "organisation\|educator\|cohort\|learner" README.md CUSTOMISING.md docs/reference.md claude_plugins/panel-framework` prints nothing; then run `/xpkg:sync_pin` (spec: Documentation and downstream, first bullet; Success criteria, first bullet)
- [x] (cmd) Record `EDUCATOR_SCOPE` in `claude_plugins/fls-dev/skills/panel-framework/SKILL.md` (spec: Documentation and downstream, FLS bullet)
- [x] (cmd) Update `claude_plugins/fls-dev/skills/testing/SKILL.md` where it names `scope_request` or the switcher (spec: Documentation and downstream, FLS bullet)
- [x] (cmd) Run `/sdd:make_pr_quickly` to open the pull request

## 5. Cleanup

- [ ] (cmd) Run `/sdd:finish_worktree` to close out the worktree, land it on main and remove the worktree
