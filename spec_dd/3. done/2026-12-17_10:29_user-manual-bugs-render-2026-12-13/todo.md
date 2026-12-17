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
- [x] (user) Decide what to do about QA bug: End-with-quiz topic embeds an unrelated video (TDD: failing test first, then fix)
- [x] (user) Decide what to do about QA bug: Route diagram leaves Stop 1 as a dead end — layout, and whether to keep the Stop 3 to Depot return leg (TDD: failing test first, then fix)
- [x] (cmd) Keep the In progress chip off the course detail page's outline: `hide_status_chips` hides every status chip there (user feedback on screenshots/page-2026-12-14T19-18-42-377Z.png)

## 4. Documentation and pull request

- [x] (cmd) Run `/sdd:document` to run the project's documentation hooks
- [x] (cmd) In the django-panel-framework paired worktree, record in the package's `visual_checklist.md` the rule that a tab row with tabs past an edge fades that edge, the page never scrolls sideways at 375px and tab labels stay on one line; commit and `/xpkg:sync_pin` before the package is released (spec R1)
- [x] (cmd) `.claude/user-docs/config.md`: replace the line naming `freedom_ls/qa_helpers/fixtures/northside-*.png` with the demo organisations' logos now in `freedom_ls/dev_tools/fixtures/` and Your Brand's in `freedom_ls/qa_helpers/fixtures/` (spec "Documentation and downstream")
- [x] (cmd) `claude_plugins/fls-dev/resources/qa_data_helper.md`: give the R9 seeds' new identities (Your Brand and Northwind Logistics, `@yourbrand.test` people, the persona-map identities they now create) (spec "Documentation and downstream")
- [x] (cmd) `claude_plugins/fls-dev/skills/panel-framework/SKILL.md`: document the `ScopeConfig.refuse` hook as FLS uses it (`refuse_role_without_staff_member`, `RoleWithoutStaffMember`) and the tab-row edge fade (spec "Documentation and downstream")
- [x] (cmd) Upgrade notes: `course_minimal_toc.html` renames `hide_paused` to `hide_status_chips`, which also hides the In progress chip; a project that shadows `course_detail.html` passes the new name
- [x] Refresh the manual flow add-media-to-a-topic (affected by demo_content/functionality_demo_end_with_topic/1. topic/content.md)
- [x] Refresh the manual flow minimum-learning-time (affected by demo_content/functionality_demo_minimum_learning_time/course.md)
- [x] Refresh the manual flow resume-a-form (affected by freedom_ls/learner_interface/templates/learner_interface/partials/course_minimal_toc.html)
- [x] Refresh the manual flow quiz-declaration (affected by freedom_ls/learner_interface/templates/learner_interface/form_declaration.html)
- [x] Refresh the manual flow inactivity-auto-exit (affected by demo_content/functionality_demo_presence_rule/01. start-here/content.md)
- [x] (cmd) Run `/sdd:make_pr_quickly` to open the pull request
- [x] Decide whether continue-a-course needs /user-docs:document_flow (shares freedom_ls/learner_interface/templates/learner_interface/partials/course_minimal_toc.html)
- [x] Decide whether read-a-course-details-page needs /user-docs:document_flow (shares freedom_ls/learner_interface/templates/learner_interface/course_detail.html)
- [x] Decide whether retire-content needs /user-docs:document_flow (shares freedom_ls/content_engine/management/commands/content_save.py)
- [x] Decide whether follow-a-learners-progress needs /user-docs:document_flow (shares freedom_ls/educator_interface/scoping.py)
- [x] Decide whether educator-messaging-settings needs /user-docs:document_flow (shares freedom_ls/educator_interface/scoping.py)
- [x] Decide whether organisation-settings needs /user-docs:document_flow (shares freedom_ls/educator_interface/scoping.py)
- [x] Decide whether shuffle-a-quiz needs /user-docs:document_flow (shares claude_plugins/fls-content/validate/schema.py)
- [x] Decide whether draw-quiz-questions needs /user-docs:document_flow (shares claude_plugins/fls-content/validate/schema.py)
- [x] Decide whether quiz-time-limit needs /user-docs:document_flow (shares freedom_ls/learner_interface/static/learner_interface/js/alpine-components.js)
- [x] Decide whether quiz-pass-mark needs /user-docs:document_flow (shares claude_plugins/fls-content/validate/schema.py)
- [x] Decide whether quiz-attempt-limits needs /user-docs:document_flow (shares freedom_ls/learner_interface/static/learner_interface/js/alpine-components.js)
- [x] Decide whether open-a-quiz-attempt needs /user-docs:document_flow (shares freedom_ls/educator_interface/scoping.py)
- [x] Decide whether quiz-disturbance needs /user-docs:document_flow (shares docs/product/content-editing-workflow.md)
- [x] Decide whether deactivate-a-learner needs /user-docs:document_flow (shares freedom_ls/educator_interface/scoping.py)
- [x] Decide whether set-a-deadline-policy needs /user-docs:document_flow (shares docs/product/learner-experience.md)

## 5. Review

- [x] (cmd) Run `/sdd:review_pr` to review the pull request with `/review`, fix the findings and review again
- [x] (user) Review the code
- [x] (cmd) Run `/sdd:do_qa` to re-check after the review fixes
- [x] (cmd) Run `/sdd:qa_fix` to decide and fix what QA left open
- [x] (user) Decide what to do about QA bug: A relative deadline shows one day late for a learner east of the site's time zone — whether a deadline's day ends in the site's zone or the learner's, or the DemoDev site gets a local time zone (TDD: failing test first, then fix)

## 6. Cleanup

- [x] (user) Approve finishing the worktree
- [x] (cmd) Run `/sdd:finish_worktree` to close out the worktree, land it on main and remove the worktree
