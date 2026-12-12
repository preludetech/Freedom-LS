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
- [x] (user) Decide whether the organisation settings browser tab title should stop repeating the organisation name (it reads 'Northside — Northside — DemoDev'), then fix it where the page title is built, in the panel framework if that is where it comes from
- [x] (cmd) Organisation settings feedback: split organisation settings into Profile and Settings tabs (plan slice 10)
- [x] (cmd) Organisation settings feedback: logos change and remove through dialogs, with in-context previews and short help text (plan slice 11)
- [x] (cmd) Organisation settings feedback: messaging rows as Default line and Current setting select, on every level (plan slice 12)
- [x] (cmd) Organisation settings feedback: the organisation chooses the educator roles learners can message (plan slice 13)
- [x] (cmd) Organisation settings feedback: screenshots of the fixed pages in screenshots/feedback

## 4. Documentation and pull request

- [ ] (cmd) Run `/sdd:document` to run the project's documentation hooks
- [ ] (cmd) Run `/sdd:document`: update the Placement table in `claude_plugins/fls-dev/skills/educator-interface/SKILL.md`: an Organisation settings page (Profile tab: Logos with Change and Remove, About; Settings tab: Messaging settings with the educator roles row), a Messaging settings panel on the cohort and learner Settings tabs, and a Messaging settings row action on the cohort Courses panel and the learner Courses tab (spec "Documentation and downstream")
- [ ] (cmd) Run `/sdd:document`: update `claude_plugins/fls-dev/skills/admin-interface/SKILL.md` and its `resources/admin_interface.md` so the admin no longer edits organisation logos, bio or below-Site messaging settings (spec "Documentation and downstream")
- [ ] (cmd) Run `/sdd:document`: add "organisation settings", "inherited value", "messaging settings" and `change_organisation_settings` to `claude_plugins/fls-dev/skills/domain-glossary/SKILL.md`, from the spec's Terminology table (spec "Documentation and downstream")
- [ ] (cmd) Run `/sdd:document`: add `fileDropZone` to the existing-components inventory (and leave out `inheritableSetting`, which was removed) in `claude_plugins/fls-dev/skills/alpine-js/SKILL.md`, with the templates that use them (spec "Documentation and downstream", the fls-dev skills)
- [ ] (cmd) Run `/sdd:make_pr_quickly` to open the pull request

## 5. Cleanup

- [ ] (cmd) Run `/sdd:finish_worktree` to close out the worktree, land it on main and remove the worktree
