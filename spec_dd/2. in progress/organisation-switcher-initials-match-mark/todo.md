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
- [x] (cmd) Run `/sdd:document`: in `claude_plugins/fls-dev/resources/mockup_shells.md`, educator shell sidebar item 1, say the tile falls back to `Organisation.initials`, then the `unknown` icon, as `<c-organisation-mark>` does, and remove the sentence about the two differing and the "draw the switcher's own" instruction (spec, "Documentation and downstream")
- [x] (cmd) Run `/sdd:document`: in `claude_plugins/fls-dev/skills/panel-framework/SKILL.md`, where it describes `EDUCATOR_SCOPE`, name `initials_of` (`organisation_initials`) beside `image_url_of` (spec, "Documentation and downstream")
- [x] (cmd) Run `/sdd:document`: in the paired django-panel-framework worktree (`/home/sheena/workspace/software_factory/django-panel-framework.git/organisation-switcher-initials-match-mark`), document `initials_of` wherever `image_url_of` is documented (`panel_framework/CUSTOMISING.md`, `docs/reference.md`, `claude_plugins/panel-framework/skills/components-and-templates/SKILL.md`, including `ScopeSwitcher.initials` and the image, initials, `unknown` icon order), and say in `claude_plugins/panel-framework/skills/host-contract/SKILL.md` that a host overriding `c-panel-icon` must draw `unknown`; run the package's `uv run pytest`, commit there, then `/xpkg:sync_pin` (spec, "Documentation and downstream"; the `## Icons` block is already done by the plan)
- [x] (cmd) Run `/sdd:make_pr_quickly` to open the pull request

## 5. Review

- [x] (cmd) Run `/sdd:review_pr` to review the pull request with `/review`, fix the findings and review again
- [ ] (user) Review the code
- [ ] (cmd) Run `/sdd:do_qa` again, to re-check after the review fixes

## 6. Cleanup

- [ ] (user) Approve finishing the worktree
- [ ] (cmd) Run `/sdd:finish_worktree` to close out the worktree, land it on main and remove the worktree
