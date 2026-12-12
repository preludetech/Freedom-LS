# Research: known complaints about overflowing, truncated and clipped tables

Topic: `known_complaints`. Question: what do users commonly complain about with admin tables that overflow their card, truncate names or emails, clip action buttons, hide content behind horizontal scroll, or wrap list cells badly?

## Summary

1. Sideways scroll hides content and users miss it. When it is the only way to reach the **Staff member actions** column, a clipped button is the only cue.
2. Truncated identifiers (names, emails) stop users telling rows apart. This matters most for destructive actions such as **Deactivate staff member**.
3. Automatic table layout lets one wide cell widen the whole table. The **Roles** cell in the idea is exactly this case.
4. Hover-only tooltips for truncated text fail on touch, on keyboard and for screen readers.
5. Fixes that wrap text must not break words badly. Labels and emails need care.

## Complaints, with sources

### Horizontal scroll is easy to miss and hides data
- NN/g's mobile tables article says a clipped last column is itself the cue that more content sits off-screen. Users then need arrows or dots to know they can scroll. https://www.nngroup.com/articles/mobile-tables/
- Morningstar's design system lists the drawbacks of horizontal scroll: users must realise they can scroll, and the viewable area is small. It suggests freezing the first column as a fixed frame of reference. https://designsystem.morningstar.com/legacy/v/2.34.0/ux-patterns/responsive-data-tables.html
- A W3C WAI list thread notes that table scrollbars are easy to miss when the page itself does not scroll. https://lists.w3.org/Archives/Public/w3c-wai-ig/2020AprJun/0117.html
- Adrian Roselli covers keyboard access to scrolling overflow regions. A scroll container needs `tabindex="0"`, a role and a label to be reachable. https://adrianroselli.com/2016/02/keyboard-and-overflow.html
- NN/g on data tables: hidden columns need discoverable, visible state cues. https://nngroup.com/articles/data-tables

### Truncated names and emails
- USAC Indigo allows an ellipsis with a tooltip only for a long number, an email or an unabbreviable word. It advises against it elsewhere. https://indigo.universalservice.org/components/ellipsis
- Maersk: truncated text is especially inaccessible on touch devices, where a hover tooltip is not available. https://designsystem.maersk.com/content/truncation/index.html
- Primer: tooltips are rarely appropriate for truncation, and misuse causes accessibility issues. It prefers wrapping where focus is not broken. https://primer.style/accessibility/patterns/truncation
- Screen reader handling differs between design systems (Elastic, Nord, Paste). Choose one approach deliberately. https://eui.elastic.co/docs/utilities/text-truncation/ and https://nordhealth.design/components/truncate/
- SAP Fiori's wrapping and truncation guidance. https://www.sap.com/design-system/fiori-design-web/v1-136/foundations/interaction/wrapping-and-truncation
- Truncation here was not designed. It is a side effect of the layout squeezing columns. The idea shows "Hana…" and "qa.ho…", where only a few letters survive. That is worse than a deliberate ellipsis with a tooltip.

### Auto layout lets one cell widen the table
- Chrome guidance: with automatic table layout, cells grow instead of truncating. Truncation needs `table-layout: fixed` and a set table width. https://developer.chrome.com/docs/modern-web-guidance/guides/ui-atoms/single-line-overflow
- Practical consequence: a free-text list cell (cohort roles) is the usual culprit when a table that fits with simple data overflows with real data. This matches the idea's "with only whole-organisation roles, the same table fits".
- Common community question, same cause: https://forum.freecodecamp.org/t/truncate-cell-text-in-table-with-auto-width/483955

### Wrap that goes wrong
- The repo's brand guidelines say table cells break only between words, and `overflow-wrap: anywhere` stays off table cells. This is so an email address or "Functionality" never splits mid-word. A fix must not reach for `anywhere` on the Staff table. `.claude/skills/brand-guidelines/visual.md` lines 118 to 122.
- The same file says a table too wide for the screen scrolls sideways inside its own container and is never squeezed. So the Staff fix must tell apart "wrap a long list cell" from "squeeze everything".
- Tension to settle in the spec: an email is one unbreakable token, and a cell cannot both stay whole and shrink. At 1280px the email column needs enough width, which means shrinking the list cell, not the email.

### Responsive table patterns people report as costly
- Stacked cards, collapsed columns and horizontal scroll each trade something. For admin tables with row actions, LogRocket and Smashing cover the options. https://blog.logrocket.com/ux-design/data-table-design-best-practices/ and https://shop.smashingmagazine.com/2022/12/accessible-front-end-patterns-responsive-tables-part2/
- Not suited to this bug: at 1280px a card or stacked layout would be a redesign.

## Feedback recorded in this repo
- `spec_dd/3. done/2026-02-27_08:53_educator-interface-cohort-course-progress/qa_report.md`: the course dropdown showed "Functionality Demo - show" (line 105), making similar courses hard to tell apart. The progress grid scrolled sideways, with a note that users may not realise more content is to the right (line 113). Both were rated medium impact.
- `spec_dd/3. done/2026-03-10_21:13_mobile-responsiveness-audit/qa_report.md`: the cohort table fit without sideways scroll because text wraps in cells (line 72). Useful as a precedent for the wrapping approach.
- `claude_plugins/fls-dev/skills/playwright-tests/SKILL.md`: `QA_VIEWPORTS` and `assert_no_horizontal_overflow` exist in `freedom_ls/tests/playwright_helpers.py`. The check should run at 1280px, not only phone and tablet widths. That is likely why this bug went unseen.
- `.claude/skills/brand-guidelines/visual.md`: rules on label breaks, table cells and long lists (see above).

## Implications for the spec
- Acceptance should be checked at 1280x800 with a Staff member holding several cohort roles, not with whole-organisation roles only.
- The check should cover each name and email shown whole, each action button label shown whole (no "Deactivate sta"), and no table-level sideways scroll.
- If a name or email must still truncate on narrower widths, a full value should be available without hover (touch and keyboard).
- Where sideways scroll is kept for narrow screens, make the container keyboard-focusable with a label and give a visible cue.
- Consider setting a minimum width on the name, email and actions columns, and letting only the **Roles** cell wrap.
- Do not use `overflow-wrap: anywhere` on the table cells.
- Add a viewport-width test for the Staff page at 1280px using the existing helper, so the bug stays fixed.

status: ok
