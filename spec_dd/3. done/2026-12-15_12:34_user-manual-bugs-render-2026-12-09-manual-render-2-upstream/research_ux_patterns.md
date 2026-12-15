# Research: UX patterns (topic `ux_patterns`)

Spec: three bugs from the manual-render-2 run (Staff table overflow at 1280px; no Retired badge or
restart guard on a learner's Courses tab; cohort report showing Not started 0/0 for a retired
course).

## Sources read

Project (read in this worktree):
- `claude_plugins/fls-dev/skills/educator-interface/SKILL.md`
- `claude_plugins/fls-dev/skills/panel-framework/SKILL.md`
- `claude_plugins/fls-dev/skills/domain-glossary/SKILL.md` (rows `retired`, `is_active`)
- `claude_plugins/fls-dev/resources/mockup_shells.md` (badge style grep only)

Not found: the panel-framework plugin skills (`panel-framework:tables-and-filters`,
`panel-framework:actions-and-bulk-actions`, visual checklist). No path under
`/home/sheena/workspace/control_plane_plugins` or the worktree matched. The spec author must read
them before the plan, because they hold the framework's cell and action rules. No `brand-guidelines`
skill file was found under `claude_plugins/fls-dev/skills/`.

Web (design systems):
- Carbon, Tag usage: https://carbondesignsystem.com/components/tag/usage/
- Carbon, Data table usage: https://carbondesignsystem.com/components/data-table/usage/
- GOV.UK, Tag: https://design-system.service.gov.uk/components/tag/
- GOV.UK, Table: https://design-system.service.gov.uk/components/table/
- GOV.UK, Button (disabled): https://design-system.service.gov.uk/components/button/
- Atlassian, Lozenge usage: https://atlassian.design/components/lozenge/usage
- Shopify Polaris, Badge: https://shopify.dev/docs/api/app-home/polaris-web-components/feedback-and-status-indicators/badge
- Material 3 chips guidelines (https://m3.material.io/components/chips/guidelines): the page fetched
  with no usable content, so nothing is claimed from it.
- Polaris IndexTable page redirected and was not followed; no Polaris claim on wide tables.

## 1. A variable-length list of tags or badges in a table cell

Patterns, in the order design systems favour them:

1. **Wrap inside the cell.** The cell has a bounded width and its chips flow onto further lines.
   Carbon allows selectable tags to wrap but advises against more than five lines
   (Carbon Tag usage). It is the right default when the list is the content the reader needs and is
   short (a handful of items).
2. **Show N then "+N more".** Keep the first one to three and fold the rest into an overflow control.
   Carbon's operational tag reveals the remainder "in a popover, modal, or detail view" (Carbon Tag
   usage). Best when length is unbounded, since row height stays predictable.
3. **Truncate with a tooltip.** Carbon truncates a long single title with an ellipsis and shows the
   full text in a tooltip on hover and on keyboard focus; truncated titles do not wrap (Carbon Tag
   usage). Warning: Atlassian says lozenges cannot take focus, so truncated text is not visible to
   keyboard users (Atlassian Lozenge usage), and Polaris says truncated badge text is not reachable
   through a tooltip (Polaris Badge). Truncate-with-tooltip is only safe where the truncated thing is
   focusable or its full text is repeated elsewhere (quick view).
4. **Expand in place or open the detail view.** The row's quick view or an expander shows the full list.
   This is the fallback that makes patterns 2 and 3 accessible.

Rule of thumb that fits the bug: a cell must never set the table's width. Give the cell a max width
and let content wrap or fold. A cell that sizes to its content is what pushed the Staff table to
1208px and 1163px.

Fit with this project:
- The educator skill already puts "Who added a role, and when" in the staff member's quick view, not
  the row. The same split fits here: a short list in the cell, the full list in the quick view.
- The Staff table puts each role's line (Deactivate role, Change cohorts) in its own column, so the
  Roles cell holds role plus cohort names. Each cohort is repeated per role line, which is why four
  cohorts widen it.
- The idea's expected result is "a long cohort list wraps inside the Roles cell". Wrapping satisfies
  the idea literally. "+N more" is an option for a list too long to wrap well; the idea does not ask
  for it, and CLAUDE.md says not to build what is not requested. Recommend wrapping first, and
  raise "+N more" only as an optional follow-up.

## 2. Keeping the primary identifier and the actions visible in a wide table

- Reduce or reflow before scrolling. GOV.UK: "aim to have less data in your tables", split data
  across tables or pages where possible, and set column widths explicitly with width classes
  (GOV.UK Table).
- Give the table room and avoid cramped containers; Carbon says data tables should have "plenty of
  space to display data without truncation" and should not sit in smaller containers (Carbon Data
  table usage). The Staff table sits in a 958px card at 1280px, so the budget is about 958px.
- Fixed widths for identifier and action columns, flexible width for the rest. The project already
  does this for the course outline: "`#`, Type and Actions columns have fixed widths and Title takes
  the rest" (educator-interface skill, Course outline). Applying the same shape to Staff means the
  Staff member and Actions columns do not shrink, and Roles absorbs the squeeze by wrapping.
- Cards when narrow. The project's table pattern `cards_when_narrow` shows a table as cards at 768,
  on a phone and beside an open quick view, "and as a table only where its columns fit". That is the
  existing responsive escape. Check whether Staff declares it, and whether the 1280px failure is a
  column-width problem rather than a breakpoint one.
- Horizontal scroll with a sticky first column and sticky actions is the usual last resort in
  design systems, but neither Carbon (as fetched) nor GOV.UK gives guidance on it. It is also the
  state the bug reports as unacceptable (the manual tells readers to scroll sideways). Do not
  propose it as the fix.
- Names must not collapse to initials. A person cell that shrinks to an avatar chip with no name
  fails the "which row am I acting on" test. Per the project, actions already carry an accessible
  name naming their object ("Deactivate Organisation admin"), which helps the screen reader but
  not the sighted reader.

## 3. Status badges for archived or retired items

- A status badge is for a state that matters and is scannable (Atlassian Lozenge usage; GOV.UK Tag:
  "show a status, especially when an item can have more than one status and that status matters").
  Retired qualifies: it changes what the user can do.
- Keep the label short (one or two words) and the same wording, colour and tone wherever it
  appears (Polaris Badge: "Apply the same tone to the same status throughout your app"; GOV.UK Tag:
  "keep a tag's colour consistent wherever it appears"). The idea states the Retired badge shows in
  the Learners list, the cohort Registrations panel and the cohort report, but not on the learner's
  Courses tab. This is an inconsistency of exactly the kind the guidance warns about, so the fix is to
  reuse the existing badge component or helper, not draw a new one.
- Do not rely on colour alone: pair it with the text label (GOV.UK Tag, Atlassian Lozenge usage).
- Not interactive. GOV.UK and Atlassian say tags and lozenges are not links or buttons.
- Wording: the domain glossary says content rows are **retired** (`retired_at`), not "inactive",
  "deactivated", "archived" or "removed". Use "Retired" in the badge and in any explanation. Use "live"
  for the opposite. A registration's own state is **Inactive** (`is_active`); the Courses tab row may
  show both, so keep the two words apart.
- Position: next to the thing it describes, near the title (Polaris Badge). On the Courses tab that is
  the Status cell or beside the course name. The educator skill says the Courses table has a Status
  column, and that a learner course page "has no badge" in its header, putting badges in a Figures
  panel instead. Check that the Retired badge is shown in all three places (row, card form, Figures
  panel) on a retired course's page too.

### Hide or disable the actions on a retired item

- GOV.UK: avoid disabled buttons; "poor contrast and can confuse some users", use only if research
  shows they help (GOV.UK Button). Carbon disables row actions only in batch mode (Carbon Data table
  usage). Net: the default is to hide an action that cannot apply, and to disable only where
  seeing the control teaches something.
- The project's own rule is the same: "a row the viewer cannot act on leaves its buttons cell empty".
  The one documented exception is a disabled "Needs permission" button on a quiz row, where the
  reason is in the label itself.
- For Restart course on a retired course the options are:
  - **Hide (recommended).** Consistent with the project rule and with the educator-interface line
    that Restart is not on an earlier run's row. The retired badge says why. A retired course is "never
    served to learners", so a restart can never lead anywhere.
  - **Disabled with a reason.** Label or tooltip such as "Course is retired". Only if educators ask
    where the button went. Disabled controls are not focusable, so any reason must be visible text and
    not tooltip-only (Atlassian and Polaris both note truncated or hover-only text is unreachable).
- The same hide-or-disable rule needs a decision for the other row actions on a retired course:
  Register for a course (header), Messaging settings per registration, Give extra attempts, Revoke.
  The idea names only Restart course. Do not widen the fix beyond what is asked; list the others as
  open questions for the spec.
- Restart course is `error`-level confirm because it cannot be undone (panel-framework skill).
  That is a second reason to remove the offer on a retired course rather than rely on the confirm.
- Reading stays allowed: the course name should still link to the learner course page (the work
  recorded before retirement is history) if the existing link rule holds.

## 4. Progress reporting for archived items

Two patterns:

| Pattern | What the cell shows | Strength | Weakness |
|---|---|---|---|
| Frozen-at-archive figures with an "Archived" marker | The last known progress ("Completed, 100%", "3 of 8 items") plus the Retired badge | Tells the truth about work done; keeps reports useful for records and audit | Needs figures that survive retirement. Content that was live has been retired, so counting against live items gives 0 of 0. The denominator must come from stored or retained data. Figures can mislead if they look current |
| Status only | "Retired" in place of a progress figure | Cheap; no wrong numbers; no denominator needed | Loses what the learner did; Kyle Govender passed Workshop Check at 100% and the report would say nothing about it |

Guidance that applies from the sources and the idea:
- The idea allows both ("It may show the work done before retirement, or a status that says the
  course is retired"). Its firm requirement is the negative: never show "Not started" for a learner
  with recorded work. The minimum acceptable fix is that "Not started" and "0 of 0" are not shown for a
  retired course.
- Never show a figure that is arithmetically meaningless ("0 of 0", a 0% bar). The project already has
  the same shape elsewhere: "A cohort over the report's learner limit is a row like the rest, with a
  short warning in place of the figure or bar." A retired course can follow it: a row like the rest,
  with a status or badge in place of the figure or bar.
- Hybrid recommended as the least-risk path: a Retired badge on the course's table, and per learner
  either the recorded status (Completed, In progress, Not started only where there is truly no
  record), taken from the progress record rather than recomputed against live items, or "Retired" when
  the figure cannot be trusted. Distinguish "no record" from "course retired" so the two are not both
  "Not started".
- Whatever figure is shown must be marked as of retirement or as recorded, so it is not read as
  current (the dashboard already has a "Figures as of <time>" line as a precedent for qualifying
  stale figures).
- Colour: do not show a retired course's progress bar in an alert colour. Retired is a neutral state,
  not a failure (Polaris: use `info` or neutral for neutral statuses).
- Check the scope too: the Learners list's Courses cell, the cohort Courses panel, and the dashboard's
  Cohort progress figures all count progress. The idea names only the cohort report, and the same
  live-items count may cause the same wrong figure there. Flag as a check, not a requirement.

## Recommendations for the spec

1. Roles cell: bound its width and let the cohort list wrap; give the Staff member and Actions
   columns fixed or minimum widths so names and Add role / Deactivate staff member stay visible at
   1280px, filtered or not. Optional later: "+N more" linking to the quick view.
2. Courses tab: show the existing Retired badge, from the same helper the other educator screens use,
   in the Status cell and in the card layout. Hide Restart course on a retired course's row.
3. Cohort report: stop computing retired-course progress against live items. Show recorded status,
   or a Retired status in place of the figure, never "Not started 0/0" for a learner with recorded
   work.
4. Tests and checks: a 1280x800 Playwright check that the Staff table fits its card with a long
   cohort list and that every action's right edge is inside the card (the existing
   `assert_canvas_holds_only_boxes` and touch-target helpers are the model); a retired-course
   fixture asserted on all three screens (the world is made by `qa_create_your_brand_world` and
   `qa_manual_retire_content`).
5. Update the educator-interface skill's "Learner Courses tab" and "Staff roles" sections and its
   Visual checklist to state the new rules, since the skill is the source of truth.

## Open questions for the spec author

- Which other actions (Register for a course, Messaging settings, extra attempts) should hide on a
  retired course? The idea names only Restart course.
- Should the retired learner's course name still open the learner course page?
- Frozen figures or status only on the report? This needs the data source for a retired course's
  item count (stored at retirement, or recounted from retired rows).
- Is the fix in FLS or the panel framework package? The idea says either; the Roles cell and the
  table width behaviour might belong to the framework (follow `Skill(xpkg:extracted-packages)`).

status: ok
