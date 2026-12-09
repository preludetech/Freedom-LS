# Research: UX patterns (user-manual-bugs-2026-12-09)

Scope: bug 1 (locked notice after redirect to the item reached), bug 3 (no sign-up copy for registered learners), bug 5 (part minimums in the educator Learning time panel), plus how quiz results show "your answer" vs "correct answer".

Evidence key: [web] fetched or searched this session, [repo] read in this repo, [general] common practice from my own knowledge, not checked against a source.

## 1. Locked-item notice after the redirect

### What the sources say
- [web] Inline notifications stay until the user dismisses them or fixes the cause. Toasts vanish on their own, so their content has to be available somewhere else. (Carbon: https://v10.carbondesignsystem.com/components/notification/usage/)
- [web] Red Hat's design system says not to put anything the user must act on only in a toast. Use an inline alert or banner. It also says timed toasts conflict with WCAG 2.2.1 (https://ux.redhat.com/patterns/alert/accessibility/).
- [web] GitHub Primer does not recommend toasts at all, citing WCAG 4.1.3 and magnification problems (https://primer.style/accessibility/toasts/). Adrian Roselli's write-up gives the same warning (https://adrianroselli.com/2020/01/defining-toast-messages.html).
- [web] The GOV.UK notification banner is placed at the top of the main content. It has role="region" by default and role="alert" for the success type. The alert type moves focus to the banner on load (https://design-system.service.gov.uk/components/notification-banner). A neutral banner suits "something elsewhere affects you".
- [web] Moodle shows a restricted item with an explanation of why it is unavailable, rather than hiding it (https://www.st-andrews.ac.uk/guides/add-access-restrictions-moodle/). I found nothing on Canvas.

### Recommendation
- **Use an inline banner, not a toast.** The learner arrives by redirect, so the message is the page's reason for being there. It must not time out, and it must still be readable after a screen reload. A toast fails on all three.
- **Placement:** at the top of the item page's main content, above the item title and below the breadcrumbs or player nav. It sits on the item they were sent to.
- **Name the locked item and the blocker.** Say what is locked and what unlocks it. This matches the bug's wording: "locked until they finish the one before it".
  - Suggested copy: **"[Item title] is locked."** then "Finish [this item's title] first, then it will open." The page's own item is the one before the locked one, so "this item" can stand in for its title.
  - If the cause is the quiz minimum-time rule rather than order, the notice should name that rule instead. Check which blocking reasons `_blocked_item_redirect` covers.
- **Tone:** `warning`. Nothing is broken, but the learner's request was not met. `info` also works. Avoid `error`, because it gives role="alert" and it reads as a fault.
- **Dismissibility:** not needed. The callout is static, and the message is tied to this one arrival. A reload or navigating away clears it. Do not add a close button (the project rule is not to build what isn't requested).
- **Accessibility:** for `warning` and `info`, `<c-callout>` sets no live-region role. That suits a message already in the page at load, because screen readers reach it in reading order. role="alert" or role="status" is meant for content that appears after load. A server-rendered redirect landing doesn't need either. If the notice should be announced on arrival, use `role="status"` (polite) and not `alert`. GOV.UK's focus-move is optional and probably too strong here.
- **Make the message survive the redirect:** [repo] `partials/messages.html` routes ordinary `django.contrib.messages` to toasts. A message tagged `auto_exit` is the one exception: `partials/auto_exit_callout.html` renders each as `<c-callout tone="warning" data-testid="auto-exit-callout">`. That is the closest precedent for "flash message becomes a callout". The `auto_exit` tag name is tied to the quiz-away feature, so the options are:
  - add a second tag (for example `locked_item`) that routes the same way, or
  - generalise the routing to "any message tagged as a callout";
  - or skip messages and pass the reason as a query parameter or session value the item view reads.
  Whichever is chosen, a plain `messages.warning(...)` would come out as a toast, and the result must be tested for that.

## 2. Course landing page CTA states

[repo] `learner_interface/templates/learner_interface/course_detail.html` renders one `signup-panel` with, in order: price (only when not registered), the `acquisition_heading` and `acquisition_subtext` block (always, when set), a paused or access-ended callout, the coming-soon interest control, or the main CTA (`cta_label`, `start_url`) plus an optional secondary link. Registered state is already available as `is_registered`.

### States and wording (common LMS pattern [general], checked against this template)
| State | Primary label | Supporting copy |
|---|---|---|
| Not registered | Start course, or Enrol or Sign up when there is a price or approval step | Acquisition copy ("Free · open to everyone", "One click. No credit card.") |
| Registered, not started | Start course | None, or a short line such as "You're enrolled." |
| In progress | Continue | Where they are: "You're on [item title]" or a progress figure. This pairs with bug 2 (Continue should open the item reached) |
| Finished | Review course, or a link to the earlier run | "You finished this course on [date]." |
| Paused or access ended | No button | The existing callouts |

### Recommendation
- Wrap the acquisition block in `{% if not is_registered %}`, as the price block already is. That is the smallest change and matches the answers file.
- Do the hiding in the template, not by clearing the context values in the view. The view's values then stay available for other uses, and the price block already works this way.
- Replace the hidden copy with nothing, or one short status line. A button that says Continue under a line saying "Start" is the real problem. A plain panel with a button and the "This course includes" list is clean.
- Keep the label (`cta_label`) and the copy consistent: the label comes from the view and the copy comes from the free access decision, so both should key off the registered state.

## 3. Educator view: time-on-task against minimums

### [repo] How the Learning time panel looks today
- `panels/learner_course_learning_time.html` extends `panel_framework/panels/data_table.html`. A one-line note sits under the heading: "Learning time counts active time on topics only. Idle time, paused time and time on quizzes are not counted."
- `partials/learning_time_against_minimum.html` formats the course figure as "25 minutes of 30 minutes" (spent, then "of", then the minimum). That is the existing idiom: **spent of required**.
- Each topic row lists its minimum. Course part minimums are missing (bug 5).

### Common patterns [general]
- Show the requirement and the actual in one cell as "spent of required", with a status. Educators scan for the rows still short, so a status chip ("Met", "Short by 40s", "Not started") is what saves them work. Colour must not carry the status alone.
- Group rows under a section heading row with a total line. For this project: "Part with a total: 1m 20s of 2 min". The sum covers the items in the part. Per-item minimums stay on their own rows.
- Show the shortfall as a figure ("40s to go"). It explains why a learner is held at the end of the part, which is the stated problem in bug 5.
- Use one duration format in both places. The existing `learning_duration_text` filter already formats "1m 20s" style values, so use it and don't write a second formatter.

### Suggested shape
Rows grouped by course part. For each part, a heading row (or the first row) with the part name, the part's required time, the time spent across its topics, and the status. Topic rows follow with their own minimum. A part that has no minimum shows no requirement text, not a zero.

## 4. Quiz results: "your answer" vs "correct answer"

### [repo] Existing behaviour
- `form_engine/templates/cotton/correct-answer-mark.html` marks the correct option with a check and the words "Correct answer: [option text]". It marks the learner's wrong choice with a cross and "Your answer". The comment says: "The words carry the meaning either way, so the mark reads without colour." `icon_only` is for rows that already carry a border and tint, and keeps the words as `sr-only`.
- `learner_interface/course_form_complete.html` shows the correct answer for wrong questions when `quiz_show_incorrect` is on. There is no separate setting (bug 7: the product doc should say so).

### Common patterns [general]
- Mark the learner's choice and the right choice on the same option list, so the two can be compared in place. Do not repeat the question in a separate review block.
- Label both in words ("Your answer", "Correct answer") and add an icon. Colour alone fails WCAG 1.4.1. This project already does that.
- When the learner got it right, show one mark ("Your answer, correct") and not two.
- For free-text answers there is no option list, so show two labelled lines: "Your answer: ..." then "Correct answer: ...".

Nothing here needs a change. The doc fix in bug 7 should describe this behaviour: wrong questions show the learner's choice and the correct answer under the **Correct answer** label.

## 5. Brand guidelines
I found no brand-guidelines skill or resource under `claude_plugins/` or `.claude/` (globs for brand, voice, tone and copy returned only unrelated agent-memory and report-branding files). Copy for the notice and the status line should follow the existing wording in the templates above: plain sentences, no exclamation marks, and the learner addressed as "you". "Your educator paused this course." and "Your access to this course ended on..." are the nearest examples.

## 6. Existing components to reuse
- `freedom_ls/base/templates/cotton/callout.html` (`<c-callout tone="warning" title="...">`). Static, no outer margin, icon by tone, role set only for `error` and `success`. The panel version is `panel-callout.html`.
- `freedom_ls/base/templates/partials/auto_exit_callout.html` (flash message to callout precedent).
- `freedom_ls/base/templates/partials/messages.html` (toast routing, the thing to avoid for bug 1).
- `freedom_ls/educator_interface/templates/educator_interface/partials/learning_time_against_minimum.html` and the `learning_duration_text` filter in `learning_time_tags`.
- `freedom_ls/form_engine/templates/cotton/correct-answer-mark.html`.
- `<c-admonition>` is for course content only and is not a fit here.

## Sources
- https://design-system.service.gov.uk/components/notification-banner
- https://v10.carbondesignsystem.com/components/notification/usage/
- https://ux.redhat.com/patterns/alert/accessibility/
- https://primer.style/accessibility/toasts/
- https://adrianroselli.com/2020/01/defining-toast-messages.html
- https://www.st-andrews.ac.uk/guides/add-access-restrictions-moodle/

Gaps: no web source was found for Canvas locked-module wording, for LMS educator time-on-task dashboards, or for quiz review pages. Sections 2 to 4 rest on repo reading and general practice.

status: ok · reason: complete, with sections 2-4 largely repo-derived
