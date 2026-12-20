# Research: UX patterns (user-manual-bugs-render-2026-12-16)

Scope: user-visible items A1 to A5 and A7 (avatars, audit log). Part B is out of scope for UX research except that A5 is already decided (remove the UUID). Sources are from my knowledge of the named design systems and were not re-fetched in this run, so treat quotes as paraphrase and check the URLs when writing the spec.

## A1. One timestamp, two roles (learner and educator)
- Pick one rule and apply it to every viewer: store UTC, render in one declared zone. Either the viewer's own zone (per-user) or the organisation's zone. Two roles seeing 04:51 and 02:51 means one path converts and the other doesn't, or they use different zones.
- Where roles compare the same event (attempt end time), prefer a single shared reference (the organisation or course zone) or show the zone label, for example "04:51 SAST". An unlabelled time is the root complaint.
- Show the zone abbreviation or offset whenever the reader could assume a different zone, and use one date-time format everywhere. GOV.UK: write times with the 12-hour or 24-hour clock consistently and name the zone if it is not obvious. https://design-system.service.gov.uk/ and https://www.gov.uk/guidance/style-guide/a-to-z-of-gov-uk-style#times
- Atlassian dates and times: show absolute time with zone for audit and records, relative time ("5 minutes ago") only for recency, with the absolute time in a tooltip. https://atlassian.design/foundations/content/ (see date and time guidance)
- Carbon date/time guidance: keep format consistent and locale-aware. https://carbondesignsystem.com/patterns/dates-and-times/
- Django angle: one template filter or tag used by both roles' templates, with `USE_TZ` and `timezone.localtime`. A test that renders the same attempt for both roles and compares text catches regressions.

## A2. Data table with expandable groups beside an open detail panel
- Opening a detail panel should not change the table's state. Expansion, selection, sort and scroll persist while the panel is open or closes. Material (master-detail / side sheets) and Carbon (side panel) both treat the panel as a supplement to the page. https://m3.material.io/components/side-sheets/overview and https://carbondesignsystem.com/components/ui-shell/usage/ (side panel) and https://carbondesignsystem.com/components/data-table/usage/
- The selected row keeps a visible selected state (highlight) so the panel's subject stays identifiable. A collapsed parent hiding the selected child breaks that link. Carbon data table: expandable rows and selected rows are independent states.
- A panel that narrows the content area should not trip the responsive breakpoint. Switch layouts on the container's width or on the viewport, but decide which, and when the panel is open either keep the table layout with horizontal scroll or reserve the card layout only for genuinely narrow viewports. Container queries are the usual mechanism.
- If the layout does switch to cards, carry the expansion state across (a group stays open, cards listed under it).

## A3. Bulk selection across responsive table to card layouts
- Selection is state of the data, not of the markup. One source of truth (the selected IDs) drives both the table checkboxes and the card checkboxes, and the "N selected" bar. Two DOM trees with separate checkboxes drift apart, as seen here (bar says 2, cards unticked).
- Carbon batch actions and Material data table selection both show a count bar plus a header "select all" tri-state (checked, unchecked, indeterminate). The header box should be indeterminate when only some are ticked. https://carbondesignsystem.com/components/data-table/usage/#batch-actions and https://m2.material.io/components/data-tables#data-table-elements
- On mobile, keep the same selection model with a per-card checkbox or a selection mode. Persist the selection across re-render by ticking from the ID set on every render, including HTMX swaps.
- Say what "select all" covers (this page or all matches). GOV.UK and Atlassian both advise stating scope explicitly; the bar here says "2 selected" which is fine.

## A4. Audit log actor: current name versus as recorded
- Audit logs are evidence, so the record usually stores who and what at the time (a snapshot), but display usually follows the current identity so people recognise the actor. Common compromise: show the current display name, keep the recorded identifier (email) available as secondary text or tooltip. Names change, emails get reused.
- Recommended default for this bug: resolve the actor by foreign key to the user and show the current name, so the same person looks the same on every row (A4 expected). Fall back to the recorded email only when the user row is gone or null.
- Fallback chain for display: full name, then email local part or full email, then "Unknown user" or "System" for no actor. Never leave the label blank.
- Avatar fallbacks: initials from the name (first letter of first and last name, max two) on a coloured tile, derived from a stable hash of the user ID so the colour does not change. With no name, initial from the email's first letter (as seen: "D"), never a generic icon for a known person. A generic person icon is for an unknown or deleted user only. Atlassian avatar: https://atlassian.design/components/avatar/ ; Carbon: https://carbondesignsystem.com/ (user avatar in UI shell); Material: https://m3.material.io/ (avatars via lists and chips); GOV.UK has no avatar component, which is why initial text is usually sufficient there.
- A7 audit log "Role removed" row showing a person icon for Marcus Ellis and Vic Moyo is the same chain failing: they have names, so initials should render. Likely the target-user path uses a different template branch from the actor path.
- Audit log content guidance (Atlassian audit log, GitHub audit log): each row carries actor, action, target, timestamp (with zone, see A1).

## A5. Hide internal IDs from end users
- Do not show database IDs or UUIDs in content areas. They carry no meaning for the reader and invite copying or confusion. The user decision is to remove the UUID from the Paper.
- If support needs a reference, expose a human-readable reference (question number, "Q3") in the UI and keep the UUID in a `data-` attribute or the URL. GOV.UK reference numbers guidance: give users a short readable reference, not a system key. https://www.gov.uk/service-manual/design/confirmation-pages
- Numbering by position ("Question 3") is the standard pattern in assessment UIs; check the Paper already numbers questions before removing the ID.
- Screenshots and manuals should not show IDs either, which is a second reason to remove it.

## A7. Organisation avatar fallback (logo versus initial tile)
- Standard order: logo image if present and loads, else a tile with the organisation's initial(s) on a deterministic colour, else a neutral building icon only if there is no name. Atlassian avatar guidance covers this for workspaces and projects. https://atlassian.design/components/avatar/
- Make the fallback look like a deliberate state: same size, shape and radius as the logo slot, readable contrast (check WCAG 1.4.3 contrast for the initial). https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html
- Initial plus logo mismatch ("N" tile for Northwind versus a logo for Your Brand) is expected behaviour if the organisation has no logo. The question for the spec is whether the seed lacks a logo or the template ignores one. Decide in code, not in the pattern: the pattern says the fallback itself is correct.
- Handle image load failure (broken URL) with the same fallback, using `alt=""` when the name sits beside it, or the name as `alt` when alone. Initials are decorative when the name is adjacent, so hide them from assistive tech (`aria-hidden`).

## Accessibility notes shared across items
- Selected state, expansion state and row checkbox need accessible names and states (`aria-expanded`, `aria-selected`, `aria-checked="mixed"` on the header box). Carbon and Material tables both document this.
- Times use the `<time datetime>` element with the ISO value so the machine value is the same for both roles.

status: ok
