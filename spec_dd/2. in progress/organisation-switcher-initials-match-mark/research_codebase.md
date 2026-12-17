# Research: codebase (organisation-switcher-initials-match-mark)

Question: what in the existing codebase does this work touch, reuse or conflict with?
Chosen approach (answers.md): add an `initials_of` hook to django-panel-framework's `ScopeConfig`
next to `image_url_of`, falling back to an icon when it returns nothing; FLS points it at
`Organisation.initials`.

Paths are relative to the FLS worktree unless stated. `PF` = `.venv/lib/python3.13/site-packages/panel_framework/`
(v0.19.0, read-only). `PFmain` = `/home/sheena/workspace/software_factory/django-panel-framework.git/main`
(framework main worktree, where the change is made via the xpkg skill; its CHANGELOG top entry is 0.19.0, 2026-12-16).

## 1. Where FLS configures the switcher

- `freedom_ls/educator_interface/scoping.py`
  - `organisation_mark_url(scope: Model) -> str | None` (lines 36-44): casts to `Organisation`,
    returns `profile_logo.url`, else `logo.url`, else `None`.
  - `EDUCATOR_SCOPE = ScopeConfig(...)` (lines 47-59); `image_url_of=organisation_mark_url` at line 58.
    The new `initials_of=...` argument goes beside it.
  - `__all__` (lines 20-26) lists `organisation_mark_url`; a new function (if one is needed rather than
    a lambda/`attrgetter`) would be added there. `Organisation.initials` is a property, so a hook needs
    a small function `def organisation_initials(scope: Model) -> str | None` (typed, `cast(Organisation, scope)`), mirroring `organisation_mark_url`. No `Any`.
- `freedom_ls/educator_interface/panels/common/request.py:8,47` types `panel_scope_config: ScopeConfig`.
- `freedom_ls/educator_interface/templates/educator_interface/_shell.html:38` includes
  `panel_framework/partials/scope_switcher.html` guarded by `request.panel_scope_config`. FLS has no
  switcher template override (`claude_plugins/fls-dev/skills/panel-framework/SKILL.md:89`). FLS does override only
  `freedom_ls/base/templates/panel_framework/partials/toast.html` and `reference/base.html`.
- Only one ScopeConfig in FLS (grep of `ScopeConfig` in `freedom_ls/` and `config/`: only the two files above).

## 2. Organisation.initials and two_or_one

- `freedom_ls/organisations/models.py:180-194` `Organisation.initials -> str | None`: NFC-normalise name, strip; no
  alphabetic char -> `None`; two or more whitespace tokens -> `two_or_one(tokens[0][0], tokens[1][0])`;
  one token -> `two_or_one(name[0], name[1] if len(name) > 1 else "")`. Imports `two_or_one` at line 14.
- `freedom_ls/base/initials.py:24` `two_or_one(first, second)`; also `is_latin`. Script-aware: a non-Latin second letter is dropped
  (`two_or_one("m", "田") == "M"`). Tests: `freedom_ls/base/tests/test_initials.py` (lines 5, 21-27).
- `User.initials` in `freedom_ls/accounts/models.py:192-207` uses the same helper (a different path, unrelated here).
- Organisation tests for the property live in `freedom_ls/organisations/tests/test_models.py` (per earlier research notes; not re-read).

Note the case difference: framework `initials` filter upper-cases (`panel_tags.py:92`); `two_or_one` output case is the helper's
(mark shows capitals, "MJ"). The hook should return the final string; the template should not re-case it (or should it upper-case defensively? decide in spec).

## 3. `<c-organisation-mark>`

- `freedom_ls/content_engine/templates/cotton/organisation-mark.html` (moved here from `learner_interface`).
  Chain: `profile_logo` (line 27) -> `logo` (29) -> `{% elif organisation.initials %}` span `aria-hidden`, text `{{ organisation.initials }}` (31-35)
  -> else `<c-icon name="unknown" class="size-[1.25em]" />` inside `aria-hidden` span (36-39).
  So the "icon fallback" in the mark is the FLS semantic icon `unknown` via `<c-icon>`.
- Used by `organisation-byline.html:34,36`, `learner_interface/course_detail.html:130`, `educator_interface/.../organisation_logo_preview.html:31`.
- Tests: `freedom_ls/learner_interface/tests/components/test_organisation_mark.py` (incl. `test_a_name_with_no_letters_renders_the_unknown_icon`), `test_organisation_byline.py:35`.
- `freedom_ls/base/tests/invariants/test_profile_picture_fallback.py` has a parametrised test over `organisation-mark.html` (no inline onerror). Not affected.

## 4. How the framework switcher renders tiles, and the icon contract

- `PF/scoping.py`
  - `ScopeConfig` (frozen dataclass; fields lines 57-77): `image_url_of: Callable[[Model], str | None] | None = None` at line 71.
    Docstring above line 55 describes fields; the new `initials_of` field + docstring entry go here.
  - `image_url_of_scope(scope)` lines 132-135: the hook-wrapper pattern to copy (`initials_of_scope`).
  - `ScopeOption` (lines 143-149: `label, url, is_current, image_url=None`) and `ScopeSwitcher`
    (152-166: `heading, noun, label, options, create_url=None, image_url=None`): both need an `initials` field (or similar) to carry the value to the template.
  - `scope_switcher(request)` lines 260-296 builds options (line 279 `image_url=scope_config.image_url_of_scope(scope)`) and the current
    scope (lines 288-290, from `getattr(request, scope_config.request_attr)`). Two call sites to extend.
  - `ScopeConfig.__post_init__` (79-115) validates the config; the hook needs no validation beyond (optionally) nothing.
- `PF/templates/panel_framework/partials/scope_switcher.html`
  - `scope_tile` partial, line 18: `{% if image_url %}<img data-scope-image ...>{% else %}<span data-scope-initials aria-hidden="true" class="flex size-6 shrink-0 ... text-[0.625rem] font-bold ...">{{ label|initials }}</span>{% endif %}`.
    Called with `{% with label=... image_url=... %}{% partial scope_tile %}` at lines 29 (trigger), 44 (each option), 75 (single-scope static state). Three call sites must pass the new value.
  - Comment block lines 13-15 describes tiles ("the image ... else its initials"); update.
- `PF/templatetags/panel_tags.py:82-92` `initials` filter: first letter of first and last word, upper-cased; one word -> one letter; empty -> `""`. Used elsewhere for avatars (`panel-avatar-chip`, person display), so leave it as is.
- Icon contract: `PF/templates/cotton/panel-icon.html` renders `panel_framework/icons/<name>.html` inline in a 24x24 svg, `aria-hidden` unless `aria_label`; unknown name raises `TemplateDoesNotExist`.
  A host with its own icon component overrides `c-panel-icon` and forwards to it.
  FLS does so: `freedom_ls/base/templates/cotton/panel-icon.html` -> `<c-icon :name="name" ...>` (FLS `freedom_ls/icons`, semantic names).
  `PF/checks.py:54-85` `REQUIRED_ICON_NAMES` (add, boolean_false/true, check, close, download, dropdown, error, filter, info, loading,
  menu, more_options, next, open_page, previous, quick_view, retry, search, settings, sort_*, success, trend_*, user, warning) is
  checked by `E010` (cannot render) and `W003` (renders empty) (checks.py lines 148-172). The framework bundles bodies under
  `PF/templates/panel_framework/icons/*.html` (includes `user.html`, no "unknown"/"question" icon).
  - Consequence: the switcher's fallback icon must be a name the framework ships a body for AND FLS's `c-icon` can draw. Options for the spec to decide: reuse the existing `user` (wrong meaning for an org), or add a new framework icon (e.g. `scope`/`unknown`) to `REQUIRED_ICON_NAMES` plus a body template, and add that semantic name to FLS `freedom_ls/icons/semantic_names.py` (FLS already has `unknown` at line 75; mapped in `freedom_ls/icons/mappings.py` lines 79, 153, 227, 301 for each icon set). FLS panel-framework skill (`claude_plugins/fls-dev/skills/panel-framework/SKILL.md:214-216`) says: "When a framework template draws a new icon, add its name to `REQUIRED_ICON_NAMES` and its body template in the package repo." If the new framework icon is named `unknown`, FLS needs no mapping change (a name FLS's `c-icon` already resolves).
  - Hard `TemplateDoesNotExist` risk: any host that does not ship the new icon body breaks only if the framework's own body is missing; the framework ships all bodies, so safe.
- Docs in the framework to update: `PFmain/docs/reference.md:193` (ScopeConfig field table) and `:232` ("Each scope shows ... image_url_of gives, else an initials tile"); `CUSTOMISING.md` lines 111-112 (`image_url_of` entry; both in `PF/` and `PFmain`); `PFmain/CHANGELOG.md` (entry format: line 213 describes how `image_url_of` was announced; top version 0.19.0 dated 2026-12-16 with Fixed/Added sections).
- Framework tests to extend: `PFmain/tests/test_scoping.py` (`image_url_of` class at ~line 369-420: lambda config, asserts on `img[data-scope-image]`, `[data-scope-initials]`; initials tile tests at ~277, 309-314). Invariants under `PFmain/tests/invariants/` (template rules, per earlier plan notes). Playwright `tests/playwright/test_scope_switcher_flow.py`.
  New tests belong there: hook returns letters -> tile shows them; returns `None` -> icon; unset -> existing filter behaviour unchanged (backward compatible default).

## 5. FLS tests touching the switcher tile

- `freedom_ls/educator_interface/tests/test_scoping.py`
  - Imports at line 22; `TestOrganisationMarkUrl` lines 133-155 (incl. `test_the_educator_scope_draws_the_mark_in_the_switcher` asserting `EDUCATOR_SCOPE.image_url_of is organisation_mark_url`, line 155: model for an `initials_of` identity assertion).
  - `test_the_switcher_shows_the_organisations_profile_logo` (158-179, asserts `data-scope-image src=...`).
  - `test_the_switcher_shows_a_logo_or_initials_per_organisation` (182-206): "River Valley" -> `["RV"]` via regex `data-scope-initials[^>]*>([^<]*)<` (line 206). Still valid (RV under both rules).
- `freedom_ls/educator_interface/tests/test_views.py` ~lines 760-820 (switcher class): `("OA Org A", "true"), ("OB Org B", "false")` (line 783), tile text `OA` / `["OA","OB"]` (798, 801-804), single-organisation shell `SO` for "Solo Org" (817-818), `assert not switcher.cssselect("svg")` (line 820). All still valid under `Organisation.initials` (two-word names give the same two letters in both rules).
  - **Conflict to watch:** line 820 `assert not switcher.cssselect("svg")` in the single-organisation test: still fine for "Solo Org" (has letters), but a new no-letters test must not reuse that assertion; the icon fallback adds an `<svg>`.
  - The data hooks `data-scope-initials` / `data-scope-image` are the contract the tests use. The idea needs a decision on whether the icon fallback gets a hook such as `data-scope-icon`.
- Missing coverage to add: a name like "Northside" (switcher now `NO`, was `N`), "Acme Corp Ltd" (`AC`, was `AL`), "123" / "---" (icon, no initials tile), in both switcher states (trigger, option, single-organisation). Use `OrganisationFactory(name=...)`.
- Test fixtures used: `OrganisationFactory`, `UserFactory(staff=True)`, `assign_object_role(user, organisation, "organisation_admin")`, `logged_in_client`, `_site_context`, helper `_two_organisation_educator()`, `_interface_url`, `_switcher` in test_views.py.

## 6. Docs that state or depend on the mismatch

- `claude_plugins/fls-dev/resources/mockup_shells.md:60-65` (Educator shell, sidebar item 1): says initials come from the framework's `initials` filter
  ("first letters of the name's first and last words, one letter for a one-word name, no icon fallback") and that they can differ from the mark ("Northside" is "N" here and "NO" in the mark; "draw the switcher's own"). Must be rewritten to say the switcher draws `Organisation.initials` (same as the mark) with the generic icon for a no-letter name. Sheena's rule: this file is the mismatch's statement "until this lands".
- `claude_plugins/fls-dev/skills/panel-framework/SKILL.md`: line 31 (`c-panel-icon` -> `c-icon` via `freedom_ls/base/templates/cotton/panel-icon.html`), line 78 (describes `ScopeConfig`), line 89 (no FLS switcher template), lines 214-216 (icon names rule). Check line 78 wording after the change to mention `initials_of`.
- `docs/product/educator-interface.md:215-221` (switcher section; no tile detail now; optional sentence about the monogram).
- `docs/product/learner-experience.md:23,53,278` state the mark's initials/icon rule (mark side, unchanged).
- `docs/user_manual/educator/change-your-organisations-logos-and-bio.md:66-68`: "Profile logo ... beside your organisation's name in the educator interface ... or the initials when there is none." Stays true; may need a screenshot or wording check. This page's file list at line 24 names `content_engine/templates/cotton/organisation-mark.html`.
- `docs/product/roadmap.md:24`; `spec_dd/1. next/roadmap.md:447` lists this spec as in progress.
- Prior specs for context: `spec_dd/3. done/2026-12-14_21:37_user-manual-bugs-open-a-cohort-report-2026-12-09-upstream/1. spec.md` (introduced `image_url_of`; line 47 notes the framework filter gives `RV`), `spec_dd/3. done/2026-12-08_16:13_panels-framework-add-organisation-switcher/` (introduced the markup contract; `data-scope-initials` at spec line 116), and `.../2026-12-12_17:21_organisation-configuration-through-educator-interface/todo.md:50` (the release + pin precedent).

## 7. Version pin and release path

- `pyproject.toml:8`: `django-panel-framework @ git+https://github.com/preludetech/django-panel-framework.git@v0.19.0`.
- `uv.lock:812-814` pins `rev=v0.19.0#01bd0011b59473ec5eb55595c259acf9d512f18a`; lock lines 1159 and 1277 repeat the dependency in the project's entry.
- A new hook is a new feature: expect 0.20.0 (additive, default unset, no deprecation). After release, bump both pin spots with uv.
- `.claude/xpkg/config.md`: repo `/home/sheena/workspace/software_factory/django-panel-framework.git`, main `main`, setup `uv sync && npm ci`, tests `uv run pytest`, release guide `RELEASING.md`; "Link worktree:" is empty (no paired package worktree exists yet; the xpkg skill creates one paired with this branch). Per CLAUDE.md, the change is made in the paired package worktree, never in `site-packages` or on the package's `main`; `/xpkg:sync_pin` and `/xpkg:finish_packages` release and re-pin. Package worktrees currently present beside `main`: `user-manual-bugs-render-2026-12-13`, `crm-intake-1-people-batches`, `panel-framework-dialogs-without-javascript`, `framework-components-cleanup` (none for this branch).

## 8. Things the spec must settle (surfaced by the above)

1. Hook name and shape: `initials_of: Callable[[Model], str | None] | None`; wrapper `initials_of_scope(scope)`; `None` result means icon. But when the hook is unset the framework must keep today's filter behaviour (backward compatible), so "None means icon" applies only when a hook is set. Distinguish "no hook" from "hook returned None" in the template (e.g. `ScopeOption.initials: str | None` plus a flag, or compute the fallback in `scope_switcher()`).
2. Where the fallback decision happens: in `scope_switcher()` (Python, testable) vs template. The existing partial gets `label` and `image_url` via `{% with %}`; precedence should stay image -> initials -> icon.
3. The framework's icon name for the fallback and the FLS `c-icon` mapping (section 4).
4. Whether the fallback icon / initials need new `data-` hooks; FLS tests at test_views.py:820 and test_scoping.py:206 rely on `data-scope-initials` and on there being no svg.
5. Size: framework tile is `size-6` with `text-[0.625rem]` (10px); two letters (`NO`) fit the same tile; `Organisation.initials` is at most two characters. Icon must scale in `size-6` (mark uses `size-[1.25em]` of the circle's font size; the switcher tile has no `text-*` size parallel, so use a fixed class such as `size-4`).
6. `docs/` and `mockup_shells.md` rewrite, and a Playwright/visual check of the switcher in the educator shell.

status: ok
