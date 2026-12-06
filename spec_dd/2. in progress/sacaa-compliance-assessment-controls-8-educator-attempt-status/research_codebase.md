# Research: codebase (spec 8, educator attempt status)

All paths are relative to the worktree root. Nouns follow `fls-dev:domain-glossary`: sitting
(`FormProgress` plus its `CourseFormAttempt`), placement (`ContentCollectionItem`), course progress
record (`CourseProgress`), attempt review (`QuizAttemptConfig`), learner course page.

## 1. The rule: `attempt_decision`

`freedom_ls/learner_progress/attempts.py` (finished spec 2,
`spec_dd/3. done/2026-12-02_07:31_sacaa-compliance-assessment-controls-2-attempt-limits/1. spec.md`).

```python
def attempt_decision(course_progress: CourseProgress, collection_item: ContentCollectionItem,
                     form: Form, now: datetime) -> AttemptDecision

@dataclass(frozen=True)
class AttemptDecision:
    used: int; max_attempts: int          # 0 = no cap
    left: int | None                      # None when no cap
    opens_at: datetime | None = None      # only set under WAITING
    remaining_seconds: int = 0            # ceil, 0 with no wait
    refusal: AttemptRefusal | None = None # PASSED | NO_ATTEMPTS_LEFT | WAITING

class AttemptRefusal(StrEnum): PASSED="passed"; NO_ATTEMPTS_LEFT="no_attempts_left"; WAITING="waiting"
```

- For a form where `Form.is_attempt_limited()` is False (`form_engine/models.py:191`, true when
  `max_attempts > 0 or retry_wait_minutes`), it returns `used`, `max_attempts=0`, `left=None`, no
  refusal. The educator view must skip such quizzes by that same test.
- Check order: `PASSED` first, then `NO_ATTEMPTS_LEFT`, then `WAITING`. When the last allowed
  sitting failed it is `NO_ATTEMPTS_LEFT`, not a wait. A learner who passed on the last attempt is
  `PASSED`, so "no attempts left" must be `refusal == NO_ATTEMPTS_LEFT` (this is exactly the flag the
  user chose; passed learners are not flagged).
- `opens_at` is non-None only for `WAITING`. `now` is a parameter.
- Not exported but related: `start_refusal(...)` (returns the decision only when it refuses; ignores
  an open sitting), `completed_attempts(course_progress, collection_item)` (QuerySet, newest first,
  `select_related("form")`), `_wait_ends`. There is NO pure function over already-loaded rows.
- Learner-side consumers for wording to reuse/mirror: `learner_interface/templates/learner_interface/partials/attempt_decision.html`
  ("Attempts: 2 of 3 used, 1 left."; callout "No attempts left" / "You have used all N attempts.";
  "You can try again at {% local_time opens_at %} (in {{ remaining_seconds|wait_duration }})").
  `wait_duration` filter lives in `base/templatetags/time_tags.py` beside `local_time`.
  `learner_interface/views.py:2176 _page_attempt_decision` is the learner-side call site.
- Educator side already shows the *configuration* in `educator_interface/panels/course/content_preview.py`
  `_quiz_facts` ("Attempts allowed", "Waits after a failed attempt"). No educator view of a learner's
  numbers exists.

## 2. How attempts are counted (and what other specs may change)

- `used` = number of **completed** sittings (`completed_time` not null) at one **placement**
  (`collection_item`) under one **course progress record** (`completed_attempts`). An open sitting
  is not counted. A sitting counts regardless of how it ended (any `CompletionReason`); a sitting
  with no verdict counts toward the cap and ends a wait.
- Wait length: failures counted over the same sittings; `retry_wait_minutes[min(N,len)-1]` from the
  latest sitting's `completed_time`, only when the latest sitting failed (`quiz_verdict(form, s) is False`,
  `form_engine/queries.py:57`).
- **Count mismatch to resolve in the spec.** The educator Quiz results table counts per
  (course progress record, `form_id`): `reports/gather.py:_quiz_result_for` reads
  `forms.completed_attempts_by_learner_form[(record_id, form.id)]` (`reports/indexes.py:475`
  `fold_form_progress_rows`), and `QuizResult.attempt_count`, `attempt_numbers` number sittings by
  form, not placement. `attempt_decision` counts per placement. They differ only when one form is
  placed twice in a course, or when `CourseFormAttempt.collection_item` is NULL (nullable,
  `SET_NULL` on placement removal: `learner_progress/models.py:263-296`; such sittings are in
  neither a placement's count nor, for attempts-table purposes, separable). The status line should
  be per placement/quiz as `attempt_decision` says; decide how a form placed twice reads.
- **Spec 7 course restart** (`spec_dd/2. in progress/sacaa-compliance-assessment-controls-7-course-restart/idea.md`,
  `research_course_restart.md`; idea only, no code yet): attempts are "counted per course progress
  record, so a fresh record resets them". Recommended data shape B: old `CourseProgress` marked
  superseded, new record minted under the same registration. Consequences for spec 8: (a) the status
  must be computed against the **current** run's record only; (b) `gather_learner_course_details`
  and `gather_course_details_for_learners` map registration -> record via
  `_record_id_by_registration` (`reports/gather.py:980`), which is last-write-wins with two records
  per registration, so spec 7 must make it run-aware, and spec 8 inherits whatever it picks;
  (c) `reports/gather.py:1020` filters `CourseProgress` by hand and is on spec 7's list. Spec 8
  should read the record id from `LearnerCourseDetail.course_progress_id` and not re-resolve
  records itself. The user decision "no restart hint/link" means spec 8 adds nothing that depends
  on spec 7 UI.
- **Spec 5 test disturbance** (`.../sacaa-compliance-assessment-controls-5-test-disturbance/idea.md`):
  a disturbed sitting completes (0 of max_score for auto-fail, normal score for auto-mark) and
  "counts as an attempt toward the caps". So counting does not change, but: a disturbed auto-fail
  sitting reads as failed and may start a wait, with `completed_time` = moment of disturbance.
  Spec 5 also adds a completion reason/event to the attempt review page
  (`quiz_attempt.py`), the same file spec 8 edits (see section 9).
- Open (unfinished) sittings: not counted; `start_refusal` ignores a held open sitting. An educator
  status for a learner mid-sitting could say "1 open" but the spec-2 numbers do not include it.
  Note a learner with an open sitting at a spent quiz can still resume it (decision says
  `NO_ATTEMPTS_LEFT` anyway, since `attempt_decision` itself does not look at open sittings).
  Edge for the flag: "no attempts left" with `used == max_attempts` but an open sitting cannot
  occur unless the open one was started before the cap was lowered.

## 3. Educator learner page: Courses tab and the quiz attempts table

- Courses tab: `educator_interface/panels/learner/panels.py:103 LearnerCoursesPanel`
  (template `templates/educator_interface/panels/learner_courses.html`): one row per registration,
  **no quiz table**. Per `claude_plugins/fls-dev/skills/educator-interface/SKILL.md` ("Learner
  Courses tab") the Courses tab is "the table of registrations and nothing else"; Quiz results and
  completed items live on the **learner course page**, reached from the course name.
- **The "quiz attempts table on the learner's Courses tab" is therefore the Quiz results table on
  the learner course page**: `educator_interface/panels/learner/learner_course.py`
  - `LearnerCourseQuizTable` (columns Quiz, Attempts, Best, Latest, Pass mark, Result via
    `BadgeColumn`; `has_child_rows`, `child_rows_collapsed`, `cards_when_narrow` with card template
    `partials/learner_course_quiz_card.html`).
  - Rows: `QuizResultRow` (frozen dataclass; `kind` "quiz"/"attempt", `attempt_count: str`,
    `children`), built by `_quiz_row` / `quiz_result_rows(facts, request)` from
    `facts.detail.quiz_results` (`QuizResult`, `reports/report_data.py:75`).
  - Panel: `LearnerCourseQuizResultsPanel` (`DataTablePanel`, `table_key="learner_course_quizzes"`),
    stack `LearnerCourseStack` (figures, quizzes, completed).
  - Facts: `learner_course_facts` / `_load_facts` (cached on the record; has `record: CourseProgress`
    only through the caller, `facts.detail.course_progress_id`, `facts.course`, `facts.learner`,
    `facts.shown`). `LearnerCourseQuickView` (`templates/educator_interface/quick_views/learner_course.html`)
    shows each quiz's latest result; candidate for the same line, not requested.
  - Cell templates in `templates/educator_interface/partials/learner_course_quiz_{title,figure,latest,card}.html`.
- Natural placement for used/left/next-opens: extend `QuizResultRow` with an attempt-status text and
  render it in the Attempts cell (today `str(quiz.attempt_count)`) or as a muted line under the quiz
  title in `learner_course_quiz_title.html`; mirror it in the card template. A new `Column` would
  need `card` handling (framework rule: every card value but the title reads "<header>: <value>").
- **Gap:** `QuizResult` / `QuizResultRow` carry no `ContentCollectionItem`, no `Form`
  attempt-limit fields and no `CourseProgress` object, which `attempt_decision` needs. Only
  `form_id` and `course_progress_id` are available. Rows only exist for quizzes with at least one
  completed sitting, which is fine since any non-trivial status needs `used >= 1`.
- The Quiz results table is the only table of attempts; there is no separate "attempts" table.

## 4. Attempt review page (spec 4, done)

`educator_interface/panels/learner/quiz_attempt.py`:
- `QuizAttemptConfig` (`url_name = "quiz-attempts"`, `instance_view = QuizAttemptInstanceView`,
  `quick_view = QuizAttemptQuickView`, `model = FormProgress`), `authorise_instance` via
  `openable_sitting_ids`.
- `QuizAttemptStack` = `summary` (`QuizAttemptSummaryPanel`, an `InstanceDetailsPanel` whose
  `get_rows()` returns Started, Completed, Completion reason, optional Time limit, Pass mark) and
  `paper` (`QuizAttemptPaperPanel`, lazy, records a question-view audit entry).
- `QuizAttemptInstanceView.get_subtitle()` and `.get_stats()` (HeaderStat Score/Percentage/Result)
  build the header. The "short status line" fits as an extra `detail_row` in the Summary panel (e.g.
  "Attempts"), or a description/callout under the header; Summary rows are the established place for
  per-sitting facts and for spec 5's disturbance rows.
- `quiz_attempt_facts(sitting)` (`QuizAttemptFacts`: `sitting`, `learner`, `course`,
  `attempt_number`, `course_progress_id`) is cached on the sitting; it already loads
  `CourseFormAttempt` with `select_related("course_progress__learner__user", ...)`, so the
  `CourseFormAttempt` (and its `collection_item`, and `course_progress`) is one `select_related` away.
  `attempt_decision` needs `course_progress` (have), `collection_item` (on that `CourseFormAttempt`;
  nullable), `form` (`sitting.form`), `now`.
- Semantics question: the review page is about one sitting (e.g. attempt 1 of 3), but the
  decision is the learner's *current* standing at the placement. The status line must say so (for
  example "Now: 2 of 3 used, 1 left" independent of which attempt is open) so an old attempt's
  page does not read as a point-in-time figure. Also the quick view (`templates/educator_interface/quick_views/quiz_attempt.html`)
  shows the result at a glance; user did not ask for the status there.
- Tests: `educator_interface/tests/panels/learner/test_quiz_attempt.py` (~50 refs).

## 5. Cohort learners table and educator learner list

Both are one class family in `educator_interface/panels/learner/data_tables.py`:
- `LearnerDataTable(DataTable)` (educator learner list, `LearnerConfig.list_view`,
  `panels/learner/config.py:45`): columns `_learner_column()`, Status (`BadgeColumn` ->
  `learner_status_badge`, `panels/common/badges.py`), Cohorts, Courses
  (`templates/educator_interface/data-table-cells/learner_courses.html`), Last active (sortable).
  `cards_when_narrow`, `get_filters` (status, cohort, course), `get_export_columns`.
- `CohortLearnerDataTable(LearnerDataTable)` (the cohort Learners tab): same columns plus a
  membership-actions column; used by `panels/cohort/data_table_panels.py:50 CohortLearnersPanel`.
  Adding a column or badge in `LearnerDataTable.get_columns()` reaches both automatically, which
  matches the user's "both lists" decision.
- **How at-risk is computed**: `reports/at_risk.py` rules (`NoRecordedActivityRule`,
  `FailedLatestQuizAttemptRule`, `InactiveForDaysRule`; `AT_RISK_RULES`) are evaluated by
  `reports/gather.py:_evaluate_at_risk_flags(detail)` into `AtRiskFlag(rule_id, label, reason,
  severity, reason_adds_information)`. Per-learner-per-course flags are built in
  `_build_course_detail` from `CourseRiskInput` (`reports/gather.py:954`, fields: has_any_progress,
  counts, `report_generated_at`, `quiz_results: list[QuizResult]`). Rules read only that Protocol
  (`LearnerDetailLike`), so a new rule needs `QuizResult` (or the input) to carry attempt facts.
- **How at-risk is displayed**: badges via `partials/learner_badges.html` ->
  `flags_beside_status` / `flag_badge` template tags (`educator_interface/templatetags/educator_tags.py`,
  `panels/common/report.py`), used on: learner Courses tab rows, learner course page figures panel,
  cohort report body and Needs attention list, dashboard, learner course quick view.
- **Important correction**: the learner list tables currently show **no at-risk badge**. In
  `LearnerDataTable`, flags only feed `RankedCourseSummary.flagged`, which only sorts courses in the
  Courses cell (`ranked_course_summaries`, `_rank`: flagged courses first). So "flag them like
  at-risk" in these lists means adding something new: a badge in the Status column or the Courses
  cell (`learner_courses.html` has a place beside the course title, where `course_retired_badge` is
  already rendered). Reusing the existing flag pipeline is possible only if the new "No attempts
  left" becomes an `AtRiskRule`/`AtRiskFlag` (then it also appears on the cohort report, Needs
  attention, dashboard counts and the Courses tab for free, and enters PDF/report downloads: the
  user said "not the cohort report", so adding it as an at-risk rule would widen scope; the
  alternative is a separate fact that only the learners tables read).
- Page-level data: `LearnerDataTable.get_rows` runs one `gather_course_details_for_learners(learners,
  site_id)` for the page and attaches the per-learner `list[LearnerCourseDetail]`
  (`attach_course_details` / `attached_course_details`). That is the hook for an attempt-status
  fact per learner without per-row queries. The cohort Learners tab shows all active registrations
  of the learner, not only the cohort's course, so a learner flagged on a course outside this cohort
  would show flagged in the cohort table (decide whether to restrict to the cohort's courses).
- Export: `get_export_columns` has no flag column; decide whether an export column is wanted (not
  requested).
- Tests: `educator_interface/tests/panels/learner/test_data_tables.py` (query-count and cell
  tests), `tests/panels/cohort/test_data_table_panels.py`, `tests/panels/cohort/test_data_tables.py`,
  `tests/panels/common/test_report.py`, `tests/panels/common/test_badges.py`.

## 6. Query cost (N+1)

- `attempt_decision` makes **one query per call**: `list(completed_attempts(course_progress,
  collection_item))` with `select_related("form")`; `quiz_verdict` and `_wait_ends` then work on
  that list with no further queries (the passed `form` is not re-fetched). It also needs the
  `collection_item`, `form` and `course_progress` objects the caller must already hold.
  Called once per (learner, quiz) in a list, that is learners x attempt-limited quizzes queries:
  an N+1 for the learners tables (a page of learners x courses x quizzes).
- The learners tables already avoid this for progress: `gather_course_details_for_learners` loads
  every sitting of the page's learners in one query (`reports/indexes.py:~425`, keyed
  `(record_id, form_id)` via `fold_form_progress_rows(..., keyed_by="course_progress")`), with
  `select_related("form", "course_attempt__course_progress")`, so each `FormProgress` row has its
  `form`, `course_attempt.collection_item_id` and `completed_time` already, and `quiz_verdict` needs
  no query. The per-learner-per-quiz decision can be made with no extra query **only if the rule is
  split** into a pure function over `list[FormProgress]` (sittings newest first) that
  `attempt_decision` also calls. Otherwise the list path needs a batched variant. Whether to split
  is the key design decision for query cost; it keeps "the one rule" single (spec 2's constraint:
  "This spec adds no rule").
- Need to know which quizzes are attempt-limited per course: `build_course_catalogue`
  (`reports/indexes.py`, `catalogue.forms_by_id`, `catalogue.quiz_form_ids`, per-course items) already
  loads the `Form` rows once, so `max_attempts`/`retry_wait_minutes` are available per quiz without
  queries. Placements: `catalogue.course_items` are the collection items.
- A quiz with only an open sitting or none is not in `quiz_results`; for the list flag "no attempts
  left" requires `used >= max_attempts >= 1` so at least one completed sitting exists, and
  `_quiz_result_for` returns non-None then. Fine.
- Learner course page / attempt review are single-record pages: calling `attempt_decision` per
  quiz row there is a handful of queries (one per attempt-limited quiz on that course). Could still
  reuse the page's already-loaded `QuizAttempt` rows (`QuizResult.attempts`, each with
  `form_progress_id`, `completed_at`, `passed`) but `attempt_decision` re-queries by itself.
- Tests must use `django_assert_num_queries`/`assertNumQueries` style as in
  `test_data_tables.py` to lock cost (check existing helper there).

## 7. Site awareness and scoping

- `FormProgress`, `CourseFormAttempt`, `CourseProgress` are `SiteAwareModel`s (site filtering on the
  default manager). `attempt_decision` / `completed_attempts` filter by course progress record so
  there is no cross-site leak when given a record the educator is authorised for. The reports
  loaders also pass `site_id` explicitly (`reports/indexes.py` `site_id=site_id`; `gather_*` take
  `site_id`; the learners table passes `learners[0].site_id`).
- Organisation scoping: every educator panel resolves learners through `learners_visible_to`
  (`learner_management/queries.py`) and registrations through `visible_registrations_with_progress`
  (`panels/learner/quick_view.py`); a registration through a cohort the educator cannot see is
  hidden. Reusing `facts.detail` (already scoped per the shown registration) and
  `quiz_attempt_facts` (behind `authorise_instance` -> `openable_sitting_ids`) keeps this. Do not
  call `attempt_decision` for a record the page did not authorise.
- Course sharing across organisations: a course owned by another organisation is shown with
  "Shared by" (`educator-interface` skill "Course names"); the status line does not change that.
- Question detail withholding (`question_detail_withheld_note`, `panels/common/question_detail.py`)
  applies to answer content only; counts and times are not question detail.

## 8. Placement and conventions from skills

- `claude_plugins/fls-dev/skills/educator-interface/SKILL.md`: the Placement table puts the Quiz
  results table on the learner course page; "Learner Courses tab" says the tab holds registrations
  and nothing else; "Learner course page" lists the three panels and the Quiz results columns
  ("Quiz, Attempts, Best, Latest, Pass mark, Result"), "attempt rows open the attempt". Whatever
  spec 8 adds changes the documented column list/card and the "Visual checklist": update the skill
  (and the table in the learner course page section) in the same change; the skill is the source of
  truth. Learner Courses tab note: the Courses tab shows a badge row per registration; the user
  decision's wording "on the learner's Courses tab" should be reconciled with this (the table is one
  click in, on the learner course page).
- `claude_plugins/fls-dev/skills/panel-framework/SKILL.md`: tables as cards when narrow, card
  values read "<header>: <value>", a status badge is short (a few words), one line, never followed by
  a sentence restating it, two badges never say the same thing (so a "No attempts left" badge must
  not duplicate the status line beside it), a badge's reason shows only when it adds a fact.
  Existing badge helper: `StatusBadge(tone, label)` (`panel_framework.views`); tone tokens
  `success|error|warning|info|muted`. At-risk severity maps `error`/`warning` directly to tone.
- `claude_plugins/fls-dev/skills/domain-glossary/SKILL.md`: use "sitting" for one attempt row pair,
  "attempt review" for `QuizAttemptConfig` (coined), "course progress record", "placement"; keep
  "attempt" for the course form attempt and its form progress record, and say which half when it
  matters. Learner-facing copy uses "attempts" (spec 2 partial) so educator copy should match
  ("Attempts: 2 of 3 used, 1 left"; "No attempts left"; "Next attempt opens <time>").
- Time rendering: `base/templatetags/time_tags.py` `local_time`, `wait_duration`; educator tables use
  `cotton/data-table-cells/date.html` / `datetime`. A `opens_at` in an educator table is
  server-computed at page load, so it is "as of load", not live (no countdown needed; read only).

## 9. In-progress specs and file collisions (`spec_dd/2. in progress/`)

Present: `extract_panels_framework-6-claude-plugin`, `new-plugin-user-docs`,
`sacaa-...-1-score-moderation`, `-5-test-disturbance`, `-6-minimum-learning-time`,
`-7-course-restart`, and this spec. Only ideas/todos exist (no code on this branch yet).
- **`-1-score-moderation`** (`idea.md:27`): adds a moderation control (with `ReasonForm` dialog) to
  the attempt review `quiz_attempt.py`, and changes how a sitting's score/verdict reads (a moderated
  score may flip a pass/fail, which changes `quiz_verdict`, hence `attempt_decision` and any wait or
  `PASSED`/`NO_ATTEMPTS_LEFT` outcome). Collision: `quiz_attempt.py`, `QuizAttemptSummaryPanel`,
  `test_quiz_attempt.py`. Spec 8 should always call the rule, never re-derive a pass.
- **`-5-test-disturbance`** (`idea.md:52-53`): adds the disturbance event and time to
  `quiz_attempt.py` (attempt review) and to the cohort report; adds `FormProgress` fields. Collision
  on the same Summary panel/rows. Its wait-from-`completed_time` note affects `opens_at`.
- **`-6-minimum-learning-time`**: no direct educator-table overlap found in its idea; may touch
  `reports`/`CourseProgress`. Not checked line by line.
- **`-7-course-restart`**: collisions on `reports/gather.py` (`_record_id_by_registration`,
  line ~1020 `CourseProgress` filter, `gather_learner_course_details`,
  `gather_course_details_for_learners`), `learner_course.py` (earlier runs list "on the educator
  learner page"), `panels/learner/panels.py`, the learner page actions. Spec 8's Quiz results rows
  must show only the current run's numbers, which spec 7 will define; coordinate so spec 8 reads
  `course_progress_id` from the detail.
- **`extract_panels_framework-6-claude-plugin`**, **`new-plugin-user-docs`**: plugin/docs only; no
  overlap with these files.
- Todo files for these specs were grepped only for the filenames above; none claims
  `learner_course.py` or `data_tables.py` explicitly.

## 10. Existing tests to extend

- `freedom_ls/educator_interface/tests/panels/learner/test_learner_course.py` (14 refs): Quiz results
  rows, `quiz_result_rows`, panel render.
- `freedom_ls/educator_interface/tests/panels/learner/test_quiz_attempt.py`: summary rows, stats,
  authorise.
- `freedom_ls/educator_interface/tests/panels/learner/test_data_tables.py`,
  `.../test_data_table_panels.py`, `.../cohort/test_data_table_panels.py`,
  `.../cohort/test_data_tables.py`: list columns and query counts.
- `freedom_ls/learner_progress/tests/test_attempts.py`: `attempt_decision` (decision-table tests; extend
  if the rule gets a pure core, then both entry points must agree).
- `freedom_ls/educator_interface/tests/panels/common/test_report.py`, `.../test_badges.py`: badge
  helpers.
- Playwright: `educator_interface/tests/playwright/test_learner_page_flow.py` (14 refs on the
  attempts flow), `test_cohort_report_layout.py`. A cards/narrow-viewport check follows the framework
  checklist.
- Fixtures/demo: `demo_content/functionality_demo_end_with_quiz/3. quiz/form.md` sets
  `max_attempts: 3`, `retry_wait_minutes: [1, 2]` (an attempt-limited quiz for QA).
  `content_engine/tests/demo_content/test_quiz_attempt_limits.py` exists.
- Docs/skills to update with the change: `claude_plugins/fls-dev/skills/educator-interface/SKILL.md`
  (columns, placement row, visual checklist), and the domain glossary only if a new noun is coined.

## 11. Questions the spec writer must settle (found while researching)

1. "Courses tab" vs learner course page (section 3): the table is on the learner course page.
2. Per placement (`attempt_decision`) vs per form (educator table counts): section 2.
3. Pure core of the rule vs batch call for the lists (section 6), without adding a second rule.
4. The learners tables show no at-risk badge today (section 5): a new badge/cell is needed; whether
   it is an `AtRiskRule` (spreads to the cohort report, dashboard, downloads) or a list-only fact.
5. Scope of the list flag on a cohort page: all of the learner's courses or the cohort's.
6. Status line on the attempt review is the learner's current standing, not the viewed sitting's.
7. A quiz with an open sitting only, or a retired quiz, or a quiz removed from the course
   (`collection_item` NULL): what the educator sees.

status: ok
