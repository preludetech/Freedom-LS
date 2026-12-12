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
- [x] (cmd) Show the client IP page on login, signup and password reset when allauth's trusted header is missing too (found during `/sdd:document`)
- [ ] (user) Review the code and the QA report
- [x] (cmd) Let the applicant details step rate-limit by address alone when allauth's trusted client IP header is missing (code review)
- [x] (cmd) Check the real wrong-password error in the profile flow test, before the CSRF step clears the cookie (code review)
- [x] (cmd) Retry a refused HTMX request once with a fresh token when it is safe: same user, not an origin failure, not already a retry (user request after QA)
- [x] (cmd) Run `/sdd:do_qa` again for the retry
- [x] (user) Decide what Test 6.2 in `3. frontend_qa.md` should check: `/educator/` returns a 404 to a signed-in learner and no learner-reachable page raises a 403, so the step has been skipped in three QA runs. Point it at a page that does refuse with a 403, or drop the step
- [x] (cmd) Code review PR 325: anchor the CSRF callout to a live element when the form left the page during the token fetch
- [x] (cmd) Code review PR 325: CSRF retry resends the original form values, including the clicked submit button
- [x] (cmd) Code review PR 325: CSRF retry keeps the original trusted triggering event so panel pages still reload on a real 403/404
- [x] (cmd) Code review PR 325: refuse the application claim before any state change when the client IP header is missing, and correct the docs
- [x] (cmd) Code review PR 325: the course-player swap fallback leaves CSRF refusals to the CSRF handler
- [x] (cmd) Code review PR 325: the CSRF retry targets only an element still on the page
- [x] (cmd) Code review PR 325: signup refuses a request with no client IP before the account is written, and correct the upgrade note
- [x] (user) Decide what to do about QA bug: the spec (`1. spec.md` lines 108 and 132) and QA plan Test 5.2 say signup succeeds without the client IP header, but the code, upgrade notes and deployment checklist refuse it with the client IP page. Pick one, then update the spec and `3. frontend_qa.md` to match, or change the code (TDD: failing test first, then fix)

## 4. Documentation and pull request

- [x] (cmd) Run `/sdd:document` to run the project's documentation hooks
- [x] (cmd) Run `/sdd:document`: in `claude_plugins/fls-dev/skills/registration/SKILL.md`, say recording callers use `get_client_ip_or_none` and store a null IP when the edge header is missing, and login shows the client IP page (spec: Documentation and downstream)
- [x] (cmd) Run `/sdd:document`: in `docs/deployment-security-checklist.md` (the missing-header note near line 163), say a missing header now stores a null IP for consent and attribution records, and login shows the client IP page instead of the generic 403 (spec: Documentation and downstream)
- [x] (cmd) Run `/sdd:make_pr_quickly` to open the pull request
- [ ] (user) Decide whether add-media-to-a-topic needs /user-docs:document_flow (shares config/settings_base.py)
- [ ] (user) Decide whether continue-a-course needs /user-docs:document_flow (shares freedom_ls/learner_interface/views.py)
- [ ] (user) Decide whether create-an-account needs /user-docs:document_flow (shares freedom_ls/accounts/forms.py)
- [ ] (user) Decide whether draw-quiz-questions needs /user-docs:document_flow (shares freedom_ls/learner_interface/views.py)
- [ ] (user) Decide whether force-delete-a-user needs /user-docs:document_flow (shares freedom_ls/accounts/middleware.py)
- [ ] (user) Decide whether inactivity-auto-exit needs /user-docs:document_flow (shares freedom_ls/learner_interface/views.py)
- [ ] (user) Decide whether minimum-learning-time needs /user-docs:document_flow (shares freedom_ls/learner_interface/views.py)
- [ ] (user) Decide whether open-a-course needs /user-docs:document_flow (shares freedom_ls/learner_interface/views.py)
- [ ] (user) Decide whether question-bank-access needs /user-docs:document_flow (shares docs/product/security-and-data-handling.md)
- [ ] (user) Decide whether quiz-attempt-limits needs /user-docs:document_flow (shares freedom_ls/learner_interface/views.py)
- [ ] (user) Decide whether quiz-declaration needs /user-docs:document_flow (shares freedom_ls/learner_interface/views.py)
- [ ] (user) Decide whether quiz-disturbance needs /user-docs:document_flow (shares freedom_ls/learner_interface/views.py)
- [ ] (user) Decide whether quiz-pass-mark needs /user-docs:document_flow (shares freedom_ls/learner_interface/views.py)
- [ ] (user) Decide whether quiz-show-incorrect needs /user-docs:document_flow (shares freedom_ls/learner_interface/views.py)
- [ ] (user) Decide whether quiz-time-limit needs /user-docs:document_flow (shares freedom_ls/learner_interface/views.py)
- [ ] (user) Decide whether read-a-course-details-page needs /user-docs:document_flow (shares freedom_ls/learner_interface/views.py)
- [ ] (user) Decide whether reset-a-password needs /user-docs:document_flow (shares config/settings_base.py)
- [ ] (user) Decide whether restart-a-learners-course needs /user-docs:document_flow (shares freedom_ls/learner_interface/views.py)
- [ ] (user) Decide whether resume-a-form needs /user-docs:document_flow (shares freedom_ls/learner_interface/views.py)
- [ ] (user) Decide whether shuffle-a-quiz needs /user-docs:document_flow (shares freedom_ls/learner_interface/views.py)
- [ ] (user) Document verification-link-problems with /user-docs:document_flow
- [ ] (user) Document form-not-sent with /user-docs:document_flow

## 5. Cleanup

- [ ] (cmd) Run `/sdd:finish_worktree` to close out the worktree, land it on main and remove the worktree
