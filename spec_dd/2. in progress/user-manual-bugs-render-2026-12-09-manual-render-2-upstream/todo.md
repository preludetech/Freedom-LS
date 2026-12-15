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
- [x] (cmd) Run `/sdd:document`: in `claude_plugins/fls-dev/skills/educator-interface/SKILL.md`, say in the Courses tab action table and the "Learner Courses tab" section that Restart course is not on a retired course's row and that the row shows the Retired badge (spec "Documentation and downstream", third bullet)
- [x] (cmd) Run `/sdd:make_pr_quickly` to open the pull request
- [x] Refresh the manual flow retire-content (affected by freedom_ls/reports/gather.py)
- [x] Decide whether open-a-cohort-report needs /user-docs:document_flow (shares freedom_ls/educator_interface/templates/educator_interface/panels/cohort_report_body_region.html)
- [x] Decide whether follow-a-learners-progress needs /user-docs:document_flow (shares freedom_ls/educator_interface/templates/educator_interface/panels/learner_courses.html)
- [x] Decide whether restart-a-learners-course needs /user-docs:document_flow (shares freedom_ls/educator_interface/templates/educator_interface/panels/learner_courses.html)
- [x] Decide whether give-extra-attempts needs /user-docs:document_flow (shares freedom_ls/educator_interface/panels/common/registration_actions.py)
- [x] Decide whether deactivate-a-learner needs /user-docs:document_flow (shares freedom_ls/educator_interface/panels/learner/panels.py)
- [x] Decide whether quiz-disturbance needs /user-docs:document_flow (shares freedom_ls/educator_interface/templates/educator_interface/panels/learner_courses.html)
- [x] Decide whether minimum-learning-time needs /user-docs:document_flow (shares freedom_ls/educator_interface/templates/educator_interface/panels/learner_courses.html)
- [x] Decide whether open-a-quiz-attempt needs /user-docs:document_flow (shares freedom_ls/educator_interface/templates/educator_interface/panels/learner_courses.html)
- [x] Decide whether review-a-quiz-attempt needs /user-docs:document_flow (shares freedom_ls/educator_interface/templates/educator_interface/panels/learner_courses.html)
- [x] Decide whether moderate-a-quiz-mark needs /user-docs:document_flow (shares freedom_ls/educator_interface/panels/learner/panels.py)
- [x] Decide whether educator-messaging-settings needs /user-docs:document_flow (shares freedom_ls/educator_interface/panels/learner/panels.py)
- [x] Decide whether question-bank-access needs /user-docs:document_flow (shares freedom_ls/educator_interface/templates/educator_interface/panels/cohort_report_body_region.html)
- [x] (cmd) Fix the manual bug: a retired course's report table, with no quiz columns, still prints the quiz footnote "Score is the latest attempt · ×n is the number of attempts · quiz columns follow course order." (retire-content)

## 5. Review

- [x] (cmd) Run `/sdd:review_pr` to review the pull request with `/review`, fix the findings and review again
- [x] (user) Review the code
- [x] (cmd) Run `/sdd:do_qa` again, to re-check after the review fixes
- [x] (cmd) Run `/sdd:qa_fix` to decide and fix what QA left open
- [x] (user) Decide what to do about QA bug: Restart course dialog names a different cohort than the row clicked when two cohorts grant a learner the same course (which run should Restart target, and should each row carry its own registration? TDD: failing test first, then fix)
- [x] (user) Decide what to do about QA bug: Learners list cuts short learner names (e.g. 'Liam Br…') at 1280 when the Cohorts cell lists two cohorts; a min-w-72 floor on the name overflowed the table, so decide which column gives way (TDD: failing test first, then fix)

## 6. Cleanup

- [ ] (user) Approve finishing the worktree
- [ ] (cmd) Run `/sdd:finish_worktree` to close out the worktree, land it on main and remove the worktree
