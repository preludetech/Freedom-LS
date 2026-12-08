# Research: UX patterns for score moderation (`ux_patterns`)

Spec: `sacaa-compliance-assessment-controls-1-score-moderation`. Inputs read: `idea.md`, `answers.md`, `claude_plugins/fls-dev/skills/panel-framework/SKILL.md`, `claude_plugins/fls-dev/skills/educator-interface/SKILL.md`, `.claude/skills/brand-guidelines/SKILL.md` (only its header; it defers colour and component detail elsewhere), `freedom_ls/educator_interface/panels/learner/quiz_attempt.py`, `.../templates/educator_interface/panels/quiz_attempt_paper_region.html`, `.../partials/quiz_attempt_verdict.html`.

## 1. What the page is today

- `QuizAttemptStack` (a `PanelStack`) holds `QuizAttemptSummaryPanel` (an `InstanceDetailsPanel`) and `QuizAttemptPaperPanel` (a `LazyBodyPanel`). Score, Percentage and Result are `HeaderStat`s from `QuizAttemptInstanceView.get_stats()`.
- Each question is drawn by `form_engine/answers/question.html`, then `partials/quiz_attempt_verdict.html`, which prints one line per question: icon plus "Marked correct", "Marked incorrect" or "Not marked", from `QuestionMark(verdict, answered)` built by `_mark`.
- The paper loads only on the page's own htmx request and each load is recorded with `record_question_view`. That is the natural gate for the control, because the control is on the paper.
- The attempt page is `in_menu = False`, reached from the learner's Courses tab. The educator-interface skill's Placement table has no row for it yet. The spec must add one.

## 2. Findings from other LMSs

- Moodle: the teacher opens an attempt and uses "Make comment or override mark". A pop-up holds a comment box and a mark field, and the override is per question. Removing the override returns the question to the automatic mark. The comment is attached to the override, and a known bug (MDL-43929) lost it when the mark was invalid, so the reason must survive a failed validation. Moodle also offers a regrade-all path after a question edit, which FLS defers (out of scope: bulk). Sources: https://docs.moodle.org/404/en/Quiz_manual_grading_report, https://www.trinitydc.edu/moodle/?p=3117, https://tracker-old.moodle.org/browse/MDL-43929, https://baldigital.port.ac.uk/marking-moodle-quizzes
- Canvas: Gradebook History is a read-only audit log of who changed which grade, filterable by student, grader, assignment and date, kept 365 days. The same data comes from an admin Grade Change Activity log and an API. The log is separate from the grading screen. FLS must keep entries forever, so the log is the existing audit log, and the attempt page shows a short per-question history. Sources: https://www.kent.edu/regional-campuses/quick-tip-gradebook-history, https://community.instructure.com/en/kb/articles/661414-how-do-i-view-grade-change-activity-for-an-account, https://developerdocs.instructure.com/services/canvas/resources/grade_change_log
- Open edX: an instructor overrides one learner's problem score from the Student Admin page, the Gradebook or the Staff Debug viewer, in a "Score Override" field. I found no documented reason field and no visible override history. That is the pattern to avoid for a regulated record. Sources: https://docs.openedx.org/en/ulmo/educators/how-tos/data/manage_learner_grades.html, https://appsembler.com/docs/changing-a-score/
- Gradescope: a learner files a regrade request per question, the instructor replies and closes it, the learner is emailed and sees the new per-question score, and the grader is anonymous to the learner. The learner-facing result is the new score with the instructor's reply. A learner-facing appeal flow is out of scope for FLS, but the "per question, reply, email on close" shape matches the verdict-flip notification. Sources: https://help.gradescope.com/article/sr7x5r3ryw, https://help.gradescope.com/article/8hchz9h8wh
- Not found: a primary page showing how any of these LMSs draws system and moderated marks side by side, or what they show in PDFs. The side-by-side advice below comes from the regulation text in `idea.md` and the project rules, not from LMS prior art. Treat it as a design recommendation, not a documented norm.

## 3. Recommendations that fit the panel framework

### 3.1 Control: inline per question, not a per-row table action

The paper is a flow of questions, not a data table, so there is no row to hold an action. The panel framework says a control sits beside the thing it changes, so the control goes in each question's verdict block (`quiz_attempt_verdict.html`).

- One small `secondary` trigger per question, rendered with `{% render_action %}` or `<c-modal-trigger>` (always `size="small"`), not `primary` or `error`.
- Label names its object, because several triggers on one page would share a bare verb. Use "Moderate question 3" (the number from `question_positions`). Its accessible name carries the same text. The framework requires "no two share a bare verb" and `aria_label` on repeated triggers.
- When the question is already moderated the label reads "Change moderation of question 3". Reversing is an override back to the system mark, so there is no separate Remove button. That keeps the destructive-looking button off the page, and "nothing is deleted" is visible in the wording.
- A viewer without both permissions gets no trigger (idea: "the control is not shown and the action is refused"). The framework's rule for a row the viewer cannot act on: state the fields, leave the buttons empty, no explanatory note. A disabled "Needs permission" button is allowed only where a spec keeps a withheld action, and the idea says not shown, so show nothing.
- Show the trigger only on a completed QUIZ attempt. The review page already only opens for those.
- A trigger sits in a footer holding buttons only. Do not put a sentence beside it. The system-versus-moderated text goes in the verdict line above it.
- Implementation shape: a `FormPanelAction` or `ConfirmAction` with `ReasonMixin`, with `row_param = "question"` and `get_row_object` / `get_hidden_fields` carrying the `FormQuestion`. The paper panel is a `LazyBodyPanel`, so after a save the action must refresh the paper region and the header stats. Check `refresh_events` on the paper region. The header stats are not inside a panel, so name the mechanism in the spec (full reload of the page body versus an event the header listens to). This is an open point for the spec.

### 3.2 Dialog: ReasonForm with a required reason and an explicit new mark

- Use `ReasonMixin` with `reason_required = True` and `reason_max_length = 500` (the audit column length). A required reason means a reason in the dialog's body textarea, with the field error as one line under the field.
- The dialog states what is true now and what the action changes, naming the records. For example: "Question 3 is marked incorrect by the system. Award the mark to Jane Doe's attempt 2 of Quiz X?" Because questions score 1 point, the new mark is binary. Use a choice rather than a free number: `reason_choices` (always required) with "Award the mark" and "Remove the mark", or one confirm that flips to the other state. The choice list can be built per request with `get_reason_choices(ctx)` so only the opposite of the current effective mark is offered. This removes a no-op override (moderated mark equal to the current one), which the spec should also refuse server-side with `refusal_response`.
- The framework's `reason_choices` doc says the text becomes "Details" and the choice is the value. If a "Why" label reads better ("Reason for moderation"), the spec should decide whether that needs a framework change. Do not widen the generic framework silently.
- The body also shows the consequence on the total and verdict when it changes: "Score goes from 6/10 to 7/10. The result changes from Failed to Passed." This uses the same helpers as the aggregate refresh. It matters because a moderated verdict flip also notifies the learner, so the moderator should see it before confirming. The confirm button is `primary` ("Award mark" / "Remove mark"), not `error`: it flips a state and does not delete a row. Loading text ends in "…", for example "Saving moderation…". Cancel is at the left and is supplied by `<c-modal-footer>`.
- A 422 for validation errors (project rule). A failed request shows the shared request-error partial. Never lose the typed reason on a 422: re-render the dialog with the text in place.
- Without JavaScript the confirmation URL renders the page with the same modal open over it. This comes free from the framework.

### 3.3 Showing system and moderated marks side by side, per question

Recommended: replace the single verdict line by a small two-column definition pair, only for a moderated question. An unmoderated question keeps today's one line, so a page with no moderation looks exactly as it does now.

```
System mark:      Marked incorrect        (muted, icon)
Moderated mark:   Marked correct   [Moderated]   (on-surface, success icon)
```

- Use text labels "System mark" and "Moderated mark" with a `<c-panel-status-badge>` reading "Moderated" (short, one line) on the moderated line. Do not use strikethrough on the system mark. Reasons: the regulation says both marks are kept and the system mark is the unmanipulated record. Strikethrough reads as "void" and for some screen readers is silent. A muted but fully legible system mark plus an explicit label is accessible and honest.
- Never rely on colour alone. The existing verdict line already pairs an icon with text, so keep that. The two-line layout uses `<c-panel-definition-list>` / `<c-panel-definition-row label>` so labels line up and a card on a phone reads "System mark: Marked incorrect".
- The effective mark is the one the rest of the page uses. State it once as the verdict (the moderated mark), and show the system mark as "System mark".
- A per-question line for a moderated question may carry the latest reason and who and when in one muted line under the pair: "Moderated by Sam Lee on 12 Mar 2026: Question was ambiguous." This is detail the framework keeps out of a row, so the long form (full history) goes behind a disclosure or the quick view (see 3.4). The reason can be long (500 characters), so truncate in the line and show in full in the history.

### 3.4 Override history, who and why

- Each question with at least one override carries a "History (N)" disclosure under its verdict block. A disclosure uses the icon chevron and `aria-expanded`, and the chevron turns while open.
- The history is a short list, oldest to newest or newest first (pick one; newest first suits "who changed it last"). Each entry has the same shape: moderator name (`<c-panel-person-link>` is for rows, so a plain name is acceptable here; follow existing audit-log display), `<c-panel-datetime>`, "System mark: incorrect, Moderated mark: correct", and the reason as body text. Superseded entries show a muted "Superseded" label. The current one shows "Current". Reversing an override to the system mark reads "Moderated mark set back to the system mark" with its own reason, and never shows as deleted.
- This list is read-only. It is not an `EditableListPanel` (that has Edit and Remove, and nothing may be edited or removed).
- The audit log is still the full record. Link the history disclosure's footer to the organisation Audit log filtered on the action and the attempt only if that filter already exists. If it does not, skip it (do not build functionality not requested). `AuditActionFilter` and a target filter exist, so check for it.
- Gradescope hides the grader from the learner, but a regulator wants a visible moderator. Keep names on the educator page (needs the moderator's display name stored or reachable, since users may be deactivated, so record the label via `record_entry` the same way `actor_label` does). The learner page does not show names.

### 3.5 Totals and pass or fail when moderated

Header stats today: Score, Percentage, Result, from `quiz_attempt_result`. Recommended:

- The header shows the effective numbers (the moderated ones). Stats are the one place the page states the verdict, so a moderated attempt must not show a stale "Failed".
- Add one `HeaderStat` "System score" ("6/10") only when the attempt is moderated, beside Score ("7/10"). Do not add a second Percentage and Result stat. A header states each fact once. Put the full system versus moderated comparison in a new "Moderation" panel (below), where the system percentage and system result can sit as a two-column pair.
- A `StatusBadge` reading "Moderated" in the header's `badge` slot is allowed, because the badge slot carries a state only when it differs from the default, and a moderated attempt does. Use that rather than a callout.
- `QuizAttemptSummaryPanel` already shows "Pass mark (current setting)". The new panel can restate "Result: Failed by the system, Passed after moderation" in one row so a verdict flip is explicit. Keep `Failed` and `Passed` wording identical to the existing header verdicts.
- Quick view (`quick_views/quiz_attempt.html`) and the Courses tab quiz attempts table should show the effective score. The table gains a "Moderated" badge in its result cell, short and on one line. The detail (system score) lives in the quick view, not the row, as the framework wants for detail a row does not need to be scanned.
- `score_outdated` callout: `compute_quiz_scores` applies overrides, so the callout does not fire on a moderated attempt. Keep the callout's text unchanged. If a question was edited and an override exists, the effective numbers still follow the override.

### 3.6 A "Moderation" panel on the attempt page

Add one panel to `QuizAttemptStack`, after Summary and before Paper, shown only when the attempt has at least one override. It does one job: summarise moderation. It is an `InstanceDetailsPanel` with rows: "Questions moderated" (count), "System score" / "Moderated score" (as `detail_row` text), "System result" / "Moderated result", "Last moderated" (`datetime`) and "Moderated by". This is the place that satisfies "show system and moderated marks side by side" at the attempt level, while the paper shows it per question. A panel with no data is not drawn (the framework avoids an empty panel).

### 3.7 What the learner sees

- The settled idea: the learner sees the moderated result in the results page, attempt list, course progress and unlocking. The question is whether to label it.
- Recommendation: show the moderated result as the result, with a small "Moderated" badge on the attempt in the attempt list and on the results page, and state per question nothing about who or why. Reasons:
  - Regulation: marks cannot be manipulated, and a record is kept with the results. A learner who sees a mark that differs from what they remember from the sitting (a pass where the screen said fail) is better served by a label than by silence. It avoids a silent change.
  - Gradescope shows learners the new per-question score and the instructor's reply, and hides who replied. FLS has no reply or appeal flow, so skip the reason text on the learner page. The reason is an internal moderation record (it may name a defective question, which may be sensitive to the question bank).
  - Do not show the system mark to the learner. The "system mark" is a regulatory record held for the educator and the regulator. The learner's page shows one number.
- This leaves one choice for the spec to confirm with the product owner: badge or no badge. Fallback if the answer is "no indication": show the moderated result only. The educator and the report still show both marks, so the regulation holds.
- A question the learner can review (if the results page shows correct and incorrect per question) shows the moderated verdict. Wording: "Marked correct" with a "Moderated" badge. It never says "Marked incorrect" for a question awarded by a moderator.

### 3.8 Notification copy for a verdict flip

`answers.md` settles: notify the learner on a verdict flip only, both directions (fail to pass, pass to fail). Use the `notifications` skill's required checklist (read `claude_plugins/fls-dev/skills/notifications/SKILL.md` before writing). Copy rules from the brand voice (plain, calm, no exclamation marks; the skill carries tone details). Suggested copy, to be checked against the brand voice:

- Fail to pass. Title: "Your result for {quiz title} has changed". Body: "After a review of the quiz, your result for attempt {n} is now Passed. Your score is {score}/{max}." Link: the results page for that attempt.
- Pass to fail. Same title. Body: "After a review of the quiz, your result for attempt {n} is now Not passed. Your score is {score}/{max}." Link: the same page. Pass-to-fail is the sensitive one, because it can lock a learner out of content. State what changes next in one sentence if it does ("Content that needed this pass is locked again until you pass"), only if unlocking really re-locks, which the spec must confirm from `quiz_verdict` and `attempt_completes_form`.
- Do not name the moderator or the question in the notification. Do not include the reason. Do not use "marked wrong" or "your marks were removed".
- Wording must say "Passed" and "Not passed" the way the learner page does (check the learner page's own labels, because the educator header uses "Failed").
- Several overrides in one sitting should fire at most one notification, because only a net flip of the verdict notifies. Compute the verdict before and after inside the same transaction and notify only if they differ. A reverse back to the original verdict in a later override flips again and notifies again. That is correct.
- Send after commit (`transaction.on_commit`), so a rolled-back override does not notify.
- A learner who has no email-notification setting still gets the in-app one, per the `notifications` skill.

### 3.9 Reports and PDFs with two marks

- Cohort report on screen: a learner's quiz result cell shows the effective result, and a moderated cell carries a "Moderated" badge. The system mark is in a second, adjacent column "System score" (or a row detail), shown only when the report has at least one moderated attempt, to keep the common report unchanged. The report's table is read-only with no action column, so it may scroll sideways inside its own region (the framework allows that). Its name column keeps a minimum width, and the badge stays on one line.
- PDF: tables in print have no hover or disclosure, so show both values inline, as text, not as colour. For a moderated cell: "7/10 (system 6/10, moderated)". For an unmoderated cell: "6/10". A footnote line at the foot of the PDF: "Moderated marks replace system marks. System marks are shown in brackets and are never changed." Print the moderator reason and name only in a separate "Moderation record" section at the end (one row per moderated question: learner, quiz, question, system mark, moderated mark, moderator, date, reason). The regulation says "a record from the moderator showing the student mark awarded must be kept with the results", so this section is that record. It must print with the results, not only live in the audit log.
- Use text labels for both marks in print. Strikethrough is lost or ambiguous in plain text and CSV, and colour is lost in greyscale.
- CSV export (`escape_csv_formula` exists): two columns "System score" and "Moderated score" (empty when not moderated), plus "Result" as effective. A flat export needs both columns because there is no badge.
- `build_sat_questions` (idea) gets the effective verdict and also carries the system verdict, so the report can show both.
- Mixed attempts: the PDF header or table caption names which mark the "Score" column is: "Score (after moderation)".

## 4. Wording and copy (brand voice)

The brand skill defers detail, so run `Skill(brand-guidelines)` when writing final copy. Suggested names, consistent with the domain glossary the idea says must get the noun first: "Moderated mark", "System mark", "Moderator" (the role), "Moderate quiz marks" (the permission). Do not call it "override" in user-facing text, because override sounds like a bypass of a control. "Moderation" matches the regulation. Use "override" only in code and the audit action if the glossary allows.

## 5. Pitfalls to design against

- A moderated mark equal to the current effective mark (no-op): refuse in the dialog and on the server.
- A stale page: two moderators edit one question. Use the superseding rule and show the last moderation in the dialog ("Last moderated by X"). Write both in order. Consider a hidden "current override id" field in the dialog and refuse with `refusal_response` if it changed.
- The paper region is lazy: after a save, refresh the region and the header stats, and keep focus on the question's trigger (the framework's focus rule for dialogs closed after a change is a named element and a polite announcement in `#scope-announcer`; the spec should name it, "Moderated question 3.").
- Phone widths: the verdict pair and the history disclosure must stay inside 375px. The badge is on one line, the trigger is as wide as its label and its hit area is 44px.
- Accessibility: the pair uses text labels, and the "Moderated" badge is text. The disclosure uses `aria-expanded` and `aria-controls`. No `text-sm` in the dialog body.
- Invariant tests apply: no hand-styled anchors, every dialog is header, body and footer, no `<c-callout>` in an educator template, no `role="alert"` outside the callout, every `ReasonMixin` subclass submits through `handle_submit`, and a Playwright test calls `assert_canvas_holds_only_boxes` for any new panel.

## 6. Decisions to hand to the spec

1. Trigger label "Moderate question N" and "Change moderation of question N", inline in the verdict block, no Remove button.
2. Dialog: `ReasonMixin`, `reason_required`, length 500, one binary choice, consequence line on total and verdict, `primary` confirm.
3. Per question: two labelled lines ("System mark", "Moderated mark" plus "Moderated" badge), no strikethrough, history in a disclosure, newest first.
4. Header stats show effective values, one added "System score" stat and a "Moderated" header badge, with a new "Moderation" panel holding the side-by-side comparison.
5. Learner: effective result with a "Moderated" badge, no system mark, no reason, no moderator name. Confirm badge versus none with the product owner.
6. Notification only on a net verdict flip, after commit, no moderator name and no reason in the copy.
7. Reports: effective score plus "system" in brackets on screen and PDF, a "Moderation record" section in the PDF, two columns in CSV.
8. Add the attempt page's moderation row to the educator-interface skill's Placement table.

Sources:
- https://docs.moodle.org/404/en/Quiz_manual_grading_report
- https://www.trinitydc.edu/moodle/?p=3117
- https://tracker-old.moodle.org/browse/MDL-43929
- https://baldigital.port.ac.uk/marking-moodle-quizzes
- https://www.kent.edu/regional-campuses/quick-tip-gradebook-history
- https://community.instructure.com/en/kb/articles/661414-how-do-i-view-grade-change-activity-for-an-account
- https://developerdocs.instructure.com/services/canvas/resources/grade_change_log
- https://docs.openedx.org/en/ulmo/educators/how-tos/data/manage_learner_grades.html
- https://appsembler.com/docs/changing-a-score/
- https://help.gradescope.com/article/sr7x5r3ryw
- https://help.gradescope.com/article/8hchz9h8wh

status: ok
