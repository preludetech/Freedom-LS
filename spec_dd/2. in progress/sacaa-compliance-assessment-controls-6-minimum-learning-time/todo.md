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
- [x] (cmd) Run `/sdd:qa_fix` to decide and fix what QA left open
- [ ] (user) Review the code and the QA report
- [x] (user) Review the create-cohort footer test change in commit 50f218610: it now measures at 320px after the sheet settles, because at 375px the settled footer fits on one row and the old pass was a mid-slide accident; keep it, or change the dialog so the footer wraps at 375px
- [x] (user) Decide whether learner durations of a minute or more should also show seconds (an 88 s minimum reads 'You have 1 minute of 1 minute' while 13 s are still left), then change learning_duration_text and its presenceClock mirror to match
- [x] (user) Decide how to rebase onto main: main's 4b7012ebe moved the per-course sections (completed items, quiz results) out of the Learner Courses tab onto a new learner course page, and batch 8 (03275c410) adds the per-topic "Learning time" list to that section. Choose where the list goes (the learner course page is the likely place) and whether recorded learning time alone makes the course name a link (main's `has_reportable_activity`); then re-run `/sdd:document`

## 4. Documentation and pull request

- [ ] (cmd) Run `/sdd:document` to run the project's documentation hooks
- [ ] (cmd) In `claude_plugins/fls-dev/skills/domain-glossary/SKILL.md`, add rows for learning time, minimum learning time, learning-time estimate and recording course (spec section "Documentation and downstream")
- [ ] (cmd) In `claude_plugins/fls-dev/skills/alpine-js/SKILL.md`, describe the `presenceClock` no-timeout mode and learning-time display (spec section "Documentation and downstream")
- [ ] (cmd) In `claude_plugins/fls-dev/skills/educator-interface/SKILL.md`, describe the Learner Courses tab's Learning time column and that recorded learning time alone links a course, and the learner course page's Learning time tile, quick-view row and panel, with its visual checklist (spec section "Documentation and downstream")
- [ ] (cmd) In `spec_dd/1. next/learner-interface-features-2-test-out/idea.md`, add that a tested-out section waives its topic and part minimums, and that the quiz minimum still counts only learning time actually recorded (spec section "Documentation and downstream")
- [ ] (cmd) Run `/sdd:make_pr_quickly` to open the pull request

## 5. Cleanup

- [ ] (cmd) Run `/sdd:finish_worktree` to close out the worktree, land it on main and remove the worktree
