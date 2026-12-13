# Codebase research: organisation logo in the scope switcher

Headline: the idea's premise is already out of date. The panel framework shipped `image_url_of` in v0.12.0 and FLS already uses it. What is left is the First Class LMS override, FLS pin hygiene and the manual. No `Bash` was available, so git state, tags and test runs were not checked, only file contents.

## 1. Panel framework

- Package repo: `/home/sheena/workspace/software_factory/django-panel-framework.git/main`. `pyproject.toml:7` says `version = "0.13.0"`; `CHANGELOG.md:10` is `[0.13.0] - 2026-12-12`.
- FLS pin: `pyproject.toml:8` `django-panel-framework @ git+https://github.com/preludetech/django-panel-framework.git@v0.12.0`. `uv.lock:817` resolves to `rev=v0.12.0#4f82b1bd...`. The installed copy (`.venv/.../panel_framework`) already has the feature, so it is at v0.12.0 or later. No `*.dist-info` was found to confirm. The pin is one tag behind the package's `main` (0.13.0: `DataTable.align_top` and table filters, unrelated).
- `CHANGELOG.md:27-41` (0.12.0, flags `requires_template_review: true`, `changed_template_paths` includes `panel_framework/partials/scope_switcher.html`, `requires_tailwind_rebuild: true`): "`ScopeConfig.image_url_of` takes a scope and returns the URL of an image... in place of the initials tile. `ScopeSwitcher.image_url` and `ScopeOption.image_url` carry it to the template. Unset, every scope keeps its initials tile."
- Installed `panel_framework/scoping.py`:
  - `ScopeConfig.image_url_of: Callable[[Model], str | None] | None = None` (line 62).
  - `ScopeConfig.image_url_of_scope(scope)` (lines 113-116).
  - `ScopeOption(label, url, is_current, image_url=None)` (lines 123-130).
  - `ScopeSwitcher(..., image_url=None)` (lines 133-147).
  - `scope_switcher(request)` fills `ScopeOption.image_url` per option and `ScopeSwitcher.image_url` from `getattr(request, scope_config.request_attr)` (lines 241-277).
- Installed `templates/panel_framework/partials/scope_switcher.html`: the `scope_tile` partialdef (line 18) draws `<img data-scope-image src=... class="size-6 shrink-0 rounded-md border border-border bg-surface object-contain p-px">` when `image_url` is set, else `<span data-scope-initials>{{ label|initials }}</span>`. It is used on the trigger (29), each option (44) and the single-scope static shell (75).
- The `initials` filter is not defined in `panel_framework` (grep for `initials` in the package found nothing). The template uses `{% load panel_tags %}` and `initials` resolves from somewhere else, most likely a built-in or host filter. A spec author should find where, because the template depends on it.
- Package tests: `.../django-panel-framework.git/main/tests/test_scoping.py` mentions `image_url`. Docs: `docs/reference.md`, `panel_framework/CUSTOMISING.md` and `claude_plugins/panel-framework/skills/components-and-templates/SKILL.md`.
- Gap: the framework carries one image URL per scope. It has no light/dark variant, and `<img>` has `bg-surface`, so a transparent logo sits on the surface colour.

## 2. FLS

- `freedom_ls/educator_interface/scoping.py`:
  - `organisation_mark_url(scope)` (lines 36-44) returns `profile_logo.url`, else `logo.url`, else `None`.
  - `EDUCATOR_SCOPE = ScopeConfig(..., image_url_of=organisation_mark_url)` (line 58).
  - `__all__` exports `organisation_mark_url`.
- `freedom_ls/educator_interface/tests/test_scoping.py`:
  - Lines ~130-154: the profile logo wins, the logo stands in, no logos gives no image, and `EDUCATOR_SCOPE.image_url_of is organisation_mark_url`.
  - Lines ~159-176: the rendered switcher contains `data-scope-image src="{profile_logo.url}"`.
- The switcher is wired in `freedom_ls/educator_interface/templates/educator_interface/_shell.html` and `panels/common/request.py` (`OrganisationScopedRequest`). FLS has no override of `scope_switcher.html`. The grep for `scope_logo` / `scope_logos` found nothing in FLS code.
- `Organisation` (`freedom_ls/organisations/models.py`): `logo` (light backgrounds, line 75), `logo_on_dark` (line 83), `profile_logo` (line 91). `LOGO_FIELD_NAMES` is at line 56. Uploads go through `get_organisation_logo_storage`.
- Learner-side chip: `freedom_ls/content_engine/templates/cotton/organisation-mark.html` (`<c-organisation-mark>`). Order is profile logo, then logo, then `organisation.initials` monogram, then the `unknown` c-icon. Used by `organisation-byline.html`, `learner_interface/course_detail.html` and `educator_interface/.../partials/organisation_logo_preview.html`. Tests: `learner_interface/tests/components/test_organisation_mark.py` and `test_organisation_byline.py`.
- The PDF cohort report cover: no `logo` match in files named `*pdf*`/`*cover*`. It was not located. The user manual says the report cover uses the logo for light backgrounds (`docs/user_manual/educator/change-your-organisations-logos-and-bio.md:66`).
- Mismatch to note: `organisation_mark_url` returns profile logo first, but the PDF cover uses the light-background logo. This matches the learner mark, and the manual (line 68) documents "Profile logo: ... beside your organisation's name in the educator interface".

## 3. First Class LMS override

- `/home/sheena/workspace/first_class/First-Class-LMS.git/main/templates/panel_framework/partials/scope_switcher.html` is a copy of the framework partial from before 0.12.0. It loads `scope_logos` and uses `{% scope_logo request as logo_url %}` and `{% scope_logo request option.url as logo_url %}`. Its tile is `<span data-scope-logo class="size-6 ... bg-surface ring-1 ring-border"><img class="size-full object-contain p-px">`, with `data-scope-initials` as the fallback.
- `apps/project_setup/templatetags/scope_logos.py`: `scope_logo_tag(request, option_url="")` looks the scope up in `request.panel_accessible_scopes`, matching by `scope_url(...) == option_url` or by the current slug. `_logo_url` returns `profile_logo` URL, else `logo` URL, else `""`. It makes no light/dark choice and uses the same order as FLS's `organisation_mark_url`. Tests: `apps/project_setup/tests/test_scope_logos.py`.
- The override is now redundant. Setting `image_url_of` on First Class's scope config, if it builds its own `ScopeConfig`, or using FLS's `EDUCATOR_SCOPE`, plus deleting the template override and `scope_logos` tag and its tests, absorbs it. Differences to account for: the markup attribute (`data-scope-logo` vs framework `data-scope-image`), and the `<img>` wrapper (override has a `ring-1` span, the framework draws a bordered `<img>`). Check First Class LMS's own pin of the framework (not checked).
- Reproduce command from the idea: `qa_create_cohort_report_tour` in First Class LMS.

## 4. User manual

- `docs/user_manual/educator/change-your-organisations-logos-and-bio.md:66-68` already documents that the profile logo shows "beside your organisation's name in the educator interface". The manual is ahead of what its screenshots showed.
- The educator flows that screenshot the sidebar (such as `docs/user_manual/educator/navigate-to-the-educator-interface.md`, `follow-a-learners-progress.md`, `message-a-learner.md`) were not individually checked for the Organisation tile. They would need re-rendering if the tile shows a logo. `docs/user_manual/reference/about-educator-roles.md:47` mentions the switcher.

## 5. Conflicts with other specs in `spec_dd/2. in progress/`

None touch the switcher or organisation logos: `deadlines-4-learner-self-pause`, `deadlines-5-reminders`, `extract-semantic-icons-app-2-host-icons`, `mutation-testing`. `extract-semantic-icons-app-2-host-icons` touches icons (`c-panel-icon`), which the switcher template uses for the dropdown and check marks, so there is a minor template-adjacent overlap only. Related finished specs in `spec_dd/3. done/`: `2026-12-08_16:13_panels-framework-add-organisation-switcher` and `2026-12-12_17:21_organisation-configuration-through-educator-interface`. The sibling `research_best_practices.md` in this spec directory was already written.

## 6. Implications for the spec

1. The framework-side and FLS-side code changes in the idea are done. A spec has to re-scope to: (a) confirm the behaviour in FLS by rendering the switcher for an organisation with and without logos, (b) decide on the dark-background logo (`logo_on_dark`), since the framework carries one URL, (c) retire the First Class LMS override, and (d) re-render the manual screenshots that show the sidebar.
2. Open question: the `initials` filter's origin.
3. Possible stale `idea.md` claim: "neither FLS nor a project can pass a logo to it today" is false at v0.12.0.

status: ok
