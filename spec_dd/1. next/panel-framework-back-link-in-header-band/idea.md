Upgrade FLS to the latest django-panel-framework release, and make whatever changes that release needs. The release this idea was written for moves an instance page's back link (`#breadcrumbs`) into the page header band.

## When this runs: check the latest release first

The details below describe the package as it stood on 2026-12-11. Treat them as a starting point, not as the spec.

When `/sdd:spec_from_idea` runs:

1. Find the package's latest release tag (`git tag --sort=-v:refname` in the repo `.claude/xpkg/config.md` names) and compare it with the FLS pin in `pyproject.toml`.
2. Read every CHANGELOG entry between the pin and that tag, flag blocks included.
3. Check whether the back-link change below is in that release. If it is, spec the upgrade to it. If it is not, the upgrade still goes ahead to the latest release, and the back-link work stays in this idea for the next one. If the latest release is the current pin, stop and tell the user.
4. Write the spec from what the release actually contains. Drop any step below the release makes unnecessary, and add whatever else its CHANGELOG asks of a host.

When `/sdd:plan_from_spec` runs, do a quick scan for anything else the upgrade needs that the spec missed:

- each `changed_template_paths` entry against FLS's overrides of that template,
- `requires_migrations`, `requires_settings_change` and `requires_tailwind_rebuild`,
- deprecation warnings the new release emits when the FLS suite runs,
- `manage.py check` output for `panel_framework` errors and warnings,
- class strings or markup FLS tests compare exactly.

Add each finding to the plan, or note that the scan found nothing.

## The back-link change, as of 2026-12-11

On 2026-12-11 the change was on the package branch `crm-people-1-person-records`, made for another host project. It was not on the package's `main` or in any release. The latest release was v0.8.1, which FLS pins.

### What the package changes

- `views/_main_base.html` renders `partials/breadcrumbs.html` at the top of the header band, inside `#main-content`, so the back link swaps with the page.
- `shell/base.html` and `navigation_response.html` pass `breadcrumbs=breadcrumbs` to the `main_template_name` include, and stop rendering the back link themselves.
- The out-of-band swap of `#breadcrumbs` is removed, along with the `oob` argument of `partials/breadcrumbs.html`.
- Filter popovers in `partials/table_toolbar.html` swap the `surface` class for `bg-surface border border-border rounded-md shadow-lg`. The applied-filter chip gains `whitespace-nowrap` and `min-w-0`.

The package's CHANGELOG entry for the change spells out what a host that overrides the shell must do.

### What breaks in FLS

FLS overrides the shell. `educator_interface/_shell.html` still includes `partials/breadcrumbs.html` in `content_header`, and `educator_interface/interface.html` includes `main_template_name` without `breadcrumbs`. Running FLS against the branch, at 375, 768 and 1920:

- Every educator page has two `#breadcrumbs` elements: the shell's, and an empty one in the band.
- A full load of a learner page shows the back link in the shell. After HTMX navigation back to the Learners list, that link stays on the list page.
- HTMX navigation from the list to another learner then shows two "← Learners" links, one above the other.

The FLS suite does not catch this. Its back-link tests use `document.cssselect("#breadcrumbs a")`, which still finds exactly one link when there are two `#breadcrumbs` elements and only one holds a link. Examples: `educator_interface/tests/test_views.py:78`, `panels/learner/test_learner_course.py:193`, `panels/learner/test_quiz_attempt.py:360`, `panels/learner/test_import_views.py:349`.

These three tests in `educator_interface/tests/panels/common/test_table_toolbar_markup.py` fail on purpose, because they compare exact class strings:
- `test_the_toolbar_with_no_filter_applied_renders_the_same_controls_in_order`
- `test_the_toolbar_with_a_filter_applied_renders_the_same_controls_in_order`
- `test_the_toolbar_comparison_holds_when_the_project_uses_another_icon_set`

### Proposed direction

1. Bump the pin to the latest release, following `Skill(panel-framework:update)` and the CHANGELOG flags of every release since the current pin.
2. `educator_interface/_shell.html`: remove the `partials/breadcrumbs.html` include from `content_header`. Check whether the `content_header_top` and `breadcrumbs` blocks and the `panel-surface` wrapper still hold anything, and remove whatever is left empty.
3. `educator_interface/interface.html`: add `breadcrumbs=breadcrumbs` to the `main_template_name` include.
4. `educator_interface/standalone_page.html` builds its own `#main-content` instead of extending `views/_main_base.html`. Give it the back link at the top of its header band where a standalone page has one: the import pages and the background-run result pages.
5. Find any other FLS page that renders the back link or passes `breadcrumbs` (for example `educator_interface/views.py:118`), and move it to the same place.
6. Update the expected class strings in the three toolbar markup tests.
7. Check that filter popovers still look right in each theme. They no longer carry `.surface`, so the `first_class` theme's `.surface` rule (`rounded-lg`) and the default `.surface` rule in `tailwind.components.css` no longer reach them.

### Tests

- Every educator page renders exactly one `#breadcrumbs`: on a full load, after HTMX navigation to an instance, and after HTMX navigation back to a list.
- A Playwright flow: open a learner page with a full load, go back to the list by the back link, and confirm the list page has no back link. Then open another learner and confirm there is exactly one, starting at the heading's left edge, at the three QA viewports.
- Tighten the existing `cssselect("#breadcrumbs a")` tests to assert one `#breadcrumbs` element as well as one link.

## Related

- `panel-framework-shell-adoption`: if FLS moves onto the package shell first, steps 2 and 3 go away, and the shell problem can't come back with the next package change.
- `crm-people-1-person-records` also changes `cotton/panel-applied-filter.html`, the template v0.8.1's chip fix changed. Combining the two is a package-side decision for whoever merges that branch, not FLS work.
