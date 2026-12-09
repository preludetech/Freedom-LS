# Prior art: user-manual-bugs-2026-12-09

Scope: this repo's own history. Paths are relative to the repo root. Done specs live under `spec_dd/3. done/<date>_<slug>/`. Searches covered `spec_dd/`, and a few code reads confirm what the specs say. Every earlier decision below was made without the bug in mind, so these are constraints, not rulings.

## Summary table

| Bug | Earlier spec that built it | Constraint on the fix |
|---|---|---|
| 1 Locked item redirect | `deadlines-2-consequence-policy`, plus the original sequential unlock | The gate is shared by four views and has a `refuse_closed` flag. Keep the redirect contract. |
| 2 Continue opens item 1 | `student-interface-unstarted-course-click-behaviour`, `home_page` | The helper was renamed with "logic unchanged". The flat item 1 target is known and was never deliberate. |
| 3 Sign-up copy to registered | `home_page`, `courses_coming_soon` | The copy is backend-owned and documented as the sign-up panel. Hiding it for registered learners fits the intent. |
| 4 At-risk flag from restart | `course-restart`, `basic_reports` | The restart ends sittings as a closed enum value. There is already a precedent for excluding a completion reason. |
| 5 Learning time panel | `minimum-learning-time` | Part totals in the educator panel were explicitly out of scope. This bug adds what was cut. |
| 6 Demo quiz text | `minimum-learning-time` | The spec says "refuses ... a quiz start". The demo text is wrong, not the code. |
| 7 Product doc | `learner-interface-features` research | One setting drives both. No separate setting was ever planned. |
| 8 Deadline config form | `deadlines-2-consequence-policy` | The spec did not set field order. No constraint. |
| 9 First-run error | none built it | Open idea `qa-declaration-scenario-first-run-error` has the same symptom. |

## Bug 1: locked items and `_blocked_item_redirect`

- `_blocked_item_redirect` reads the status of the course index's `is_current` row. It is called from `view_course_item`, `form_start` and `form_fill_page`. Sources: `spec_dd/3. done/2026-11-01_23:53_deadlines-2-consequence-policy/research_codebase.md` (lines 115-138, 224-248) and `spec_dd/3. done/2026-08-24_20:56_extract_forms_into_seperate_app/research_current_coupling.md` (line 155, "sequential unlock via `current_entry_status(get_course_index(...))`").
- `deadlines-2-consequence-policy/1. spec.md` line 258 and `2. plan.md` line 418 added `refuse_closed: bool = False`. It redirects when the current entry is `BLOCKED`, or `CLOSED` and `refuse_closed` is true. `form_start` and `form_fill_page` pass `course_index=` so the gate and the chrome read one index. A new notice has to work for both the `BLOCKED` and `CLOSED` outcomes, or leave `CLOSED` alone on purpose.
- `form_submit_and_exit` and `course_form_complete` do not go through the gate. Ending access is separate from locking (`research_codebase.md` lines 242-248 of that spec).
- `spec_dd/1. next/reference-material-content/research_learner_player.md` line 47 notes that a topic outside the learning path has no `is_current` row, so `current_entry_status` returns None and callers must read that as not blocked. A "go to the item you reached" redirect must handle a None current entry the same way.
- No earlier spec or idea considered a locked notice. The answers (`answers.md`) already decide: redirect to the item reached, with the notice there.
- Test files that assert the redirect target will need to change. They were not read here.

## Bug 2: the Continue button and `_detail_start_url`

- Created as `_preview_start_url` in `student-interface-unstarted-course-click-behaviour`. Its `2. plan.md` line 179 says "Rename ... **logic unchanged**", and `1. spec.md` lines 182-185 give a "Start course" label that links to the first item, with "Continue" or "Review course" as labels only.
- `home_page/1. spec.md` lines 154-162: the registered learner's button is view-owned and does not use `decision.cta_label`. The three-state label ("Start course" / "Continue" / "Review course") is deliberate. The spec says `_detail_start_url` goes "into the first course item, or `course_home`".
- `applying-for-courses/2. plan.md` line 388 says `_detail_start_url` "already owns the progress-aware 'resume at item 1 vs `course_home`'", but only the progress-aware label is in fact there.
- A bug note already exists. `educator-interface-course-content-preview/research_prior_art.md` line 44 and `reference-material-content-2-learner-reference/research_prior_art.md` line 33 name an idea called `course-detail-continue-restarts-at-item-one` (LEARN-2), with the same symptom. That idea file is not in `spec_dd/` now, so it was dropped or folded in. This batch's bug 2 is the same defect and the older notes confirm it is long-standing.
- `reference-material-content/research_learner_player.md` line 66: with no items, `_detail_start_url(has_items=False)` returns `course_home` for registered learners, and the button leads to a 404 for a library course. Keep this branch when changing the helper.
- `deadlines-1` and `deadlines-2` research (`research_deadline_integration_points.md` line 353) shows the page taking its CTA from `_detail_cta_label` and `_detail_start_url`.
- The dashboard card already resumes correctly (`better-learner-dashboard-course-display/research_current_dashboard_behaviour.md`). Reuse its resume logic rather than add a second one.

## Bug 3: acquisition copy on the details page

- `home_page/1. spec.md` lines 120-128 define `enrolment_summary`, `acquisition_heading` and `acquisition_subtext` as "the sign-up panel heading + subtext", backend-owned: free gives "Free · open to everyone" / "One click. No credit card."; gated gives "Application required" / "Apply and we'll review your request.". The stated reason is that a gated course must not inherit the free funnel's copy. The spec says nothing about whether a registered learner should see it. Its section is written for the not-registered visitor.
- `courses_coming_soon/1. spec.md` line 203 and `2. plan.md` line 245 set the same three fields to "coming soon" copy so the page does not inherit free or gated copy.
- `multi-step-course-applications-1-review-states/2. plan.md` line 473 and `research_codebase.md` line 120 use them for application states ("Application required" and similar), for visitors without access.
- `course-prices/research_fls_integration.md` lines 95-117: the template renders the price, then the acquisition copy, then the CTA. The `CourseAccessDecision` docstring calls the fields display-only.
- Current template (`freedom_ls/learner_interface/templates/learner_interface/course_detail.html` lines 53-73): the price is already wrapped in `{% if not is_registered %}`, but the acquisition block (line 60) is not. The price is the precedent for hiding sign-up material from registered learners.
- Verdict: nothing in the prior specs makes showing the copy to registered learners deliberate, and it was never reviewed. The answer already given (hide it) is consistent with the price handling. Note the paused and access-ended callouts sit in the same panel below the copy.

## Bug 4: restart, earlier runs and at-risk flags

- `sacaa-compliance-assessment-controls-7-course-restart/1. spec.md`:
  - Decision 10 (lines 87-89): "A restart closes the earlier run's open sittings", so the timed-quiz housekeeping sweep cannot later complete a sitting on a run that must not change. This is why restart ends the attempt, and it must stay.
  - Lines 165-168: each open `FormProgress` is completed with the new `CompletionReason.COURSE_RESTARTED` ("Course restarted"), "scored as a sitting that ran out of time is". So a restart-ended sitting is scored, and a low score reads as a fail. This explains the flag.
  - Lines 319-323 and `2. plan.md` line 752: the at-risk flags "work within the current run", and earlier runs are shown on the educator learner page's Courses tab (`gather_learner_course_details`). That spec never said what at-risk flags should do for an earlier run. The report spec says "Earlier and current runs are never mixed in one figure" (line 333-334), which supports not flagging earlier runs for an event the restart caused.
- `basic_reports/2. plan.md` line 454 defines `FailedLatestQuizAttemptRule` ("Failed most recent quiz attempt"). `educator-interface-page-polish/1. spec.md` line 119 shortened the label to "Failed most recent quiz" and kept the reason text. These two specs are the only place the rule is defined. The rules live in `freedom_ls/reports/at_risk.py`, registered in `AT_RISK_RULES`.
- Precedent for excluding a completion reason: `freedom_ls/reports/indexes.py` line 682 does `.exclude(completion_reason=CompletionReason.DISTURBED_FAIL)` when picking each learner's first attempt, and the docstring explains why. `COURSE_RESTARTED` is used in `freedom_ls/learner_progress/signals.py` line 454 and defined at `freedom_ls/form_engine/enums.py` line 56; line 64 defines a set of disturbed reasons. The same exclude shape fits the at-risk rule. First-attempt and other readers (`load_first_attempt_ids`) are noted in the restart spec as needing the same current-run handling, so check them for the same flaw.
- `deadlines-7-educator-at-risk/idea.md` (open) adds an overdue rule to `AT_RISK_RULES`. Fixing the quiz rule first leaves that idea unaffected, but both edit the same file.
- Confirms the answer already given: fix in the at-risk rules.

## Bug 5 and 6: minimum learning time

- `sacaa-compliance-assessment-controls-6-minimum-learning-time/1. spec.md`:
  - Line 41 lists "Per-part totals in the educator panel" under out of scope. Line 163 shows the educator "Learning time" panel as one row per topic (Topic, Learning time, Minimum). Bug 5 is the part total left out on purpose, so it is a small follow-up, not a regression.
  - Line 45: "One part minimum is one total." It does not cascade to its topics. The panel row must show the part total against the part minimum, not split it across topics.
  - Lines 82-88: `part_minimum_seconds(course, part)` and `start_shortfall` / `completion_shortfall` exist already. The part minimum is met on the last live placement of the part. Reuse these, do not rewrite the rule. The educator panel is fed by `topic_learning_times` (line 157).
  - Line 19: the quiz minimum is met by the course total, and a part ending in a quiz holds the learner at the quiz start. Lines 88 and 148-149: the start is refused with "This quiz opens after {left} more learning time ...". So the code stops the start, and the demo quiz text "You can submit it only once ..." is wrong. Bug 6 is a content fix only.
  - Line 224: `docs/product/learner-experience.md` was meant to be updated for "the rules, the time-left display". The part-minimum-on-quiz-start sentence missing from that doc is bug 7's second half, so it was an omission.
- `demo_content/functionality_demo_minimum_learning_time/` is listed on line 226 as built by that spec. Its quiz text was not covered by a test.

## Bug 7: quiz results and `quiz_show_incorrect`

- `spec_dd/1. next/learner-interface-features/research_question_model.md` line 26: the results page, when `quiz_show_incorrect` is on, lists each wrong answer with "Your answer" and "Correct answer" (`FormProgress.get_incorrect_quiz_answers()`). Free-text questions are skipped. Line 73 proposes explanation fields later, with `quiz_show_incorrect` as the first consumer. No spec planned a separate setting, so "Correct answer" is one switch with "which they got wrong".
- Sibling research already in this directory agrees: `research_reference_implementations.md` line 35 and `research_ux_patterns.md` line 70.
- `learner-quiz-ux/idea.md` (open, unscoped) is about quiz page wording, alerts and key-value layout. It could overlap if bug 6 or bug 7 touches quiz copy, but it names no specifics.

## Bug 8: deadline config admin

- `deadlines-2-consequence-policy/1. spec.md` lines 318-324 define one `SiteAwareModelAdmin` per config model with `list_display`, `autocomplete_fields` on the owner, `list_select_related` and a constraint mixin. Field order was not specified, so the owner field sits last by default in the form. `freedom_ls/deadlines/admin.py` lines 445-480 show the shared base `_DeadlineConfigAdmin` (form `DeadlineConfigForm`, fields `CONFIG_FIELDS`) and one admin per owner. A fix in the shared base is possible, but the cohort course admin mixes in `CohortRegistrationPickerAdmin`, so check its ordering. The site admin has no owner field, since the site is filled from the request.
- `messaging_policy/admin.py` is the model the spec copied, and it may have the same ordering problem.
- `deadlines-6-educator-management/idea.md` (open) adds educator screens. Nothing there conflicts.

## Bug 9: `qa_helpers` first-run error

- Open idea: `spec_dd/1. next/qa-declaration-scenario-first-run-error/idea.md`. Same exception (`LearnerCourseRegistration.DoesNotExist`) on first run, a different command (`qa_create_quiz_declaration_scenario`), passes on a second run. It lists suspects: `ensure_course_progress_record`, `_clear_form_progress`, `_complete_topic`, `start_attempt` or a signal one fires. No traceback was kept. `_register` in `qa_create_dashboard_paging_fixtures.py` uses `get_or_create`, so the lookup that raises is likely elsewhere. It is rated Urgent and "ready" in `spec_dd/1. next/roadmap.md` (lines 28, 215).
- `roadmap.md` line 231 states the two "may share a cause". The first bug in this batch to be reproduced should keep its traceback and decide. If the cause is a shared helper, fixing it here closes both. The idea's "Out of scope" says other QA seed commands are excluded unless the cause is a shared helper, which matches.
- `qa_create_fresh_course_learners` appears in done QA reports as used successfully (`sacaa-compliance-2-shuffle/qa_report.md` line 90, `sacaa-compliance-3-question-pools/qa_report.md` line 94), mostly on existing learners. That fits the first-run-for-a-new-learner symptom: the failing path is a new account.
- Restart is a new source of `LearnerCourseRegistration` rows with receivers that mint `CourseProgress` inside the transaction (restart spec lines 161-175, and a no-op `post_save` receiver that mints on commit). A `post_save`-on-commit receiver and a scenario command that looks the registration up before commit may be the race. This is a guess; the restart spec's QA scenario `qa_create_course_restart_scenario` should be checked too.

## Open ideas overlapping the batch

- `spec_dd/1. next/qa-declaration-scenario-first-run-error/idea.md`: bug 9.
- `spec_dd/1. next/deadlines-7-educator-at-risk/idea.md`: shares `reports/at_risk.py` with bug 4.
- `spec_dd/1. next/deadlines-4-learner-self-pause/idea.md`, `deadlines-6-educator-management/idea.md`: named as out of scope in the idea.
- `spec_dd/1. next/learner-quiz-ux/idea.md`: possible overlap with the quiz copy in bugs 6 and 7.
- Sibling in-progress ideas: `user-manual-bugs-message-a-learner`, `user-manual-bugs-read-the-audit-log-and-history-2026-12-09` and `user-manual-bugs-render-2026-12-08-upstream` (listed in `roadmap.md`) come from the same manual-writing exercise but cover different bugs.

## Not found

- No earlier spec on a locked-item notice or a "you reached item N" message.
- No earlier decision to show acquisition copy to registered learners.
- No done spec on admin form field ordering for deadline configs.

status: ok
