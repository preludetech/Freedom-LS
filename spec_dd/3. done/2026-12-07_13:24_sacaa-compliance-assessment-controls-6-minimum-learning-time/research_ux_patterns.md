# Research: UX patterns for minimum learning time

Question: how do learning products show a learner the minimum learning time still owed (countdown, disabled Next with reason, progress indicator, locked-quiz message), and how do they show educators time spent per item and per course? Findings are fitted to the existing FLS templates.

## 1. What FLS already has that the design should reuse

- **Topic page** (`freedom_ls/learner_interface/templates/learner_interface/course_topic.html`): markdown, then `<c-player-footer>` with a `<form method="post">` holding a `<c-button name="mark_complete">` ("Next" or "Finish Course"). Page title block already includes `partials/presence_notice.html`; `presence_clock.html` sits at the top of `content`.
- **Player footer** (`cotton/player-footer.html`): Previous left, forward control in the slot, right. Shared by topics, form start pages and form completion pages, so one blocked-forward pattern can serve all three.
- **Quiz start page** (`course_form.html`): fact pills, `partials/attempt_decision.html`, a `<c-callout tone="info">` for the time limit, then the footer with Start/Continue buttons.
- **Closest existing precedent: the attempt-wait countdown** (`partials/attempt_decision.html`). Attempt wait shows a sentence ("You can try again at 14:30 (in 12 min)."), an Alpine `attemptCountdown` component driven by `data-remaining-seconds`, a **disabled real submit button** (`#attempt-retry-button`) with `aria_describedby="attempt-wait-reason"`, an `x-show` swap to "You can try again now.", and an `sr-only role="status"` announcement. Minimum-time on the quiz start page and the topic Next is the same shape, so reuse or generalise it rather than inventing a second countdown.
- **Voice rule** (`.claude/skills/brand-guidelines/voice.md`, "Dialogs and list pages"): "A disabled action shows its reason beside the control, and the control names it with `aria-describedby`." Also: a refusal uses the plain word, the reason is labelled "Reason", bad news is said as a person would say it, and times use `{% local_time %}`, `<c-date>`, `<c-datetime>` (a template never writes a format).
- **Educator view**: `educator_interface/panels/learner_courses.html` already has a per-course table (Course, Status, Progress, Items, Last completed), a `<c-panel-progress-bar>`, a collapsible "Completed items (N)" `<details>` list using `<c-panel-list-row>` with a trailing date, and a card layout for narrow screens via `<c-panel-definition-row>`. Learning time slots into these without new structure.

## 2. Patterns for the learner

### 2.1 Disabled Next with a visible reason (recommended primary pattern)

Consensus across accessibility guidance: a control that is unavailable must say why, in text next to it, and the control must reference that text.

- MDN: `aria-disabled` marks an element perceivable but not operable; it does not block clicks, so the server (or JS) must still refuse. https://developer.mozilla.org/en-US/docs/Web/Accessibility/ARIA/Reference/Attributes/aria-disabled
- Native `disabled` removes the button from the tab order, so keyboard and screen reader users may never find it. Several design systems (Vivid, USWDS, PatternFly) therefore prefer `aria-disabled="true"` plus a click guard, with the reason linked by `aria-describedby`. https://vivid.vonage.com/components/button/accessibility/ , https://patternfly.org/components/button/accessibility
- Wix design system: when the reason is not inside the control, point to a visible explanation with `aria-describedby`. https://dev.wix.com/docs/wix-design-system/guidelines/interaction-behavior/disabled-states
- Contrary view: disabling hurts usability and an error on submit may be better. https://adrianroselli.com/dont-disable-form-controls , https://smashingmagazine.com/2021/08/frustrating-design-patterns-disabled-buttons/ , USWDS research notes https://github.com/uswds/uswds/wiki/Disabled-States-Research-Findings-2023
- Fit to FLS: the attempt-retry button is already a real disabled button with `aria-describedby`; staying consistent with it is a defensible choice and the voice guide mandates the reason beside the control. The server-side check in `view_topic` remains the real gate (spec requirement), so the disabled state is only presentation. If the spec prefers `aria-disabled`, the Next form must still POST-refuse; note that a native disabled submit cannot be activated by keyboard at all, which is fine here because the server also refuses.
- Copy shape that fits the voice (plain, specific, no softener):
  - Topic: "Next opens after 4 more minutes of learning time on this page. You have spent 6 of 10 minutes."
  - Course part: "This part needs 45 minutes of learning time before you can finish it. You have spent 31."
  - Quiz start: "This quiz opens after 3 h of learning time on the course. You have spent 2 h 10 min, 50 min to go."
  Use "learning time" consistently (the idea's term), not "time on page" or "seat time".

### 2.2 Countdown that counts active time, not wall clock

Authoring-tool communities show two common approaches: a visible timer telling the learner when Next activates, and hiding or greying the button until a delay has passed (Articulate/Captivate forum threads, e.g. https://community.articulate.com/discussions/discuss/disable-next-button-untill-specified-time-has-elapsed/644337/replies/644346 and https://community.adobe.com/t5/captivate-discussions/course-minimum-time-requirement/m-p/9852313). Those are client-only and spoofable; the FLS design differs in that the server counts.

Design points specific to FLS:
- The remaining time only drops while the learner is active (signal from spec 4). A wall-clock countdown would lie once the learner is idle or the tab is hidden. So the client display should tick only while the activity detector says active, and freeze otherwise, with the authoritative figure re-read from each activity report response.
- Show a "paused" state in words when the clock is frozen ("Counting stops when you are idle."), so a stuck number is explained. This pairs with the existing presence notice and dialog.
- The server holds the truth. After each report, update the remaining seconds from the response (HTMX swap of a small fragment or JSON for the Alpine component), so a forged or lagging client cannot show "ready" early. When remaining reaches zero, enable Next and announce it, as `attemptCountdown` does ("You can try again now." plus `sr-only role="status"`).
- Accessibility of a ticking number: do not put `aria-live` on a per-second counter; it floods screen readers. Keep the ticking text `aria-hidden` while counting (as the attempt countdown already does with `x-bind:aria-hidden="waiting"`) and announce only coarse milestones and the ready state through the `role="status"` region. A coarse display (minutes, not seconds, until the last minute) also reads calmer.
- Refresh: after a reload or return hours later the stored counter, not the client, supplies the starting value.

### 2.3 Progress indicator (secondary, for long minimums)

For minimums of tens of minutes or hours (course part, quiz), a bar plus text beats a bare countdown: "31 of 45 minutes". FLS already has `cotton/course-progress-bar.html` (learner) and `<c-panel-progress-bar>` (educator, takes `percentage` and `label`). Pattern: a slim bar under the reason sentence with the numbers in text; the bar is decoration, the sentence is the accessible content (`label` still set). Keep the text as the primary carrier; colour alone must not signal state.

Where to show: on the topic page above the footer (not in the title block, which holds the presence notice), and beside the Next control. A learner who has met the minimum sees nothing extra, or a muted "Learning time met" line only if the minimum was visible before; avoid adding noise to topics with no minimum (off by default).

### 2.4 Quiz locked message

Existing pattern for a closed quiz: `partials/attempt_decision.html` uses `<c-callout tone="warning" title="No attempts left">` for a refusal and a muted paragraph plus disabled button for a wait. Recommended mapping:
- A time shortfall is a wait that the learner can resolve by doing work, so use the "wait" shape (muted sentence beside a disabled Start button, `aria-describedby`) rather than the warning callout, which signals a dead end.
- Say what to do: "Keep going through the course: this quiz opens once you reach 3 h of learning time." Name the numbers (required, spent, left). A link to the first incomplete item is useful but is extra functionality; only add if the spec asks.
- If the quiz is also blocked by incomplete earlier modules, sequential unlock already blocks it (`BLOCKED` plus `_blocked_item_redirect`). Show one reason at a time, the module reason first, so the learner is not shown a time countdown they cannot act on.
- Course-part minimum whose last item is a form (answers.md): the same start-page message, worded for the part: "This part needs 45 minutes of learning time before you can start this quiz."
- Refusal from the start route (URL guess or race): redirect back to the start page, which renders the same sentence; for an HTMX request return 422 with the message fragment (project convention).

### 2.5 Course outline / table of contents

Common in e-learning: a lock icon plus a one-line hint on the locked row. FLS `course_detail.html` and `partials/course_minimal_toc.html` already show blocked items. Optional: append the remaining time to the blocked quiz's row. Treat as a nice-to-have; the page-level message is the requirement.

### 2.6 Things other products do that FLS should not copy

- Client-only timers that unlock the button (forum advice above); easy to bypass and the regulation needs a record.
- Counting wall-clock time open in a tab; the spec counts active time only.
- Surprise gating: showing the minimum only after the learner clicks Next. Show the requirement on arrival, so the learner knows the cost (the same point as the "instruction before error" reasoning in WCAG 3.3.2 labels or instructions).

## 3. Patterns for the educator

### 3.1 Per course (learner level)

Add a **Learning time** column to the learner's course table in `panels/learner_courses.html` (and the matching `<c-panel-definition-row label="Learning time">` in the card layout, which the template already duplicates). Format: hours and minutes, tabular numerals (`tabular-nums` is already used on the Items column), e.g. "3 h 20 min". Under a minute: "Under 1 min"; zero: "None". Where a course has a quiz minimum, show it against the requirement: "2 h 10 min of 3 h required", which tells the educator at a glance why a learner cannot open a quiz. A single plain text figure beats a chart for compliance records.

### 3.2 Per item

The "Completed items (N)" `<details>` list renders `<c-panel-list-row :title>` with a trailing date. Extend each row with the time: "Topic title, 12 min, completed 3 Nov 2026". Two further decisions for the spec:
- Include **in-progress** items with time but no completion (a topic opened and left). Today only completed items list; time-per-item is most useful where it is not complete. Either rename the section to "Items" with a per-row status, or add an "In progress" group.
- Show minimum next to the time where one is set ("12 of 15 min"), so an educator sees the shortfall.

### 3.3 Cohort and report level

Out of the ask ("per item and per course") but the usual extension is a cohort report column and CSV export column of total learning time; there is an existing `cohort_report_body_region` and report downloads. Mention to the spec author as a possible follow-up, not a requirement; the idea says only learner progress views.

### 3.4 Honesty of the number

Educators will read the figure as time studied. Add a one-line note on the panel or in docs: "Learning time counts active time on topics only. Idle time, time paused and time on quizzes do not count." Also say that learners who finished items before the feature shipped show no time (the out-of-scope back-fill), otherwise zero reads as "did not study". A blank/"Not recorded" value for items completed before recording started is clearer than "0 min". This needs a way to tell "not recorded" from zero; the idea's out-of-scope note implies it (no recorded time), so the spec should decide: show "Not recorded" when the item is complete and the counter is zero.

## 4. Recommendations in short

1. One reusable "time left" partial (sentence + optional slim bar + `sr-only role="status"` announcement), driven by seconds remaining from the server, used on the topic page, the form start page and the course part case. Model it on `attempt_decision.html` and `attemptCountdown`.
2. Disabled forward control with the reason beside it and `aria-describedby`, consistent with the attempt-retry button and the voice guide. Server remains the gate.
3. Count down only while active; freeze with a stated reason when idle; re-sync from each server report; announce only the ready state.
4. Quiz: wait-shaped message (muted sentence + disabled Start), not a warning callout; plain numbers; one reason at a time (earlier modules first).
5. Educator: "Learning time" column in the learner course table and card layout, per-row time in the items list including in-progress items, shortfall shown against any minimum, "Not recorded" for pre-existing completions, and a one-line note on what counts.

## Sources

- https://developer.mozilla.org/en-US/docs/Web/Accessibility/ARIA/Reference/Attributes/aria-disabled
- https://vivid.vonage.com/components/button/accessibility/
- https://patternfly.org/components/button/accessibility
- https://dev.wix.com/docs/wix-design-system/guidelines/interaction-behavior/disabled-states
- https://adrianroselli.com/dont-disable-form-controls
- https://smashingmagazine.com/2021/08/frustrating-design-patterns-disabled-buttons/
- https://github.com/uswds/uswds/wiki/Disabled-States-Research-Findings-2023
- https://community.articulate.com/discussions/discuss/disable-next-button-untill-specified-time-has-elapsed/644337/replies/644346
- https://community.adobe.com/t5/captivate-discussions/course-minimum-time-requirement/m-p/9852313

Caveat: web searches returned no authoritative Moodle or Canvas documentation on a native minimum-time setting; the product evidence is community forum advice for authoring tools. The aria-describedby, role="status" and aria-live points rest on general accessibility guidance and the project's existing templates.

status: ok
