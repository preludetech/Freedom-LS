# Best practices research: table overflow, retired-course badge, retired-course reporting

Note: URLs below are well-known reference pages cited from prior knowledge. I did not re-fetch them in this run, so check details before quoting them in the spec.

## 1. Responsive data-table column sizing and wrapping

Cause. With `table-layout: auto`, the browser sizes each column to its max-content width. A cell holding a long unbroken list (cohort roles rendered inline, or with `whitespace-nowrap`) sets a large min/max-content width and widens the whole table. The card then scrolls and the shrinkable columns collapse to their min-content width, which is why the name column falls to initials.

Practices:
- Let long-content cells wrap.
  - Remove `whitespace-nowrap` from the Roles cell.
  - Render roles as a flex-wrap container of badges (`flex flex-wrap gap-1`), not an inline run of text.
  - Add `overflow-wrap: anywhere` (Tailwind `wrap-anywhere`, or `break-words`) on free-text cells such as emails and long role names. `anywhere`, unlike `break-word`, lets the break opportunity shrink the min-content width, so the column can actually narrow. (MDN `overflow-wrap`)
- Give the flexible column a bounded width.
  - Put `max-w-*` or `w-*` on the Roles `<th>`/`<td>`, for example `max-w-xs` or `w-1/3`.
  - In `table-layout: auto`, `max-width` on cells is unreliable. A width on the column does work in `table-layout: fixed`.
  - `table-layout: fixed` with `width: 100%` gives predictable columns: widths come from the first row or `<col>` and content wraps. Use `<colgroup>` or header widths. (MDN `table-layout`)
- Protect the identity and action columns.
  - Give the name column `min-w-[10rem]`, or `whitespace-nowrap` where the name is short.
  - Give the actions column `whitespace-nowrap w-px` (shrink to fit) so it keeps its natural width.
  - Let only the long-content column absorb the squeeze.
- Make the table fit its container: `w-full`, `min-w-0` on flex or grid parents, and `overflow-x-auto` on the wrapper only as a fallback, not the primary strategy.
- Sticky columns, as a second layer for tables that really are wide:
  - `position: sticky; left: 0` on the name column and `right: 0` on the actions column, with a background colour and a z-index.
  - Sticky needs a scroll container that is the wrapper (`overflow-x-auto`), not an ancestor with `overflow: hidden`.
  - Add a shadow or border so the content does not look cut.
  - Sticky does not fix the underlying widening, so fix the wrapping first.
- A scroll container must be keyboard-reachable: `tabindex="0"`, a role of `region`, and an accessible label. (WCAG 2.1 SC 1.4.10 Reflow is the relevant criterion. Two-dimensional data tables are exempt from reflow at 320px, but content should not be lost or hidden at 1280px.)
- Design systems:
  - GOV.UK table guidance: keep tables simple and avoid truncation.
  - Carbon data table: has a documented fixed or auto layout, and long-text cells wrap or are truncated with a tooltip.
  - Atlassian dynamic table: columns have an optional width and `shouldTruncate`; truncation is opt-in per column.
  - Common thread: identifiers and actions are never truncated; multi-value cells wrap or collapse to "+N more".
- Fallback for very long lists: show the first N badges plus a "+N" overflow control. This is optional; wrapping alone satisfies the idea's expected behaviour.

Sources:
- https://developer.mozilla.org/en-US/docs/Web/CSS/overflow-wrap
- https://developer.mozilla.org/en-US/docs/Web/CSS/table-layout
- https://developer.mozilla.org/en-US/docs/Web/CSS/position#sticky_positioning
- https://www.w3.org/WAI/WCAG21/Understanding/reflow.html
- https://design-system.service.gov.uk/components/table/
- https://carbondesignsystem.com/components/data-table/usage/
- https://atlassian.design/components/dynamic-table/examples
- https://tailwindcss.com/docs/table-layout and https://tailwindcss.com/docs/overflow-wrap

## 2. Representing archived/retired entities in admin UIs

- Be consistent. The same entity should carry the same status indicator on every screen. The idea notes the Retired badge already appears in the Learners list, the Registrations panel and the cohort report. The learner Courses tab is the odd one out, so reuse the existing badge component and the same predicate (for example one `is_retired` property or template tag) rather than a new inline check.
- Do not rely on colour alone to show status (WCAG 1.4.1 Use of Color). Use a text label ("Retired") in a badge or tag. This follows Carbon status indicators, Atlassian lozenge, and GOV.UK tag, which all pair a text label with colour.
- Disable or hide actions that no longer make sense.
  - For a retired course, hide "Restart course" or show it disabled.
  - A disabled control needs an explanation (tooltip or adjacent text such as "Course is retired") rather than silently disappearing, so the educator understands why.
  - Enforce it server-side too. The restart view should reject retired courses (403 or 422 for HTMX), not only hide the button.
- Keep history visible and read-only. Archived items stay listed, with their status labelled, so records are not lost. Moodle and Canvas behave like this. Concluded or hidden courses stay in the gradebook and learner records, and the grades and completion remain viewable while submission and new activity are blocked.
- Add a "Retired" or status filter so staff can include or exclude archived items.

Sources:
- https://www.w3.org/WAI/WCAG21/Understanding/use-of-color.html
- https://carbondesignsystem.com/patterns/status-indicator-pattern/
- https://atlassian.design/components/lozenge/
- https://design-system.service.gov.uk/components/tag/
- https://docs.moodle.org/en/Course_visibility and https://docs.moodle.org/en/Course_completion
- https://community.canvaslms.com/t5/Canvas-Basics-Guide/tkb-p/guides (Canvas course states: concluded courses remain viewable read-only)

## 3. Reporting on archived content

- Never present absence of data as "Not started". Not started means the learner has no recorded progress. With 0/0 items, the denominator is 0 and the status is undefined, not "Not started". Treat a zero denominator as its own state.
- Choose a source of truth for retired courses. Two accepted approaches:
  1. Historical snapshot. Report the learner's stored progress (completed items and results recorded before retirement). Count progress against the items the learner actually has records for, or against the items as they were at retirement. This keeps learner records meaningful, which matches Moodle completion data and Canvas concluded courses. It means the item set cannot be taken only from the live items.
  2. Status only. Show a "Retired" status in place of a progress status and omit the numeric progress. This is the smaller change and never misreports.
  - A hybrid is common: show the recorded progress, plus a Retired badge.
- Choose the denominator deliberately:
  - If items are soft-deleted or unpublished on retirement, query them including retired or inactive items (a separate manager or an `include_retired` filter).
  - If they are removed, derive the progress from the learner's own completion records.
  - Either way, an item completed by the learner counts even if the item is no longer live.
- Preserve learner records. Retiring a course must not delete or hide progress and results (Kyle's 100% Workshop Check pass). Records are needed for compliance, certificates and audit.
- Keep a single computation path for progress (one function or queryset) used by both the learner page and the cohort report, so retired and live courses cannot diverge. Add a test with a retired course and a learner with recorded work, asserting the status is not "Not started".
- Label the report so it is clear that the data is historical: a "Retired" badge on the course table heading, and a note such as "Progress as at retirement".

Sources:
- https://docs.moodle.org/en/Course_completion
- https://docs.moodle.org/en/Course_visibility
- https://community.canvaslms.com/t5/Canvas-Basics-Guide/tkb-p/guides
- https://www.w3.org/WAI/WCAG21/Understanding/use-of-color.html

## Recommendations for the spec

1. Bug 1: remove `whitespace-nowrap` from the Roles cell, render roles as wrapping badges, bound the column's width, and keep the name and actions columns at a minimum or natural width. Consider sticky name and actions only as a fallback. Verify at 1280px with the unfiltered and the single-row table. This lives in the panel framework package if the table is there.
2. Bug 2: reuse the existing Retired badge and predicate on the learner Courses tab. Hide or disable Restart course for retired courses, with a server-side guard.
3. Bug 3: stop treating 0/0 as Not started. At minimum show a Retired status. Preferably compute progress from the learner's recorded work and show it with the Retired badge. Share the progress code between views and test both.

status: ok
