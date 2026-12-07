# Research: UX patterns for educator-side attempt-limit status (topic `ux_patterns`)

Scope: how staff see a learner's attempt status in a table cell and on a detail page, and how list tables flag such learners. The learner-side wording is in `spec_dd/3. done/2026-12-02_07:31_sacaa-compliance-assessment-controls-2-attempt-limits/research_ux_patterns.md` and is not repeated.

## 1. This repo's conventions (these decide most of the design)

### What exists
- The Quiz results table on the learner course page (`freedom_ls/educator_interface/panels/learner/learner_course.py`) has one row per quiz with columns Quiz, Attempts (`attempt_count`, a plain number string), Best, Latest, Pass mark, Result. Result is a `StatusBadge` ("Passed" success / "Failed" error). Attempts are child rows, collapsed. The "Attempts" column is where used/left belongs (the user already chose this table). `educator-interface` skill, "Learner course page".
- At-risk flags are `AtRiskFlag` objects (`freedom_ls/reports/at_risk.py`: label, severity, reason, rule id). Rules today: "No recorded activity" (error), "Failed most recent quiz" (error), "No activity recently" (warning). `flag_badge()` in `educator_interface/panels/common/report.py` turns one into a `StatusBadge(tone=severity, label=label)`. `partials/learner_badges.html` shows the progress status badge then one badge per flag, with the flag's `reason` beside it only when `reason_adds_information`. Every surface that shows a learner includes this partial "so the status and the flags read the same wherever the learner appears". A new "No attempts left" flag therefore fits as a new `AtRiskRule` and appears wherever that partial is used, with no new list-view mechanism.
- Badge tones are the five status tones only: `success|warning|error|info|muted` (brand `visual.md` line 83 and 160). A label that is not a status is a chip.

### Rules that constrain the design (`panel-framework` skill)
- A status badge "stays on one line, so its label is short: a few words naming the state ... detail goes in the flag's reason beside it, never in the label. A reason shows only when it adds a fact the badge lacks (a number of days)." So badge "No attempts left"; the quiz name goes in the reason, and only because it adds a fact. Two badges never say the same thing.
- Tables whose columns do not fit show as cards (`cards_when_narrow`); every card value reads `<column header>: <value>`. A cell value must therefore make sense after "Attempts:".
- A cell or footer holding buttons holds buttons only; no sentence beside a button. Do not put the status text next to the attempt-number link/button; give it its own column or its own cell text.
- Detail a row does not need to be scanned lives in the quick view, not the row. The next-open time is a candidate for the row (it is a scan-relevant fact only while a wait runs) but a long sentence is not.
- Sequence-backed tables (`get_row_sequence`) have no filters, no sortable columns and no search. The Quiz results table is computed per quiz, so if it is sequence-backed it cannot sort or filter; check before promising a "sort by attempts left" on it.
- `InstanceDetailsPanel.detail_row(label, value, kind)`: `kind="datetime"` shows a moment with time of day and takes a datetime, never a string. Use it for "Next attempt opens" on the attempt review page (details-panel row) rather than a hand-built string.
- Notices on panel pages are `<c-panel-callout tone title>`, only inside a card or dialog body. "A sentence that stands in for panel content the viewer may not see is a plain `<p>`". The attempt review page's "short status line" should be a definition row or badge plus text inside an existing panel, not a callout (nothing has gone wrong; the callout would shout) and never on the bare canvas (`assert_canvas_holds_only_boxes`).
- Filters (`filters.py`): `ToggleFilter` widens, `BooleanFilter` narrows; a filter dropdown is a `<details>`; more than 8 options adds search. A "Has no attempts left" filter fits as a `BooleanFilter` on the learners tables. Sorting is by column, and the column must be a real queryable field; a computed flag is sortable only if annotated or if the table is sequence-backed (then not at all).
- Placement: no action beside the status (read only, and the user answered no restart hint or link). So no button, no "Restart course" hint in the cell. This also removes the usual "grant extra attempt" affordance seen in other LMSs (section 3).

### Icons and colour
- `<c-icon>` only, semantic names from `freedom_ls/icons/semantic_names.py`. Existing names that fit: `locked` (line 24), `warning` (line 20), `time_limit` (clock glyph "named for what it shows", line 67). `size-3` inside badges, `size-4` in lists. An icon beside a label is decorative (aria-hidden). An icon alone needs `aria_label`. `c-panel-status-badge` takes tone and label only, so an icon in the badge is not available today; if wanted, the icon goes in the cell beside the text, not the badge. Recommendation: skip icons in the badge; the text label is enough and matches how the at-risk badges look.
- Tone mapping: at-risk "no attempts left" is an error-severity condition in the existing scale (same tone as "Failed most recent quiz"); a retry wait is not flagged, and shown as `info` or `muted` text, not warning/error. "N left" with plenty left is plain text, no badge.

### How the at-risk flag looks in the educator interface
- A coloured badge (error = red, warning = amber) beside the progress status badge, flex-wrapped, `text-sm`; optional muted reason text after it. On the learner course page, the Figures panel shows the status and at-risk badges above the four figures. "Not started" suppresses the redundant "No recorded activity" flag (`flags_beside_status`): a precedent for suppressing a badge a neighbour already states.
- Open question for the spec: a learner with no attempts left on a quiz is flagged; if the learner also carries "Failed most recent quiz" (very likely, since the attempts ran out on failing), two error badges sit side by side. The "two badges never say the same thing" rule applies only if they say the same thing; "Failed" and "No attempts left" are different facts, but the spec should decide whether the new flag shows alone when the failed flag is present, as `flags_beside_status` does for "Not started".

## 2. Outside patterns (cell text)

Not found in sources with a clean citation: Moodle's grades report page does not state a remaining-attempts column in what was retrievable. Canvas's Moderate page is the one mainstream instructor view that lists per-student attempts (see 3). The patterns below are therefore mostly synthesis from design-system guidance plus the LMS examples; flag any as "common practice" rather than a standard.

| Pattern | Example text | Where it works | Notes |
|---|---|---|---|
| Used of limit | "2 of 3 used" | Table cell | States both numbers, so the reader needs no subtraction; also reads well on cards ("Attempts: 2 of 3 used"). Most common in LMS instructor views. |
| Remaining | "1 left" | Narrow cell, badge-free | Shorter, but loses the limit; ambiguous without the quiz's limit visible elsewhere. Best as the secondary text or tooltip. |
| Exhausted | "No attempts left" badge | Cell and list flag | Matches this repo's flag wording and the learner side. Pair with "3 of 3 used" in the table only if the column is wide; otherwise the badge replaces the count. |
| Unlimited | "2 attempts, no limit" or plain "2" | Cell | A quiz with a wait but no `max_attempts` should not show "of N". Show just the count (the current plain "Attempts: 2") and the wait line. |
| Wait running | "Next attempt opens 14:30, 6 Dec" | Cell second line or detail row | See time guidance below. |

Recommendation for the Attempts column: keep one value and one optional second line, e.g. `2 of 3 used` / muted `1 left`; or for a limited-out learner the `No attempts left` badge plus `3 of 3 used` muted. Never join values with dashes (panel-framework "values are never joined into a sentence with dashes").

### Time of next attempt
Design-system guidance (Cloudscape, Red Hat, Close, UX Movement, Adobe) converges on:
- Relative time for recent or imminent moments, absolute for reference, and the other available on hover or in a detail view. For a future moment that staff act on ("opens in 40 minutes"), relative is quicker to scan; absolute is what they quote to a learner who calls.
- Absolute times need a time zone: in a table that mixes learners or staff in several zones, state the zone or convert to the viewer's. FLS has a `datetime` display kind already; reuse it for the detail page.
- Cutoffs differ (Close: one hour; Adobe: seven days). A retry wait is usually minutes to days, so the simple rule is: absolute date and time always ("14:30, 6 Dec"), with a relative gloss ("in 40 minutes") only while under a day. This keeps one fact in the row and avoids a stale relative value (the page is server-rendered, so "in 40 minutes" goes stale while the tab sits open; absolute never does). Stale relative text is the main risk of relative time on a server-rendered, non-live table.
- Past moment ("opened 2 hours ago"): once the wait has passed there is no status to show; the learner has an attempt available again, so show the plain count.

## 3. LMS examples
- Canvas Moderate page (Classic and New Quizzes): instructor view lists each student with attempts and, in the classic-era guide, remaining attempts, with controls to give extra attempts or time. Actions sit beside the status, which this spec deliberately omits (read only). Sources: https://community.canvaslms.com/t5/Instructor-Guide/How-do-I-use-the-Moderate-page-in-New-Quizzes/ta-p/616 , https://community.canvaslms.com/docs/DOC-2979 , https://www.humboldt.edu/ctl/new-quizzes-how-add-extra-time-or-attempts
- Moodle Quiz grades report: lists every attempt with grades; selection checkboxes for regrade or delete; no remaining-attempts column was confirmed. https://docs.moodle.org/502/en/Quiz_grades_report
- The spec's own `research_known_complaints.md` item 3 records that instructors complain staff cannot see why a learner is locked out; the cure those sources suggest is the status and reason in the same row as the learner, which is what this spec's design does.

## 4. Flagging learners in list tables (outside guidance)
- Never colour alone: the text label carries the meaning; icons or dots are an addition, never a replacement. A badge that is the only content of a cell needs a screen-reader label giving the column context. Sources: Wayne State badge docs https://wayneui.apps.wayne.edu/docs/components/badge , Red Hat https://ux.redhat.com/elements/badge/accessibility/ , Dynatrace https://developer.dynatrace.com/design/patterns/status-and-health/ , Carbon https://www.carbondesignsystem.com/patterns/status-indicator-pattern , Alberta https://design.alberta.ca/examples/show-status-in-a-table (fetch redirects to the http:// URL; summary not retrieved).
- Badges are non-interactive: no focus, no hover effect. The repo's `c-panel-status-badge` is that already.
- A flag column or a badge beside the name scales poorly past two or three flags per row. FLS already shows status plus flags in one flex-wrap line, so one more flag is cheap, but the reason text should stay off the list rows unless it adds a fact (the quiz name is a fact; "no attempts left" is not).
- Filter for flagged rows is expected next to a flag: a "Needs attention" or per-flag filter. Sorting by a flag means a count or a boolean column; common practice is flagged rows first on an explicit sort, never by default (the default order stays the table's own).
- Do not flag transient states: the user's answer (only no-attempts-left flagged; a retry wait is not) matches the common advice that a flag should mean "needs a human decision", and a wait that clears itself needs none.
- Count of flagged learners as a header or dashboard figure is common ("Needs attention"): the dashboard already has a Needs attention card; check if the new flag should surface there (not asked; do not build unless the spec says so).

## 5. Recommendations (for the spec)
1. Quiz results table: put the status in the existing Attempts column (`2 of 3 used`, second muted line `1 left`; exhausted = `No attempts left` badge; wait running = muted `Next attempt opens 14:30, 6 Dec`). No new columns, no buttons. Check if the table is sequence-backed before promising sort or filter.
2. Attempt review page: a definition row inside the page's existing details panel, "Attempts: 2 of 3 used", plus "Next attempt opens" with `kind="datetime"` while a wait runs. No callout.
3. Time: absolute date and time as the value; relative gloss at most within a day; never rely on relative alone on a server-rendered page.
4. List flag: a new `AtRiskRule` (label "No attempts left", error severity) so `learner_badges.html` shows it on every surface; decide whether it hides when "Failed most recent quiz" is already shown. A `BooleanFilter` for the two lists named in `answers.md` (cohort learners tab, educator learner list); sorting only if the column is real or annotated.
5. No icon in the badge; if an icon is wanted beside text use `locked` at `size-4` with no aria-label (decorative).
6. No restart hint or link anywhere in the status (answers.md).

status: ok
