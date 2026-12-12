# Research: best practices for keeping a data table inside its card

Topic: a Tailwind, server-rendered Django table whose **Roles** cell holds a variable-length list
("RPL Intake February 2027, RPL Intake June 2026 +1 more") must not widen the table at 1280px.
Other columns (**Staff member**, **Staff member actions**) must stay readable and unclipped.

Some points below come from general CSS knowledge, not the fetched sources. Those are marked
"(verify)". Check them in a browser before the spec relies on them.

## Why the table widens

Under `table-layout: auto` the browser sizes each column from its content. A cell with long
unbreakable-by-design content (a comma list with `whitespace-nowrap`, or long tokens) sets the
column's min-content width. A wrapping list still has a min-content equal to its longest word or
token. So the widening in the idea most likely comes from one of two causes:

1. The Roles cell (or its badges) has `whitespace-nowrap` or `inline-flex` without `flex-wrap`.
2. The other columns have `whitespace-nowrap` or `truncate`. They then give up space to Roles, and
   the table overflows the card's `overflow-x-auto` wrapper.

The spec should read the actual template first to confirm which one it is. (verify)

## Practices

### 1. `table-layout: auto` vs `fixed`

- `auto` (Tailwind `table-auto`, the default) sizes columns from content. It gives the best result
  for mixed content, but one wide cell can push the table past its container.
- `fixed` (`table-fixed`) takes column widths from the table width plus the first row's `th` or
  `col` widths. It needs an explicit table width such as `w-full`. It is faster and predictable.
  Cell content then wraps or clips instead of widening columns. It only clips if the cell's
  `overflow` is set.
- Trade-off: with `fixed` you must assign widths per column (`w-1/4`, `w-48`, and so on). Content
  that needs more room, such as a button group, can then clip. It suits tables with a stable
  column set. Staff has a handful of columns, so it is workable. `auto` plus a constrained Roles
  cell is the lighter fix.
- Sources: [Tailwind table-layout](https://tailwindcss.com/docs/table-layout),
  [MDN table-layout](https://developer.mozilla.org/en/docs/Web/CSS/table-layout).

### 2. Let the variable-length cell wrap

- Preferred fix for this bug: keep the Roles cell wrappable. Use normal `whitespace-normal` and,
  for badge or chip lists, `flex flex-wrap gap-1`. Give the cell a bounded width so wrapping
  happens, for example `max-w-xs` or `w-1/3` (verify).
- `max-width` on a `td` is unreliable under `auto` layout. Put the constraint on an inner `div`
  (`max-w-xs`) or use `w-*` on the `th`. The `max-w-0 w-full` trick on a cell makes it absorb
  leftover space and shrink. It pairs with `truncate` for single-line truncation. (verify)
- Pin the columns that must not shrink with `whitespace-nowrap`. Use it on the actions column, so
  **Deactivate staff member** reads in full, and add `w-px` or `w-1` to the `th` so the column
  takes only its content width. (verify)

### 3. `overflow-wrap` / `break-words`

- Tailwind `break-words` (`overflow-wrap: break-word`) lets a long unbroken token such as an email
  wrap at any character. In table cells under `auto` layout, `overflow-wrap: break-word` does not
  reduce the min-content width, so the column can still widen. `overflow-wrap: anywhere`
  (`wrap-anywhere` in Tailwind v4) does reduce it. (verify)
- Apply it to the name/email cell as a safety net, for long emails. Do not rely on it to fix the
  Roles problem.

### 4. Truncation (`truncate`) with `title` or a tooltip

- `truncate` is `overflow: hidden; text-overflow: ellipsis; white-space: nowrap`. It works on a
  block or inline-block child with a bounded width. It does not work directly on a `td` under
  `auto` layout without `max-w-0` or a fixed layout.
- The idea says names and emails must stay readable, so truncating them is the failure mode. Use
  truncation only for low-value text. For the Roles list, "+N more" is already a truncation
  pattern. Wrapping is preferable.
- The `title` attribute is not a reliable way to expose truncated text. Keyboard users cannot
  reach it, mobile browsers do not show it, and screen reader support varies. Sources:
  [eBay Evo title tooltip anti-pattern](https://opensource.ebay.com/evo-web/accessibility/anti-patterns/title-tooltip),
  [TPGi on the title attribute](https://www.tpgi.com/using-the-html-title-attribute-updated/).
- If a tooltip is needed, use a focusable trigger whose content is dismissable, hoverable and
  persistent, per [WCAG 1.4.13 Content on Hover or Focus](https://www.w3.org/WAI/WCAG22/Understanding/content-on-hover-or-focus).

### 5. Horizontal-scroll wrapper

- Wrapping the table in `overflow-x-auto` is the standard fallback. It keeps the card intact on
  narrow screens. It is a safety net, not the fix for 1280px. The idea's expected result is that
  the table fits at 1280px.
- Keep the wrapper, but do not depend on it at laptop widths. A scrollable region should be
  keyboard-reachable (`tabindex="0"`, with a label) so keyboard users can scroll it. (verify)
- Add `min-w-0` on flex or grid parents of the card. A flex child's default `min-width: auto`
  stops it shrinking below its content, which makes the card itself grow and defeats the wrapper.
  (verify)

### 6. Accessibility of truncated or wrapped text

- Prefer wrapping to truncation. Wrapped text stays fully available to every user and to screen
  readers. It also meets [WCAG 1.4.10 Reflow](https://www.w3.org/WAI/WCAG22/Understanding/reflow),
  which allows two-dimensional scrolling for data tables as an exception.
- If you must truncate, make the full text available without hover: a visually-hidden full text, a
  link to the detail page, or an accessible disclosure for the "+N more" part.
- Keep real `<table>`, `<th scope>` and a `<caption>` or `aria-label`. Do not turn rows into
  divs to solve a width problem.
- Buttons need text that stays whole. Clipped action labels such as "Deactivate sta" are a
  readability failure, not only a visual one.

### 7. Testing layout overflow

- Core check: an element overflows when `el.scrollWidth > el.clientWidth`
  ([MDN scrollWidth](https://developer.mozilla.org/en-US/Web/API/Element/scrollWidth)). The value
  is rounded to an integer. Use `getBoundingClientRect()` for sub-pixel work.
- Playwright pattern: set the viewport to 1280x800, load the page with the data that triggers the
  bug (a staff member with cohort roles on several cohorts), then run `page.evaluate` against the
  table's scroll wrapper and assert `scrollWidth <= clientWidth`. A page-level version asserts
  `document.documentElement.scrollWidth` equals the viewport width
  ([alexwlchan note](https://alexwlchan.net/notes/2026/test-width-of-page/)).
- An `overflow-x-auto` wrapper reports `scrollWidth > clientWidth` when it scrolls. That is the
  exact symptom here, so the wrapper check is the right regression test. Also assert the actions
  column: for each action button, `button.getBoundingClientRect().right <=
  wrapper.getBoundingClientRect().right`, and the button's own `scrollWidth <= clientWidth` so its
  label is not clipped.
- Finding the culprit: scan every element for `scrollWidth > clientWidth` and report tag and class
  ([walkthrough](https://dev.to/ohugonnot/zero-overflow-in-10-minutes-responsive-testing-with-claude-code-and-playwright-59an)).
  Beware that scans which skip `overflow: hidden` or `text-overflow: ellipsis` elements miss real
  clipping. Include those elements for this bug, because the clipping is the defect.
- The test needs the seeded data. The idea's `qa_create_cohort_report_tour` and
  `qa_create_question_access_scenario` commands produce it. Without cohort roles the table fits,
  so a test without that data passes for the wrong reason.
- Also check a second width, such as 1024px, to see whether the safety-net scroll still works.

## Recommended approach for the spec

1. Read the Staff table template and find which cell forces the width.
2. Make the Roles cell wrap: a bounded-width inner container with `flex flex-wrap gap-1`, or
   `whitespace-normal`. Keep "+N more" as is.
3. Keep `whitespace-nowrap` on the actions column and give it a content-sized width.
4. Add `break-words` or `wrap-anywhere` to the name/email cell as a safety net. Do not truncate it.
5. Keep the `overflow-x-auto` wrapper as a fallback for narrow screens.
6. Add a Playwright test at 1280x800 with the seeded cohort-role data that asserts no horizontal
   scroll in the wrapper and no clipped action buttons.
7. Retake the user manual Staff captures after the fix.
8. Check whether other FLS tables use the same markup. If they share a component, fix it once
   there.

## Sources

- https://tailwindcss.com/docs/table-layout
- https://developer.mozilla.org/en/docs/Web/CSS/table-layout
- https://developer.mozilla.org/en-US/Web/API/Element/scrollWidth
- https://alexwlchan.net/notes/2026/test-width-of-page/
- https://dev.to/ohugonnot/zero-overflow-in-10-minutes-responsive-testing-with-claude-code-and-playwright
- https://opensource.ebay.com/evo-web/accessibility/anti-patterns/title-tooltip
- https://www.tpgi.com/using-the-html-title-attribute-updated/
- https://www.w3.org/WAI/WCAG22/Understanding/content-on-hover-or-focus
- https://www.w3.org/WAI/WCAG22/Understanding/reflow

status: ok
reason: web-sourced findings written; items marked (verify) are from general CSS knowledge, not fetched pages
