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
- [x] (user) Decide what to do about QA bug: an attempt with no served paper shows each answered question's recorded version (commit 05817bf4b), but the spec and QA plan Test 4 say "Version not recorded", and the predates callout still says wording is the quiz's current one. Pick one behaviour; if the review fix stays, reword the callout and update the spec and Test 4 (TDD: failing test first, then fix)

## 4. Documentation and pull request

- [x] (cmd) Run `/sdd:document` to run the project's documentation hooks
- [x] (cmd) Refresh the manual flow review-a-quiz-attempt (affected by freedom_ls/educator_interface/templates/educator_interface/panels/quiz_attempt_paper_region.html)
- [x] (cmd) Refresh the manual flow moderate-a-quiz-mark (affected by freedom_ls/educator_interface/templates/educator_interface/panels/quiz_attempt_paper_region.html)
- [x] (cmd) Refresh the manual flow quiz-disturbance (affected by freedom_ls/educator_interface/templates/educator_interface/panels/quiz_attempt_paper_region.html)
- [x] (cmd) Refresh the manual flow quiz-attempt-limits (affected by freedom_ls/educator_interface/panels/learner/quiz_attempt.py)
- [x] (cmd) Refresh the manual flow quiz-time-limit (affected by freedom_ls/educator_interface/panels/learner/quiz_attempt.py)
- [x] (cmd) Refresh the manual flow retire-content (affected by freedom_ls/educator_interface/panels/common/badges.py)
- [x] (cmd) Run `/sdd:make_pr_quickly` to open the pull request
- [x] (cmd) Review fix: older attempts without a served paper read each question as the version the answer records (badge, wording, marks)
- [x] (cmd) Review fix: version line Saved date uses `<c-datetime>`
- [x] (cmd) Review fix: spot-retired-content page covers a retired question on an attempt's Paper
- [x] (cmd) Review fix: `versioned_quiz(from_migration=True)` copies every versioned field

## 5. Cleanup

- [ ] (cmd) Run `/sdd:finish_worktree` to close out the worktree, land it on main and remove the worktree
