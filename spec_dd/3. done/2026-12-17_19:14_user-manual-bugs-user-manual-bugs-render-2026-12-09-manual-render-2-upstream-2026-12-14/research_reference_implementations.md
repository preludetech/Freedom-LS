# Research: reference implementations

Paths below are relative to `freedom_ls/qa_helpers/` unless noted. "12-13" means the worktree
`/home/sheena/workspace/lms/freedom-ls-worktrees/user-manual-bugs-render-2026-12-13`. This
spec's worktree still holds the old seed: `qa_create_retire_walkthrough_scenario.py` lines 8, 15,
70-71, 77, 87 use `qa-retire-a@example.com`, `qa-cohort-1@example.com` and similar.

## Key finding: 12-13 fixes bugs 2 and 3 but still retires nothing

- 12-13's `management/commands/qa_create_retire_walkthrough_scenario.py` is a full rewrite. It
  uses Your Brand (line 223), `@yourbrand.test` emails (lines 85-88, 101-125), cohort "Warehouse
  Induction Retire Review" (line 71), and finds demo content by uuid (lines 73-82).
- Its docstring says it runs "BEFORE the tester retires anything". It creates learners and
  sittings but never calls a retire step. It also reads retired rows and tolerates them
  (`_placements`, `_sit_quiz_before_retirement`). So bug 1 (the seed retires nothing) is still
  open there. Whether a retired course, topic and question exist on a fresh database depends
  on the demo content loader having already retired some.
- 12-13's `management/commands/qa_create_retired_content_scenario.py` is unchanged from main. It
  still has "QA Retire Cohort" (line 76), `qa.retire.a@example.com` (lines 101, 111), name
  "Retire A/B" (line 297), and `seed_organisation(site, None)` (line 261, the default
  organisation, not Your Brand). The walkthrough imports helpers from it (lines 59-67).
  This spec's scope covers moving this file to Your Brand and `@yourbrand.test`.
- 12-13's test `tests/management/commands/test_qa_create_retire_walkthrough_scenario.py` is the
  pattern for this spec's tests. It builds minimal content with factories, runs the command
  twice, and asserts one row per person, Your Brand ownership (lines 155-164) and
  `identities_that_read_as_test_data(...) == []` (lines 167-172, from `tests/seed_identity.py`).

## Best in-repo pattern per need

| Need | Pattern to copy | Where |
|---|---|---|
| Retire a course | `retire(row)` helper: one queryset `update(retired_at=stamp, updated_at=stamp)` with no `save()`, as a content save does. Registrations on a retired course are written with the factory (no `clean()`) | `freedom_ls/tests/retire.py:8-14` (in 12-13 and presumably main). Registration: `qa_create_retired_content_scenario.py:290-293` |
| Retire a topic | The same `retire()`. Content save's own rule is `_retire_missing`, lines 2040-2050 of `freedom_ls/content_engine/management/commands/content_save.py`. No existing QA seed retires a topic directly; the walkthrough only completes one (`_complete_topic`, `qa_create_retired_content_scenario.py:152-162`) | |
| Retire a quiz question | `question.retired_at = timezone.now(); question.save(update_fields=["retired_at"])` after the sitting is taken | `qa_create_attempt_review_scenario.py:737-741` and `qa_create_version_line_scenario.py:237-240` (there inside `transaction.atomic()`, followed by a revision). Prefer `retire()` so `updated_at` moves too |
| Record learner work before retirement | Two options. (a) Order the steps: sit and complete first, retire after (`qa_create_attempt_review_scenario.py:727-741`, `qa_create_version_line_scenario.py:226-239`). (b) When content is already retired, `_sit_quiz_before_retirement`: in one transaction un-retire the form's pages, questions and options, answer and `complete()`, then restore the original `retired_at` values | (b) `qa_create_retired_content_scenario.py:183-257`. Reuse the helper; do not rewrite it. Option (a) is simpler for a seed that does its own retiring: complete topics (`_complete_topic`, lines 152-162) and the quiz sitting, then retire |
| Backdate learner work | `_sit(..., started_days_ago=N)` in the attempt-review seed. Dates are not backdated in the retired seeds, so `complete_time = timezone.now()` today. If the manual needs work visibly older than the retirement stamp, retire with `retire(row, at=timezone.now())` after work. Never retire with a stamp earlier than the work | `qa_create_attempt_review_scenario.py:727-736`; `freedom_ls/tests/retire.py:8` (`at=` parameter) |
| Idempotent lookups | Check-then-create, or `get_or_create`: `_get_or_create_cohort` filtered by name, site and organisation (12-13 walkthrough lines 151-159); `_register` and `_register_cohort`/`_add_member` check existence before the factory (`qa_create_multiselect_quiz_scoring.py:264-280, 367-383`); `_get_or_create_user` resets password to the email and re-verifies the address (lines 137-167); completed sittings are returned as they are (`_complete_quiz_attempt` lines 316-320; `_sit_quiz_before_retirement` lines 215-217). `retire()` is idempotent only if guarded: filter `retired_at__isnull=True`, as content save does (line 2043) | |
| Find demo content by uuid | Pin uuids in constants and look up by id with `_base_manager`, so titles and retired state do not matter | 12-13 walkthrough lines 73-82, 128-148 |
| Your Brand ownership | `ensure_your_brand_organisation(site)` returns the org with logo and bio, slug `your-brand`, fields filled only when empty. Pass `organisation=` to `_register(...)`, `CohortFactory(..., organisation=...)`; `_add_member` already uses `cohort.organisation` | `your_brand.py:22-35`; 12-13 walkthrough lines 162-181, 223-231. 30 files in `qa_helpers` already use `ensure_your_brand_organisation` or `yourbrand.test`; `qa_create_course_restart_scenario.py` (12 hits) and `qa_create_attempt_review_scenario.py` (7) are mid-size examples |
| `@yourbrand.test` emails | Realistic first.last@yourbrand.test, password equals the email, names real-looking (Zodwa Mthembu, Yusuf Karim, Ingrid Olsen, Hugo Lambert). Guarded by `tests/seed_identity.py` `identities_that_read_as_test_data`. The persona map (`qa_apply_persona_map`) has no line for them, so keep the seed's own emails final and add no persona-map entry | 12-13 walkthrough lines 85-125; its test lines 167-172 |

## Recommended approach for this spec

1. Rebase on 12-13 and take its walkthrough file as the base.
2. Add a "retire" step to the walkthrough that runs after the learner work: the course, one topic
   and one quiz question. Use `freedom_ls/tests/retire.py` semantics (stamp `retired_at` and
   `updated_at`; guard on `retired_at__isnull=True`) inside `transaction.atomic()`. Check whether
   `freedom_ls/tests/retire.py` may be imported from a management command, since it lives in
   the tests package; if not, copy its three lines locally.
3. Choose the retired course, topic and question from the uuid constants. Do not retire items
   the walkthrough still needs live (the flow's author step "retire-course-content.md" has the
   tester retire things by content save; keep at least one live item for that step unless the
   flow is changed).
4. Since 12-13 only reads retired state, a re-run on a database where content save already
   retired the same rows must stay a no-op. The `retire()` guard and `_sit_quiz_before_retirement`
   cover that.
5. Bring `qa_create_retired_content_scenario` to Your Brand and `@yourbrand.test` with named
   people and a cohort name that suits the manual. Its helpers are imported by the walkthrough,
   so change constants (cohort name, emails, names) and the org lookup
   (`_get_or_create_cohort`, line 260) together, and update its dependants.

## Outside the repo

Reference findings are brief. The searches covered the docs, not source code.

- **Moodle.** Seeding is done by the developer-only test course generator: `php
  admin/tool/generator/cli/maketestcourse.php --shortname=SIZE_S --size=S`. It builds sized
  synthetic courses for performance testing and does not model retirement or learner history
  ([Test course generator](https://docs.moodle.org/403/en/Test_course_generator),
  [moodledev.io generator](https://moodledev.io/general/development/tools/generator)). Hidden
  courses are a visibility flag: scheduled backups skip them by default
  ([MDL-25454](https://tracker-old.moodle.org/browse/MDL-25454)); restores can change
  hidden-state ([MDL-72692](https://tracker-old.moodle.org/browse/MDL-72692)). I did not
  confirm Moodle's hidden-question behaviour for quizzes with attempts from these results.
- **Open edX.** Retirement is date-driven: after the course end date the course is "archived".
  Learners can still see it and view most material but cannot submit graded work, and Studio
  moves it to an Archived Courses tab
  ([edX support](https://support.edx.org/hc/en-us/articles/207201017-Can-I-continue-after-the-end-date-What-is-an-archive-),
  [edunext docs](https://public.docs.edunext.co/en/latest/external/course_instructors/course_eol/archived_course.html)).
  Learner state stays; the course is not removed. I found nothing on a demo-data seeding tool.
- **Canvas.** "Conclude" a course: read-only for staff and students; students keep access to
  materials, submissions and grades; the course moves to Past Enrollments; instructors can
  un-conclude ([Harvard policy](https://canvas.gse.harvard.edu/resource/canvas-course-conclusion-policy),
  [Iowa State](https://celt.iastate.edu/learning-teaching-technology/course-conclusion-in-canvas),
  [IIT](https://www.iit.edu/cli/canvas/managing-your-course/post-semester-course-access-and-management)).
  No demo-seeding finding.

**Take-away.** All three keep learner history and hide or lock the content by a flag or date,
which matches this project's `retired_at` on content with learner rows left in place. None gives
a seeding pattern to copy. The in-repo seeds are the reference; the "work first, retire after"
order matches how the outside systems get there in real use (learners work while the course is
live, then it is concluded or archived).

status: ok
