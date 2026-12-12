# SDD Todo

Checklist for taking this spec from idea to merged PR. Commands tick their own item; you tick
`(user)` items. See `commands/README.md` in this plugin.

## 1. Spec

- [x] (cmd) Run `/sdd:spec_from_idea` to research the idea and write the spec
- [x] (user) Review the spec and edit where needed; after substantial hand edits, run `/sdd:spec_review`

## 2. Plan

- [x] (cmd) Run `/sdd:plan_from_spec` to generate the implementation plan and QA plan
- [ ] (user) Review both plans and edit where needed

## 3. Implementation and QA

- [ ] (cmd) Run `/sdd:implement_plan` to execute the implementation plan
- [ ] (cmd) Run `/sdd:do_qa` to execute the QA plan
- [ ] (cmd) Run `/sdd:qa_fix` to decide and fix what QA left open
- [ ] (user) Review the QA report and ask for any further fixes

## 4. Documentation and pull request

- [ ] (cmd) Run `/sdd:document` to run the project's documentation hooks
- [ ] (cmd) In `claude_plugins/fls-dev/skills/icon-usage/resources/configuring-icons.md` add sections for `SEMANTIC_ICONS_NAMES`, `SEMANTIC_ICONS_SVG` (the `currentColor` rule and the sanitising limits), `SEMANTIC_ICONS_SETS` (flat JSON, no aliases or transforms, hold only mapped glyphs), `register_names` in `ready()` with the app-label prefix convention, the precedence order and every check ID; make "Adding a new semantic name" lead with the host route, keeping the edit-the-app recipe for built-ins only; then extend `tests/test_semantic_icon_names_guard.py` (or `freedom_ls/icons/tests/test_checks.py`) to assert every ID from `icons.E009` to `icons.E017` appears in that file (spec "Documentation and downstream" and "Testing: Static guards")
- [ ] (cmd) Re-read `claude_plugins/fls-dev/skills/icon-usage/resources/custom-icon-backend.md` for reads of `ICON_SETS` and point them at `registry.icon_sets()` (spec "Documentation and downstream")
- [ ] (cmd) In `claude_plugins/fls-dev/skills/icon-usage/SKILL.md` say semantic names come from the registry (built-in names plus host and app registrations), not only `SEMANTIC_ICON_NAMES` (spec "Documentation and downstream")
- [ ] (cmd) Run `/sdd:make_pr_quickly` to open the pull request

## 5. Review

- [ ] (cmd) Run `/sdd:review_pr` to review the pull request with `/review`, fix the findings and review again
- [ ] (user) Review the code
- [ ] (cmd) Run `/sdd:do_qa` again, to re-check after the review fixes

## 6. Cleanup

- [ ] (user) Approve finishing the worktree
- [ ] (cmd) Run `/sdd:finish_worktree` to close out the worktree, land it on main and remove the worktree
