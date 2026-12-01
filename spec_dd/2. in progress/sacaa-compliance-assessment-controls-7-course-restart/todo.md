# SDD Todo

Checklist for taking this spec from idea to merged PR. Commands tick their own item; you tick
`(user)` items. See `claude_plugins/sdd/commands/README.md`.

## 1. Spec

- [x] (cmd) Run `/sdd:spec_from_idea` to research the idea and write the spec
- [x] (user) Decide what to change after reading upstream_change_review.md, then edit the idea, spec or plan it names
- [ ] (user) Review the spec and edit where needed; after substantial hand edits, run `/sdd:spec_review`

## 2. Plan

- [x] (cmd) Run `/sdd:plan_from_spec` to generate the implementation plan and QA plan
- [ ] (user) Review both plans and edit where needed

## 3. Implementation and QA

- [ ] (cmd) Run `/sdd:implement_plan` to execute the implementation plan
- [ ] (cmd) Run `/sdd:do_qa` to execute the QA plan
- [ ] (cmd) Run `/sdd:qa_fix` to decide and fix what QA left open
- [ ] (user) Review the code and the QA report

## 4. Documentation and pull request

- [ ] (cmd) Run `/sdd:document` to run the project's documentation hooks
- [ ] (cmd) In `claude_plugins/fls-dev/skills/domain-glossary/SKILL.md`: add `restarted` to the verb table, add the spec's Terminology terms (run, restart registration, superseded, closed for the learner, earlier run / current run, run number), and say `LearnerCourseRegistration` is keyed `(site, learner, course)` among non-superseded rows (spec, "Documentation and downstream")
- [ ] (cmd) In `claude_plugins/fls-dev/skills/educator-interface/SKILL.md`: the Courses tab's table has a Restart course action on each current run's row, a row per earlier run and a section per run; add the Restart course row to the Placement table (spec, "Documentation and downstream")
- [ ] (cmd) In `claude_plugins/fls-dev/skills/panel-framework/SKILL.md`: the tone rule gains the irreversible, non-deleting confirm (`error`, as Restart uses) (spec, "Documentation and downstream")
- [ ] (cmd) In `freedom_ls/audit_log/README.md`: add the `registration.restarted` action row (spec, "Audit log, webhook and notification registries" and "Documentation and downstream")
- [ ] (cmd) In `spec_dd/1. next/learner-interface-features-2-test-out/idea.md`, open question 7: record spec Decisions 1 and 2, and that line 40 ("A learner has one individual registration per course") no longer holds (spec, "Documentation and downstream")
- [ ] (cmd) In the ideas `spec_dd/1. next/deadlines-4-learner-self-pause`, `-5-reminders`, `-6-educator-management`, `-7-educator-at-risk` and `sacaa-compliance-assessment-controls-6-minimum-learning-time`: add one line each saying its readers skip earlier runs through the `learner_progress` helper (spec, "Documentation and downstream")
- [ ] (cmd) Run `/sdd:make_pr_quickly` to open the pull request

## 5. Cleanup

- [ ] (cmd) Run `/sdd:finish_worktree` to close out the worktree, land it on main and remove the worktree
