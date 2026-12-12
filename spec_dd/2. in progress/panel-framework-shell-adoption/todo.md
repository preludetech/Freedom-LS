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
- [ ] (cmd) Run `/sdd:qa_fix` to decide and fix what QA left open
- [ ] (user) Short-page footer (QA bug B1): decided that the footer sits at the bottom of the viewport, but the fix is blocked on the package. In the paired django-panel-framework worktree, cap the docked sidebar in panel_framework/css/side_panel.css (lg rule: height: min(calc(100vh - var(--sidebar-top, 0px)), 100%)) and sync the pin. Then drop the min-height calc from the educator and account shells' wrapper_class, test first, and re-run /sdd:qa_fix
- [ ] (user) Review the code and the QA report
- [x] (user) Decide whether scripted controls outside the shell navigation (the site header's message, notification and user menus, the organisation switcher, a table's Sort button and the mobile Filter sheet's close button) must hide or keep working with JavaScript off, then fix them test first; the Filter sheet part is in django-panel-framework's partials/table_sheet.html (QA bug B1, qa_report.md)
- [ ] (user) Decide whether a short shell page at 1920 and 768 should show the compact footer inside the viewport (canvas stops at the footer) or keep the full-height canvas with the footer just below the fold, then fix it test first and make the QA plan's two checklist lines agree (QA bug B1, qa_report.md)

## 4. Documentation and pull request

- [x] (cmd) Run `/sdd:document` to run the project's documentation hooks
- [ ] (user) Decide whether add-media-to-a-topic needs /user-docs:document_flow (shares config/settings_base.py)
- [ ] (user) Decide whether message-a-learner needs /user-docs:document_flow (shares freedom_ls/base/templates/_base.html)
- [ ] (user) Decide whether continue-a-course needs /user-docs:document_flow (shares freedom_ls/learner_interface/templates/learner_interface/_course_base.html; its source_files still lists the deleted _base_interface.html)
- [ ] (user) Decide whether create-an-account needs /user-docs:document_flow (shares freedom_ls/learner_interface/templates/learner_interface/dashboard.html)
- [ ] (user) Decide whether quiz-disturbance needs /user-docs:document_flow (shares freedom_ls/learner_interface/templates/learner_interface/_course_base.html)
- [ ] (user) Decide whether open-a-course needs /user-docs:document_flow (shares freedom_ls/learner_interface/templates/learner_interface/_course_base.html)
- [ ] (user) Decide whether read-a-course-details-page needs /user-docs:document_flow (shares freedom_ls/learner_interface/templates/learner_interface/course_detail.html)
- [ ] (user) Decide whether reset-a-password needs /user-docs:document_flow (shares freedom_ls/learner_interface/templates/learner_interface/dashboard.html)
- [ ] (user) Decide whether quiz-attempt-limits needs /user-docs:document_flow (shares freedom_ls/learner_interface/templates/learner_interface/_exam_runner_base.html)
- [ ] (user) Decide whether quiz-declaration needs /user-docs:document_flow (shares freedom_ls/learner_interface/templates/learner_interface/_exam_runner_base.html)
- [ ] (user) Decide whether configure-messaging needs /user-docs:document_flow (shares freedom_ls/base/templates/_base.html)
- [ ] (user) Decide whether inactivity-auto-exit needs /user-docs:document_flow (shares freedom_ls/learner_interface/templates/learner_interface/_course_base.html)
- [ ] (user) Decide whether draw-quiz-questions needs /user-docs:document_flow (shares freedom_ls/learner_interface/templates/learner_interface/_exam_runner_base.html)
- [ ] (user) Decide whether shuffle-a-quiz needs /user-docs:document_flow (shares freedom_ls/learner_interface/templates/learner_interface/_exam_runner_base.html)
- [ ] (user) Decide whether quiz-time-limit needs /user-docs:document_flow (shares freedom_ls/learner_interface/templates/learner_interface/_exam_runner_base.html)
- [x] (cmd) Run `/sdd:document`: in the paired package worktree, update `panel_framework/CUSTOMISING.md` "Your own shell" with the `PANEL_FRAMEWORK_SHELL_PARENT` setting, the `shell_parent` context processor, the `document_body` contract, the `site_header`/`site_footer` blocks, the shell hooks and `side_panel.css` (spec "Documentation and downstream", requirements 1 to 6)
- [x] (cmd) Run `/sdd:document`: in the paired package worktree, update the plugin skills `host-contract` (the setting, the processor, W004) and `components-and-templates` (`shell/document.html`, the hooks, `side_panel.css` and the generated import), keeping the text host-free (spec "Documentation and downstream")
- [x] (cmd) Run `/sdd:document`: rewrite FLS mentions of `_base_interface.html` and the old block names in `claude_plugins/fls-dev/skills/panel-framework/SKILL.md` ("Shells, scripts and CSS", the `side-panel-dialog` bullet, the visual checklist side-panel line), `claude_plugins/fls-dev/skills/alpine-js/SKILL.md` (`sidePanel` location), `docs/how tos/theme-fls.md` (`--color-sidepanel`), `docs/how tos/landing-pages.md` (`extra_head` → `head_extra`) and `.claude/skills/brand-guidelines/visual.md` (the interface shells) (spec "Documentation and downstream")
- [ ] (cmd) Run `/sdd:document`: delete `spec_dd/1. next/panel-framework-back-link-in-header-band/` and refresh the roadmap (spec requirement 20)
- [x] (cmd) Run `/sdd:make_pr_quickly` to open the pull request
- [x] (cmd) Code review of PR 327: course player pages no longer reload on an unmarked 403/404 (package `data-htmx-no-reload` marker on the `_course_base.html` wrapper)
- [x] (cmd) Code review of PR 327: null `.focus()` after an htmx swap on course pages with no `#main-content` (package guard in the focus fallback, pinned to 9f2fc5b)

## 5. Cleanup

- [ ] (cmd) Run `/sdd:finish_worktree` to close out the worktree, land it on main and remove the worktree
