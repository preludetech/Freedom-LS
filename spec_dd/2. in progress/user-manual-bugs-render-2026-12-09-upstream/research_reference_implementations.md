# Research: reference implementations for person + multi-valued roles + row actions tables

Question: how do admin and data tables show a person (name and email), a multi-valued roles cell and row actions without overflowing at laptop widths (1280px)?

Method note: this is written from knowledge of these systems' documented behaviour and markup. I did not fetch the pages in this run, so check the URLs before quoting any detail as fact. The patterns below are common to all of them, and the FLS recommendation at the end doesn't depend on any one system's exact markup.

## Patterns by system

### GitHub (org People, Teams pages)
- Person cell: avatar, then name, then login stacked or inline. The text truncates with an ellipsis, and the full value is in the title or link.
- Multi-valued cells (teams, roles) do not widen the row. They show the first few items, then a count link such as "3 teams" that opens a detail page or hover card.
- Row actions sit in a trailing `...` kebab menu (a details/summary dropdown) or a single select-menu button. Actions are never a row of text buttons.
- Choice: the list is collapsed to a count. The row height stays fixed.
- Refs: https://primer.style/components/data-table , https://primer.style/components/action-menu

### Google Workspace Admin console, Users list
- Person cell: avatar, name, email below in muted text (two-line cell).
- The column set is user-configurable (the "column settings" gear). Columns beyond the viewport width hide or scroll.
- Multi-valued data (roles, groups) is not in the default list. It is on the detail page.
- Row actions: a hover-revealed icon or `More options` (kebab) menu.
- Choice: show few columns by default and move multi-valued data to a detail view.
- Ref: https://support.google.com/a/answer/9303435 (user list columns)

### Django admin (changelist)
- The table uses `table-layout: auto`, so a wide cell widens the table. Django wraps the changelist in a container with `overflow-x: auto`, so a wide table scrolls sideways. That is the failure mode FLS has.
- M2M columns are rendered as a joined string via a `display` method. Long strings wrap, because the cells do not set `white-space: nowrap`. Admin keeps `nowrap` only on the header and on the date and checkbox columns.
- Row actions are a bulk "Action" dropdown above the table, not per-row buttons.
- Choice: normal wrapping, plus an `overflow-x` scroll fallback.
- Ref: https://docs.djangoproject.com/en/stable/ref/contrib/admin/#django.contrib.admin.ModelAdmin.list_display

### Tailwind UI tables / Tailwind docs
- Standard pattern: `<div class="overflow-x-auto"><table class="min-w-full divide-y">`. Cells are `whitespace-nowrap px-3 py-4 text-sm`. This is the cause of the overflow: nowrap on every cell, with the scroll fallback hiding the problem.
- Their "with avatars" and "with stacked columns" examples use a flex cell of `h-11 w-11 flex-shrink-0` for the avatar and a name div and an email div with `text-gray-500`.
- Responsive hiding: `hidden lg:table-cell`, `hidden sm:table-cell`, and `sm:hidden` on a stacked duplicate of the secondary value inside the first column. Example: the email shows under the name on small screens, and its own column appears at `lg`.
- Row actions: a trailing cell with a text link such as "Edit" and `sr-only` context text, or a menu button.
- Wrapping: swap `whitespace-nowrap` for `whitespace-normal`, or add `max-w-*` and `break-words` to long-text cells.
- Refs: https://tailwindcss.com/plus/ui-blocks/application-ui/lists/tables , https://tailwindcss.com/docs/table-layout , https://tailwindcss.com/docs/overflow-wrap , https://tailwindcss.com/docs/text-overflow

### shadcn/ui Data Table (TanStack Table)
- The example puts the table in `rounded-md border` with the `<Table>` primitive. The wrapper is `relative w-full overflow-auto`, so the table scrolls inside its card.
- Column visibility is a user dropdown ("Columns"), driven by TanStack `columnVisibility`. Responsive hiding is by the developer's own classes.
- Row actions: the last column is a `DropdownMenu` with a `MoreHorizontal` icon button, `sr-only` "Open menu". The data table doc shows this as the standard row-action pattern.
- Fixed widths: `size`, `minSize`, `maxSize` per column, applied as `style={{width}}`. Long text cells use `truncate` with `max-w-[500px]`.
- Refs: https://ui.shadcn.com/docs/components/data-table , https://tanstack.com/table/latest/docs/guide/column-sizing

### Material UI / Material Design data tables
- Material Design says a data table has a horizontal scroll fallback. Cell text wraps by default, and a column can set `white-space: nowrap`.
- MUI `TableCell` uses `padding`, `size="small"`, and `sx={{maxWidth, overflow:'hidden', textOverflow:'ellipsis'}}` for truncation.
- Multi-valued cells use MUI `Chip` groups in a `Stack direction="row" flexWrap="wrap" gap`. The "+N" overflow chip is a common idiom (the DataGrid `renderCell` examples and `Autocomplete` `limitTags` with "+N").
- Refs: https://m2.material.io/components/data-tables , https://mui.com/material-ui/react-table/ , https://mui.com/material-ui/react-autocomplete/#limit-tags

### IBM Carbon DataTable
- Carbon states that cells wrap by default, and that a table should not scroll sideways unless it has to. It supports a `TableToolbar` and a row `OverflowMenu` (kebab) for row actions.
- Carbon says to use an overflow menu when a row has more than about two actions, and to show a primary action inline only if there is one.
- Tags in a cell: Carbon `Tag` with `TagSet` and "overflow" popover, e.g. "+3".
- Refs: https://carbondesignsystem.com/components/data-table/usage/ , https://carbondesignsystem.com/components/overflow-menu/usage/ , https://carbondesignsystem.com/components/tag/usage/

### Shopify Polaris IndexTable
- Polaris collapses the table into a card list at small widths (`condensed`). It has a `hasZebraStriping` option and an option to put text in a `Text truncate`.
- Multi-valued cells use `Tag` lists or a `Text` joined with commas. Polaris `Badge` groups use `InlineStack wrap gap`.
- Row actions go in `ButtonGroup` with an `ActionList` popover ("More actions"), or via a `Popover` kebab.
- Refs: https://polaris.shopify.com/components/tables/index-table , https://polaris.shopify.com/components/actions/button-group

## Cross-cutting choices (what recurs)

| Concern | Common solution | Concrete CSS or markup |
| --- | --- | --- |
| Person cell | One column, two stacked lines: name (medium weight) over email (muted, small) | `<div class="font-medium">` plus `<div class="text-sm text-gray-500">`; email gets `break-all` or `truncate` with a `title` |
| List cell | Let it wrap, never `nowrap` | `flex flex-wrap gap-1` of chips, cell `whitespace-normal`, `min-w-0` |
| "+N more" | Show the first 2 to 3 chips, then a `+N` chip. The full list is in the `title`, a popover or a detail page | Chip with `title="A, B, C"` or `<details>` / Alpine popover |
| Column widths | Content column gets the slack, actions column is shrink-to-fit | `table-fixed` with `w-*` per column, or `table-auto` with `w-px whitespace-nowrap` on the actions column and `w-full` or `max-w-*` on the roles column |
| Overflow fallback | Scroll in the wrapper, as a last resort only | `overflow-x-auto` on the wrapper. It hides a bug and does not fix it |
| Row actions | Kebab or overflow menu once there are 2 or more actions. Inline buttons only if they fit | Trailing cell with a menu button (`sr-only` label), or `flex flex-wrap justify-end gap-2` |
| Responsive hiding | Hide low-value columns below a breakpoint; fold the secondary value into the first cell | `hidden lg:table-cell` on the column, `lg:hidden` duplicate under the name |
| Small screens | Card-list layout (Polaris condensed, Tailwind stacked) | `block` rows below `md` |

## Implications for the Staff table

1. The root cause matches Tailwind UI's default: a `whitespace-nowrap` or auto-sized Roles cell with no width cap. Django admin is the same, except its cells wrap.
2. Smallest fix, used by most references: make the Roles cell a wrapping flex of chips with `min-w-0`, cap its width (for example `max-w-xs`), keep the actions cell `whitespace-nowrap` and shrink-to-fit. The name and email column then keeps the slack.
3. If wrapping alone is not enough at 1280px, apply the "+N more" collapse: show N chips and put the rest behind a `title` or popover. The spec must decide whether the full list stays visible, because the idea's expected outcome says the list wraps. That favours wrapping over collapse.
4. If the actions (Deactivate staff member plus others) still do not fit, the references' answer is a kebab menu. That would change the visible button text, which the user manual captures and the idea's "every action button shows in full" expectation rely on. Prefer wrapping the buttons (`flex-wrap`) over a menu.
5. Do not rely on `overflow-x-auto`. Every reference has it as a fallback, and it is what hides this bug today.

## Status

Not verified by fetch. URLs are the documented canonical pages for each system as of my knowledge.

status: ok · reason: written from knowledge, URLs not fetched this run
