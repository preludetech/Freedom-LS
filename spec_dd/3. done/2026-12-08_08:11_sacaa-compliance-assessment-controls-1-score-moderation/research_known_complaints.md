# Research: known complaints about grade overrides, regrading and moderation

Scope: Moodle, Canvas, Blackboard, Open edX (from search summaries, not full thread reads). D2L and Gradescope were not searched. Treat each item as a pattern, not a verified bug report.

## Findings by complaint

### 1. Manual marks lost or ignored on regrade
- Moodle: forum threads report regrading zeroing or changing scores. See https://moodle.org/mod/forum/discuss.php?d=1307 and https://moodle.org/mod/forum/discuss.php?d=161802.
- Moodle: a later attempt that builds on a previous one does not copy the teacher's manual grade, so every question needs regrading. See https://moodle.org/mod/forum/discuss.php?d=332687.
- Moodle: the Regrade action does not change manually graded question states. See https://docs.moodle.org/503/en/Quiz_grades_report.
- Canvas: New Quizzes manual scores revert when a result-view or multiple-attempts setting is toggled. See https://community.canvaslms.com/t5/Known-Issues/OPEN-New-Quiz-scores-are-reverting-when-Restrict-student-result/ta-p/589396.
- Canvas: override scores vanished for all students with no history of who removed them. See https://community.canvaslms.com/t5/Canvas-Question-Forum/Override-Scores-Missing/m-p/561426.

### 2. Confusion about which mark counts
- Moodle: the overview table shows only the revised grade. The original sits as a separate "Manual grade" entry inside the attempt. See https://moodle.org/mod/forum/discuss.php?d=18281.
- Moodle: a gradebook item flagged "overridden" detaches from the activity. The teacher must clear the override to hand control back. See https://moodle.org/mod/forum/discuss.php?d=167833.
- Canvas: "Edited grade and now it doesn't count". See https://community.canvaslms.com/t5/Question-Forum/Edited-grade-and-now-it-doesn-t-count/m-p/466198.

### 3. Quiz, gradebook and report mismatch (override not propagating)
- Moodle MDL-15847: changing question marks without regrading left the quiz review and the gradebook out of step. See https://tracker-old.moodle.org/browse/MDL-15847.
- Moodle MDL-38732: a concurrent gradebook edit overwrote a quiz grade with a dash. See https://tracker-old.moodle.org/browse/MDL-38732.
- Canvas: a regrade did not update student submissions, and Gradebook history did not show it. See https://community.canvaslms.com/t5/Archived-Questions/Quiz-question-regrade-didn-t-change-student-scores/m-p/417629/highlight/true and https://support.csuchico.edu/TDClient/1984/Portal/KB/ArticleDet?ID=114626.
- Canvas: a regrade did not touch every student's question. See https://community.canvaslms.com/t5/Canvas-Question-Forum/Canvas-Regrading-didn-t-regrade-all-the-students-questions/m-p/551669/highlight/true.

### 4. Override not reaching completion or certificates
- Open edX: a learner marked passed by hand still showed incomplete and got no certificate. See https://discuss.openedx.org/t/progress-shows-0-but-course-is-passed-and-certificate-should-be-issued/13719.
- Open edX: certificate exceptions are a separate mechanism from grades. The grade stays 0% and the progress bar disagrees with the certificate. See https://discuss.openedx.org/t/open-edx-certificate-exceptions-dont-show-on-progress-bar/3844.
- Open edX: override changes must be pushed explicitly to downstream credentials, which is why `notify_credentials` was added for overrides. See https://git.andalsoftware.com/Andal.LND/edx-platform/src/commit/dbfe2a3f2b99dcba2fec285c204f3cb1e2ddbf5a.
- Open edX: certificates can need an admin to regenerate them after a change. See https://groups.google.com/g/edx-code/c/A-qExl6Bqp4/m/QaitZaupAQAJ.

### 5. Audit trail and reason
- Blackboard treats Grade History as an audit feature. Each override and each revert is logged, and the log is exportable by date range. See https://help.blackboard.com/Learn/Instructor/Original/Grade/Grade_History and https://help.blackboard.com/Learn/Instructor/Original/Grade/Grading_Tasks/Override_Grades.
- Reports of data loss (the Canvas "Override Scores Missing" thread above) are worse where no history exists.
- Canvas advice is to overwrite the score or add fudge points, which hides the original. See https://community.canvaslms.com/t5/Question-Forum/How-to-adjust-just-one-student-s-score-to-remove-lateness/m-p/440857.
- Canvas: a regraded question did not keep the original. See https://community.canvaslms.com/t5/Question-Forum/Regraded-a-Question-in-New-Quiz-and-it-didn-t-keep-the-original/td-p/421898.
- Not found: any source showing a reason field is required. Blackboard and Canvas history record who, when and what, not why. The required reason is therefore a gap the spec fills.

### 6. Per-attempt tedium
- Moodle and Canvas regrade tools exist for correcting answers, but manual overrides are one attempt or one student at a time. This is why the idea defers the bulk award to a later spec.

### 7. Learners surprised, notifications, permissions
- No strong thread was found on notification spam or permission confusion in the sources searched. Weak signal only: grade changes that appear without explanation, as in the Canvas "Override Scores Missing" thread. This supports the verdict-flip notification decision in `answers.md`, plus a visible "moderated" label.

## Pitfalls the spec should guard against
1. Never write the moderated mark over `scores`. Hold a separate nullable pair so the system mark survives. This is the Canvas overwrite and fudge-points failure.
2. Overrides must survive regrade and recompute. No regrade, recompute or "score outdated" path may drop or ignore them. Pin this with tests: `compute_quiz_scores` and `stored_score_outdated`, plus any future re-score or question-version change. The override is keyed on `FormQuestion`, not on option rows.
3. Keep the moderated aggregate in step with the overrides. Refresh it on every save, supersede and reversal, in the same transaction as the audit entry, so quiz, report and certificate never disagree (Moodle MDL-15847).
4. Propagate the new verdict to `CourseProgress`, unlocking and certificate or completion. Send the same recalculation as `form_attempt_completed`. Test both directions, fail to pass and pass to fail (Open edX).
5. One reader, one rule. Route every reader through one helper that picks the moderated value when present. Audit the list in the idea: reports, `build_sat_questions`, at-risk, learner results page, attempt list, PDF. A single missed reader produces the "report shows the wrong mark" complaint.
6. Show both marks, labelled, side by side on the review and cohort report. Make clear which one counts, and mark moderated questions. Do not hide the original in a sub-entry (Moodle "Manual grade" confusion).
7. Make reversal explicit. Reverting is an override back to the system mark. Superseded overrides stay as history, each with its own audit entry, with nothing deleted. Reversal restores the system mark and does not leave a stale "overridden" flag (Moodle).
8. Require the reason (max 500) and log old mark, new mark, actor and time. Refuse a blank or whitespace-only reason server-side, not just in the form.
9. Guard concurrent edits. Two moderators on one attempt, or a moderator and a learner submit, must not silently overwrite each other. Use a transaction and a lock or uniqueness on (`FormProgress`, `FormQuestion`) for the current override (Moodle MDL-38732).
10. Restrict to completed QUIZ attempts. Refuse the action server-side for open attempts and non-QUIZ forms, not only by hiding the control.
11. Enforce both permissions (moderate plus question-viewing) on the view and the action. Hide the control when missing and refuse the POST. Keep the new role minimal so permission grants are not confusing.
12. Notify only on a verdict flip, once per save, not per question. Batch so a multi-question edit sends at most one message, as decided. Show the moderated result on the learner pages regardless of notification.
13. Keep `max_score` and the percentage maths consistent. Check that `quiz_percentage()`, `passed()` and `quiz_verdict` pick the moderated pair together. Do not mix a moderated numerator with a system denominator in one view.
14. Out-of-scope boundaries to state in the spec: no bulk award, no per-attempt total override, no appeal flow. These are the main sources of tedium complaints, so name them as deferred.

status: ok
