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
- [x] (user) Decide whether a cohort admin's learner History may cost 44 fixed queries against an organisation admin's 13 (its test in `panels/audit_log/test_config.py` only checks the count does not grow with rows), then accept it or ask for the repeated permission lookups in `LearnerHistoryPanel` to be cut
- [x] (user) Decide which column gives up width so Learner tables fit their card at 1280px (ordinary 31-33 character emails are cut and a cohort's Remove column sits off the card; a quick fix adding an FLS `min-w-96` to the learner column and capping Courses at `max-w-32` was reverted because the plan wants no FLS classes and it cut course titles to 'QA Progress Cour…'), then fix QA bug B1 (TDD: failing test first, then fix)
- [x] (user) Decide whether a ~30-character email must show whole on 375px learner cards (today it is cut; the spec asks only for 1024 and 1280), then either change the card layout or correct the QA plan's Test 1 step 4 (QA bug B2)

## 4. Documentation and pull request

- [x] (cmd) Run `/sdd:document` to run the project's documentation hooks
- [x] (cmd) Run `/sdd:document`: In the paired django-panel-framework worktree, add a `CHANGELOG.md` entry for the person-cell minimum width, and describe it where `claude_plugins/panel-framework/skills/tables-and-filters/SKILL.md` covers person columns (spec: Documentation and downstream)
- [x] (cmd) Run `/sdd:document`: In `claude_plugins/fls-dev/skills/educator-interface/SKILL.md`, replace l.62 ("A failed quiz counts: the course still reads 'Not started'") with the new rule, and say in the History section that a cohort admin reads a learner's History filtered to their cohorts (spec: Documentation and downstream)
- [x] (cmd) Run `/sdd:document`: In `spec_dd/1. next/user-manual-bugs-educator-messaging-settings-2026-12-12/idea.md`, mark the Learners-table truncation entry as fixed by this spec (spec: Documentation and downstream) — no longer applicable (user decision)
- [x] (cmd) Run `/sdd:document`: In `spec_dd/1. next/roadmap.md` (~l.96), drop the note saying to cut this spec, since the user decided not to cut it (spec: Documentation and downstream)
- [x] (cmd) Run `/sdd:make_pr_quickly` to open the pull request
- [x] Refresh the manual flow follow-a-learners-progress (affected by freedom_ls/reports/statuses.py)
- [x] Refresh the manual flow open-a-quiz-attempt (affected by freedom_ls/educator_interface/panels/learner/data_tables.py)
- [x] Refresh the manual flow read-a-learners-history (affected by freedom_ls/educator_interface/panels/learner/data_table_panels.py)
- [x] (user) Decide whether retire-content needs /user-docs:document_flow (shares freedom_ls/reports/gather.py) — not re-run
- [x] (user) Decide whether deactivate-a-learner needs /user-docs:document_flow (shares freedom_ls/educator_interface/panels/learner/data_tables.py) — re-run
- [x] (user) Decide whether moderate-a-quiz-mark needs /user-docs:document_flow (shares freedom_ls/educator_interface/panels/learner/data_tables.py) — re-run
- [x] (user) Decide whether navigate-to-educator-interface needs /user-docs:document_flow (shares freedom_ls/educator_interface/panels/dashboard/panels.py) — re-run
- [x] (user) Decide whether open-a-cohort-report needs /user-docs:document_flow (shares freedom_ls/educator_interface/templates/educator_interface/panels/cohort_report_body_region.html) — re-run
- [x] (user) Decide whether restart-a-learners-course needs /user-docs:document_flow (shares freedom_ls/educator_interface/templates/educator_interface/panels/learner_courses.html) — not re-run
- [x] (user) Decide whether quiz-disturbance needs /user-docs:document_flow (shares freedom_ls/educator_interface/templates/educator_interface/panels/learner_courses.html) — not re-run
- [x] (user) Decide whether review-a-quiz-attempt needs /user-docs:document_flow (shares freedom_ls/educator_interface/templates/educator_interface/data-table-cells/learner_courses.html) — re-run
- [x] (user) Decide whether minimum-learning-time needs /user-docs:document_flow (shares freedom_ls/educator_interface/templates/educator_interface/panels/learner_courses.html) — not re-run
- [x] (user) Decide whether question-bank-access needs /user-docs:document_flow (shares freedom_ls/educator_interface/templates/educator_interface/panels/cohort_report_body_region.html) — not re-run
- [x] Refresh the manual flow navigate-to-educator-interface (affected by freedom_ls/educator_interface/panels/dashboard/panels.py)
- [x] Refresh the manual flow open-a-cohort-report (affected by freedom_ls/educator_interface/templates/educator_interface/panels/cohort_report_body_region.html)
- [x] Refresh the manual flow review-a-quiz-attempt (affected by freedom_ls/educator_interface/templates/educator_interface/data-table-cells/learner_courses.html)
- [x] Refresh the manual flow moderate-a-quiz-mark (affected by freedom_ls/educator_interface/panels/learner/data_tables.py)
- [x] Refresh the manual flow deactivate-a-learner (affected by freedom_ls/educator_interface/panels/learner/data_tables.py)

## 5. Review

- [x] (cmd) Run `/sdd:review_pr` to review the pull request with `/review`, fix the findings and review again
- [x] (user) Review the code
- [x] (cmd) Run `/sdd:do_qa` again, to re-check after the review fixes

## 6. Cleanup

- [x] (user) Decide what to do about the django-panel-framework tag `v0.18.1` in /home/sheena/workspace/software_factory/django-panel-framework.git/main: it was pushed on commit 2ea12fb, three scoped-interface commits past the release commit d85fd26 (another process fast-forwarded `panel-framework-scoped-interface` onto `main` while the release's consumer suite ran), then re-run `/sdd:finish_worktree` — pin FLS to the newest release tag on the package's main (v0.19.0); never move a pushed tag
- [x] (user) Approve finishing the worktree
- [x] (cmd) Run `/sdd:finish_worktree` to close out the worktree, land it on main and remove the worktree
</content>
