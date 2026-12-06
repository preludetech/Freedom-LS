# SDD Todo

Checklist for taking this spec from idea to merged PR. Commands tick their own item; you tick
`(user)` items. See `claude_plugins/sdd/commands/README.md`.

## 1. Spec

- [x] (cmd) Run `/sdd:spec_from_idea` to research the idea and write the spec
- [x] (user) Decide what to change after reading upstream_change_review.md, then edit the idea, spec or plan it names
- [ ] (user) Review the spec and edit where needed; after substantial hand edits, run `/sdd:spec_review`

## 2. Plan

- [x] (cmd) Run `/sdd:plan_from_spec` to generate the implementation plan and QA plan
- [ ] (user) Review both plans and edit where needed

## 3. Implementation and QA

- [x] (cmd) Run `/sdd:implement_plan` to execute the implementation plan
- [x] (cmd) Run `/sdd:do_qa` to execute the QA plan
- [x] (cmd) Run `/sdd:qa_fix` to decide and fix what QA left open
- [ ] (user) Review the code and the QA report
- [x] (user) Decide whether to fix the learner dashboard query bound on main: `test_dashboard_queries_stay_within_a_fixed_bound` (freedom_ls/learner_interface/tests/views/test_course_revision.py) counts 63 queries on main too, so this branch raised `DASHBOARD_QUERIES` from 60 to 63; then either cut the queries on main or keep 63
- [x] (user) Decide how downstream projects get the drf-spectacular enum override: this branch added `SPECTACULAR_SETTINGS['ENUM_NAME_OVERRIDES']` (`RegistrationKindEnum` -> `freedom_ls.learner_progress.api.REGISTRATION_KINDS`) to `config/settings_base.py`, which projects installing FLS do not inherit; then either keep it in settings and record it in the upgrade notes, or move the fix into FLS code
- [x] (user) Decide whether the Courses tab should show a Closed date for a cohort run whose restart registration was later deactivated: today `closed_at` comes from the following restart registration, which is not in the tab's list when inactive, so Closed renders '-' (freedom_ls/reports/gather.py, run label builder); then either load the closing restart registration or accept '-'
- [x] (user) Decide whether resuming an earlier run with no open pause should be refused: `resume_course` (freedom_ls/deadlines/actions.py) returns before the earlier-run check when nothing is paused, so it is a silent no-op rather than 'This course was restarted.'; then either move the check first or keep the no-op
- [x] (user) Decide what to do about QA bug: an earlier run's quiz attempt cannot be opened, the attempt quick view and review page answer 404 for an earlier run's sitting; decide how earlier-run sittings are scoped (organisation and cohort visibility) before the attempt views return them (TDD: failing test first, then fix)
- [x] (user) Decide whether a learner's own deadline override carries to the restart run: the plan copies the registration deadline config and turns cohort overrides into learner overrides, but leaves the earlier run's LearnerDeadlineOverride rows behind, while QA test 11.1 expects a learner's 30-day relative deadline to carry; then either copy learner overrides in carry_deadline_config_on_restart (freedom_ls/deadlines/signals.py) or correct QA test 11.1

## 4. Documentation and pull request

- [x] (cmd) Run `/sdd:document` to run the project's documentation hooks
- [x] (cmd) In `claude_plugins/fls-dev/skills/domain-glossary/SKILL.md`: add `restarted` to the verb table, add the spec's Terminology terms (run, restart registration, superseded, closed for the learner, earlier run / current run, run number), and say `LearnerCourseRegistration` is keyed `(site, learner, course)` among non-superseded rows (spec, "Documentation and downstream")
- [x] (cmd) In `claude_plugins/fls-dev/skills/educator-interface/SKILL.md`: the Courses tab's table has a Restart course action on each current run's row, a row per earlier run and a section per run; add the Restart course row to the Placement table (spec, "Documentation and downstream")
- [x] (cmd) In `claude_plugins/fls-dev/skills/panel-framework/SKILL.md`: the tone rule gains the irreversible, non-deleting confirm (`error`, as Restart uses) (spec, "Documentation and downstream")
- [x] (cmd) In `freedom_ls/audit_log/README.md`: add the `registration.restarted` action row (spec, "Audit log, webhook and notification registries" and "Documentation and downstream")
- [x] (cmd) In `spec_dd/1. next/learner-interface-features-2-test-out/idea.md`, open question 7: record spec Decisions 1 and 2, and that line 40 ("A learner has one individual registration per course") no longer holds (spec, "Documentation and downstream")
- [x] (cmd) In the ideas `spec_dd/1. next/deadlines-4-learner-self-pause`, `-5-reminders`, `-6-educator-management`, `-7-educator-at-risk` and `sacaa-compliance-assessment-controls-6-minimum-learning-time`: add one line each saying its readers skip earlier runs through the `learner_progress` helper (spec, "Documentation and downstream")
- [x] (cmd) Run `/sdd:make_pr_quickly` to open the pull request
- [x] (cmd) Rebase onto main: main moved quiz results off the learner Courses tab onto the learner course page; an earlier run's row links to its own learner course page, which now opens for an earlier run's record (read-only)

## 5. Cleanup

- [ ] (cmd) Run `/sdd:finish_worktree` to close out the worktree, land it on main and remove the worktree
