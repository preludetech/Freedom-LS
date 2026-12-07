# Prior art: educator view of quiz attempt status and flagging locked-out learners

Scope: this repo's `spec_dd/` history first, then other LMSs. No new web searches were run. The external evidence is what spec 2 already gathered, with its URLs. The caveat there still holds: it is mostly docs and help pages, with few first-hand forum threads.

## 1. Earlier FLS specs: what has been tried and what they constrain

Nobody has built an educator view of attempts used, left or next-open time. It was deferred twice:

- Spec 2's research flagged it as a gap, "a gap to flag, not a decision"
  (`spec_dd/3. done/2026-12-02_07:31_sacaa-compliance-assessment-controls-2-attempt-limits/research_known_complaints.md`, item 3 and implications).
- Spec 2 then put it out of scope and told the user to write this spec
  (`.../2026-12-02_07:31_sacaa-compliance-assessment-controls-2-attempt-limits/1. spec.md`, "Out", and its `answers.md`: "No. Add a new spec for the educator view").
- Spec 2's research found that no educator or report consumer reads a cap or wait
  (`.../research_codebase.md`, section 10, around line 87).

### 1.1 Spec 2's `attempt_decision` (shipped; this spec's only source of numbers)

Source: `freedom_ls/learner_progress/attempts.py` lines 199-296, and spec 2's `1. spec.md` requirements 6-8.

- Signature: `attempt_decision(course_progress, collection_item, form, now) -> AttemptDecision`. `now` is a parameter.
- `AttemptDecision` fields: `used`, `max_attempts` (0 means no limit), `left` (`None` when there is no limit), `opens_at`, `remaining_seconds`, `refusal`.
- `AttemptRefusal` has three values: `PASSED`, `NO_ATTEMPTS_LEFT`, `WAITING`.
- Check order: `PASSED`, then `NO_ATTEMPTS_LEFT`, then `WAITING`. Constraints that follow:
  - A learner who passes on the last allowed sitting is `PASSED`, not `NO_ATTEMPTS_LEFT`. "Flag only learners with no attempts left" (this spec's `answers.md`) therefore must test `refusal == NO_ATTEMPTS_LEFT`, not `left == 0`. Using `left == 0` would flag a learner who passed on the last try.
  - When the last allowed sitting failed, the refusal is `NO_ATTEMPTS_LEFT` even if a wait is also running. `opens_at` is `None` in that case.
  - A learner in a wait is `WAITING`. That matches the answer "a retry wait is not flagged".
- Counts are per placement (collection item) and per `CourseProgress`. A fresh `CourseProgress` therefore resets them.
- It makes one query: `completed_attempts`, plus `quiz_verdict` per sitting.
  - `attempt_decision` is not cheap to call once per learner x quiz in a list view.
  - Spec 4's table already numbers sittings in a bounded number of queries, via `FormProgressIndex.completed_attempts_by_learner_form`. A list flag must either reuse such an index or batch.
  - `attempt_decision` with an open sitting: `start_refusal` returns `None` when an open sitting exists. A plain `attempt_decision` call does not look at open sittings. A learner who is mid-sitting but out of attempts cannot happen, because an open sitting is not a completed one and the cap counts only completed ones.
- Staff preview and "Attempts allowed" facts already exist on the educator side (spec 2 requirement 18, `educator_interface/panels/course/content_preview.py` `_quiz_facts`). They show the cap and waits for the quiz, not per learner.
- Wording: spec 2 deliberately says "No attempts left", not "locked" (spec 2 `1. spec.md`, Terminology and open questions). Keep that wording for staff. Spec 2 also coined "attempt-limited quiz" and "placement".

### 1.2 Spec 7's course restart (in progress, `spec_dd/2. in progress/sacaa-compliance-assessment-controls-7-course-restart/`)

- The idea's settled section: a quiz cap "only locks that quiz and does not trigger a restart". Restart is manual, from the educator learner page, by staff, with a required reason (`idea.md`).
- Its Open section recommends data shape B: a superseded `CourseProgress` plus a new one under the same registration (`idea.md`, "Open until the spec"; `research_course_restart.md`).
  - Attempts are counted per `CourseProgress` (`research_course_restart.md` line 35, 60). After a restart the count starts at 0 on the new record.
  - Readers that act on the current run "must skip a superseded run" (idea, "What is settled"). That applies to this spec. A flag must read the current run only, or an old run's exhausted quiz would flag a learner who has since been restarted.
  - Earlier runs are kept read-only and are shown in a collapsed "earlier runs" list on the learner page. The attempts table on the Courses tab must not mix runs, so the status line applies to the current run only.
  - This spec's answers say no hint or link to restart. That fits spec 7 putting the restart action on the learner page, not on the quiz table.
- Dependency note: spec 7 is not shipped. `attempt_decision` takes a `course_progress`, so it is run-safe, but any list query that picks "the learner's course progress" has to pick the current run. Check how spec 7 lands (a `superseded` marker or similar) before writing the list query.

### 1.3 At-risk: how it was built (constrains the list flag)

Sources: `freedom_ls/reports/at_risk.py`; `spec_dd/3. done/2026-10-24_08:10_educator-interface-10-reporting-dashboards/1. spec.md` (lines 135-152, 189-202); `spec_dd/3. done/2026-11-27_08:07_educator-interface-page-polish/` (`1. spec.md` line 67, 113; `2. plan.md`).

- `AT_RISK_RULES` is a list of rule objects, each with `id`, `label`, `severity` (`error` or `warning`), `reason_adds_information` and `evaluate(learner) -> str | None`. Rules read a `LearnerDetailLike` protocol: `has_any_progress`, `completed_item_count`, `total_item_count`, `last_completed_at`, `report_generated_at`, `quiz_results` (with `completed_at` and `passed`).
- Today's rules: no recorded activity, failed most recent quiz, no activity in 7 days. The "failed most recent quiz" rule is the nearest existing signal. It flags a learner whose latest quiz failed, with no knowledge of caps. A learner out of attempts will usually already carry that flag unless they passed an earlier quiz later, so the new flag is narrower and more specific, not new coverage.
- Spec 10 decided: no other module re-implements a rule. Each flag shows as a badge labelled with the rule's `label`, with the reason visible on the row. The tone follows `severity`. `reports` returns no markup.
- Spec 10 fixed the lists that consume flags:
  - the cohort `CohortNeedsAttentionPanel`;
  - the organisation dashboard's "Learners needing attention" tile and needs-attention list;
  - the cohort report and PDF.
- Spec 10 built `AT_RISK_RULES` into the gather (`reports/gather.py:_evaluate_at_risk_flags`, line ~677). The gather result is cached for the screen (`reports/screen_cache.py`, `SCHEMA_VERSION`), and spec 4 bumped the version when it added a field. A new rule that reads attempt status means adding a field to `QuizResult`/`LearnerDetail` and bumping `SCHEMA_VERSION` again. A rule will also be as stale as the cache. A running wait or a countdown cannot be live there, but "No attempts left" can only change when a sitting completes or a restart happens.
- Educator-interface page polish: Courses tab flagged courses are evaluated by `AT_RISK_RULES` (`1. spec.md` line 67). Dropping rule reasons from the Courses tab was settled there only for `NoRecordedActivityRule`.
- The pending `deadlines-7-educator-at-risk` idea (`spec_dd/1. next/deadlines-7-educator-at-risk/idea.md`) plans to add a rule to `AT_RISK_RULES` and extend `LearnerDetailLike`. It is listed in `roadmap.md` as colliding on `reports/at_risk.py`. This spec will probably collide with it the same way. It also shows the precedent: extend the protocol, add a rule, show an as-of time where a view is not live, stay read-only, and use `cohorts_visible_to` / `learners_visible_to` for visibility.
- Answer to this spec's second open question: the user chose the learner table on a cohort's page and the educator learner list (`answers.md`). Spec 10's lists are the cohort Needs-attention panel and the dashboard list. The user's two lists are different, so check whether those two tables show at-risk badges today.

### 1.4 Attempt review (spec 4) layout constraints

Source: `spec_dd/3. done/2026-11-24_17:39_sacaa-compliance-4-attempt-review/1. spec.md`.

- The review is an instance page at URL segment `quiz-attempts`, section `QuizAttemptConfig`, `in_menu = False`. It is reached from the quiz attempts table on the learner's Courses tab. It shows one completed QUIZ sitting. Sitting numbers come from one shared numbering function that both the table and the page call, so they are always equal. The spec made the verdict a header stat, not a badge ("a header badge only for a non-default state").
- Its attempt number is the 1-based place among completed sittings of one form under one `CourseProgress`. A cap does not change numbering (spec 2 `research_codebase.md`, section 10).
- Openable-sitting predicate: one function used by `authorise_instance` and the Courses tab, evaluated for all rows in a bounded number of queries. A status line on the review page needs `(course_progress, collection_item, form)` for that sitting. All three are reachable from the sitting's `CourseFormAttempt`.
- Spec 4 did not show attempts used or left, because the cap did not exist. Where the review page shows a header stat or detail row, a short status line fits the existing `detail_row` pattern. Check the panel framework's current header slots rather than adding new generic additions.
- Not-yet-shipped collisions: `sacaa-compliance-content-versions-and-access-5-answered-version-review` and `sacaa-compliance-assessment-controls-1-score-moderation` also edit the attempt review panel (`roadmap.md`, SACAA notes). Keep this spec's change to the page small.
- Row and table rules: the Courses tab quiz attempts table has an "Attempt" column and rows that are openable only if the predicate holds. The status belongs per quiz, not per attempt row, so it likely sits above or beside the table, or per quiz group, rather than in an attempt row.

### 1.5 Other related FLS decisions

- Educator-interface status vocabulary (`spec_dd/3. done/2026-09-29_14:19_educator-interface-4-panel-framework-components/research_status_vocabulary.md`): shared badge and tone vocabulary. Use it for the "No attempts left" badge so no second vocabulary appears. I did not re-read it for this note.
- SACAA roadmap decisions (`spec_dd/1. next/roadmap.md`, "SACAA compliance" notes): attempts count per `CourseProgress`, restart is by hand, every control is off by default. An unlimited quiz must show nothing new.
- Past misgivings about notification and cache staleness appear in deadlines research (`spec_dd/1. next/deadlines/research_deadlines_user_sentiment.md`, section f, implication 12). Both name stale data as the top complaint about at-risk views, so show an as-of time where the list is cached.

## 2. Other systems

All taken from spec 2's research (`research_known_complaints.md` and its URLs). Spec 8 itself ran no new searches.

| System | What staff see | Source |
| --- | --- | --- |
| Moodle | Teachers delete an attempt from the Results report. Per-user and per-group overrides change the cap. Staff fix an attempt that was used by mistake, but there is no per-learner "attempts left" column. Deletion is irreversible, and a Moodle tracker item reports the count going wrong after deletions. | https://docs.moodle.org/en/Capabilities/mod/quiz:deleteattempts , https://docs.moodle.org/503/en/Quiz_configuration , https://support.sou.edu/kb/articles/pdf/faculty-clear-student-quiz-attempt |
| Canvas | Instructors check the quiz log, then grant extra attempts or time. There is no list view that flags locked learners in the sources found. | https://teaching.usask.ca/articles/2025-03-04-digital-exam-disruptions.php , https://community.canvaslms.com/t5/Archived-Questions/ARCHIVED-Giving-a-student-a-second-chance-on-their-original-quiz/m-p/450491 |
| Open edX | "Staff Debug Info" shows the attempt count per learner for a problem. It is per problem and per learner, not a list flag. | https://docs.openedx.org/en/ulmo/educators/references/course_development/learner_problem_view.html |
| Canvas "Students in Need of Attention" and Docebo "My Team" overdue page | Named in the deadlines research as at-risk views users praise. Their common complaint is stale data. They flag on deadlines and activity, not on quiz caps. | `spec_dd/1. next/deadlines-7-educator-at-risk/idea.md` ("Why") |

What happened elsewhere, in short:

- Staff views exist mainly to support a staff fix: Moodle overrides, Canvas extra attempts. FLS has no grant, so its staff view shows status only and the way forward is the course restart (spec 7). The user chose not to hint at restart in the view.
- No source found describes a list flag for "no attempts left". Treat the list flag as new design, not a copy of a known pattern.
- The complaint that count and state go wrong (stored counters drift after deletion) supports spec 2's choice to derive the count each time and store nothing. This spec adds no stored counter.
- The recurring complaint about at-risk views is staleness. Show an as-of time on any cached list.

## 3. What this means for the spec

1. Reuse `attempt_decision` as written. No new rule and no counter. Test the flag with `refusal == NO_ATTEMPTS_LEFT`, which excludes `PASSED` and `WAITING`.
2. The list flag goes through `AT_RISK_RULES`. Don't re-implement it in `educator_interface`. This needs a new `LearnerDetailLike` field and probably a `SCHEMA_VERSION` bump. It may reach `deadlines-7-educator-at-risk` on `reports/at_risk.py`. Decide the order.
   - Check first whether the learners table on a cohort's page and the educator learner list show at-risk badges today. If they don't, the flag is a new column or badge there, not just a new rule. That makes the work larger than a rule.
3. The attempts table on the Courses tab and the review page both resolve `(course_progress, collection_item, form)`. The list view must be one batch, not `attempt_decision` per learner and quiz.
4. Read the current run only, because spec 7's superseded runs have an exhausted count that no longer applies.
5. Spec 2 wording: "No attempts left", never "locked". Show the next-open time in the learner's timezone with the existing `local_time` filter. Sources for the countdown, skew and cache complaints are in spec 2's research.
6. A live countdown is not needed for staff. A static "opens at" time is enough, and the list flag excludes waits anyway.

status: ok
