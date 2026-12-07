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
- [x] (code review) Review page and learner course page show no live attempt status for a closed earlier run
- [x] (code review) No "No attempts left" flag for a retired quiz (learner course detail and cohort learner detail)
- [x] (code review) NoAttemptsLeftRule raises no flag for a quiz with no pass mark
- [x] (code review) A quiz placed twice: the attempt status judges every placement in the record and flags any that is used up
- [x] (code review) At-risk badges in the learner list Courses cell stack one per line
- [x] (code review) qa_seed_attempt_status teardown deletes users on its own site only

## 4. Documentation and pull request

- [x] (cmd) Run `/sdd:document` to run the project's documentation hooks
- [x] (cmd) Refresh the manual flow review-a-quiz-attempt (affected by freedom_ls/educator_interface/panels/learner/quiz_attempt.py)
- [ ] (user) Decide whether `docs/user_manual/educator/message-a-learner.md` and `docs/user_manual/educator/read-a-learners-conversations.md` need /user-docs:document_flow (they show the Learners list, whose Courses cell now has at-risk badges)
- [x] (cmd) Refresh the manual flow retire-content (affected by freedom_ls/educator_interface/templates/educator_interface/data-table-cells/learner_courses.html)
- [x] (cmd) Refresh the manual flow quiz-attempt-limits (affected by freedom_ls/learner_progress/attempts.py)
- [x] (cmd) Refresh the manual flow quiz-declaration (affected by freedom_ls/learner_progress/attempts.py)
- [x] (cmd) Refresh the manual flow quiz-time-limit (affected by freedom_ls/educator_interface/panels/learner/quiz_attempt.py)
- [x] (cmd) In `claude_plugins/fls-dev/skills/educator-interface/SKILL.md`, "Learner course page": describe what the Attempts column of the Quiz results table shows, and say that the learner lists show at-risk badges in the Courses cell (spec section "Documentation and downstream")
- [x] (cmd) Add the collisions listed in `collisions.md` to the roadmap `spec_dd/1. next/roadmap.md` (spec section "Documentation and downstream")
- [x] (cmd) Run `/sdd:make_pr_quickly` to open the pull request

## 5. Cleanup

- [x] (cmd) Run `/sdd:finish_worktree` to close out the worktree, land it on main and remove the worktree
