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
- [ ] (cmd) Run `/sdd:do_qa` to execute the QA plan
- [ ] (cmd) Run `/sdd:qa_fix` to decide and fix what QA left open
- [ ] (user) Review the code and the QA report

## 4. Documentation and pull request

- [x] (cmd) Run `/sdd:document` to run the project's documentation hooks
- [x] (cmd) Run `/sdd:make_pr_quickly` to open the pull request
- [x] (cmd) Fix the /code-review 324 findings (Semgrep suppressions, nosec/bidi scanner gaps, refusal test, fetcher annotation)
- [ ] (user) Decide whether force-delete-a-user needs /user-docs:document_flow (shares freedom_ls/form_engine/models.py)
- [ ] (user) Decide whether draw-quiz-questions needs /user-docs:document_flow (shares freedom_ls/form_engine/models.py)
- [ ] (user) Decide whether review-a-quiz-attempt needs /user-docs:document_flow (shares freedom_ls/form_engine/models.py)
- [ ] (user) Decide whether add-media-to-a-topic needs /user-docs:document_flow (shares freedom_ls/content_engine/templatetags/content_tags.py)
- [ ] (user) Decide whether quiz-declaration needs /user-docs:document_flow (shares freedom_ls/form_engine/models.py)
- [ ] (user) Decide whether quiz-time-limit needs /user-docs:document_flow (shares freedom_ls/form_engine/models.py)
- [ ] (user) Decide whether resume-a-form needs /user-docs:document_flow (shares freedom_ls/form_engine/models.py)
- [ ] (user) Decide whether moderate-a-quiz-mark needs /user-docs:document_flow (shares freedom_ls/form_engine/models.py)
- [ ] (user) Decide whether quiz-show-incorrect needs /user-docs:document_flow (shares freedom_ls/form_engine/models.py)
- [ ] (user) Decide whether shuffle-a-quiz needs /user-docs:document_flow (shares freedom_ls/form_engine/models.py)
- [ ] (user) Decide whether quiz-attempt-limits needs /user-docs:document_flow (shares freedom_ls/form_engine/models.py)
- [ ] (user) Decide whether quiz-pass-mark needs /user-docs:document_flow (shares freedom_ls/form_engine/models.py)
- [ ] (user) Decide whether retire-content needs /user-docs:document_flow (shares freedom_ls/form_engine/models.py)

## 5. Cleanup

- [x] (cmd) Run `/sdd:finish_worktree` to close out the worktree, land it on main and remove the worktree
