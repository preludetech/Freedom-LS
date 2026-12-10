# Research: known complaints on django-unfold upgrades (0.87.0 to latest)

Date: 2026-12-09. The latest release seen was 0.112.0. Release notes on GitHub do not label breaking changes. "Likely breaking" below is inferred from titles, so check the linked PRs before relying on it.

## FLS baseline (from the repo)

- uv.lock pins django-unfold 0.87.0, Django 6.0.4, django-guardian 3.3.1 and django-import-export 4.4.1. pyproject says `django-unfold>=0.83.0` and `django>=6.0.4,<6.1`.
- INSTALLED_APPS (config/settings_base.py ~97-110) uses `unfold.apps.BasicAppConfig` and these contrib apps: filters, forms, inlines, import_export, guardian, simple_history, location_field, constance. Contrib import_export must precede `import_export`.
- FLS has many custom admin templates under `freedom_ls/*/templates/admin/...`: action forms, confirm pages, an answers change form and a registration_rules preview. They are overrides or new pages that probably extend unfold's base templates.
- The commented-out UNFOLD settings block suggests few UNFOLD settings are active.

## Version-by-version items that could touch FLS (0.88.0 to 0.112.0)

Sources: GitHub release pages (links at the end).

- 0.88.0 (2026-04-07): compressed fields enabled by default. Template blocks that were unbound were removed. Unused redirect params were removed. These could affect templates that override blocks, and the form look.
- 0.90.0 / 0.91.0 / 0.97.0: dropped Django 4.2, 5.0 and 5.1. FLS is on Django 6.0, so no impact. 0.91.0 fixed a "Django 6.1 template tag parameter" issue.
- 0.92.0: dropped Python 3.11. FLS needs Python 3.13+, so no impact.
- 0.93.0: fixed the Django 6.0 readonly password widget (#2013), and redesigned fieldset tabs (#2014). Issue #1985 (closed) says unfold's ReadOnlyPasswordHashWidget template override broke the password button on Django 6.0. This applies to FLS, since it uses Django 6.0 and a custom User admin.
- 0.94.0: resizable sidebar (#2026). Changelist row actions can show as buttons (#2036).
- 0.95.0: command UI redesign (#2058). django-hijack support.
- 0.96.0: stacked inline redesign (#2071). simple-history UI improvements (#2069).
- 0.98.0: command search is the default (#2103). This changes the header search behaviour.
- 0.101.0: "Preserve filters after delete" (#2149) changes the redirect after delete. Table CSS and scrolling changes (#2138, #2139, #2150).
- 0.102.0 (27 Jul): major redesign of the changelist (#2154), guardian views (#2160), import-export views (#2161), and history and simple-history views (#2162, #2164). Special table styling and extra headers were removed (#2172, #2173). django-modeltranslation was deprecated (#2181). This is the biggest risk release for FLS: it uses all three integrations, and custom templates that mimic unfold changelist markup may look off.
- 0.103.0: "Remove uncompressed fields support" (#2187). Any use of the uncompressed field option or class would break. Also removed `nowrap` from the changelist table (#2186) and fixed the guardian manage form (#2188).
- 0.104.0: renamed inline `hide_title` to `show_title` (#2212). This is likely breaking for any inline that sets `hide_title`. Added Django 6.1 support (#2199). Sidebar badge and custom icon template options (#2208, #2210).
- 0.104.1: fixed a Django 6.2 `import_string` problem (#2214).
- 0.105.0: removed JS dependencies from filters (#2222). Relevant because FLS uses `unfold.contrib.filters`.
- 0.109.0: "Match Django's annotations for changelist_view and changeform_view" (#2310). Matters if FLS admin classes override those methods and are type-checked. Added reversion support.
- 0.111.0: dropped Python 3.12, which is fine for FLS. "Htmx4" (#2426): unfold moved to HTMX 4 for its own admin assets. Translation message IDs were aligned with Django's (#2425). These change what the admin ships, not FLS's own HTMX 2.x front end, but check that no FLS admin template relies on unfold's bundled HTMX.
- 0.112.0: nothing flagged in the visible notes.

Pages not read in full: only the 0.105.0 to 0.112.0 page gave one-line titles, so several mid-range items (0.106 to 0.110) are unexamined.

## Complaint patterns seen in GitHub issues

From the issues list (https://github.com/unfoldadmin/django-unfold/issues). Only the first results page was visible, so this is a sample.

1. Custom template overrides break after upgrades. This is the most common pattern.
   - #1938 "Invalid blocks 'nav-sidebar' and 'usertools' after upgrading to latest version" (closed Mar 2026). Overrides referencing blocks that unfold removed or renamed fail template checks.
   - #1729 "Actions disappeared after upgrade, likely due to overridden templates" (closed Dec 2025).
   - #1739 Logout button disappeared after 0.73.1. #1786 Logout button not visible. #1787 "Add" button not visible although in the markup. #1785 "Run" button missing for bulk delete (all closed Jan 2026).
   - #1812 Custom dashboard content disappeared from 0.76.0 to 0.77.0.
   - #1816 `KeyError: 'default'` in the `action_item_classes` filter (0.77.1).
   - Applies to FLS: yes, since FLS has about 16 admin templates. They should be diffed against unfold's changed base blocks (0.88.0 removed unbound blocks).
2. Missing or stale CSS after large jumps. Issue #2067 (https://github.com/unfoldadmin/django-unfold/issues/2067): styling was lost after 0.49.1 to 0.95.0 and Django 5.0 to 5.2. The maintainer's diagnosis: the Tailwind 3 to 4 compiled CSS changed, so run `collectstatic --clear`. The user's nginx served only `admin/js` and `admin/css`, not `unfold/`, so `unfold/css/styles.css` returned 404. They had also added absolute-path `STYLES` and `SCRIPTS`.
   - Applies to FLS: partly. The jump 0.87 to 0.112 stays within Tailwind 4, so a big CSS regression is unlikely. Run collectstatic and confirm `unfold/css/styles.css` is served in each deployment, including any static-file allowlist. FLS's own `npm run tailwind_build` is separate from unfold's prebuilt CSS.
3. Stale browser state. #2046: a "light" theme setting overridden by stale localStorage. Low relevance.
4. Django-version interaction. #1985: the password widget template override broke on Django 6.0 (fixed in 0.93.0 via #2013). Fixed before the target release.
5. Sidebar regression reports. See the side note.

Not found in the visible results: reports about import-export, simple-history or guardian breaking on upgrade. Only the redesign in 0.102.0 and the guardian fix #2188 appear in release notes. Pages 2 and 3 of the issues list were not read, so absence is not confirmed.

## Official upgrade guidance

- The migration guide (mintlify mirror) says: 0.82.0 and later require Python 3.11+. After upgrading, test the admin for breakage in custom templates and widgets, run `collectstatic`, and rebuild custom Tailwind styles if used. For 0.7x to 0.80, widgets were renamed (PR #1867). (The mirror returned HTTP 410 on a direct fetch; these points come from a search summary, not the page text.)
- Unfold's migration blog warns that its temporary template loader and middleware should be removed after migration. Not relevant to FLS unless it copied that approach.

## Side note: the sidebar bug

- Issue #2260 (https://github.com/unfoldadmin/django-unfold/issues/2260): reporter says the sidebar loses its open state and will not open on model change pages in every version after 0.96.0 through 0.104.1. They blamed `theme()` and `crispyFormsetToggleAdd()` in app.js. The maintainer could not reproduce it and closed it "not planned" on 2026-09-14.
- That differs from the idea's cause (`sidebarOpen` negated in `sidebarToggle()` at 1280px or narrower). It is unclear whether the idea's bug has a separate report or a fix in 0.105 to 0.112. This is out of scope per answers.md.

## Recommendations for the spec

- After the bump, smoke-test every FLS admin template listed above and each admin page that uses import-export, guardian and simple-history. Release 0.102.0 is the riskiest.
- Grep FLS for `hide_title` (renamed `show_title` in 0.104.0), uncompressed-field usage (removed 0.103.0), and template blocks `nav-sidebar` and `usertools`.
- Check FLS admin `changelist_view` and `changeform_view` overrides against #2310 (0.109.0).
- Run `collectstatic --clear` in the verification steps. Confirm unfold static assets are served by any deployment proxy.
- Check that unfold 0.111+ HTMX 4 does not clash with FLS's HTMX 2.x on admin pages that mix them.
- Django 6.0.4 and Python 3.13 are inside every supported range from 0.88.0 to 0.112.0, as far as the notes show. Verify the latest release's `requires-python` and Django classifiers on PyPI before pinning.

## Sources

- https://github.com/unfoldadmin/django-unfold/releases (pages 1 to 4)
- https://github.com/unfoldadmin/django-unfold/issues
- https://github.com/unfoldadmin/django-unfold/issues/2260
- https://github.com/unfoldadmin/django-unfold/issues/2067
- https://www.mintlify.com/unfoldadmin/django-unfold/resources/migration-guide (via search summary)
- https://unfoldadmin.com/blog/migrating-django-admin-unfold/ (via search summary)

status: ok
