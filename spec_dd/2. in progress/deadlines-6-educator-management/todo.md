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
- [x] (user) Decide whether the learner course page keeps deadlines split across three panels ("Pause and policy", "Deadlines", "Extensions"; the spec has one Deadlines panel, split because the framework refreshes a data table panel's table only), then ask for a merge or leave it
- [x] (cmd) Run `/sdd:do_qa` to execute the QA plan
- [x] (cmd) Run `/sdd:qa_fix` to decide and fix what QA left open
- [x] (user) Review the QA report and ask for any further fixes
- [x] (user) Decide what to do about QA bug: bulk Extend deadlines loses a Reason typed while the form refreshes; the cause is in django-panel-framework's bulk picker (whole-form re-render on change, Confirm posts stale hidden copies, focus jumps to Cancel), so the fix is a package change (TDD: failing test first, then fix)
- [x] (user) Decide what to do about QA bug: the cohort Courses tab shows an empty Deadlines column to staff without `view_deadlines`; the QA plan says no column, the implementation plan chose an always-declared empty column, so pick one and fix the code or the QA plan (TDD: failing test first, then fix)
- [x] (cmd) Reword the skip reasons in the extend dialogs so each reads as a sentence
- [x] (cmd) Hide Extend deadline and Pause course for a retired course on a learner's Registrations card
- [x] (cmd) Offer only Resume course and Revoke for a retired course on the learner course page

## 4. Documentation and pull request

- [x] (cmd) Run `/sdd:document` to run the project's documentation hooks
- [x] (cmd) Refresh the manual flow follow-a-learners-progress (affected by freedom_ls/educator_interface/panels/learner/learner_course.py)
- [x] (cmd) Refresh the manual flow deactivate-a-learner, step 13 on a phone (affected by freedom_ls/educator_interface/panels/learner/bulk_actions.py)
- [x] (cmd) Refresh the manual pages set-a-deadline-policy, about-educator-roles, about-custom-roles and about-audit-log-entries, by text
- [x] (cmd) Refresh the manual flows retire-content and restart-a-learners-course with /user-docs:document_flow
- [x] (cmd) Document change-a-learners-deadlines, pause-a-learners-course and set-deadlines-for-a-cohort with /user-docs:document_flow
- [x] (cmd) Update `claude_plugins/fls-dev/skills/educator-interface/SKILL.md`: Placement rows for Set deadline, Extend deadline, Revoke, Pause course, Resume course, Edit deadlines, Extend for cohort and bulk Extend deadlines; the learner course page's panel list (new `pause`, `deadlines` and `extensions` panels); the Courses tab link rule (links for `view_deadlines` holders); and the Visual checklist (spec "Documentation and downstream")
- [x] (cmd) Run `/sdd:make_pr_quickly` to open the pull request

## 5. Review

- [x] (cmd) Run `/sdd:review_pr` to review the pull request with `/review`, fix the findings and review again
- [x] (user) Review the code
- [x] (cmd) Run `/sdd:do_qa` again, to re-check after the review fixes

## 6. Cleanup

- [ ] (user) Approve finishing the worktree
- [ ] (cmd) Run `/sdd:finish_worktree` to close out the worktree, land it on main and remove the worktree
