# Prior art: Staff DataTable overflowing its card at 1280px

Limits: no shell tool was available, so `git log -S` and `--grep` were not run. Findings come from file search of the worktree, `spec_dd/3. done/`, and the panel-framework checkout at `/home/sheena/workspace/software_factory/django-panel-framework.git/main`. No web search was done. The "Elsewhere" section is from general knowledge, with no URLs fetched.

## Here: no earlier fix for this bug

- No spec, QA report or feedback file under `spec_dd/` mentions the Staff table overflowing. The two earlier `user-manual-bugs-*` specs found nothing about it:
  - `spec_dd/3. done/2026-12-10_16:42_user-manual-bugs-render-2026-12-08-upstream/` covered Django admin and unfold overflow only. See `qa_report.md` B1, and the Reset password button clipped below `lg`, fixed in commit 60f4b242f.
  - `spec_dd/3. done/2026-12-11_07:23_user-manual-bugs-read-the-audit-log-and-history-2026-12-09/` covered the audit log and history pages.
- The Roles cell was written to avoid this. `freedom_ls/educator_interface/templates/educator_interface/data-table-cells/staff_roles.html` puts each role in an `<li class="flex min-h-12 min-w-0 flex-col">`. Both lines use `block truncate`, and the full cohort list sits in `title="{{ entry.full_scope }}"`. The template comment says the visible text names only the first two cohorts.
- The scope text still widens the column. In `scope`, "RPL Intake February 2027, RPL Intake June 2026 +1 more" is a long unbroken line. `truncate` is `overflow:hidden; text-overflow:ellipsis; white-space:nowrap`, and a table cell under auto layout takes the nowrap text's width as its minimum content width. `min-w-0` on the `<li>` and `truncate` on the spans therefore do not cap the column unless the cell or table gives a `max-w-*` or `table-fixed`. This is my inference from the markup. It is not tested.
- The expected behaviour in `idea.md` ("a long cohort list wraps inside the Roles cell") contradicts the current `truncate` plus `title` design, so the fix is a decision. Options are to allow wrapping on the scope line and drop the `title`, or to keep truncation with an explicit max width. `min-h-12` ties each Roles line to a line in the Role actions column (`staff_role_actions.html`). Wrapping would break that alignment unless both columns grow together.
- `freedom_ls/educator_interface/panels/staff/data_tables.py:54-63`: `StaffDataTable` already sets `cards_when_narrow = True`. The same flag is set on the audit log, cohort, learner and learner-course tables.

## Rules already on file

- `.claude/skills/brand-guidelines/visual.md:120`: "A table cell breaks only between words. A table too wide for a phone or tablet scrolls sideways inside its own container; it is never squeezed to the screen width. `overflow-wrap: anywhere` stays off table cells." A fix must not use `break-all` or `anywhere` on the Roles cell. It must wrap at spaces.
- `visual.md:118`: a field label breaks only between words. A value may wrap anywhere, but only in a stacked card layout.
- `visual.md:116`: a button label fits on one line down to 375px. The "Deactivate sta" clip is a breach of this.
- Panel-framework `claude_plugins/panel-framework/resources/visual_checklist.md:27-29`: "A table with action columns has `cards_when_narrow` on: it shows as cards at 768 and beside an open quick view, with no button cut off or behind a sideways scroll. In a table that scrolls sideways, every person's name is readable." The Staff table has the flag, so it meets the first half. The 1280px failure is the second half: the table is in table mode and scrolls.
- Panel-framework `skills/tables-and-filters/SKILL.md:111-113`: "A table that scrolls sideways in its own region pins its row-header column (`sticky left-0`) from `sm` up only... Every table in that region scrolls or wraps; none clips its last column." The `data-table.html` region is `overflow-x-auto`, so the scroll is the designed fallback and the clipping is a spec breach.
- `claude_plugins/fls-dev/skills/playwright-tests/SKILL.md:17`: `QA_VIEWPORTS` and `assert_no_horizontal_overflow` in `freedom_ls/tests/playwright_helpers.py` are the existing layout check. A regression test should use them with a multi-cohort fixture. See `qa_create_cohort_report_tour` and `qa_create_question_access_scenario` in `idea.md`.

## Panel-framework mechanics

- `panel_framework/templates/cotton/data-table.html` (lines 43-91, 227): with `cards_when_narrow`, the wrapper is `@container`. The table shows from `@min-[58rem]` (928px of container width) and cards show below. Without the flag the cut is at `md` (768px).
- The 928px threshold is on the container's width, not the viewport. At 1280px viewport the sidebar and card padding leave a container wider than 928px, so the table shows. It then overflows when the columns' minimum content widths exceed the container. The framework's switch cannot know that one cell has grown. The threshold is fixed per table.
- `CHANGELOG.md:200`: an earlier framework fix made the `c-panel-card` header wrap on a narrow card. This is a precedent for fixing a width problem in the framework's own markup.
- A fix inside the framework (for example a `max-w` or `min-w-0` default on cells) follows `Skill(xpkg:extracted-packages)`. It goes on the paired package worktree, not `site-packages`. The `.claude/xpkg/config.md` "Link worktree:" entry is empty.
- I did not search the package's git history. The CHANGELOG and skills show no earlier fix for cell content forcing table width.

## Elsewhere (general knowledge, no URLs fetched)

- This is the CSS table-layout behaviour: under `table-layout: auto`, `white-space: nowrap` (including Tailwind `truncate`) sets a cell's min-content width, and `text-overflow: ellipsis` has no effect until the cell is width-constrained.
- The usual remedies are `table-layout: fixed` with column widths, a `max-width` on the cell with `overflow: hidden`, allowing the cell text to wrap, or switching to cards. The Bootstrap `.table-responsive` wrapper and the Tailwind `table-fixed` plus `truncate` pattern are the same ideas.
- The same pattern appears in unfold's changelist `nowrap`, which unfold removed in 0.103.0 (#2186). See `research_known_complaints.md` in the 2026-12-08 spec for that history.
- Unfold's own #2461 sidebar report is unrelated.

status: ok
