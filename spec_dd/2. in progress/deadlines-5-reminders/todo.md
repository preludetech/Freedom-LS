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
- [x] (cmd) Refresh the manual flow set-a-deadline-policy (affected by freedom_ls/deadlines/admin.py)
- [x] (cmd) In `claude_plugins/fls-dev/skills/domain-glossary/SKILL.md`, add `DeadlineReminder` and `reminder_days_before` on the deadline policy; under "Changes", widen the noun `deadline` to "a deadline extension, or one unmet deadline" and add a row for the verb `missed` (webhook-only; not `overdue`, `expired` or `lapsed`) (spec "Documentation and downstream")
- [x] (cmd) In `claude_plugins/fls-dev/skills/notifications/SKILL.md`, mark the "Deadline approaching" row built and correct "No FLS category does today" about rollups, now that `deadline.learners_missed` is one (spec "Documentation and downstream")
- [x] (cmd) Run `/sdd:make_pr_quickly` to open the pull request
- [x] (user) Decide whether restart-a-learners-course needs /user-docs:document_flow (shares freedom_ls/deadlines/signals.py)
- [x] (user) Decide whether continue-a-course needs /user-docs:document_flow (shares freedom_ls/learner_progress/queries.py)
- [x] (user) Decide whether read-a-course-details-page needs /user-docs:document_flow (shares docs/product/learner-experience.md)
- [x] (user) Decide whether quiz-disturbance needs /user-docs:document_flow (shares docs/product/learner-experience.md)
- [x] (user) Decide whether quiz-declaration needs /user-docs:document_flow (shares docs/product/learner-experience.md)
- [x] (user) Decide whether quiz-time-limit needs /user-docs:document_flow (shares docs/product/deployment.md)
- [x] (cmd) Fix the manual bug: the deadline policy form's Notify educators help text still reads "Record that educators should be told about missed deadlines", though the setting now sends educators a missed-deadlines notification (set-a-deadline-policy)

## 5. Review

- [x] (cmd) Run `/sdd:review_pr` to review the pull request with `/review`, fix the findings and review again
- [x] (user) Decide what to do about review finding: the educator missed-deadlines link for individually registered learners points at the course's organisation, which may not be the educator's (freedom_ls/educator_interface/notification_urls.py)
- [x] (user) Decide what to do about review finding: the educator recount resolves every learner on a course or cohort registration in one task, enqueued once per reminder batch (freedom_ls/deadlines/tasks.py)
- [x] (user) Review the code
- [x] (cmd) Run `/sdd:do_qa` again, to re-check after the review fixes

## 6. Cleanup

- [ ] (user) Approve finishing the worktree
- [ ] (cmd) Run `/sdd:finish_worktree` to close out the worktree, land it on main and remove the worktree
