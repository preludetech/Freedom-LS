---
name: reference-report-fixture-commands
description: qa_create_report_course / qa_create_report_cohort / qa_create_report_fixtures — the ten-fixture cohort-progress-report QA matrix, and the four gotchas that make scored fixtures work
metadata:
  type: reference
---

Three commands build the browser-QA data for the cohort progress report
(`<Spec root>/3_done/2026-08-21_20:12_basic_reports/3a. report_generation_qa/frontend_qa_report_generation.md`).
All idempotent, all default to
`--site-name DemoDev`, all logins follow password == email.

## `qa_create_report_fixtures` — the one you normally run

`uv run manage.py qa_create_report_fixtures [--reset] [--only <key>] [--long-course-quizzes N]`

Builds the whole matrix in one process by importing `build_report_course` and
`build_report_cohort` from the two builders (it does not shell out).

Fixture keys → cohort names: `empty-cohort` (0 learners), `no-registrations` (5, no
`CohortCourseRegistration`), `tiny-cohort-short-course` (3), `small-cohort-medium-course` (9),
`standard-cohort-medium-course` (9), `large-cohort-medium-course` (25),
`xl-cohort-long-course` (40, 18 flagged), `two-course-cohort` (9, one inactive registration),
`no-progress-cohort` (9, zero rows), `blank-answer-cohort` (9), `no-pass-mark-cohort` (9). Cohort
names are `QA Report <Something> Cohort`; learners are `qa-report-<prefix>-NN@email.com`.

Courses: `qa-report-{short,medium,long,nopass,second,blank}-course` — 4/12/30/12/8/2 items with
1/4/12/4/2/2 quizzes. `--reset` deletes only the fixture cohorts and their `qa-report-*` learners.

Also seeds `qa-report-educator@email.com` (guardian `view_cohort` on every fixture cohort) and
`qa-report-restricted@email.com` (`is_staff`, all `GeneratedReport` model perms, `view_cohort` on
*QA Report Standard Cohort* only — cohort A for the permission checks). Model-level
`learner_management.view_cohort` is deliberately NOT granted: guardian returns every object to a
user holding the global perm, which would defeat object-level scoping.

### `blank-answer-cohort` — the "Not answered" wrong-answer row (QA 2.12)

*QA Report Blank Answer Cohort*, prefix `qa-report-blank`, on `qa-report-blank-course`. Three moving
parts, all needed together:

1. `build_report_course(..., optional_last_question=True)` clears `required` on each quiz's LAST
   question (order `question_count - 1`, so a `checkboxes` one). The `_ensure_questions` re-run pass
   rewrites `required` on existing questions, the way the pass mark is rewritten.
2. `_choose_options()` in the cohort builder returns `[]` for a question the learner should miss
   when `not question.required` — an optional question is the only one a learner can genuinely
   submit blank (`form_fill_page` 422s on a required one).
3. `_complete_attempt()` writes **no** `QuestionAnswer` row when the chosen list is empty, matching
   what `save_answers` does in the browser. `compute_quiz_scores()` still counts the question toward
   `max_score`, so the score is identical either way.

The course is **2 items / 2 quizzes and no topics on purpose**: the completion ladder only gives the
lower rungs the first slot or two, and `quiz_positions()` centres the quizzes, so a course that
*opens* on a quiz is the only way most of the cohort reaches one. Yields 4 "Not answered" rows
across 4 learners, mixed into tables that also carry ordinary chip rows.

## `qa_create_report_course`

`--course-key <key> --num-items N --num-quizzes Q [--questions-per-quiz n] [--big-quiz-questions n]
[--pass-percentage 50] [--no-pass-mark-quiz]`

Standalone course; quizzes evenly interleaved among topics. Additive — raising `--num-quizzes`
appends quizzes and re-lays the course out, which is how the QA 7 landscape column budget is dialled
up. `--no-pass-mark-quiz` unsets the **first** quiz's pass mark (first, not last, so most of the
cohort actually reaches it). `--big-quiz-questions >10` on the first quiz is what makes the report's
"showing worst 10 of N" confusion cap disclosure appear.

## `qa_create_report_cohort`

`--cohort-name "<name>" --num-learners N [--course-slug ...] [--inactive-course-slug ...]
[--num-flagged F] [--no-progress] [--email-prefix ...] [--educator-email ...]`

Learners are spread across a completion ladder stretched across the *unflagged* learners
(opened-nothing-completed / 20 / 40 / 60 / 80 / 100%). `--num-flagged` cycles the three base at-risk
rules: no rows at all (`no_activity`), stopping on a failed pass-marked quiz (`failed_latest_quiz`),
and activity backdated 30 days (`inactive`). The highest-progress learner gets **three** completed
attempts at the first quiz, all wrong on the same question — the QA 5.6 per-attempt vs first-attempt
cross-check.

## Gotchas confirmed

- **Auto timestamps.** `FormProgress.start_time` is `auto_now_add` and `complete()` stamps
  `completed_time` with `now()`. Backdating must be a follow-up
  `FormProgress.objects.filter(pk=...).update(start_time=..., completed_time=...)`; assigning before
  save is silently overwritten. Same for `TopicProgress.complete_time` if you rely on `save()`.
- **CourseProgress site NOT NULL.** Completing a Topic or Form fires
  `update_course_progress_on_completion`, which calls `CourseProgress.objects.update_or_create()`
  *without* a site → `NotNullViolation`. Pre-create the row with `site=` first. See
  [[reference_completing_a_course]].
- **`children()` memoization.** Write every `ContentCollectionItem` link before the first
  `viewable_items()` read on that Course instance, or the count comes back stale. See
  [[reference_course_access_types_command]].
- **`TopicProgress` is `unique_together(user, topic)`.** A Topic shared between two fixture courses
  leaks one course's completion into the other's percentages, so each QA course owns its own topics
  (slugs carry the course key).

## Report-data facts these fixtures are tuned to (`freedom_ls/reports/gather.py`)

- Completion is recomputed from `TopicProgress.complete_time` / `FormProgress.completed_time`;
  `CourseProgress.progress_percentage` is never read by the report.
- A quiz cell needs `completed_time` AND `scores` — a bare `completed_time` renders nothing.
- `MIN_RESPONDENTS_FOR_PERCENTAGE = 10` (first-attempt respondents per question), so ≥10 learners
  must actually complete a quiz before confusion percentages replace plain counts.
- `CONFUSIONS_PER_QUIZ_MAX = 10`, `ATTENTION_LIST_MAX = 12`.
- The `{% empty %}` "Not answered" branch on `wrong.selected_options` is reached by **either**
  shape — a `QuestionAnswer` with zero `selected_options`, or no row at all. `build_sat_questions()`
  pairs every completed sitting with every non-free-text question regardless of the rows, and
  `is_quiz_answer_correct()` scores an empty selection wrong; `wrong_selected_counts` is a
  `defaultdict`, so the missing key yields an empty list. Prefer the no-row shape: it is what the
  browser actually stores.
- Scored quizzes are built from option-backed questions only: `score_quiz()` counts every question
  toward `max_score`, so one free-text question puts a permanent ceiling under 100%. See
  [[reference_multiselect_quiz_scoring_command]].
