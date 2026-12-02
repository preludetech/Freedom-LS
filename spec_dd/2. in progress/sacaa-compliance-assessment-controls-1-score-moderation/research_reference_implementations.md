# Reference implementations: overriding one question mark in a completed attempt

Topic `reference_implementations`. Question: how do Moodle, Open edX, Canvas and Blackboard keep the system mark, store an override with reason and history, and apply it to totals and pass/fail? Terms below are each system's own. The FLS comparison is at the end. Regulation text is in `../../1. next/sacaa-compliance-assessment-controls/research_regulation_and_prior_art.md` and is not repeated.

Confidence: (v) = read in a fetched source or doc this session. (s) = from search-result summaries only. (?) = not verified.

## 1. Moodle (quiz manual grading, "Make comment or override mark")

Data model (v, source `question/engine/questionattempt.php`, now under `public/`): https://raw.githubusercontent.com/moodle/moodle/main/public/question/engine/questionattempt.php
- A `question_attempt` holds an ordered list of `question_attempt_step` rows (`question_attempt_steps` table, with `question_attempt_step_data` name/value rows). Steps are only appended. `add_step()` does `$this->steps[] = $step`.
- `manual_grade($comment, $mark, $commentformat)` builds `-comment`, `-commentformat`, and, only if a mark is given, `-mark` and `-maxmark`. It sends them through `process_action()`, which wraps them in a `question_attempt_pending_step` (with timestamp and the grading user's id) and appends it if the behaviour returns KEEP.
- Where the original is kept: the automatic grade stays in its original step. The override is a new step. `get_mark()` reads `get_last_step()->get_fraction()`, so the latest step wins. Nothing is edited in place.
- Each step carries `userid` and `timecreated`, so "who and when" is built in. The comment is the reason. In the UI it is optional, and a mark may be entered with no comment (this is the weakness the regulation closes). (s) Moodle tracker MDL-43929 shows a mark above the maximum is rejected: https://tracker-old.moodle.org/browse/MDL-43929
- Mark is stored as an absolute `-mark` plus the `-maxmark` at the time. `get_current_manual_mark()` rescales if `maxmark` changed later. This is relevant to FLS only as a warning: store the moderated result next to the max it was set against, or (FLS's case) a 0/1 flag where max is always 1 per question.

Totals and pass/fail:
- The quiz attempt sum (`quiz_attempts.sumgrades`) is recomputed from the last step of every question attempt when a manual grade is saved (I recall `quiz_attempt::process_submitted_actions`/`question_usage_by_activity::get_total_mark` then `quiz_save_best_grade`; not fetched, (?)). The gradebook grade is then rescaled by the quiz grade settings (best/average/first/last attempt). So totals are derived on write and cached on the attempt row, which matches the FLS "aggregate readers never recompute" constraint.
- Regrade is a different thing: it replays stored responses through the current question definition and writes new steps. Moodle docs call regrade of a quiz with a changed question hard to undo, and for a broken question suggest awarding everyone the full mark by hand (already noted in the prior research file; https://docs.moodle.org/en/Quiz_statistics_report). Regrade is a bulk system action, so it is not a model for a per-question moderator override.

UI placement (s): from the attempt review page ("Review attempt" from the Results report) a "Make comment or override mark" link beside each question opens a popup with mark and comment. The same thing is available per question across attempts in Results > Manual grading, which can also list auto-graded questions "if you need to edit their grades by hand". Sources: https://docs.moodle.org/en/Quiz_reports ; guides: https://baldigital.port.ac.uk/marking-moodle-quizzes , https://teachinghub.bath.ac.uk/guide/how-to-grade-view-results-of-a-moodle-quiz/ , https://www.waikato.ac.nz/elearning-resources/moodle/grades/manual-grading
- Review UI shows the moderator's comment under the question, and the mark shown is the final one. The earlier automatic mark is visible only through the "history of steps" detail in the review, (?) not verified.

Permissions (v): capability `mod/quiz:grade` "allows a user to change the scores on a quiz", default Allow for Administrator, Teacher and Non-editing Teacher: https://docs.moodle.org/en/Capabilities/mod/quiz:grade . It is one capability for both manual grading and override, per course module context. There is a separate `mod/quiz:regrade` (?).

Learner notification: none specific. The learner sees the new mark when they review the attempt, if review options allow it. (?) Moodle quiz has no override-specific message.

Gradebook override (separate feature): overridden grades get a flag icon; docs do not describe a retained original (prior research file; https://docs.moodle.org/en/Grader_report). Moodle keeps `grade_grades_history` for gradebook changes (?, not verified).

## 2. Open edX (persistent subsection grade override)

Source (v, as summarised by fetch of `lms/djangoapps/grades/models.py`): https://github.com/openedx/edx-platform/blob/master/lms/djangoapps/grades/models.py
- `PersistentSubsectionGrade` is the system grade, one row per learner and subsection.
- `PersistentSubsectionGradeOverride` is a separate table. `grade` is a `OneToOneField` to the subsection grade (`related_name='override'`, CASCADE), so at most one live override per grade. Nullable `earned_all_override`, `possible_all_override`, `earned_graded_override`, `possible_graded_override`. `system` (max 100, source of the override, for example gradebook or proctoring). `override_reason` (max 300). `created` and `modified`, both indexed, with the code comment "Created/modified timestamps prevent race-conditions when using with async rescoring tasks".
- Fields not supplied fall back to the system grade's values (`_prepare_override_params`). Original is kept because the override lives in its own row and the system grade is untouched.
- History: `history = HistoricalRecords()` (django-simple-history) on the override gives a `PersistentSubsectionGradeOverrideHistory` table. `update_or_create_override()` sets `_history_user` to the requesting user before save, so each version records who. A developer doc commit confirms: latest override in the override table, full history in the override history table "for auditing purposes": https://git.andalsoftware.com/Andal.LND/edx-platform/commit/3ce04b798368f51cc5ec310e59833ed4c1d6590e (mirror of an edx-platform docs commit).
- Replace semantics: one live row, updated in place, with history rows beside it. This is the "supersede, keep history" answer reached by a different shape from Moodle's append-only steps.

Totals: the course grade is computed from subsection grades. Readers take the override values when `get_override()` finds one (prefetched per learner and course into the request cache). A signal/task path recomputes the course grade after an override is saved, so the course grade, and therefore pass/fail and certificates, follow it (?, I did not open the signal handlers). Overrides are at subsection level, not per problem: per-problem changes go through score changes on the problem itself (docs below).

UI and permissions: Instructor Dashboard > Student Admin > View Gradebook, per-subsection "override" cell with a grade; there is also a bulk CSV with a `new_override-<id>` column (bulk is a Master's-track feature in the docs). Docs: https://docs.openedx.org/en/ulmo/educators/how-tos/data/manage_learner_grades.html ; frontend: https://github.com/openedx/frontend-app-gradebook . The export's `grade-<id>` column is the effective grade (override if any, else original). Access is course staff/instructor role; the gradebook write API requires a course staff permission (?, view file not fetched: `lms/djangoapps/grades/api/v1/gradebook_views.py`).
- Reason is a model field, but the instructor docs I found do not show it as required in the UI. (?)
- Learner notification: none found (?).

## 3. Canvas

Fudge points (s): a manual signed adjustment to a learner's whole-quiz score, entered in SpeedGrader (bottom of the window), may be negative, kept apart from the sum of question scores, so question totals no longer match the overall score. Entering a final score in the gradebook sets the fudge points automatically and leaves the question values intact. Sources: https://tigertracks.isu.edu/TDClient/1950/Portal/KB/Article/169021/Regrading-Classic-and-New-Quizzes-in-ISU-Canvas , https://community.canvaslms.com/t5/Canvas-Question-Forum/Update-Points-for-Multiple-Choice-Quiz-without-Manually/m-p/633974 . No reason field.
- Per question, an instructor can edit the points awarded on a question in SpeedGrader (Classic Quizzes) and "Update Scores" to push totals to the gradebook (s): https://confluence.esg.wsu.edu/display/KB/Classic+Quiz+in+Canvas+showing+a+total+of+0+points . That edits the question score in place on the submission, so the system mark is lost apart from the grade change log. This is the shape the FLS idea rejects.
- Quiz regrade (Classic): changes the correct answer or credit on a question and rescores all submissions; limited to multiple choice, true/false and multiple answers; affects everyone, so it parallels Moodle regrade and the deferred bulk-award spec, not this one (s): https://canvas.ubc.ca/courses/66705/modules/items/2437335 , https://tigertracks.isu.edu/TDClient/1950/Portal/KB/Article/169021/Regrading-Classic-and-New-Quizzes-in-ISU-Canvas

Grade change audit log (v): Admin Tools > Logging > Grade Change Activity lists date and time, previous and new grade, grader, student, course, assignment, whether the grader hid student names. Searchable by course, assignment, grader or student. https://community.instructure.com/en/kb/articles/661414-how-do-i-view-grade-change-activity-for-an-account . API object `GradeChangeEvent` has `grade_before`, `grade_after`, `event_type`, links to assignment, course, student, grader, page view: https://developerdocs.instructure.com/services/canvas/resources/grade_change_log . It is an append-only event log at assignment level, not per question, and has no reason field.
- Permission (v): a separate permission "Grades - view change logs" gates reading the log, distinct from the permission to grade (`manage_grades`): https://developerdocs.instructure.com/services/canvas/permissions/details/file.permissions_view_grade_changes . Lesson: split "may override" from "may see the history".
- Learner notification: Canvas can notify on "Grade changed" (a notification preference for graded submissions) (?, from memory).

## 4. Blackboard (Ultra) and D2L (light touch)

Blackboard "Override Grades": instructor overrides a Gradebook cell; the original calculated value is retained and shown, and overridden grades are marked, with the grade history available in the cell's "Grade history"/audit (?). Doc: https://help.blackboard.com/Learn/Instructor/Ultra/Grade/Grading_Tasks/Override_Grades . Not read in detail; cell-level, not per question.
D2L Brightspace: per-question score edit in the quiz attempt view ("Update question scores"/regrade), with a separate regrade for question changes. Not researched; no source cited. (?)

## 5. Patterns across systems

1. Keep the original beside the override, not under it. Moodle: append-only steps. Open edX: separate override table with its own history table. Canvas fudge points: separate additive field. Canvas question edit: overwrites (the antipattern; only the audit log keeps the old value).
2. History comes from one of two shapes: append-only rows (Moodle steps; FLS audit entries) or one live row plus a history table (Open edX with simple-history). Both give "supersede, keep every earlier one".
3. Totals are stored on write and read cached: Moodle's attempt sum, Open edX's persistent grades. Readers prefer the override; Open edX does it with `get_override()` and the export's "effective grade".
4. Reason: only Open edX has a reason column (300 chars, nullable) and Moodle has a free comment. Neither forces it. The FLS rule (required, 500) is stricter than all of them.
5. Permissions: one capability to change marks, held by teachers by default (Moodle `mod/quiz:grade`); Canvas splits write from log-view. Neither has a dedicated moderator role.
6. Notification: none of the systems notifies on override by default as far as found. The answered FLS rule (notify on verdict flip only) has no precedent here, so it is original design, and the decision point is the verdict before and after the aggregate refresh.
7. Regrade (Moodle, Canvas) is a bulk, definition-driven recompute of all attempts. It is not an override, and the two should not share a code path.
8. Override granularity: Moodle overrides per question per attempt (the closest match). Open edX and Canvas override at subsection/assignment/quiz total. Per-question override is therefore rare, and Moodle's is the only close reference.

## 6. What this means for FLS (candidate choices, not decisions)

- Model: a `QuizMarkOverride`-style row per (`FormProgress`, `FormQuestion`), append-only (Moodle shape), with `awarded` bool (0 or 1 mark), `reason`, `moderator`, `created_at`, and "current" resolved as the latest row, or a `superseded_by`/`is_current` marker. This fits the settled "keyed on FormQuestion identity, PROTECT" and the answered "keep history". An Open edX style single live row plus history table would duplicate the `record_entry` audit trail, so the append-only table plus audit entry is the closer fit.
- Store the system mark and moderated mark apart (the answers already settle a nullable moderated-scores pair on `FormProgress`). This matches Open edX's "effective grade = override else original".
- Refresh the moderated aggregate in the same transaction as the override and the audit entry; this mirrors Moodle recalculating the attempt sum on save.
- Do not copy Canvas question-score editing or Moodle's optional comment.
- Permission: a distinct moderate permission, with log or history viewing gated by the existing question-viewing and audit permissions. Canvas supports splitting write and view-log.
- Notification: no reference to copy. Compare the stored verdict before and after the refresh and notify only on a flip, per the answers.

## References

- Moodle question engine source: https://raw.githubusercontent.com/moodle/moodle/main/public/question/engine/questionattempt.php
- Moodle quiz reports (manual grading, regrade): https://docs.moodle.org/en/Quiz_reports
- Moodle `mod/quiz:grade`: https://docs.moodle.org/en/Capabilities/mod/quiz:grade
- Moodle tracker MDL-43929: https://tracker-old.moodle.org/browse/MDL-43929
- Moodle guides: https://baldigital.port.ac.uk/marking-moodle-quizzes , https://teachinghub.bath.ac.uk/guide/how-to-grade-view-results-of-a-moodle-quiz/ , https://www.waikato.ac.nz/elearning-resources/moodle/grades/manual-grading
- Open edX models: https://github.com/openedx/edx-platform/blob/master/lms/djangoapps/grades/models.py
- Open edX docs: https://docs.openedx.org/en/ulmo/educators/how-tos/data/manage_learner_grades.html ; https://github.com/openedx/frontend-app-gradebook ; https://git.andalsoftware.com/Andal.LND/edx-platform/commit/3ce04b798368f51cc5ec310e59833ed4c1d6590e
- Canvas: https://community.instructure.com/en/kb/articles/661414-how-do-i-view-grade-change-activity-for-an-account ; https://developerdocs.instructure.com/services/canvas/resources/grade_change_log ; https://developerdocs.instructure.com/services/canvas/permissions/details/file.permissions_view_grade_changes ; https://tigertracks.isu.edu/TDClient/1950/Portal/KB/Article/169021/Regrading-Classic-and-New-Quizzes-in-ISU-Canvas ; https://confluence.esg.wsu.edu/display/KB/Classic+Quiz+in+Canvas+showing+a+total+of+0+points ; https://canvas.ubc.ca/courses/66705/modules/items/2437335
- Blackboard: https://help.blackboard.com/Learn/Instructor/Ultra/Grade/Grading_Tasks/Override_Grades

status: ok
