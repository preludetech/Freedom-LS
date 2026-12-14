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
- [x] (user) Add the `Phone audiences` key to FLS's user-docs config on `main`: the local user-docs plugin's `templates/config.md` now has it, so `tests/test_user_docs_fls_wiring.py::test_config_holds_every_template_key` and `::test_init_command_names_every_template_key` fail locally on every branch (CI passes). Once it's added, those two tests pass locally again

## 4. Documentation and pull request

- [x] (cmd) Run `/sdd:document` to run the project's documentation hooks
- [x] (cmd) In `claude_plugins/fls-dev/skills/icon-usage/resources/configuring-icons.md` add sections for `SEMANTIC_ICONS_NAMES`, `SEMANTIC_ICONS_SVG` (the `currentColor` rule and the sanitising limits), `SEMANTIC_ICONS_SETS` (flat JSON, no aliases or transforms, hold only mapped glyphs), `register_names` in `ready()` with the app-label prefix convention, the precedence order and every check ID; make "Adding a new semantic name" lead with the host route, keeping the edit-the-app recipe for built-ins only; then extend `tests/test_semantic_icon_names_guard.py` (or `freedom_ls/icons/tests/test_checks.py`) to assert every ID from `icons.E009` to `icons.E017` appears in that file (spec "Documentation and downstream" and "Testing: Static guards")
- [x] (cmd) Re-read `claude_plugins/fls-dev/skills/icon-usage/resources/custom-icon-backend.md` for reads of `ICON_SETS` and point them at `registry.icon_sets()` (spec "Documentation and downstream")
- [x] (cmd) In `claude_plugins/fls-dev/skills/icon-usage/SKILL.md` say semantic names come from the registry (built-in names plus host and app registrations), not only `SEMANTIC_ICON_NAMES` (spec "Documentation and downstream")
- [x] (cmd) Run `/sdd:make_pr_quickly` to open the pull request
- [x] (user) Decide whether quiz-declaration needs /user-docs:document_flow (shares claude_plugins/fls-content/validate/schema.py)
- [x] (user) Decide whether quiz-time-limit needs /user-docs:document_flow (shares claude_plugins/fls-content/validate/schema.py)
- [x] (user) Decide whether draw-quiz-questions needs /user-docs:document_flow (shares claude_plugins/fls-content/validate/schema.py)
- [x] (user) Decide whether minimum-learning-time needs /user-docs:document_flow (shares freedom_ls/content_engine/schema.py)
- [x] (user) Decide whether inactivity-auto-exit needs /user-docs:document_flow (shares claude_plugins/fls-content/validate/schema.py)
- [x] (user) Decide whether shuffle-a-quiz needs /user-docs:document_flow (shares claude_plugins/fls-content/validate/schema.py)
- [x] (user) Decide whether quiz-pass-mark needs /user-docs:document_flow (shares claude_plugins/fls-content/validate/schema.py)
- [x] (user) Decide whether quiz-attempt-limits needs /user-docs:document_flow (shares claude_plugins/fls-content/validate/schema.py)

## 5. Review

- [x] (cmd) Run `/sdd:review_pr` to review the pull request with `/review`, fix the findings and review again
- [x] (user) Review the code
- [x] (cmd) Run `/sdd:do_qa` again, to re-check after the review fixes

## 6. Cleanup

- [x] (user) Approve finishing the worktree
- [x] (cmd) Run `/sdd:finish_worktree` to close out the worktree, land it on main and remove the worktree
