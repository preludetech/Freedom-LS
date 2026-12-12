# Research: codebase (Staff table overflow at 1280px)

Paths are relative to the repo root unless prefixed `.venv/` (installed `panel_framework`).

## Verdict

The cause is in FLS. The Roles cell template sets `truncate` (nowrap + overflow hidden + ellipsis) on both of its lines. The fix belongs in FLS, in `staff_roles.html`, with probably a matching change in `staff_role_actions.html`. The framework table template sets no width rules, so no extracted-package change is needed. The card template already wraps correctly and is the in-repo precedent.

## Where the Roles cell is built

- `freedom_ls/educator_interface/panels/staff/data_tables.py:132-136`: the Roles `Column` uses `educator_interface/data-table-cells/staff_roles.html`. Line 63 sets `cards_when_narrow = True`, so the table shows from 58rem (928px) of wrapper width and cards show below that.
- `freedom_ls/educator_interface/templates/educator_interface/data-table-cells/staff_roles.html:11-17`:
  - `<ul class="m-0 flex list-none flex-col gap-2 p-0">`
  - each `<li class="flex min-h-12 min-w-0 flex-col justify-center">`
  - line 14: role name, `<span class="block truncate font-semibold ...">`
  - line 15: scope, `<span class="block truncate text-on-surface" title="{{ entry.full_scope }}">{{ entry.scope }}</span>`
  - The scope line is the one that holds "A, B +1 more". `truncate` is `overflow:hidden; text-overflow:ellipsis; white-space:nowrap`, so the line cannot wrap.
- The framework wraps each cell in a plain `<td>` (`.venv/lib/python3.13/site-packages/panel_framework/templates/cotton/data-table.html:197-200`). The table is `<table>` with no class or `table-layout` (line 101), inside `<div role="region" class="overflow-x-auto @min-[58rem]:block ...">` (line 91). The browser lays it out with `table-layout: auto`. `overflow:hidden` on a child does not lower a cell's min-content width in auto layout, so a long nowrap string sets that column's width. That matches the report ("widens that column", "scrolls sideways inside the card" is the `overflow-x-auto` region at line 91).
- I found no `nowrap`, `max-w`, `table-layout` or min-width rule in the framework templates or CSS under `panel_framework/`. The only table CSS in FLS is `tailwind.components.css:263-275`: `.panel-data-table td .btn` is `px-2 py-1.5 text-sm`, and `.panel-data-table-actions .btn` is `whitespace-nowrap`. That is why "Deactivate staff member" cannot wrap and gets clipped once the table scrolls (`data-table-actions.html:20` also sets `[&_.panel-btn]:whitespace-nowrap`; layout `stack` is `flex-col items-start`).

## Why names truncate

- `freedom_ls/educator_interface/templates/educator_interface/data-table-cells/staff_member.html:13`: `<c-panel-person-link ... class="min-w-0 @min-[58rem]:max-w-56">`. The Staff member cell is capped at 14rem (224px). The framework's `panel-person-link.html:42-43` puts the avatar chip in `<span class="min-w-0">`. The avatar chip is where `span.truncate` on the name and email comes from; the existing test selects `#main-content span.truncate` at `freedom_ls/educator_interface/tests/panels/staff/test_data_tables.py:69-73`. I did not read `panel-avatar-chip.html`, so confirm there.
- The `max-w-56` is an upper bound only. With auto layout, an over-wide Roles column plus two nowrap button columns leaves the Staff member column its minimum width, which gives "Hana…". So names truncate as a side effect of the Roles width, not of a rule of their own. This is my inference. A browser check would confirm that wrapping Roles alone restores the names.
- The Role actions and Staff member actions columns carry nowrap buttons (`staff_role_actions.html` and `staff_member_actions.html:9`, layout `stack`). Their widths are fixed by button label and cannot shrink, so the table's free width has to come from the Roles and Staff member columns.

## Constraint the fix must respect: row alignment

`staff_roles.html:3-6` and `staff_role_actions.html:2-7` document that each role's line in Roles is the same height as its line in Role actions, so each role's buttons sit beside it. Both use `min-h-12` (3rem) `<li>`s with `gap-2`, in separate `<td>`s of one row. If the scope text wraps to two or more lines, the Roles `<li>` grows taller than 3rem and the Role actions `<li>`s drift out of line. The spec has to choose between:
- a scope text that wraps but stays level, for example by capping at a known number of lines. (Cap the text and the `title` tooltip still holds `full_scope`.)
- accepting that the buttons align to the top of a taller role block.
- a markup change so that role and its buttons share one row, which means a shared template per role line and is a larger change.

## How "+N more" is built

- `freedom_ls/educator_interface/staff.py:26`: `_NAMED_COHORTS = 2`.
- `staff.py:48-56` (`RoleEntry.scope`): an organisation role returns `ORGANISATION_SCOPE` ("Whole organisation", line 25). With two or fewer cohorts it returns `", ".join(names)`. Otherwise `f"{', '.join(names[:2])} +{len(names) - 2} more"`. Names come from `_cohort_label` (line 29), which adds " (inactive)" for an inactive cohort.
- `staff.py:58-63` (`full_scope`): every cohort name, used as the `title` tooltip and in the quick view.
- So "RPL Intake February 2027, RPL Intake June 2026 +1 more" is a single string of about 55 characters. The wrap points are the spaces, and the text has no markup between names. Wrapping at a comma between names would need either a change to the string (a different structure for the template) or accepting that breaks fall between any words.
- Tests: `freedom_ls/educator_interface/tests/test_staff.py:80-135` (scope strings: `"Alpha, Bravo +2 more"` at line 104, `full_scope` at 119-134) and `tests/panels/staff/test_data_tables.py:140-142` (`row.cssselect("ul li span[title]")` text "Alpha, Bravo +2 more" and its `title`). Any fix must keep a `span[title]` inside `ul li` or update `_scope_lines` (line 88-89) and the test at 125, 140, 154 and 318.

## Precedents that wrap correctly

- `freedom_ls/educator_interface/templates/educator_interface/partials/staff_card.html:17`: the same scope line on the phone card uses `class="block text-on-surface break-words"` (no `truncate`) with the same `title`. Cards already wrap.
- `freedom_ls/educator_interface/templates/educator_interface/data-table-cells/audit_target.html:7-23`: a `flex flex-wrap items-center gap-x-1` row with a nowrap group, where "+N more" sits outside the group "so it moves to the next line before a name is cut". Commented as such.
- `learner_courses.html:7,32` shows "+N more" as a link in another table, capped, not wrapped.
- The `panel-data-table-card` and `cards_when_narrow` conventions are documented in the framework's `data-table.html:59-65` (58rem is "what a row of four columns with buttons needs"). This is a possible secondary lever: the 58rem breakpoint is on the wrapper's width, and at a 1280px viewport the wrapper is narrower (sidebar and card padding), so the table form is still shown. The breakpoint is a framework default (`@min-[58rem]` hard-coded in the framework template), not configurable per table in FLS beyond `cards_when_narrow`. Raising it would be a package change and is the wrong tool; the Roles cell should shrink.

## Tests that exist

- Unit and render tests for the staff table: `freedom_ls/educator_interface/tests/panels/staff/` (`test_data_tables.py`, `test_actions.py`, `test_config.py`, `test_filters.py`, `test_quick_view.py`), plus `tests/test_staff.py`, `tests/test_views.py`, `tests/invariants/test_panel_template_rules.py` and `test_permission_matrix.py`. None of them assert layout or widths. `test_data_tables.py:69-73` asserts on the `span.truncate` class for the nameless-email case, so changing the avatar chip is unsafe; changing the Roles `truncate` spans does not touch that test.
- Playwright layout tests exist in `freedom_ls/educator_interface/tests/playwright/` but none targets the Staff table (`test_section_smoke.py`, `test_lost_access_flow.py` and `test_members_flow.py` mention staff only in passing). The closest model is `test_cohort_report_layout.py:146-153`, which asserts `table.scrollWidth <= table.parentElement.clientWidth` for a table at several widths with `page.get_by_role("table", name=...)` (the caption name is `Staff members`, from `data-table.html:102`). Other width patterns: `freedom_ls/accounts/tests/playwright/test_admin_user_change_mobile.py:39-78` and `freedom_ls/api_admin/tests/playwright/test_add_form_layout.py:53-66` (iterating `QA_VIEWPORTS`). `test_dashboard_attention_layout.py` is a smaller example of a layout-only test file. Playwright fixtures are in `tests/playwright/conftest.py` (staff user fixtures at lines 19-50) and `helpers.py`.
- A regression test needs a staff member with a cohort role on at least three cohorts with long names, a 1280x800 viewport, and the assertions: no horizontal scroll in the table's region (`region.scrollWidth <= clientWidth`), the Staff member actions column's button is fully visible (its right edge is within the region), and the name/email are not ellipsised (`scrollWidth <= clientWidth` on the `span.truncate`). The data setup helper is `freedom_ls/qa_helpers/management/commands/qa_create_staff_administration_scenario.py` (and its test), which the idea's repro commands also sit alongside.

## Extracted package

`.claude/xpkg/config.md` lists `django-panel-framework` (repo `/home/sheena/workspace/software_factory/django-panel-framework.git`, link worktree blank, so no paired package worktree is set up). Because the fix is in an FLS cell template, `Skill(xpkg:extracted-packages)` does not apply unless the investigation shows the framework's `data-table.html` or the avatar chip needs a change. `.venv/.../panel_framework` is read-only for this work.

## Things to carry into the spec

1. Replace `truncate` on the scope span (and probably the role-name span) at `staff_roles.html:14-15` with wrapping classes already used in this repo (`break-words`, as in `staff_card.html:17`), and give the Roles column a width that lets it shrink.
2. Decide the alignment rule with the Role actions column (see above).
3. Check at 1280px that Staff member and Role actions columns then fit; the Staff member cell's `@min-[58rem]:max-w-56` (`staff_member.html:13`) may need review if names still clip.
4. Add a Playwright layout test at 1280x800 beside the existing ones, and keep the existing `span[title]` unit assertions green.
5. The user manual's Staff captures were taken with the bug and need to be retaken (user-docs; out of scope for the code fix).

status: ok
