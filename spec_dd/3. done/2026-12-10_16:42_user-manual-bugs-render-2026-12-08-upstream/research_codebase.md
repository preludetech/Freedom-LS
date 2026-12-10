# Research: codebase — what an django-unfold upgrade touches in FLS

Scope per `answers.md`: the sidebar bug is out of scope (no override, no cap, nothing upstream). The work is moving FLS's django-unfold to the latest release for security fixes.

## 1. Versions

- `pyproject.toml:14`: `django-unfold>=0.83.0`. `uv.lock` (`name = "django-unfold"`, line ~887) pins **0.87.0** (uploaded 2026-03-25). Installed copy in this worktree: `.venv/.../django_unfold-0.87.0.dist-info`.
- Installed 0.98.0 in the First-Class-LMS `main` venv (uploaded 2026-06-19). **0.98.0 is not the latest.** PyPI JSON (https://pypi.org/pypi/django-unfold/json) shows the latest release is **0.112.0**, uploaded 2026-12-07. Recent releases: 0.111.0 (2026-11-25), 0.110.1, 0.110.0, 0.109.0, 0.108.0, 0.107.0, 0.106.1.
- 0.112.0 metadata: `Requires-Python <4.0,>=3.13`, `Requires-Dist: django>=5.2`. 0.87.0 needed Python >=3.11 and Django >=4.2; 0.98.0 needs Python >=3.12 and Django >=5.2. FLS is `requires-python >=3.13` and `django>=6.0.4,<6.1` (locked 6.0.4), so the new floors do not conflict. The 0.111.0 release dropped Python 3.12 (FLS is unaffected).
- I could only diff the two installed copies (0.87.0 vs 0.98.0). **0.99.0 to 0.112.0 is not installed anywhere I can read**, so changes in that range are known only from the GitHub release notes (https://github.com/unfoldadmin/django-unfold/releases covers 0.105.0 to 0.112.0; 0.99 to 0.104.1 were not on the page I fetched). The implementation step must do a real `uv lock --upgrade-package django-unfold` and re-run the checks in section 8.
- The release notes I could read label no entry as a security fix or a breaking change. They do not state why the upgrade matters for security; the user's stated reason is not checked against any advisory here.
- The concrete project `/home/sheena/workspace/first_class/First-Class-LMS.git/main` already runs FLS code (as `submodules/Freedom-LS`) on unfold 0.98.0 (`uv.lock` line 935), with the same `django-unfold>=0.83.0` floor in its `pyproject.toml:14` and the same `INSTALLED_APPS` unfold block. That is practical evidence the FLS code base works on 0.98.0 (it also has its own `UNFOLD = {...}` dict at its `config/settings_base.py:353`).

## 2. Settings and config keys

- `config/settings_base.py` lines 97-111: `INSTALLED_APPS` lists, in order:
  `unfold.apps.BasicAppConfig`, `unfold.contrib.filters`, `unfold.contrib.forms`, `unfold.contrib.inlines`, `unfold.contrib.import_export` (must precede `import_export`), `import_export`, `unfold.contrib.guardian`, `unfold.contrib.simple_history`, `unfold.contrib.location_field`, `unfold.contrib.constance`, then `freedom_ls.base.admin_config.FreedomLSAdminConfig`.
- **FLS uses no `UNFOLD` config key.** `config/settings_base.py:346-351` is a fully commented-out `UNFOLD = {SITE_TITLE, SITE_HEADER, SHOW_VIEW_ON_SITE, COLORS}` block referencing a `get_unfold_value` that does not exist. `docs/product/admin-interface.md:33` says branding "is present in settings but commented out". So FLS runs on unfold's defaults: a settings-key change in unfold cannot break FLS, but any default-behaviour change (sidebar, theme) does reach FLS unchanged.
- 0.87.0 vs 0.98.0 `UnfoldAdminSite.each_context` (`unfold/sites.py`): the 0.87.0 context has a `sidebar_command_search` key (from `SIDEBAR["command_search"]`) that 0.98.0 dropped. FLS references neither (grep of `freedom_ls` finds no `sidebar_command_search` or `command_search`). `get_urls` return annotation and a `login_not_required` shim also changed; neither matters to FLS.
- `unfold.apps`: `DefaultAppConfig` and `BasicAppConfig` are byte-identical in 0.87.0 and 0.98.0.
- `freedom_ls/base/admin_config.py`: `FreedomLSAdminConfig(AdminConfig)` with `default_site = "unfold.sites.UnfoldAdminSite"`. `UnfoldAdminSite` still exists at `unfold.sites` in 0.98.0 (class at line 24). The module and the conformance probe `freedom_ls/contrib/conformance/test_admin_site.py` (`test_admin_registry_survives_installed_apps_override`) pin this pattern. The probe fails if a newer unfold's `ready()` rebinds `admin.site` for `BasicAppConfig`; in 0.98.0 `BasicAppConfig` has no `ready()`. The probe should be re-run against 0.112.0.
- `pyproject.toml:422`: mypy `ignore_missing_imports`-style override list includes `"unfold.*"`. No type-ignore comments to touch.

## 3. Imports from `unfold.*` and how each fared 0.87.0 to 0.98.0

All of these symbols exist in 0.98.0 (checked by reading both copies):

| FLS file | Import | 0.87 to 0.98 change |
|---|---|---|
| `site_aware_models/admin.py` | `unfold.admin.ModelAdmin`, `TabularInline` | Class bodies moved: inline mixin `BaseModelAdminMixin` became `FormFieldModelAdminMixin` (admin.py lines 266/270 vs 269/273). Public names unchanged. FLS subclasses only set `exclude`, `Media`, `extra`. |
| `hr_attributes/admin.py`, `registration_rules/admin.py` | `unfold.admin.StackedInline` | same as above |
| `deadlines/admin.py`, `mail/admin.py`, `reports/views.py`, `webhooks/views.py` | `unfold.admin.ModelAdmin` | same |
| `accounts/admin.py` | `unfold.forms.AdminPasswordChangeForm`, `UserChangeForm`, `UserCreationForm` | `UserChangeForm.__init__` in 0.98.0 branches on `DJANGO_VERSION <= (6, 0)`. On FLS's Django 6.0.4 it takes the `else` branch: `password.widget.template_name = "auth/widgets/read_only_password_hash_new.html"` (template exists in 0.98.0 under `unfold/templates/auth/widgets/`). In 0.87.0 the help text was always the `../password/` link version. The `UserAdmin` change page's password row therefore renders differently after upgrade. A TODO in 0.98.0 says to remove the branch "once django 5.2 is not supported". |
| `api_admin/admin.py`, `deadlines/admin.py`, `mail/admin.py` | `unfold.dataclasses.UnfoldAction` | **Changed.** 0.87.0: `@dataclass(frozen=True)` with `method: ActionFunction`. 0.98.0: not frozen, `method: Action` (a new `Action` dataclass), plus new fields `dialog` and `extra_options`. FLS only uses it as a type annotation on `get_actions_detail` return values (`api_admin/admin.py:87-94`, `deadlines/admin.py:313-325`) and passes the list through from `super().get_actions_detail(request, object_id)`. No construction or field access, so no break. |
| `api_admin`, `deadlines`, `learner_progress/force_delete_admin.py`, `mail`, `reports`, `webhooks` admins | `unfold.decorators.action` | 0.98.0 adds `dialog` and `extra_options` keyword parameters and wraps the inner function with `functools.wraps`; permission handling is unchanged. FLS passes `description`, `url_path`, `permissions`, `variant` only. The 0.87.0 `inner` did not use `wraps`; the new one keeps `__name__`, which is already what `permissions` logic uses. |
| `learner_progress/admin.py` | `unfold.decorators.display` | present in both |
| `learner_progress/force_delete_admin.py` | `unfold.enums.ActionVariant` | identical |
| `*/forms.py`, `learner_management/admin_forms.py`, `organisations/forms.py`, `deadlines/forms.py`, `api_admin/forms.py`, `messaging_policy/forms.py`, `reports/forms.py`, `webhooks/forms.py`, `force_delete_admin.py`, `organisations/tests/test_admin.py` | `unfold.widgets.UnfoldAdminTextareaWidget`, `UnfoldAdminSelectWidget`, `UnfoldAdminEmailInputWidget`, `UnfoldAdminCheckboxSelectMultipleWidget` | Constructor signatures unchanged in both copies. 0.98.0 also adds a deprecated alias `UnfoldAdminCheckboxSelectMultiple` (warns); FLS uses the `...Widget` name already. |
| `course_applications/admin.py`, `form_engine/admin.py`, `learner_progress/admin.py`, `deadlines/admin.py`, `referral_tracking/admin.py` | `unfold.contrib.filters.admin.RelatedDropdownFilter`, `TextFilter` (and `RangeDateTimeFilter` in `site_aware_models/admin_filters.py`) | `unfold/contrib/filters/admin/__init__.py` is identical in both. `datetime_filters.py` (`RangeDateTimeFilter`) is identical line for line. |
| `site_aware_models/admin_filters.py` | `unfold.contrib.filters.forms.RangeDateTimeForm`, `unfold.utils.parse_datetime_str` | `InclusiveRangeDateTimeFilter` depends on `used_parameters` keys `<name>_from_0/_from_1/_to_0/_to_1`, `form_class`, and `parse_datetime_str`'s signature, all unchanged. 0.111.0 and 0.112.0 notes mention range date filter fixes (same-day, date fields), so re-check this file and `site_aware_models/tests/test_admin_filters.py` on the final version. |
| `site_aware_models/admin.py` | `unfold.contrib.import_export.forms.ExportForm` | **Changed.** 0.87.0 `ExportForm` adds `SELECT_CLASSES` to the resource and format widgets. 0.98.0 `ExportForm(ImportExportWidgetsMixin, BaseExportForm)` replaces those widgets with `UnfoldAdminSelectWidget` and rewrites the format choices (blank `---` becomes "Select format"; readonly when one format). `SiteAwareExportModelAdmin` sets `export_form_class = ExportForm`, `skip_export_form = True`, `skip_export_form_from_action = True`, `show_change_form_export = False`, `get_export_formats()`, `has_export_permission()`. With the form skipped it is not rendered, but check it still constructs with a single `FormulaSafeCSV` format and `resource_classes`. FLS imports `ExportActionMixin` from `import_export.admin` (not unfold's mixin), so unfold's own import/export admin mixins are not used. |

## 4. Template overrides and unfold template-component use

- FLS has **no templates under a `unfold/` path** (glob of `freedom_ls/**/templates/unfold/**` is empty), so nothing shadows an unfold template. Admin page templates live under `freedom_ls/*/templates/admin/<app>/`: `api_admin/{key_issued,revoke_confirm}.html`, `deadlines/{_action_form,resume_course}.html`, `form_engine/{_answers,_summary,answers_change_form}.html`, `learner_progress/force_delete_confirm.html`, `mail/resend_confirm.html`, `registration_rules/{preview,preview_list,preview_reasons}.html`, `reports/generate_form.html`, `webhooks/{_detail_row,send_test_form,send_test_result}.html`.
- These templates consume unfold's cotton-style `{% component %}` tags: `unfold/components/card.html` (with `title`), `unfold/components/text.html`, `unfold/components/button.html` (args `href`, `variant` = `default|primary|danger`, `submit`, `name`), and `{% include "unfold/helpers/form_label.html" with field=... %}` in `reports/generate_form.html:15` and `webhooks/send_test_form.html:15`. All exist in 0.98.0.
  - `button.html` in 0.98.0 adds `type`/`size == "lg"` handling and a `-ml-2` icon offset; the args FLS passes are unchanged.
  - `helpers/form_label.html` in 0.98.0 loads `{% load unfold %}` and uses the `class_name` filter, adds `has_label`/`label` support, and switches class to `font-semibold text-important whitespace-nowrap`; it still reads `field.id_for_label`, `field.label`, `field.field.required`. Visual change only (label no longer wraps).
  - `card.html` has changed size (31 vs fewer lines of markup); not diffed line by line.
- Admin-extending templates must keep working with `admin_page_context(request, model_admin, title)` in `site_aware_models/admin.py`, which merges `model_admin.admin_site.each_context(request)`. This relies on unfold's `each_context` keys; the one removed key (`sidebar_command_search`) is not used by FLS.

## 5. Admin classes (surface touched by an upgrade)

- Base: `SiteAwareModelAdmin(ModelAdmin)`, `GuardedSiteAwareModelAdmin(ModelAdmin, GuardedModelAdmin)`, `SiteAwareExportModelAdmin(ExportActionMixin, SiteAwareModelAdmin)`, `ReadOnlyInline(ReadOnlyAdminMixin, TabularInline)` — all in `freedom_ls/site_aware_models/admin.py`. `GuardedSiteAwareModelAdmin` depends on unfold's `ModelAdmin` MRO coexisting with guardian's `GuardedModelAdmin` (the file's own docstring and `fls-dev` skill both warn this is unguaranteed). It is the likeliest place for a silent MRO or template issue after an upgrade; used by the organisations admin.
- `unfold.contrib.guardian` is in `INSTALLED_APPS`; its templates must still win for the object-permissions page.
- ModelAdmin options FLS uses: `list_filter_submit = True` (course_applications 105/238; deadlines 267/372; form_engine 128; learner_progress 263/326/422/501; referral_tracking 125), `actions_list = ["generate_report_action"]` (`reports/admin.py:45`), `actions_detail` with `get_actions_detail` overrides (`api_admin/admin.py:71,87`; `deadlines/admin.py:280,313`), `@display(...)` (`learner_progress/admin.py:378,384`), `add_fieldsets` / `form` / `add_form` / `change_password_form` on `UserAdmin`. `get_actions_detail` in unfold 0.98.0 types `object_id` as `int | str` (was `int`); FLS annotates `str`. FLS tests read `response.context["actions_detail"]` as dicts with a `title` key (`deadlines/tests/test_admin.py:482,493,650`); 0.98.0's `_get_actions_navigation` still builds `{"title": action.description, "icon": ...}` entries, but this test needs a re-run since 0.111.0 added "variant support to action rows and submit line actions".
- `unfold.decorators.action` in unfold 0.98.0 can run `dialog` actions; FLS does not use `dialog`.

## 6. Custom unfold CSS and JS; Tailwind

- No Tailwind integration for unfold: unfold ships a prebuilt `unfold/static/unfold/css/styles.css`. FLS's own Tailwind build is separate (`npm run tailwind_build`) and does not target the admin. No file under `freedom_ls` or the repo root's JS/JSON config names unfold.
- `freedom_ls/site_aware_models/static/site_aware_models/css/admin.css`, loaded through `SiteAwareModelAdmin.Media` and `GuardedSiteAwareModelAdmin.Media`, patches unfold's prebuilt stylesheet:
  - `.readonly { overflow-wrap: anywhere }` (read-only value wrapper)
  - `.answer-text { white-space: pre-line }` (no `whitespace-pre-line` in unfold)
  - `@media (max-width: 1023.98px) #result_list td, th` and `::before` rules (unfold's changelist card layout below `lg`: cells fixed at 45px, `overflow: hidden`)
  - `fieldset.module { min-width: 0 }`
  - `.break-all` (no `break-all` utility)
  - `label > input[type="checkbox"] + span.truncate` (unfold's checkbox option `span.truncate`)
  - `details.group[open] .group-open\:rotate-180` (no `group-open` variant)
  - `.size-4` (no `size-4` utility)
- I grepped the compiled `styles.css` in both 0.87.0 and 0.98.0 for `.size-4`, `.break-all`, `whitespace-pre-line`, `group-open`, `.sr-only`; **none are present in either**, so each patch is still needed on 0.98.0. I did not check 0.112.0's stylesheet. The 0.112.0 notes list sidebar, hover, icon and colour-picker redesigns, so `#result_list` card layout and `span.truncate` need a real check after the upgrade.
- `referral_tracking/static/referral_tracking/css/copy_button.css` and `js/copy_button.js` also work around unfold: button classes unreachable outside its button template; `sr-only` absent from compiled CSS. Same re-check.
- Tests that pin these workarounds: `learner_progress/tests/test_force_delete_admin.py:614-` (`test_chevron_size_does_not_depend_on_the_icon_set`, reads `admin.css` through `finders.find`), and Playwright `learner_progress/tests/playwright/test_force_delete_chevron.py`, `test_admin_changelist_mobile.py` (in `learner_progress`, `mail`, `messaging_policy`).

## 7. Tests touching admin rendering

- Django client tests: `organisations/tests/test_admin.py:294` asserts `isinstance(bio_widget, UnfoldAdminTextareaWidget)`; `course_interest/tests/test_admin.py` asserts through `response.context["cl"].result_list` because "the rendered page also carries an unrelated Unfold navigation listing every course"; `deadlines/tests/test_admin.py` (context `actions_detail`); `learner_progress/tests/test_force_delete_admin.py`; `site_aware_models/tests/test_admin_filters.py`; `contrib/conformance/test_admin_site.py`.
- Playwright (real browser, ignored by default runs): the three `test_admin_changelist_mobile.py` files and `test_force_delete_chevron.py`. These assert computed styles of unfold's changelist cards and are the tests most likely to move with an unfold redesign.
- No test pins the unfold sidebar button or sidebar open state. The `#sidebar-nav`, `#sidebar-user` and `dialog[aria-label='Navigation']` selectors in the educator and account tests belong to FLS's own panel-framework interface, not unfold. The 1280px sidebar bug (the original idea) therefore has no test and no workaround in the repo.

## 8. Skills and docs that describe unfold

- `claude_plugins/fls-dev/skills/admin-interface/SKILL.md`: says read `Skill(ds:admin-interface)` first; "Use Unfold's `ModelAdmin` as the base; `SiteAwareModelAdmin` re-exports it". `claude_plugins/fls-dev/resources/admin_interface.md`: site-aware admin, CSV export variant, view-only mixin, guardian variant. Neither names a version.
- `.claude/ds/config.md:22`: `Admin theme: unfold`. `claude_plugins/fls-dev/README.md:84` mentions `admin_unfold` + `admin_guardian`.
- **The ds skill no longer lives where the task named.** `/home/sheena/workspace/control_plane_plugins/plugins/ds/` does not exist; the matching files are `plugins/django-stack/skills/admin-interface/SKILL.md` and `plugins/django-stack/resources/admin_unfold.md`. That resource says base classes come from `unfold.admin` (`ModelAdmin`, `TabularInline`, `StackedInline`), register with Django's decorator, and warns about third-party `ModelAdmin` subclasses such as `GuardedModelAdmin`. It states no version-specific API and needs no edit for an upgrade. (FLS docs still cite `ds`; that naming mismatch is outside this spec.)
- `docs/product/admin-interface.md:7,29-33`: "enhanced with the Unfold UI framework ... branding customisation ... is present in settings but commented out". `docs/product/README.md:24`. Neither names a version; no edit needed unless the final version changes branding behaviour.
- `docs/user_manual/admin/*.md` and its screenshots were rendered against 0.98.0 (First-Class-LMS). A 0.112.0 sidebar and rail redesign (0.112.0 notes: "new sidebar rail", "new open/close icon", "mobile close icon position") may change how those pages look; this is a manual-regeneration matter, not a code one.

## 9. Does the pyproject floor need to move?

- Nothing in FLS requires a feature newer than 0.83.0 in its own code: `UnfoldAction`, `unfold.decorators.action`/`display`, `ActionVariant`, `list_filter_submit`, `unfold.contrib.import_export.forms.ExportForm`, the cotton components and `unfold.sites.UnfoldAdminSite` are all present in 0.87.0, and so was every other import.
- The security motive is to stop *resolving* to old releases. `uv.lock` is what pins; raising only `uv.lock` fixes FLS's own checkout, but FLS "is designed to be installed into other Django projects" (CLAUDE.md), and a concrete project such as First-Class-LMS carries its own `django-unfold>=0.83.0` floor and its own lock. A consumer can therefore stay on an old, unpatched unfold unless FLS's floor rises. This is the only reason to move the floor; I could not find which release fixed which issue, so the right floor value (for example the first release with the fix, or the new latest) is a spec decision once the advisory is known. Any floor above 0.98.0 also makes Python >=3.12 effectively required (FLS already needs 3.13), and from 0.111.0 python 3.13+ only matters as metadata (0.112.0's `Requires-Python` is `>=3.13`, matching FLS).
- The comment at `config/settings_base.py:97-99` ("BasicAppConfig, not the 'unfold' default") and the conformance probe both encode a behaviour of the default app config. If a newer release changes `BasicAppConfig` or `DefaultAppConfig.ready()`, both would need updating. 0.98.0 left them identical to 0.87.0.

## 10. Things the upgrade touches, reuses or conflicts with (summary)

- Touches: `pyproject.toml:14`, `uv.lock` (django-unfold block; transitive `django` constraint is already satisfied), the unfold `INSTALLED_APPS` block in `config/settings_base.py`, `freedom_ls/base/admin_config.py`, `freedom_ls/site_aware_models/{admin.py,admin_filters.py,static/.../admin.css}`, the admin templates listed in section 4, and the tests in section 7.
- Reuses: the `FreedomLSAdminConfig` plus `BasicAppConfig` arrangement and the conformance probe as the check that the admin registry survives; `admin.css` workarounds; the existing admin tests as a regression net.
- Conflicts or risk points, ranked: (1) `UserChangeForm` password-row template differs on Django 6 (`accounts/admin.py`); (2) `ExportForm` rewrite behind `SiteAwareExportModelAdmin`; (3) `UnfoldAction` dataclass changes (type annotations only); (4) the `GuardedSiteAwareModelAdmin` MRO and `unfold.contrib.guardian` templates; (5) CSS patches in `admin.css` and the Playwright tests that pin them; (6) 0.99.0 to 0.112.0 changes, unread.
- Not a conflict: no `UNFOLD` settings, no unfold template overrides, no FLS code reading `sidebar_command_search`, no use of unfold dialogs/datasets/tabs/sidebar config.

## 11. Suggested checks for the implementation step

1. `uv lock --upgrade-package django-unfold` then `uv sync`; confirm the resolved version (expected 0.112.0 as of 2026-12-09 per PyPI).
2. `uv run pytest` (Django client tests) including `freedom_ls/contrib/conformance/test_admin_site.py`, `site_aware_models/tests/test_admin_filters.py`, `deadlines/tests/test_admin.py`, `learner_progress/tests/test_force_delete_admin.py`, `organisations/tests/test_admin.py`, `api_admin` and `mail` admin tests.
3. Playwright admin tests: the three `test_admin_changelist_mobile.py` files and `test_force_delete_chevron.py`.
4. Open, in a browser, the User change page (password row), the user changelist export button, an organisation change page (guardian) and a `list_filter_submit` changelist.
5. Diff the new installed `unfold` against 0.87.0 for the symbols listed in section 3 (this research did that for 0.98.0 only).

## Sources

- PyPI JSON for django-unfold: https://pypi.org/pypi/django-unfold/json
- django-unfold releases page: https://github.com/unfoldadmin/django-unfold/releases
- Installed 0.87.0: `/home/sheena/workspace/lms/freedom-ls-worktrees/user-manual-bugs-render-2026-12-08-upstream/.venv/lib/python3.13/site-packages/unfold`
- Installed 0.98.0: `/home/sheena/workspace/first_class/First-Class-LMS.git/main/.venv/lib/python3.13/site-packages/unfold`

status: ok
