# Research: UX patterns for the test disturbance rule

Topic `ux_patterns`. Covers (a) the warning before the exam, (b) the explanation afterwards, (c) the
educator view of the triggering event and time. Repo patterns first, then external prior art, then
a recommendation per surface.

## 1. What the repo already does (the patterns to match)

| Surface | Existing pattern | File |
|---|---|---|
| Start page, time limit | `<c-callout tone="info" class="text-left">` above the player footer, only when `form.time_limit_minutes`: "This quiz has a time limit of X. The clock starts when you press Start and does not stop if you leave. When time runs out, your quiz is submitted with the answers you have saved." | `freedom_ls/learner_interface/templates/learner_interface/course_form.html:59-63` |
| Start page, presence | One muted line under the title via `presence_notice.html`: "This page needs some activity at least every {{ duration }}." Rendered when `presence_rule` is set. | `learner_interface/partials/presence_notice.html`, included at `course_form.html:33` |
| Start page, facts | Fact pills (`form_facts.html`) with an icon, e.g. the time limit. | `freedom_ls/form_engine/templates/form_engine/partials/form_facts.html:15-18` |
| In-exam warning | Native `<dialog>` "Are you still there?", says what will happen and when ("We'll sign you out in <timer> unless you carry on"), and on a form page "Answers on this page that you haven't saved will be lost." One button, autofocused. Screen-reader announcement in an `aria-live="assertive"` region. | `learner_interface/partials/presence_clock.html` |
| Results page | A single muted sentence under the verdict heading, with a test id: "Time ran out. Your quiz was submitted with the answers you had saved." (`time_expired` context flag). | `course_form_complete.html:65-69` |
| Educator attempt review | `QuizAttemptSummaryPanel` rows: Started, Completed, "Completion reason" (`get_completion_reason_display()`), "Time limit" (only when set, as recorded on the sitting), "Pass mark (current setting)". Score and verdict are in the header stats. | `freedom_ls/educator_interface/panels/learner/quiz_attempt.py:189-220` |
| Cohort report | The learner-detail attempts table has columns Quiz, Attempt, Date, "Completion reason", Score; the reason is `attempt_row.get_completion_reason_display()`. | `freedom_ls/reports/templates/reports/partials/learner_detail.html:55-85`, `freedom_ls/reports/gather.py:447` |
| Reason labels | `CompletionReason`: "Learner submitted", "Time ran out". | `freedom_ls/form_engine/enums.py:51-55` |

Consequence: every surface already has a slot. The disturbance spec adds copy and rows to these
slots; it needs no new component.

Brand voice (`.claude/skills/brand-guidelines/voice.md`) rules that apply:
- "Plain outcomes for adults": bad news uses the word a person would say out loud, and a softer word
  that could mean something else fails. So say "fail" and "your attempt will be failed", not "may
  not count".
- "A label names what the thing is": label the row by what it tells the reader ("Reason", "Triggered
  by"), not by how it was recorded.
- Dates: `<c-datetime>` renders `3 Nov 2026, 07:37` in the viewer's zone; never hand-format.
- Name the problem, suggest the fix, leave blame out. Every sentence in a confirm is true after the
  action.

## 2. External prior art

### 2.1 Telling candidates before the exam

- Remote-proctoring vendors list leaving as a violation up front in rules pages and candidate
  guides, not on the exam screen: PSI treats leaving the room without permission as a behaviour
  that triggers a warning or termination
  (https://www.psiexams.com/test-taker-blog/tips-to-avoid-flags-in-the-psi-online-proctoring-system/);
  Pearson VUE OnVUE flags "leaving the testing space"
  (https://learn.microsoft.com/en-us/answers/a/12700445).
- Linux Foundation separates two tiers, a warning the candidate can resolve and immediate
  termination without warning, and publishes both in a policy page
  (https://docs.linuxfoundation.org/tc-docs/certification/lf-handbook2/policy-on-warnings-and-exam-terminations).
  Our rule is the second tier only, so the start page must say so flatly: there is no warning
  before the attempt ends. (The presence dialog is the one warning, and only for inactivity.)
- Respondus LockDown Browser tells students to submit before leaving, because the browser closes on
  an attempted switch
  (https://cte.bryant.edu/wp-content/uploads/2024/12/Respondus-LockDown-Browser-Recommendation.pdf).
  Pattern worth copying: the pre-exam text tells the learner the safe action ("finish and submit
  before you leave"), not only the penalty.
- Re-entry rules vary per deployment (open, via support, none)
  (https://www.byui.edu/testing-center/proctorio-guides). Pattern: state re-entry explicitly. Here
  the answer is "no re-entry: the attempt is over".
- Moodle states the timer rule on the start screen and its docs describe attempt states (In
  progress, Overdue, Never submitted, Finished)
  (https://docs.moodle.org/dev/States_of_a_quiz_attempt). Moodle's Overdue/grace model is not what
  this spec does (we complete immediately), but the lesson is that an attempt the learner never
  returned to needs its own visible state for educators.
- A candidate who disputes a termination ("exam terminated unfairly") is the failure the warning
  prevents
  (https://learn.microsoft.com/en-us/answers/questions/5927636/exam-has-been-terminated-unfairly).
  Only an anecdote, but it supports putting the rule on the start page where it can later be cited.
- No source found that tests pre-start warning wording. The results above are vendor and
  institution help pages, not UX research. Treat the recommendations below as convention, not
  evidence.

Common shape across sources: (1) rule stated before the start button, in plain words; (2) says
what counts, what happens, and whether it can be undone; (3) says the safe action; (4) is
acknowledged by the learner (some vendors force a checkbox or "I understand"). Point 4 is the only
one the repo does not do for the time limit and presence notice today, and the idea does not ask
for it. Flag it as an Open question, do not build it.

### 2.2 Telling the candidate afterwards

- Canvas auto-submits at time expiry only when the student is on the page; a student who navigated
  away stays "outstanding" until an instructor submits it, and a New Quizzes thread reports a
  submission stamped hours after the limit
  (https://it.umn.edu/services-technologies/how-tos/canvas-manually-submit-outstanding,
  https://community.canvaslms.com/t5/New-Quizzes-Discussion/ISSUE-New-Quiz-and-auto-submit-when-student-leaves-a-test-before/m-p/626017).
  Lesson that matches the idea's settled point: the completion time must be the moment of
  disturbance, not the moment cleanup ran, or the learner and educator see a misleading timestamp.
- Moodle labels the end state ("Never submitted") rather than leaving it blank
  (https://docs.moodle.org/dev/States_of_a_quiz_attempt). Lesson: a named reason, not an empty
  state.
- Vendor pages describe what triggers termination; none found describe the after-screen wording.
  The existing repo sentence for time expiry is the best local template.

Pattern for the after-screen: one sentence that names the event, states the consequence in the
same words used before the exam, and says what happens to the answers. Because the learner may have
been logged out, the explanation must also appear the next time they open the item (results page),
not only at the moment of the event. A learner whose session ended cannot see a message at that
moment.

### 2.3 Showing educators the event and time

- Canvas quiz logs list per-event rows ("Stopped viewing the Canvas quiz-taking page") with
  timestamps, reached by a "View Log" link on Moderate
  (https://oit.colorado.edu/services/teaching-learning-applications/canvas/enhancements-integrations/canvas-data/quiz-logs,
  https://teaching.usask.ca/articles/2025-03-04-understanding-canvas-quiz-logs.php). Forum reports
  say the log is incomplete and educators distrust it
  (https://community.canvaslms.com/t5/New-Quizzes-Discussion/New-Quiz-logs-don-t-track-if-students-cheat/m-p/579481).
  Lesson: show one authoritative server-recorded event, label what was detected, and do not imply
  more certainty than the signal has. For leave-and-return the signal is "no interaction for longer
  than the presence timeout", so say that rather than "left the page".
- Moodle puts the state in the attempts report column and lets teachers act on overdue attempts
  there (https://docs.moodle.org/dev/Better_handling_of_overdue_quiz_attempts). Pattern: the reason
  is a column in the report table, not only on the detail page. The repo's cohort report already
  follows it with "Completion reason".

## 3. Recommendations per surface

### (a) Start page (`course_form.html`)

- Add a second `<c-callout>` beside the time-limit one, shown only when the form's disturbance rule
  is auto-fail or auto-mark. Tone: use `warning` for auto-fail (the learner is told they will fail)
  and `info` for auto-mark, if the callout component has both; confirm in
  `claude_plugins/fls-dev/resources/templates_and_cotton.md`. If tones are too many, use `warning`
  for both so the rule is not skimmed.
- Draft copy, in the voice of the existing callouts and keeping the three-part shape (what counts,
  what happens, safe action):
  - Auto-fail: "If you log out, your session ends, or you leave this quiz and come back later, your
    attempt ends and is failed with a score of 0. It still counts as one of your attempts. Finish
    and submit before you leave."
  - Auto-mark: "If you log out, your session ends, or you leave this quiz and come back later, your
    attempt ends and is marked on the answers you have saved. Answers on a page you have not
    submitted are lost. It counts as one of your attempts."
- "Leave and come back later" needs the number, because the threshold is the presence timeout
  (answers.md). Reuse `presence_duration_text` ("... for more than 2 minutes 30 seconds") so the
  presence notice and the disturbance callout quote the same figure. The existing presence notice
  line stays; do not merge them.
- Say that switching tab or window does not count. This stops a learner assuming the worst and is
  true by the settled scope. One short clause is enough.
- Order on the page: time-limit callout, then disturbance callout, then footer with the Start
  button, so the warning is the last thing read before Start (the same slot as today). Do not hide
  it in a fact pill: pills are for neutral facts.
- Also show the rule on the "continue" state (a learner resuming an open attempt) only if the
  existing time-limit callout does. It sits under `{% if not paused %}` and is shown for all button
  actions, so the new one inherits this for free.
- Accessibility: callout is static text, no focus handling needed. The presence dialog already
  announces its own events.
- Optional, not requested: a required "I understand" tick. Flag as Open for the spec author; do
  not add by default (CLAUDE.md: do not build what is not asked).

### (b) After the attempt (`course_form_complete.html`)

- Extend the existing `{% if time_expired %}` note into a reason-keyed note: one muted paragraph
  with a test id per reason, directly under the verdict heading, matching `time-expired-note`.
  Suggest `data-testid="disturbance-note"`.
- Copy keyed on event kind (the two stored fields give the kind), each ending with what happened to
  the score:
  - Logout: "You logged out during the quiz. Your attempt was failed with a score of 0." (auto-fail)
    or "... Your quiz was marked with the answers you had saved." (auto-mark).
  - Session ended: "Your session ended during the quiz. ..."
  - Inactivity auto exit: "You were inactive for longer than {{ timeout }}, so the quiz ended. ..."
  - Left and came back: "You left the quiz and came back after more than {{ timeout }}. ..."
- When auto-fail, the verdict heading already reads as failed from the stored 0 of `max_score`;
  the note explains why. Do not show the answer-level review as if the learner had completed it
  honestly: check what the results page shows for a 0-score attempt so the score ring does not
  contradict the note (spec writer to verify in the template).
- Also show the reason in `exam_previous_attempts.html` (the list the start page shows) if it
  already shows time expiry; otherwise leave it, because the results page is the settled location.
- Show the time of the event with `<c-datetime>`: "at 3 Nov 2026, 07:37". Learners dispute a
  disturbance more easily when they can name the time.
- Keep the attempt-cap and retry-wait messaging from `attempt_decision.html` untouched; the wait
  runs from the disturbance time, so the learner sees a "try again after ..." that matches the
  note.
- Plain language per voice principle 5: "failed", not "not successful".

### (c) Educator attempt review and cohort report

Attempt review (`QuizAttemptSummaryPanel.get_rows`):
- "Completion reason" already shows "Time ran out". Add the disturbance reason as another
  `CompletionReason` label (suggest "Disturbance: auto-failed" and "Disturbance: auto-marked", or a
  single "Disturbance" label with the outcome visible in the score row; pick one in the spec).
  Recommend a single label "Disturbance" plus a new row, because the outcome (fail vs mark) is
  already in the header stats and the rule is a form setting, so repeating it in the reason
  duplicates two sources of truth.
- Add a "Triggered by" row (event kind label, e.g. "Logout", "Session ended", "Inactivity timeout",
  "Left and returned") and a "Disturbed at" row with `detail_row(..., "datetime")`, shown only
  when the sitting has an event. This follows the existing "Time limit" pattern (a row appears only
  when the data exists, taken from what was recorded on the sitting, not the form's current
  setting).
- When `Completed` differs from `Disturbed at` (should not, per the settled point) there is
  nothing to show; keep both rows anyway because the event time is the educator's evidence and
  `Completed` is the plumbing.
- Wording of detection is honest about the signal: for leave-and-return use "No activity for more
  than the presence timeout" in a help line, not "left the page". Label the kind by the thing
  detected.
- The paper panel for an auto-fail still shows the learner's saved answers marked as usual; add no
  banner there. The summary rows are the explanation.

Cohort report (`learner_detail.html`, `gather.py`):
- The table already has a "Completion reason" column. Add the event kind and time inside the same
  cell rather than a new column, e.g. "Disturbance: Logout, 3 Nov 2026, 07:37", so the table width
  does not grow (the report is a print/PDF layout, see `col-attempt-*` classes). Fall back to a
  separate "Triggered by" column only if the spec wants the cohort report filterable by event.
- `AttemptRow` in `reports/report_data.py:68` carries `completion_reason` as a display string, so
  adding a second display string (or composing it in `gather.py:447`) keeps the template
  unchanged apart from the cell. The date uses `<c-date>` today; the event time needs
  `<c-datetime>`, so import the date-time component for that cell.
- Plain outcomes: the score cell already uses the pass/fail glyph; an auto-failed 0/N shows a fail
  glyph and "0%", which agrees with the reason column.

## 4. Open questions to carry into the spec

1. One "Disturbance" completion reason with a separate event kind, or one reason per kind. The idea
   settles on a reason plus two event fields; UI copy keys off the event kind.
2. Whether the start page requires an acknowledgement. Not asked; not recommended by default.
3. Whether the callout uses the `warning` tone for both rules.
4. Wording for the leave-and-return threshold when the presence timeout comes from an enclosing
   part (the figure should be the effective one for the form, as the presence notice shows).
5. Whether `submit_on_exit` forms (deprecated alias for auto-mark) get the new callout. They
   should, since the behaviour is now the same; the exit dialog text stays unchanged.

## Sources

- https://www.psiexams.com/test-taker-blog/tips-to-avoid-flags-in-the-psi-online-proctoring-system/
- https://learn.microsoft.com/en-us/answers/a/12700445
- https://learn.microsoft.com/en-us/answers/questions/5927636/exam-has-been-terminated-unfairly
- https://docs.linuxfoundation.org/tc-docs/certification/lf-handbook2/policy-on-warnings-and-exam-terminations
- https://cte.bryant.edu/wp-content/uploads/2024/12/Respondus-LockDown-Browser-Recommendation.pdf
- https://www.byui.edu/testing-center/proctorio-guides
- https://docs.moodle.org/dev/States_of_a_quiz_attempt
- https://docs.moodle.org/dev/Better_handling_of_overdue_quiz_attempts
- https://it.umn.edu/services-technologies/how-tos/canvas-manually-submit-outstanding
- https://community.canvaslms.com/t5/New-Quizzes-Discussion/ISSUE-New-Quiz-and-auto-submit-when-student-leaves-a-test-before/m-p/626017
- https://oit.colorado.edu/services/teaching-learning-applications/canvas/enhancements-integrations/canvas-data/quiz-logs
- https://teaching.usask.ca/articles/2025-03-04-understanding-canvas-quiz-logs.php
- https://community.canvaslms.com/t5/New-Quizzes-Discussion/New-Quiz-logs-don-t-track-if-students-cheat/m-p/579481

Evidence caveat: external sources are vendor help pages and forum threads, not UX studies, and the
search found no tested pre-start wording. Copy here is derived from repo conventions and the brand
voice.

status: ok
