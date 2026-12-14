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
- [ ] (cmd) Run `/sdd:do_qa` to execute the QA plan
- [ ] (cmd) Run `/sdd:qa_fix` to decide and fix what QA left open
- [ ] (user) Review the QA report and ask for any further fixes
- [ ] (user) Decide whether a cohort admin's learner History may cost 44 fixed queries against an organisation admin's 13 (its test in `panels/audit_log/test_config.py` only checks the count does not grow with rows), then accept it or ask for the repeated permission lookups in `LearnerHistoryPanel` to be cut

## 4. Documentation and pull request

- [ ] (cmd) Run `/sdd:document` to run the project's documentation hooks
- [ ] (cmd) Run `/sdd:document`: In the paired django-panel-framework worktree, add a `CHANGELOG.md` entry for the person-cell minimum width, and describe it where `claude_plugins/panel-framework/skills/tables-and-filters/SKILL.md` covers person columns (spec: Documentation and downstream)
- [ ] (cmd) Run `/sdd:document`: In `claude_plugins/fls-dev/skills/educator-interface/SKILL.md`, replace l.62 ("A failed quiz counts: the course still reads 'Not started'") with the new rule, and say in the History section that a cohort admin reads a learner's History filtered to their cohorts (spec: Documentation and downstream)
- [ ] (cmd) Run `/sdd:document`: In `spec_dd/1. next/user-manual-bugs-educator-messaging-settings-2026-12-12/idea.md`, mark the Learners-table truncation entry as fixed by this spec (spec: Documentation and downstream)
- [ ] (cmd) Run `/sdd:document`: In `spec_dd/1. next/roadmap.md` (~l.96), drop the note saying to cut this spec, since the user decided not to cut it (spec: Documentation and downstream)
- [ ] (cmd) Run `/sdd:make_pr_quickly` to open the pull request

## 5. Review

- [ ] (cmd) Run `/sdd:review_pr` to review the pull request with `/review`, fix the findings and review again
- [ ] (user) Review the code
- [ ] (cmd) Run `/sdd:do_qa` again, to re-check after the review fixes

## 6. Cleanup

- [ ] (user) Approve finishing the worktree
- [ ] (cmd) Run `/sdd:finish_worktree` to close out the worktree, land it on main and remove the worktree
</content>
