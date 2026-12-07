# SDD Todo

Checklist for taking this spec from idea to merged PR. Commands tick their own item; you tick
`(user)` items. See `claude_plugins/sdd/commands/README.md`.

## 1. Spec

- [x] (cmd) Run `/sdd:spec_from_idea` to research the idea and write the spec
- [ ] (user) Review the spec and edit where needed; after substantial hand edits, run `/sdd:spec_review`
- [x] (user) Review the five mockups (`mockup_1` … `mockup_5` `.drawio.svg`) and decide the two spec mismatches they flag: the attempts table is on the learner course page, not the Courses tab (mockup 4); the notification says "is now Passed" while the learner results page says "Quiz passed!" (mockup 3)

## 2. Plan

- [x] (cmd) Run `/sdd:plan_from_spec` to generate the implementation plan and QA plan
- [ ] (user) Review both plans and edit where needed

## 3. Implementation and QA

- [x] (cmd) Run `/sdd:implement_plan` to execute the implementation plan
- [x] (cmd) Run `/sdd:do_qa` to execute the QA plan
- [x] (cmd) Run `/sdd:qa_fix` to decide and fix what QA left open
- [ ] (user) Review the code and the QA report
- [x] (user) Decide whether any role granting view_cohort at organisation or site level should admit its holder to the organisation (now true for every such role, added so a holder of only Mark moderator can open the attempt review; see `organisations_accessible_to` in freedom_ls/learner_management/queries.py), or narrow it to mark_moderator; then tell Claude which
- [x] (user) Decide whether to keep the new learner_progress → markdown_rendering import edge (mark_moderation.py renders the question text to strip markup for the audit entry's question label) or switch to plain strip_tags and drop the edge; then tell Claude which
- [x] (user) Decide whether the learner's results page should explain a question whose mark was removed although their answer matches the correct answer (it now shows "Marked wrong" beside identical answers, with no reason), then tell Claude what, if anything, it should say

## 4. Documentation and pull request

- [x] (cmd) Run `/sdd:document` to run the project's documentation hooks
- [x] (cmd) Run `/sdd:document`: in `claude_plugins/fls-dev/skills/domain-glossary/SKILL.md`, add system mark, moderated mark, effective mark, `MarkModeration`, mark moderation and mark moderator (`mark_moderator`); add noun `mark` and verb `moderated` to the Changes section; add bare "moderation" under words already taken (spec "Documentation and downstream")
- [x] (cmd) Run `/sdd:document`: in `claude_plugins/fls-dev/skills/notifications/SKILL.md` examples table, add "a mark moderator flips a verdict → yes (`mark.moderated`)" (spec "Documentation and downstream")
- [x] (cmd) Run `/sdd:document`: in `claude_plugins/fls-dev/skills/educator-interface/SKILL.md` Placement table, add "moderate a quiz mark → attempt review, per question, in the question's quick view" (spec "Documentation and downstream")
- [x] (cmd) Run `/sdd:document`: add the `mark.moderated` row to the code table in `freedom_ls/audit_log/README.md` (code, label "Quiz mark moderated", group Other, target the sitting, subject the learner, `details` keys) (spec "Audit log" and "Documentation and downstream")
- [x] (cmd) Run `/sdd:document`: in `freedom_ls/role_based_permissions/README.md`, name the `mark_moderator` role, its four permissions, and that it sees every learner and cohort in its organisation (spec "Decisions" and "Documentation and downstream")
- [ ] (cmd) Run `/sdd:document`: in `spec_dd/2. in progress/sacaa-compliance-assessment-controls-7-course-restart/idea.md`, note that a mark moderation on an earlier run's sitting is allowed and recalculates that run's `CourseProgress` (spec "Documentation and downstream")
- [x] (cmd) Run `/sdd:make_pr_quickly` to open the pull request
- [x] Refresh the manual flow review-a-quiz-attempt (affected by freedom_ls/educator_interface/panels/learner/quiz_attempt.py)
- [x] Refresh the manual flow quiz-attempt-limits (affected by freedom_ls/learner_interface/templates/learner_interface/partials/exam_previous_attempts.html)
- [x] Refresh the manual flow question-bank-access (affected by freedom_ls/role_based_permissions/roles.py)
- [x] (user) Decide whether quiz-time-limit needs /user-docs:document_flow (shares freedom_ls/form_engine/models.py)
- [x] (user) Decide whether draw-quiz-questions needs /user-docs:document_flow (shares freedom_ls/form_engine/models.py)
- [x] (user) Decide whether shuffle-a-quiz needs /user-docs:document_flow (shares freedom_ls/form_engine/models.py)
- [x] (user) Decide whether quiz-declaration needs /user-docs:document_flow (shares freedom_ls/form_engine/models.py)
- [x] (user) Decide whether retire-content needs /user-docs:document_flow (shares freedom_ls/reports/gather.py)
- [x] (user) Decide whether inactivity-auto-exit needs /user-docs:document_flow (shares freedom_ls/learner_progress/admin.py)
- [x] (user) Decide whether force-delete-a-user needs /user-docs:document_flow (shares freedom_ls/audit_log/actions.py)
- [x] (user) Decide whether continue-a-course needs /user-docs:document_flow (shares freedom_ls/learner_interface/views.py)
- [x] (user) Decide whether read-a-learners-conversations needs /user-docs:document_flow (shares freedom_ls/role_based_permissions/roles.py)
- [x] (user) Document moderate-a-quiz-mark (a mark moderator awards or removes one question's mark from the attempt review) with /user-docs:document_flow
- [x] Refresh the manual flows continue-a-course, read-a-learners-conversations, shuffle-a-quiz, draw-quiz-questions, quiz-declaration, quiz-time-limit, inactivity-auto-exit, force-delete-a-user and retire-content (re-run at the owner's request)
- [ ] (user) Decide whether qa_create_mark_moderation_scenario should create a fresh unmoderated sitting on each run: its own learners were already moderated by QA, so the moderate-a-quiz-mark page was driven on an extra learner, qa-mm-fresh@example.com, that the seed does not create
- [ ] (user) Decide whether the quiz `disturbance` setting (auto_fail / auto_mark) needs its own manual flow: no page explains it, and the "Why it ended" row in reference/about-quiz-attempt-records.md lists only Learner submitted and Time ran out

## 5. Cleanup

- [ ] (cmd) Run `/sdd:finish_worktree` to close out the worktree, land it on main and remove the worktree
