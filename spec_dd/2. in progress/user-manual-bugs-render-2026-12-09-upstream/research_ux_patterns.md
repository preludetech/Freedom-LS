# Research: UX patterns for a multi-valued Roles cell in the Staff table

Topic `ux_patterns`. Question: how do admin tables show a multi-valued "roles" cell ("A, B +1 more") beside a name+email cell and per-row action buttons at laptop widths (1280px)?

## What the project already prescribes

Read: `.claude/skills/brand-guidelines/SKILL.md` and `visual.md`, and `claude_plugins/fls-dev/skills/panel-framework/SKILL.md`.

Not found: the panel-framework plugin's `tables-and-filters` skill. A search under `/home/sheena/workspace` and the repo's `.claude` returned no file, and Bash was not available to widen it. Rules from that skill are NOT reported here. The caller should read `Skill(panel-framework:tables-and-filters)` before the spec sets the fix.

From `visual.md` and the FLS panel-framework skill:

- **A table cell breaks only between words** (`visual.md` line 120). `overflow-wrap: anywhere` stays off table cells, so an email address stays whole. This is a rule for phone and tablet widths: a table too wide for them scrolls sideways inside its own container and is never squeezed to the screen width.
- Tension with the idea: the idea asks that the table fit the card at 1280px and that names stay readable. The brand rule says a table that cannot fit scrolls, and does not squeeze. At a laptop width the table should fit. The fix is to wrap the Roles cell between words and not to squeeze the other columns.
- **Placement** (`visual.md` lines 130-138): "On the Staff table, Add role sits in the Staff member actions column, beside the person it gives a role to; the per-role actions sit in the Role actions column." So action placement is already decided. The fix must not move actions.
- **Button labels fit on one line** (line 116), down to 375px. "Deactivate staff member" must show whole at 1280px. Where several rows repeat a label, the accessible name carries the item ("Deactivate Organisation admin").
- **Long lists scroll in their own region** (line 122) applies to blocks of more than about ten rows. It is not the rule for a cell.
- **Things line up** (line 64): items of one kind sit in one column.
- Badges for a person go in the `badges` slot of `<c-panel-person-link>` (FLS panel-framework skill, "Table examples").
- Multi-row cells already exist: the learner table's Courses cell is a list of rows with `space-y-2` and no rules between rows. A stacked cell is established house style.
- The "+N more" summary is built in `freedom_ls/educator_interface/staff.py` (line 56, `_NAMED_COHORTS`). The cell text is a pre-joined string, not a list of items.

## Common patterns in the wild

### Wrap, truncate or expand

- **Wrap first** is the mainstream default. Primer (GitHub) calls wrapping the preferred way to take long content because it hides nothing. Truncation is a last resort when widths are fixed, with the full value in a tooltip. SAP Fiori wraps first, then truncates at a line limit.
- **Never truncate identifying text.** Elastic EUI: long-text columns showing important information such as names should never be truncated. Truncation is allowed only past about four lines.
- **Truncate only when row height must stay stable**, and then give the full value in a tooltip (EUI). A tooltip is hover-only, so it fails on touch and for keyboard users unless focusable.
- **Cost of wrapping:** rows grow taller (Sage). Cap that with a line limit or a "+N more" summary.
- **Expand on click** (a button or `<details>` that reveals the rest) suits cells with many values, such as more than five. It adds a click per row and moves the layout when rows open. For three to five values it is more work than wrapping.

### "+N more" disclosure

- The summary (first two named, then "+N more") keeps a row to two or three lines. The weakness is that the hidden values are not discoverable. A staff member's cohorts can matter before a Deactivate or Add role click.
- Common refinements:
  - Make the "+N more" a real control (button or disclosure) that reveals the full list in place or in a popover. The FLS expand-chevron rule (`visual.md` line 124) already covers `<details>` and `aria-expanded` triggers.
  - Or give the full list in the row's detail page or quick view, and keep the cell a summary.
  - Or put the full text in a `title` or tooltip. This is the weakest of the three on touch.
- A static "+1 more" with no way to see the item is the pattern to avoid. Check whether the Staff table's per-role rows (the Role actions column) already list every role. If they do, the summary only needs to wrap.
- Summary text should wrap at spaces, so "RPL Intake February 2027," breaks between words and not inside a name.

### Which column gives way first

- Give way **in this order**: the free-text and multi-valued column (Roles) wraps first; the identity column (name and email) keeps its width and wraps only at word boundaries; the actions column never shrinks, so its labels stay whole.
- Tools: set a `max-width` on the expandable column so it cannot widen the table (EUI: always set a maximum width to prevent over-expansion), give the actions column `whitespace-nowrap` or a fixed minimum, and give the name column a minimum width.
- Applied to the idea's bug: a long roles string with no cap sets the column's max-content width. With `table-layout: auto` the browser then shrinks name and actions to fit, which cuts them. Giving Roles a max width, or letting it wrap, hands the extra width back to the other columns.
- Priority for squeeze: Roles, then optionally the email (wrap at the `@`/`.` is not allowed by the brand rule, so email stays whole). Name and actions do not give way.

### Action button placement

- Common patterns:
  - Last column, right-aligned or left-aligned, with each button's accessible name naming the row.
  - A kebab/overflow menu when there are three or more actions. FLS has `<c-dropdown-menu>`.
  - Sticky last column for wide tables. This is a horizontal-scroll remedy and does not apply when the table fits.
- FLS already places Add role in the Staff member actions column and per-role actions in a separate Role actions column. Two action columns plus Roles is what makes the table wide. If the fix needs more room, folding Staff member actions into a menu is a placement change that conflicts with `visual.md` ("A control that changes a thing sits where the thing is shown") and with the visible-label rule. Treat it as a last resort, not as the first fix.

## Suggested direction for the spec (not a decision)

1. Let the Roles cell wrap between words, with a max width so it never widens the table. The idea's expected result says the same.
2. Keep name+email and the action buttons at their natural width (`whitespace-nowrap` on the actions, a min width on the name).
3. Keep "+N more" as is. Consider whether the hidden cohorts are reachable somewhere, as an optional follow-up.
4. Verify at 1280px, and at tablet and phone widths with the existing sideways-scroll rule, using the idea's reproduce steps.

## Reference URLs

- Primer data table guidelines (wrap preferred, truncation last resort): https://primer.style/product/components/data-table/guidelines
- Elastic EUI table layout guidelines (never truncate names, max width, stable rows with tooltip): https://eui.elastic.co/docs/components/tables/layout-guidelines/
- SAP Fiori wrapping and truncation (wrap first, then truncate at a line limit): https://www.sap.com/design-system/fiori-design-web/v1-142/foundations/interaction/wrapping-and-truncation
- Sage text overflow cells (wrapping raises row height): https://help-sageestimating.na.sage.com/en-us/25_2/Content/ss/hidc_colsetting_wraptext.htm

The web search returned nothing specific on "+N more" overflow chips; the disclosure advice above is general practice, not sourced from a cited guideline.

status: ok
