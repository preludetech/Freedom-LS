# SDD Todo

Checklist for taking this spec from idea to merged PR. Commands tick their own item; you tick
`(user)` items. See `claude_plugins/sdd/commands/README.md`.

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
- [ ] (user) Review the code and the QA report
- [ ] (user) Decide whether to fix freedom_ls/educator_interface/tests/panels/learner/test_quiz_attempt.py::test_the_quick_view_stays_under_its_query_bound, which fails on main and on this branch when run on its own (30 queries against a bound of 29) but passes in the full suite; if so, fix it on main with /sdd:hotfix
- [ ] (user) Decide what to do about QA bug: opening the quiz after a sign-out or the sweep ends a sitting shows the start page, not the results page (TDD: failing test first, then fix)
- [ ] (user) Decide whether the quiz item page sends the learner to results once after a disturbance (needs a 'results seen' marker and a migration) or on every visit until a new sitting starts, then fix the quiz item view to match
- [ ] (user) Decide what to do about QA bug: the cohort report's Quiz confusions counts answers from disturbed_fail sittings whose marks are not counted (TDD: failing test first, then fix)
- [ ] (user) Decide whether disturbed_fail sittings feed the cohort report's Quiz confusions statistics, then exclude them in reports/gather.py if not

## 4. Documentation and pull request

- [ ] (cmd) Run `/sdd:document` to run the project's documentation hooks
- [ ] (cmd) In `claude_plugins/fls-dev/skills/domain-glossary/SKILL.md`, add rows for disturbance rule, effective disturbance rule, disturbance and away (the away row says it is not an auto exit), and extend the **interaction** row to say the clock is also stamped on the course form attempt, from the spec's 'Documentation and downstream' section
- [ ] (cmd) Run `/sdd:make_pr_quickly` to open the pull request

## 5. Cleanup

- [ ] (cmd) Run `/sdd:finish_worktree` to close out the worktree, land it on main and remove the worktree
