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
- [x] (cmd) QA fix: move pause and resume from course detail into the course player (paused panel, unlinked outline, pause link at the bottom of the outline, course detail keeps CTA + Paused until line) — plan Slice 4
- [x] (cmd) QA fix: paused course keeps results visible (lessons closed, "Your results" on the paused panel, read-only results page with a back link) — plan Slice 5
- [x] (user) Review the QA report and ask for any further fixes

## 4. Documentation and pull request

- [x] (cmd) Run `/sdd:document` to run the project's documentation hooks
- [x] (cmd) Run `/sdd:document`: in `claude_plugins/fls-dev/skills/domain-glossary/SKILL.md`, add **self-pause**, **staff pause** and `SelfPauseDecision` (spec, "Documentation and downstream" and Terminology)
- [x] (cmd) Run `/sdd:document`: in `spec_dd/1. next/roadmap.md`, Deadlines notes, change "enforced by nobody yet" to "enforced for learners by `self_pause.py`; staff are not limited" (spec, "Documentation and downstream")
- [x] (cmd) Run `/sdd:document`: in the `deadlines-5-reminders` spec (`spec_dd/2. in progress/deadlines-5-reminders/`), note that a self-pause under a maximum length always has a planned resume date for its sweep to announce (spec, "Documentation and downstream")
- [x] (cmd) Run `/sdd:make_pr_quickly` to open the pull request
- [ ] wait for human review
- [x] Refresh the manual flow set-a-deadline-policy (affected by docs/product/admin-interface.md)
- [ ] Document pause-a-course (learner pauses and resumes their own course: the pause page, the paused panel and its results) with /user-docs:document_flow

## 5. Review

- [x] (cmd) Run `/sdd:review_pr` to review the pull request with `/review`, fix the findings and review again
- [x] (user) Decide what to do about review finding: a learner the access backend denies content to can still pause and resume (freedom_ls/learner_interface/views.py)
- [x] (user) Decide what to do about review finding: reference pages send a paused learner to course detail, not the paused panel (freedom_ls/learner_interface/views.py)
- [x] (user) Decide what to do about review finding: a timed quiz sitting left open keeps its clock running through a self-pause and is auto-submitted (freedom_ls/deadlines/self_pause.py)
- [x] (user) Review the code
- [x] (cmd) Run `/sdd:do_qa` again, to re-check after the review fixes

## 6. Cleanup

- [x] (user) Approve finishing the worktree
- [x] (cmd) Run `/sdd:finish_worktree` to close out the worktree, land it on main and remove the worktree
