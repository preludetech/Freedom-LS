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
- [ ] (user) Review the QA report and ask for any further fixes
- [x] (user) Decide what to do about QA bug: End-with-quiz topic embeds an unrelated video (TDD: failing test first, then fix)
- [x] (user) Decide what to do about QA bug: Route diagram leaves Stop 1 as a dead end — layout, and whether to keep the Stop 3 to Depot return leg (TDD: failing test first, then fix)
- [x] (cmd) Keep the In progress chip off the course detail page's outline: `hide_status_chips` hides every status chip there (user feedback on screenshots/page-2026-12-14T19-18-42-377Z.png)

## 4. Documentation and pull request

- [ ] (cmd) Run `/sdd:document` to run the project's documentation hooks
- [ ] (cmd) In the django-panel-framework paired worktree, record in the package's `visual_checklist.md` the rule that a tab row with tabs past an edge fades that edge, the page never scrolls sideways at 375px and tab labels stay on one line; commit and `/xpkg:sync_pin` before the package is released (spec R1)
- [ ] (cmd) `.claude/user-docs/config.md`: replace the line naming `freedom_ls/qa_helpers/fixtures/northside-*.png` with the demo organisations' logos now in `freedom_ls/dev_tools/fixtures/` and Your Brand's in `freedom_ls/qa_helpers/fixtures/` (spec "Documentation and downstream")
- [ ] (cmd) `claude_plugins/fls-dev/resources/qa_data_helper.md`: give the R9 seeds' new identities (Your Brand and Northwind Logistics, `@yourbrand.test` people, the persona-map identities they now create) (spec "Documentation and downstream")
- [ ] (cmd) `claude_plugins/fls-dev/skills/panel-framework/SKILL.md`: document the `ScopeConfig.refuse` hook as FLS uses it (`refuse_role_without_staff_member`, `RoleWithoutStaffMember`) and the tab-row edge fade (spec "Documentation and downstream")
- [ ] (cmd) Upgrade notes: `course_minimal_toc.html` renames `hide_paused` to `hide_status_chips`, which also hides the In progress chip; a project that shadows `course_detail.html` passes the new name
- [ ] (cmd) Run `/sdd:make_pr_quickly` to open the pull request

## 5. Review

- [ ] (cmd) Run `/sdd:review_pr` to review the pull request with `/review`, fix the findings and review again
- [ ] (user) Review the code
- [x] (cmd) Run `/sdd:do_qa` to re-check after the review fixes
- [ ] (cmd) Run `/sdd:qa_fix` to decide and fix what QA left open
- [ ] (user) Decide what to do about QA bug: A relative deadline shows one day late for a learner east of the site's time zone — whether a deadline's day ends in the site's zone or the learner's, or the DemoDev site gets a local time zone (TDD: failing test first, then fix)

## 6. Cleanup

- [ ] (user) Approve finishing the worktree
- [ ] (cmd) Run `/sdd:finish_worktree` to close out the worktree, land it on main and remove the worktree
