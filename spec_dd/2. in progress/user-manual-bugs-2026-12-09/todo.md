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
- [x] (cmd) Run `/sdd:qa_fix` to decide and fix what QA left open
- [x] (cmd) `qa_create_fresh_course_learners` first run: not a failure, a stray traceback. Cause: `_register` used `get_or_create`, whose create runs inside its `except DoesNotExist` block, so the registration's on-commit hooks (webhook task) fired there and Django's task logger attached the live exception: `Traceback ... query.py get_or_create ... LearnerCourseRegistration.DoesNotExist: LearnerCourseRegistration matching query does not exist.` (exit 0). The receivers are correct and untouched. Fix: `_register` does filter().first() then create().
- [ ] (user) Review the code and the QA report
- [x] (user) Decide where the Learning time panel puts a course part row when none of the part's topics has recorded time: it now goes after all topic rows, while the plan wanted its place in course order (needs a course-order list on `LearnerCourseDetail`); then keep it or file the change
- [x] (user) Decide whether to add `Bash(uv sync --directory *)` and `Bash(git -C * submodule status*)` to `.claude/settings.json`: the full suite fails 3 tests in `tests/test_update_concrete_projects.py` on main itself (this branch touches none of the files they read); then fix it on main
- [x] (cmd) `freedom_ls/reports/gather.py` `_part_learning_times`: a part's learning time on the educator Learning time panel counts its retired placements too, matching `part_learning_seconds` (code review of PR 320)
- [x] (cmd) `freedom_ls/learner_interface/utils.py` `reached_entry`: a failed quiz with no attempts left is never the dashboard's Next up, the Continue target or the locked-item redirect target; `get_course_index` rows carry `out_of_attempts` (code review of PR 320)

## 4. Documentation and pull request

- [x] (cmd) Run `/sdd:document` to run the project's documentation hooks
- [x] (cmd) Refresh the manual flow continue-a-course (affected by freedom_ls/learner_interface/views.py)
- [x] (cmd) Refresh the manual flow open-a-course (affected by freedom_ls/learner_interface/templates/learner_interface/course_detail.html)
- [x] (cmd) Refresh the manual flow read-a-course-details-page (affected by freedom_ls/learner_interface/templates/learner_interface/course_detail.html)
- [x] (cmd) Refresh the manual flow minimum-learning-time (affected by freedom_ls/educator_interface/panels/learner/learner_course.py)
- [x] (cmd) Refresh the manual flow set-a-deadline-policy (affected by freedom_ls/deadlines/admin.py)
- [x] (cmd) `docs/product/learner-experience.md` "Sequential Item Unlock" (~line 260): say a learner who opens a locked item lands on the item they should be working on, with a notice "{item} is locked. Finish the items before it first. You're on {item}." (spec R2 Docs)
- [x] (cmd) `docs/product/learner-experience.md` "Progress-aware CTA (already-registered learners)" (~line 141): say the acquisition copy is for visitors who aren't registered (spec R4)
- [x] (cmd) `docs/product/reports.md` (~line 9) and `docs/user_manual/reference/about-learner-progress-and-at-risk-flags.md` (~line 87): say a sitting ended by a course restart doesn't count toward "Failed most recent quiz" (spec R5)
- [x] (cmd) `docs/product/educator-interface.md` (learner course page) and `claude_plugins/fls-dev/skills/educator-interface/SKILL.md` (Learning time bullet and its Visual checklist line): the Learning time panel has a row per course part with a minimum, before that part's topics; first column "Item", footer counts items (spec R6)
- [x] (cmd) `docs/product/learner-experience.md` "Quiz Feedback" "Incorrect answers" bullet (~line 336): with `quiz_show_incorrect` on, each wrong question shows the learner's answer and the correct one under **Correct answer**, no separate setting; "Minimum Learning Time" (~lines 310-314): a quiz that is the last item of a course part can't be started until the part's minimum is met, on top of its own minimum (spec R8; the `content-editing-workflow.md` line is already fixed on main)
- [x] (cmd) Run `/sdd:make_pr_quickly` to open the pull request

## 5. Cleanup

- [ ] (cmd) Run `/sdd:finish_worktree` to close out the worktree, land it on main and remove the worktree
