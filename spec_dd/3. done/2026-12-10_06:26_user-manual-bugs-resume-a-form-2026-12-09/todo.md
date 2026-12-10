# SDD Todo

Checklist for taking this spec from idea to merged PR. Commands tick their own item; you tick
`(user)` items. See `commands/README.md` in this plugin.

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
- [x] Refresh the manual flow resume-a-form (affected by freedom_ls/learner_interface/templates/learner_interface/course_form_page.html)
- [x] Refresh the manual flow quiz-time-limit (affected by freedom_ls/learner_interface/templates/learner_interface/course_form_page.html)
- [x] Refresh the manual flow quiz-disturbance (affected by freedom_ls/learner_interface/templates/learner_interface/course_form_page.html)
- [x] (cmd) Run `/sdd:make_pr_quickly` to open the pull request
- [x] (cmd) Fix code review finding: Leave and save after an expired session landed on a 405; a GET of save-and-exit now redirects to the form's start page
- [x] (cmd) Fix code review finding: Enter in an answer on the form runner presses the exit dialog's Leave and save/Leave and submit instead of Next (hidden default button inside runner-page-form)
- [x] (cmd) Fix code review finding: _fill_gate lets a paused or ended-with-outline learner write to a retake of a completed form (refuse anyone without content access)
- [ ] (user) Decide whether create-an-account needs /user-docs:document_flow (shares config/settings_base.py)
- [ ] (user) Decide whether reset-a-password needs /user-docs:document_flow (shares config/settings_base.py)
- [ ] (user) Decide whether open-a-course needs /user-docs:document_flow (shares freedom_ls/learner_interface/views.py)
- [ ] (user) Decide whether continue-a-course needs /user-docs:document_flow (shares freedom_ls/learner_interface/views.py)
- [ ] (user) Decide whether read-a-course-details-page needs /user-docs:document_flow (shares freedom_ls/learner_interface/views.py)
- [ ] (user) Decide whether add-media-to-a-topic needs /user-docs:document_flow (shares config/settings_base.py)
- [ ] (user) Decide whether restart-a-learners-course needs /user-docs:document_flow (shares freedom_ls/learner_interface/views.py)
- [ ] (user) Decide whether shuffle-a-quiz needs /user-docs:document_flow (shares freedom_ls/learner_interface/templates/learner_interface/course_form_page.html)
- [ ] (user) Decide whether draw-quiz-questions needs /user-docs:document_flow (shares freedom_ls/learner_interface/templates/learner_interface/course_form_page.html)
- [ ] (user) Decide whether quiz-declaration needs /user-docs:document_flow (shares freedom_ls/learner_interface/templates/learner_interface/course_form_page.html)
- [ ] (user) Decide whether quiz-attempt-limits needs /user-docs:document_flow (shares freedom_ls/learner_interface/templates/learner_interface/course_form_page.html)
- [ ] (user) Decide whether inactivity-auto-exit needs /user-docs:document_flow (shares freedom_ls/learner_interface/static/learner_interface/js/alpine-components.js)
- [ ] (user) Decide whether minimum-learning-time needs /user-docs:document_flow (shares freedom_ls/learner_interface/views.py)
- [ ] (user) Decide whether quiz-pass-mark needs /user-docs:document_flow (shares freedom_ls/learner_interface/views.py)
- [ ] (user) Decide whether quiz-show-incorrect needs /user-docs:document_flow (shares freedom_ls/learner_interface/views.py)

## 5. Cleanup

- [x] (cmd) Run `/sdd:finish_worktree` to close out the worktree, land it on main and remove the worktree
