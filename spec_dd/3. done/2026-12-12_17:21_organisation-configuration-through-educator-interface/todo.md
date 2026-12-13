# SDD Todo

Checklist for taking this spec from idea to merged PR. Commands tick their own item; you tick
`(user)` items. See `commands/README.md` in this plugin.

## 1. Spec

- [x] (cmd) Run `/sdd:spec_from_idea` to research the idea and write the spec
- [x] (user) Commit or discard the uncommitted `spec_dd/1. next/roadmap.md` change in the main worktree, then re-run `/sdd:finish_worktree`
- [ ] (user) Review the spec and edit where needed; after substantial hand edits, run `/sdd:spec_review`

## 2. Plan

- [x] (cmd) Run `/sdd:plan_from_spec` to generate the implementation plan and QA plan
- [ ] (user) Review both plans and edit where needed

## 3. Implementation and QA

- [x] (cmd) Run `/sdd:implement_plan` to execute the implementation plan
- [x] (cmd) Run `/sdd:do_qa` to execute the QA plan
- [x] (cmd) Run `/sdd:qa_fix` to decide and fix what QA left open
- [ ] (user) Review the code and the QA report
- [x] (user) Decide whether the organisation settings browser tab title should stop repeating the organisation name (it reads 'Northside — Northside — DemoDev'), then fix it where the page title is built, in the panel framework if that is where it comes from
- [x] (cmd) Organisation settings feedback: split organisation settings into Profile and Settings tabs (plan slice 10)
- [x] (cmd) Organisation settings feedback: logos change and remove through dialogs, with in-context previews and short help text (plan slice 11)
- [x] (cmd) Organisation settings feedback: messaging rows as Default line and Current setting select, on every level (plan slice 12)
- [x] (cmd) Organisation settings feedback: the organisation chooses the educator roles learners can message (plan slice 13)
- [x] (cmd) Organisation settings feedback: screenshots of the fixed pages in screenshots/feedback

## 4. Documentation and pull request

- [x] (cmd) Run `/sdd:document` to run the project's documentation hooks
- [x] (cmd) Run `/sdd:document`: update the Placement table in `claude_plugins/fls-dev/skills/educator-interface/SKILL.md`: an Organisation settings page (Profile tab: Logos with Change and Remove, About; Settings tab: Messaging settings with the educator roles row), a Messaging settings panel on the cohort and learner Settings tabs, and a Messaging settings row action on the cohort Courses panel and the learner Courses tab (spec "Documentation and downstream")
- [x] (cmd) Run `/sdd:document`: update `claude_plugins/fls-dev/skills/admin-interface/SKILL.md` and its `resources/admin_interface.md` so the admin no longer edits organisation logos, bio or below-Site messaging settings (spec "Documentation and downstream")
- [x] (cmd) Run `/sdd:document`: add "organisation settings", "inherited value", "messaging settings" and `change_organisation_settings` to `claude_plugins/fls-dev/skills/domain-glossary/SKILL.md`, from the spec's Terminology table (spec "Documentation and downstream")
- [x] (cmd) Run `/sdd:document`: add `fileDropZone` to the existing-components inventory (and leave out `inheritableSetting`, which was removed) in `claude_plugins/fls-dev/skills/alpine-js/SKILL.md`, with the templates that use them (spec "Documentation and downstream", the fls-dev skills)
- [x] (cmd) Run `/sdd:make_pr_quickly` to open the pull request
- [x] (cmd) Code review of PR #328: refuse an empty logo Save when a logo is already stored
- [x] (cmd) Code review of PR #328: delete a superseded organisation logo only after the save commits
- [x] (cmd) Code review of PR #328: show the organisation and site educators' default on a learner in a cohort
- [x] (cmd) Code review of PR #328: release django-panel-framework v0.10.0 and pin FLS to it
- [x] (cmd) Refresh the manual flow configure-messaging (affected by freedom_ls/messaging_policy/admin.py)
- [x] (user) Decide whether the learner Courses tab flows (follow-a-learners-progress, restart-a-learners-course, open-a-quiz-attempt, review-a-quiz-attempt, minimum-learning-time, quiz-disturbance) need /user-docs:document_flow (shares freedom_ls/educator_interface/templates/educator_interface/panels/learner_courses.html)
- [x] (user) Decide whether message-a-learner and read-a-learners-conversations need /user-docs:document_flow (shares freedom_ls/messaging_policy/policy.py)
- [x] (user) Decide whether read-the-audit-log-and-history needs /user-docs:document_flow (shares freedom_ls/audit_log/actions.py)
- [x] (user) Decide whether the roles-only flows (deactivate-a-learner, give-a-staff-role, give-extra-attempts, moderate-a-quiz-mark, open-a-cohort-report, view-course-content, navigate-to-educator-interface, question-bank-access, retire-content, force-delete-a-user, set-a-deadline-policy) need /user-docs:document_flow (shares freedom_ls/role_based_permissions/roles.py)
- [x] (cmd) Fix the manual bug: the educator interface's organisation switcher showed initials for an organisation with a logo (organisation-settings); scope switcher images in django-panel-framework, pinned to 4b4e968
- [x] (cmd) Fix the manual bug: after Change on the Logos panel the old logo kept showing, because the logo's URL never changed (organisation-settings)
- [x] (cmd) Fix the manual bug: after saving a logo the browser tab title reads 'Northside — Northside — DemoDev' (organisation-settings)
- [x] (cmd) Run /xpkg:finish_packages to release django-panel-framework with ScopeConfig.image_url_of and pin FLS to the release
- [x] (cmd) Document organisation-settings (logos and bio on the educator interface's Organisation settings page) with /user-docs:document_flow
- [x] (cmd) Document educator messaging settings (organisation, cohort, learner and course-registration Messaging settings in the educator interface) with /user-docs:document_flow
- [x] (cmd) Fix the manual bug: on the organisation's Messaging settings, the "Current setting" heading of Educators learners can message is bold and indented, unlike the plain "Current setting" label on the three rows above it (educator-messaging-settings)
- [x] (cmd) Fix the manual bug: the course registration Messaging settings dialog never names the course it changes, and the page behind it is blurred, so the reader cannot tell which registration they are editing (educator-messaging-settings)
- [x] (cmd) Fix the manual bug: a learner's default line for a course registration repeats the context as its source, as in "Workplace Health and Safety via Intake February 2027: Open (registration Workplace Health and Safety via Intake February 2027)" (educator-messaging-settings)

## 5. Cleanup

- [x] (cmd) Run `/sdd:finish_worktree` to close out the worktree, land it on main and remove the worktree
