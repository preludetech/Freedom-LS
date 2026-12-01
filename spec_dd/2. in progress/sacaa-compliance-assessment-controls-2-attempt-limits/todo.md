# SDD Todo

Checklist for taking this spec from idea to merged PR. Commands tick their own item; you tick
`(user)` items. See `claude_plugins/sdd/commands/README.md`.

## 1. Spec

- [x] (cmd) Run `/sdd:spec_from_idea` to research the idea and write the spec
- [ ] (user) Review the spec and edit where needed; after substantial hand edits, run `/sdd:spec_review`
- [ ] (user) Run `/sdd:roadmap` on main after this branch lands, to add `sacaa-compliance-assessment-controls-8-educator-attempt-status` (new idea, depends on this spec) to the roadmap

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
- [x] (cmd) Run `/sdd:document`: in `claude_plugins/fls-dev/skills/alpine-js/SKILL.md`, add an `attemptCountdown` row to the inventory table beside `examCountdown` (app `learner_interface`, template `learner_interface/partials/attempt_decision.html`; counts down the wait before the next sitting from `data-remaining-seconds`, enables the button named by `data-button-id` at zero and announces it once) (spec requirement 17)
- [x] (cmd) Run `/sdd:document`: in `spec_dd/1. next/sacaa-compliance-assessment-controls-5-test-disturbance/idea.md`, add that a disturbed sitting's `completed_time` must be the moment it was disturbed, not the moment cleanup ran, or the wait after a failed sitting starts late, and that the spec adds a `Form` migration after this one's (spec "Documentation and downstream")
- [x] (cmd) Run `/sdd:make_pr_quickly` to open the pull request

## 5. Cleanup

- [ ] (cmd) Run `/sdd:finish_worktree` to close out the worktree, land it on main and remove the worktree
