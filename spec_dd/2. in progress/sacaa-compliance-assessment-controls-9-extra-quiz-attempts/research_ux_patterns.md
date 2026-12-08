# Research: UX patterns for granting and revoking extra quiz attempts (topic `ux_patterns`)

Scope: where the educator action sits, the grant dialog, confirmation, grant history, revoke, and the learner "attempts used / left" line. The attempt status display (cell text, wait time wording, flags) is in spec 8's `research_ux_patterns.md` and is not repeated. Inputs: `idea.md`, `answers.md` (number default 1; optional "start now" box, off by default; revoke while unused; learner sees only the raised count).

Limits of this research: the panel-framework plugin skills `dialogs-and-quick-view` and `actions-and-bulk-actions` were not found on disk (not under `claude_plugins/` or the worktree `.venv`). Framework rules below come from `claude_plugins/fls-dev/skills/panel-framework/SKILL.md`, `fls-dev:educator-interface`, the brand `voice.md`, and the working code of the sibling actions (`LearnerRestart` in `freedom_ls/educator_interface/panels/common/registration_actions.py`, `ModerateMarkAction` in `panels/learner/mark_moderation_action.py`, and their `modal/*_confirmation.html` templates). The spec writer should check the two framework skills for anything this contradicts. Web findings come from spec 8's research and are marked as such; no new web search was run.

## 1. What the repo already does (the pattern to copy)

- Placement rule (`educator-interface` Placement table, brand visual system): a control sits beside the thing it changes. Restart course sits on the current run's row; Award/Remove mark sits in the question's quick view, and that quick view also holds the mark history. Neither action sits in a Settings tab.
- Quiz results table, Attempts cell: spec 8 is now done and the skill states the wording: "N of M used", then "K left", and while a wait runs "Next attempt opens <time>"; at zero left the at-risk "no attempts left" badge replaces "K left". `attempt_status_lines` in `panels/common/attempt_status.py` is the one source. A grant changes the numbers fed to it, not its wording.
- Dialog shape for a reasoned, irreversible change: `LearnerRestart(ReasonMixin, ConfirmAction)` with `reason_required = True`, `capability = CHANGE_LEARNER_REGISTRATION`, a title that names the person and thing ("Restart Sam's Course X?"), a body of short true sentences, `confirm_label` naming the change, `confirm_variant="error"` only because it cannot be undone, `loading_text`, hidden fields carrying what the dialog was opened on so a stale submit is refused, and a 422 `refuse(...)` for a race. Grant should reuse this skeleton (same capability check as restart, as the idea recommends).
- Dialog body for a change to numbers: `moderate_mark_confirmation.html` uses a two-column `c-panel-definition-list` with Current / Next rows. This is the right model for "before and after": brand voice says a confirm "states what is true now and what the action changes".
- Audit: restart and moderation write audit entries and surface as History rows; History tables sort/filter on time, actor, action (`educator-interface` "Audit log and History tables").

## 2. Where the action sits

Options seen:
1. A button in the Attempts cell on the quiz row. Rejected by the repo's own rules: "a cell or footer holding buttons holds buttons only; no sentence beside a button", and the Attempts cell holds status text. A button cannot share the cell with "2 of 3 used / No attempts left".
2. A row action in the table's Actions column (this is how Restart course sits on the Courses tab, and how Canvas's Moderate page puts per-student controls). Needs a new Actions column on the Quiz results table, which has none today, and it must be empty on attempt rows ("a row the viewer cannot act on leaves its buttons cell empty").
3. In the quiz row's quick view / the attempt review page Summary panel (the idea's recommendation for the review page).
4. Learner Courses tab row, beside Restart course. Wrong grain: a grant is per quiz, not per course.

Recommendation: the grant action is a row action on the quiz row of the Quiz results table (Actions column, quiz rows only, attempt rows empty; shows as a card footer button when the table is cards), plus a copy on the attempt review page's Summary panel header or its attempts definition row area (same action class, `renders_in_footer = False`). Both open the same dialog. This matches Canvas's per-student Moderate controls (source in section 6) and the FLS placement rule. The skill's Placement table needs a new row: "A learner course page's Quiz results table | Give extra attempts on a capped quiz's row; Revoke on the grant row in the History panel".

Visibility rules:
- Show only on `Form.is_attempt_limited()` quizzes (idea). A quiz with a wait but no cap shows no button (the idea's recommendation); if "start now" alone were wanted there, that is a separate, smaller feature and out of scope.
- Show on the current run only, never an earlier run's quiz rows (same rule as Restart course; grants do not carry over).
- Show to someone who may restart that learner's course; hide (not disable) otherwise. The framework hides actions the viewer cannot perform, with Needs permission the one exception for quiz previews.
- Should the button show while the learner still has attempts left? Common LMS practice (Canvas) allows adding attempts at any time. Recommend show always on capped quizzes of the current run, so staff can pre-empt a known incident; but then the dialog must show the current "N of M used" so the educator sees a grant is not yet needed. Alternative to decide in the spec: show only when none are left or a wait runs. The always-show choice is simpler and avoids a hidden affordance that appears and vanishes as attempts are used.
- Label: "Give extra attempts" (verb names its noun; brand voice: never a bare verb, "two buttons in one row never share a bare verb"). Avoid "Grant", which reads as a permission term here. Coin "extra attempts" as the noun, matching the spec name; the glossary check belongs to the spec.
- Passed quizzes: a learner who has passed has no use for extra attempts. Recommend hide on a quiz whose passed state is current, to avoid a button that tempts retake-for-better-mark; note this as a decision for the spec (the idea does not settle it).

## 3. The grant dialog

Title (names person and thing, ends in a question mark like Restart): "Give Sam Dlamini extra attempts at <Quiz title>?"

Body, top to bottom, following the repo's dialog rules (each sentence true after the action, nothing repeating the title, no help paragraph):
1. A definition list (as in moderate-mark): "Attempts used" `2 of 3`, "Attempts left" `0`, and "After this" `1 left` as the live "Next" row. The "After this" value updates as the number changes. If updating live needs HTMX, that is a cost; a static sentence "They will have N attempts in total." computed server side on submit refusal is not enough, so recommend keeping the live row only if the framework dialog already supports a dependent field, else show "Allowance now: 3 attempts" and the form's plain sentence "Adds to the 3 attempts the quiz allows."
2. Field "Extra attempts": number input, default 1, min 1. Max: Canvas lets a number be typed freely; bounded fields are common practice (an upper bound prevents `100` typos that defeat the cap). Recommend a small hard max (e.g. 5, set once as a constant) with the error "Give between 1 and 5 extra attempts." Note the SACAA tension in the idea: the regulation allows two rewrites, so a number field that defaults to 1 and is capped low keeps grants proportionate; confirm the bound with the user.
3. Field "Reason" (required, textarea, from `ReasonMixin`, label "Reason" per brand voice). Required fields stay enabled with the error shown on submit (voice rule: "A required field is not a reason to disable"). Help text under it: "Recorded with your name in the audit log." no more; it says where it goes, not what to write. Do not pre-fill suggestion chips (known incident reasons) in the first release; a free-text reason is what auditors read, and canned reasons make the audit log say nothing.
4. Optional checkbox "Let them start now": shown only while a retry wait is running at the moment the dialog opens (the dialog's GET knows). When no wait runs the checkbox is absent, not disabled and not explained; a control with nothing to do is noise. Off by default (answers.md). Help line beside it, only while shown: "Their next attempt would open at 14:30, 6 Dec. Ticking this opens it now, for the next attempt only." Time via the one date-time format (`<c-datetime>`, "6 Dec 2026, 14:30"; `voice.md` Dates and times). Do not hide the consequence: say "for the next attempt only", which matches the settled behaviour ("ends the wait before the next sitting only").
5. A refusal region (422) for races: quiz no longer capped, run restarted meanwhile, learner passed meanwhile. Reuse `refuse(...)` with a plain message ("This course was already restarted." style): "Sam Dlamini restarted this course. Extra attempts apply to the new run on its own." Include the hidden `current_registration` pattern so a stale dialog is refused.

Footer: Cancel (left), "Give extra attempts" (primary) with `loading_text = "Giving…"`. Not `error` variant: a grant is revocable while unused, so the red "this cannot be undone" styling restart uses does not apply (restart is red because irreversible). Use the default confirm variant. A button "names what the person does": "Give extra attempts", or for one, the label can stay plural; do not switch between singular and plural live.

Notify line: whether the learner is told depends on the spec's notifications decision (the idea says check `fls-dev:notifications`). Restart's dialog states "{{ name }} is told their course was restarted." and omits it for the viewer's own course. If a notification is sent, the dialog must say so in the same way, because every sentence in a confirm must be true after the action; if none is sent, say nothing. The answers say the learner sees "just the raised count" with no mention of a grant, which points to no notification, but that is a spec decision not stated in answers.md.

Self-grant: restart addresses the viewer as "you" when they act on themselves. An educator who is also the learner is an odd case; recommend the same check and a block ("You cannot give yourself extra attempts") rather than the "you" wording, since self-granting is a separation-of-duties problem auditors flag. This is not in the idea; flag it as an open question.

## 4. Confirmation

- One step: the form dialog is itself the confirm; the "after" is visible in the definition list, so no second confirm page. This is the framework's `ConfirmAction` shape (restart does the same with reason inside the one dialog). A multi-step dialog would use "Next"/"Confirm" (voice.md) but nothing here needs a lookup step.
- After success: the dialog closes and the table refreshes via the existing `registration_changed_response`-style HX response, so the quiz row now shows the raised numbers ("2 of 4 used", "2 left", the no-attempts badge gone). The feedback is the changed cell, not a toast; if the framework has a toast, the text is "Gave Sam Dlamini 1 extra attempt at <Quiz title>." (full stop, human, per voice.md: routine actions end on a full stop). Avoid "Success!".
- Do not offer "Give and give another": voice.md reserves "Add and add another" for adding records by hand; a grant is one decision about one learner and quiz.

## 5. Showing the history and where an allowance came from

Needs: educators and auditors ask "why does this learner have 4 attempts when the quiz says 3?". Settled in the idea: grants are records (who, when, how many, reason), not an edited number. Patterns:

- A one-line source in the Attempts cell, as a muted third line: "3 + 1 extra". Cheap to scan, explains the count without a click, and uses the repo's "values never joined with dashes" rule (a plus is arithmetic, not a joiner). Caveat: the cell already holds two or three lines (count, "K left", wait). Spec 8's recommendation was "one value and one optional second line". A third muted line only when a grant exists keeps normal rows unchanged. The cell on a card reads "Attempts: 2 of 4 used" then lines, which holds. Recommend: the cell says "2 of 4 used" and the quick view / history says why. Show "includes 1 extra" in the cell only if the spec wants it visible without a click; the lean option is not to, keeping the cell to spec 8's wording.
- The quiz row's quick view (the framework's quick view is the home for detail "a row does not need to be scanned") holding a "Extra attempts" list: one row per grant, newest first: Given by, Given at (`kind="datetime"`), Extra attempts (number), Reason, Status (Active, Used, Revoked). This mirrors how the question quick view holds the mark history. A Revoke button on an Active row (row action, "Revoke extra attempts", names its noun).
- The attempt review page: a definition row "Extra attempts" under "Attempts" in the details panel, "1 given by Alex Botha, 6 Dec 2026, 14:30" and the reason beneath, only when any grant exists; the full list on the quick view. Avoid a callout (spec 8 rule: nothing went wrong).
- The audit log already shows every grant as a History row; the dialog's own "Reason" is the audit entry's reason. The educator-facing "history" is therefore two views of the same record: the grant list (current state, revocable) and the audit log (event stream). They must not diverge: a revoke is a new audit entry, and the grant's row shows Revoked, never disappears (matches "records never an edited number").
- Panel or tab: a separate "Extra attempts" panel on the learner course page (between Quiz results and Completed items) is the alternative. It shows all grants for the course in one table (Quiz, Extra attempts, Given by, Given at, Reason, Status, Actions with Revoke). Pro: one place to see and revoke, and auditors see a full list on one page, no clicking a quick view per quiz. Con: another panel on a page that already has four. Recommend the panel only when the course has at least one grant (like Learning time appears only on courses that record time); otherwise the quick view alone. Spec decision; the panel makes revoke discoverable, which the quick-view-only design does not.

Status wording: "Active" (not yet used), "Used" (the learner has started the sitting it covers), "Revoked" (given then withdrawn). Plain words, no soft ones (voice.md principle 5).

## 6. Revoke while unused

- Semantics to state in the UI: a grant is "unused" while the learner's attempts used do not exceed what the quiz's base cap and earlier grants account for. Because there is no stored counter, "used" is derived: with a base cap of 3, grants of 1 and 2, and 4 attempts made, the first grant is consumed, the second is not. The spec must define the consumption order (oldest grant first) and say which rows can be revoked. A grant of several attempts partly used: revoke what remains or refuse? Recommend revoke only a wholly unused grant, since "revoke while unused" is the user's wording and a partial revoke needs a second number in the dialog.
- Revoke dialog: title "Revoke 2 extra attempts for Sam Dlamini at <Quiz title>?", body: the grant's facts (given by, given at, reason) as a definition list, then "After this they have 3 attempts in total, and have used 3." Reason required (audit entry, same `ReasonMixin`; revoking is the reversal of an auditable act, so it needs its own reason). Confirm "Revoke extra attempts"; `error` variant is reasonable because the learner may be mid-plan, but undo is just granting again, so use default styling; the spec should choose. Race: if the learner started the extra attempt while the dialog was open, the 422 refusal reads "Sam Dlamini has already used these extra attempts, so they cannot be revoked." (plain, says why).
- A revoked grant leaves a History row and a Revoked row on the grant list; the allowance returns to its earlier value, and if a learner had an open sitting the revoke must not touch it (nothing in the dialog implies cutting a running attempt short).
- Revoke also undoes "start now"? The settled text says "start now" ends the wait for the next sitting only. A revoke after a "start now" does not restore the wait (the wait is a time, not a count); say nothing about it in the revoke dialog if the spec agrees, since no sentence should promise what it does not do. Decision for the spec.
- A wrongly granted grant that has been used: no revoke; the educator cannot undo the learner's sitting. Staff who need to reset use course restart. The grant list shows Used with no button and, if useful, nothing explaining why (voice: no explanatory paragraphs on pages).

## 7. Learner-facing line (answers.md: only the raised count)

- The existing line on the learner start and results pages ("attempts used / left") just uses the raised allowance: "2 of 4 used" or "2 left". No "bonus", no "extra", no icon, no mention of who gave it or why. This follows the user's answer and is also common practice: Canvas shows a student only attempts allowed and taken, not whether the instructor raised them.
- If the learner had hit "No attempts left", the line switches back to the normal state. The open-the-quiz gate (`decide_attempt`) opens the start button; nothing explains why. A learner who remembered "3 of 3 used" and sees "3 of 4 used" may be confused; it is acceptable per the user's answer, and the learner can ask staff. Do not add an unrequested hint.
- A wait that was skipped by "start now": the learner's wait line disappears (the wait ended), which reads as normal. If the learner's page was open during the wait it is stale until reload; that is existing behaviour of server-rendered pages (the spec 8 stale-relative-time concern), so no live update is promised.
- A revoked grant lowers the number back. If a learner's page was open the start press is refused by the gate; the refusal message is the existing "no attempts left" message from spec 2. Nothing new to write.
- Educators' view of the same line shows the same raised count (the spec's own rule that all surfaces agree through `decide_attempt`).

## 8. Edge cases the design must show or refuse

| Case | Behaviour |
|---|---|
| Learner mid-sitting when granted | Allowed; the allowance changes, the open sitting continues untouched. The dialog does not mention it. |
| Quiz without a cap | No button (idea). |
| Earlier run | No button; grants do not carry over (idea). |
| Learner has passed | Recommend no button (spec decision). |
| Course restarted while dialog open | 422 with a plain message, as restart's `current_registration` pattern. |
| Wait running, box unticked | Learner has more attempts but the wait still holds them; the cell keeps "Next attempt opens <time>". No extra feedback in the dialog beyond the help line next to the box. |
| Number invalid / reason blank | Field errors on submit, dialog stays open with 422 (project HTMX rule). |
| Viewer lacks the restart permission | No button; if they hit the URL, 403/404 as the sibling actions do. |
| Viewer cannot see the learner's run (hidden cohort) | 404, as `_current_run` does. |
| Grants beyond SACAA's two rewrites | Allowed with reason and audit (idea). Optional: dialog shows a muted line when the allowance after the grant exceeds a configured count. Not in the idea; do not build unless the spec adds the site setting. |

## 9. Copy table (voice.md compliant)

| Place | Text |
|---|---|
| Row action | Give extra attempts |
| Dialog title | Give <Learner> extra attempts at <Quiz>? |
| Number field | Extra attempts |
| Reason field | Reason |
| Checkbox (only during a wait) | Let them start now |
| Checkbox help | Their next attempt opens at <time>. This opens it now, for the next attempt only. |
| Confirm button | Give extra attempts |
| Loading | Giving… |
| Refusal (restart race) | <Learner> restarted this course. Extra attempts apply to the new run on its own. |
| Revoke action | Revoke extra attempts |
| Revoke refusal | <Learner> has already used these extra attempts, so they cannot be revoked. |
| History status | Active, Used, Revoked |
| Learner start / results page | the existing "N of M used" and "K left", with the larger M |

## 10. Recommendations for the spec

1. Action: "Give extra attempts" row action on capped quiz rows of the current run in the Quiz results table (Actions column, empty on attempt rows) and on the attempt review page's Summary panel; same `ConfirmAction` + `ReasonMixin` skeleton and capability as `LearnerRestart`. Add the row to the skill's Placement table.
2. Dialog: title with learner and quiz; definition list (used, left, after this); number field default 1 with a small max; required Reason; "Let them start now" only while a wait runs, off by default, with a "next attempt only" help line; default (not red) confirm. One step, no second confirm, no "and give another".
3. History: grants are listed per quiz in the quick view (given by, given at, number, reason, Active/Used/Revoked), with Revoke on Active rows only; consider a course-level "Extra attempts" panel that appears only when a grant exists. The Attempts cell keeps spec 8's wording; no grant text in the cell unless the spec wants it visible without a click.
4. Revoke: only a wholly unused grant; own required reason; its own audit entry; the grant row stays as Revoked.
5. Learner: only the raised count in the existing line; no hint, no notification unless the spec's notification check says otherwise (and then the dialog says so).
6. Open decisions to put to the user or settle in the spec: show on passed quizzes (recommend no); upper bound on the number; self-grant block; whether a partially used multi-attempt grant can be revoked in part (recommend no); whether a course-level grants panel is worth a fifth panel; consumption order of grants; whether the learner is notified.

## Sources

- Repo: `claude_plugins/fls-dev/skills/educator-interface/SKILL.md`, `claude_plugins/fls-dev/skills/panel-framework/SKILL.md`, `.claude/skills/brand-guidelines/voice.md`, `freedom_ls/educator_interface/panels/common/registration_actions.py` (`LearnerRestart`), `freedom_ls/educator_interface/templates/educator_interface/modal/restart_course_confirmation.html` and `moderate_mark_confirmation.html`, spec 8 `research_ux_patterns.md`.
- Web (via spec 8's research, not re-fetched): Canvas Moderate page, per-student controls to give extra attempts or time: https://community.canvaslms.com/t5/Instructor-Guide/How-do-I-use-the-Moderate-page-in-New-Quizzes/ta-p/616 , https://community.canvaslms.com/docs/DOC-2979 , https://www.humboldt.edu/ctl/new-quizzes-how-add-extra-time-or-attempts . Claims about Canvas here ("anytime", "student sees only attempts allowed") are inferred from those guides, not quoted; treat as common practice, not a standard.

status: ok
