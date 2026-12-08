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

## 4. Documentation and pull request

- [x] (cmd) Run `/sdd:document` to run the project's documentation hooks
- [x] Refresh the manual flow quiz-attempt-limits (affected by freedom_ls/learner_progress/attempts.py)
- [x] Refresh the manual flow review-a-quiz-attempt (affected by freedom_ls/educator_interface/panels/learner/learner_course.py)
- [x] Refresh the manual flow moderate-a-quiz-mark (affected by freedom_ls/educator_interface/panels/learner/quiz_attempt.py)
- [x] Refresh the manual flow quiz-disturbance (affected by freedom_ls/educator_interface/panels/learner/quiz_attempt.py)
- [x] Refresh the manual flow quiz-time-limit (affected by freedom_ls/educator_interface/panels/learner/quiz_attempt.py)
- [x] Refresh the manual flow quiz-declaration (affected by freedom_ls/learner_progress/attempts.py)
- [x] Refresh the manual flow question-bank-access (affected by freedom_ls/audit_log/actions.py)
- [x] Refresh the manual flow force-delete-a-user (affected by freedom_ls/learner_progress/admin.py)
- [x] Refresh the manual flow inactivity-auto-exit (affected by freedom_ls/learner_progress/models.py)
- [x] Refresh the manual flow retire-content (affected by freedom_ls/reports/gather.py)
- [x] Document give-extra-attempts with /user-docs:document_flow
- [x] (cmd) In `claude_plugins/fls-dev/skills/domain-glossary/SKILL.md`, add rows for extra attempts, extra attempts entry, allowance, unused extra attempts, attempt standing and `ExtraAttemptEntry`; add the noun `extra_attempts`; add the verb `given` and widen `revoked` from API keys to extra attempts (spec: Terminology, Documentation and downstream)
- [x] (cmd) In `claude_plugins/fls-dev/skills/educator-interface/SKILL.md`, record where Give and Revoke extra attempts sit, and the Extra attempts panel and the Quiz results Actions column on the learner course page (spec: Documentation and downstream)
- [x] (cmd) Run `/sdd:make_pr_quickly` to open the pull request
- [x] (cmd) Fix the code review findings on PR #314

## 5. Cleanup

- [ ] (cmd) Run `/sdd:finish_worktree` to close out the worktree, land it on main and remove the worktree
