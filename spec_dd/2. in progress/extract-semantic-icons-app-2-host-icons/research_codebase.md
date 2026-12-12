# Research: what the existing FLS codebase touches, reuses or conflicts with

## Recommendation (first)

1. **Build one merged registry module** inside `freedom_ls/icons/` (for example `registry.py`) and make it the single source of truth for names, per-set mappings, variants, host SVGs and sets. Every place that today reads the hard-coded `SEMANTIC_ICON_NAMES` / `ICON_SETS` / `PACKAGE_MAP` must read the registry instead. There are exactly these hard-coded readers (see "Conflicts"): `checks.py`, `backend.py` `DefaultIconBackend.render`, `render.py` (`render_icon` step 2, `_render_literal`), `loader.py` (`PACKAGE_MAP`, `set_file`, `load_iconify_data`), `mappings.required_glyphs`, `scripts/generate_icon_subset.py`, and, outside the app, `freedom_ls/content_engine/icon_validation.py`. Keep `SEMANTIC_ICON_NAMES`, `ICON_SETS` and `PACKAGE_MAP` as the **built-in** tables (E007 and the data-bundle tests rely on them being exactly the 63 names / 4 sets), and have the registry layer over them.
2. **Add the three settings as `Setting(...)` entries in `IconsConfig.declared_settings`** (`config.py`), flat `SEMANTIC_ICONS_NAMES` (default `{}`), `SEMANTIC_ICONS_SVG` (default `{}`), `SEMANTIC_ICONS_SETS` (default `{}`), with matching annotations. The `AppSettings.__getattr__` deep-copies defaults, so no shared-mutable risk. No deprecation entry is needed (the `DEPRECATED_SETTINGS` map only covers the three renamed ones).
3. **Registry API goes in a new module and is called in `AppConfig.ready()`** of reusable apps. `IconsConfig.ready()` in `apps.py` only imports `checks` today; the registry must be built lazily on first read (after all `ready()` calls), not inside the icons app's own `ready()`, because app ordering in `INSTALLED_APPS` is not guaranteed. Collect app registrations in a module-level list, and build/cache the merged view on first use. Registration collisions raise at the register call (apps' `ready()`), and the same collisions are re-surfaced by a check.
4. **Staticfiles finders are usable from a check.** `django.contrib.staticfiles.finders.find()` works at check time and also with no `django.contrib.staticfiles` in `INSTALLED_APPS` (the standalone test settings have none; `FileSystemFinder` and `AppDirectoriesFinder` are the default `STATICFILES_FINDERS`). FLS test settings change `STATICFILES_DIRS` safely: Django's test `setting_changed` handler (`django/test/signals.py`, lines ~40 and ~197) clears `finders.get_finder` for `STATICFILES_FINDERS`/`STATICFILES_DIRS`. A check must catch `SuspiciousFileOperation`-free cases only: `find()` returns `None` (or `[]` with `find_all=True`) for a missing file, so "not found" is a plain `None` test. Note FLS's `configure_theme` prepends theme static dirs to `STATICFILES_DIRS` (`config/settings_base.py` lines ~295-305), so a themed host SVG would resolve through the same finder. The standalone run (`freedom_ls/icons/tests/standalone_settings.py`) has no `STATICFILES_DIRS`, so a standalone SVG test must set it via the `settings` fixture to a `tmp_path`.
5. **Own SVG as an in-memory single-variant set is the cleaner implementation**, because `build_svg(set_name, lookup_name, ...)` reads `load_iconify_data(set_name)["icons"][lookup_name]["body"]`, with `width`/`height` from the entry or file. A parsed host SVG maps naturally to `{"body": ..., "width": w, "height": h}`. Doing it as a separate path would duplicate the `role`/`aria-label`/`data-icon` building in `build_svg`. Either way, `build_svg` needs a small seam (accept an `IconEntry` directly or a registry lookup) because it hard-wires `load_iconify_data`.
6. **Do not add `setting_changed` handlers that already exist elsewhere in a different form.** The app has none. Today invalidation is test-side: `get_icon_backend.cache_clear()` (backend, `@functools.cache`) and `loader.clear_cache()` (autouse fixture `_fresh_icon_cache` in `freedom_ls/icons/tests/conftest.py`). Spec says "Tests that change icon settings invalidate it, as the backend cache is invalidated today": the minimal reuse is to extend `loader.clear_cache()` (or add a `registry.clear_cache()` called from it) so the existing autouse fixture covers the registry with no test edits. A `setting_changed` receiver for `SEMANTIC_ICONS_*` in `apps.py` would be a new pattern and also make `override_settings` work without manual clearing; it is optional but would remove the need for tests to call `get_icon_backend.cache_clear()` (today `test_semantic_names.py` does that per case).
7. **Fix the W001 semantics deliberately.** `check_variant_support` is per active set, not per name, and warns whenever `outline` or `solid` is missing from `ICON_SETS[active].variants` (so lucide warns about `solid` today; `test_checks.py::TestCheckVariantSupport::test_lucide_warns_about_solid_variant` pins this). "Skip custom SVGs" therefore only has meaning if SVG-pointed names are modelled in a way that W001 can see. If an SVG is its own single-variant set, W001 must not fire for it. A custom set (from `SEMANTIC_ICONS_SETS`) will be subject to W001 as first-class sets are.
8. **FLS settings today set only two icon values** and register nothing. Spec says "FLS's own test and demo settings exercise each path": there is no test-settings module for icons beyond `config/settings_dev.py` (pytest's `DJANGO_SETTINGS_MODULE`, `pyproject.toml` line 90) and `config/settings_base.py`. Tests should use the `settings` fixture / `override_settings` for the new settings; demo content use needs settings in `config/settings_dev.py` or `settings_base.py`, plus an SVG under `static/` (`STATICFILES_DIRS = [BASE_DIR / "static"]`) and an app registration in some app's `ready()`.
9. **The panel framework contract is 28 names in the installed package, not 21.** The idea, roadmap and the fls-dev skill say 21. Installed `panel_framework/checks.py` (`.venv/lib/python3.13/site-packages/panel_framework/checks.py`, lines 49-80) defines `REQUIRED_ICON_NAMES` with 28 names. All 28 are within the 63 built-ins. Do not state "21" in the spec without re-verifying against the pinned version.

## Details

### `freedom_ls/icons/` layout

Files: `__init__.py`, `apps.py`, `app_settings.py`, `config.py`, `checks.py`, `backend.py`, `render.py`, `loader.py`, `mappings.py`, `semantic_names.py`, `templatetags/icon_tags.py`, `templates/cotton/icon.html`, `data/` , `tests/`.

### `app_settings.py`

- `Setting(NamedTuple)`: `default`, `required`.
- `project_value(name)`: `getattr(settings, name, None)`, strips strings, `None`/`""` is "unset". Note: an empty dict `{}` is **not** `None`/`""` in the `value in (None, "")` test... `{} in (None, "")` is False, so an empty dict set by the project counts as set and is returned. Fine for the new dict settings.
- `AppSettings.__getattr__`: returns project value, else deep copy of default, raises `ImproperlyConfigured` for required-and-missing; `missing_required()`.

### `config.py`

- `DEPRECATED_SETTINGS`: `SEMANTIC_ICONS_SET`/`OVERRIDES`/`BACKEND` -> `FREEDOM_LS_ICON_*`.
- `IconsConfig(AppSettings)` annotations and `declared_settings`: `SEMANTIC_ICONS_SET="heroicons"`, `SEMANTIC_ICONS_OVERRIDES={}`, `SEMANTIC_ICONS_BACKEND=None`, `SEMANTIC_ICONS_ICONIFY_DIR=None`. Overrides `__getattr__` to fall back to the old name when the new one is unset. `config = IconsConfig()` module singleton. The new settings slot straight in here. The class name `IconsConfig` collides in name (not in module) with `apps.IconsConfig`.
- Type rule: no `Any`; annotate as `dict[str, dict[str, str]]`, `dict[str, str]`, and a typed shape for sets.

### `apps.py`

`IconsConfig(AppConfig)`, `name = "freedom_ls.icons"` (label is `icons`, which is why check IDs are `icons.*`), `ready()` only imports `checks` to register them. `freedom_ls/contrib/conformance/tests/test_app_labels.py` line 60 builds `AppConfig("freedom_ls.icons", freedom_ls)` and asserts on the label; the next spec renames to `semantic_icons`, not this one.

### `checks.py`: every existing check

All use `@register()` with no tags, run on every `manage.py check`.

| ID | Function | What it checks |
|---|---|---|
| `icons.E001` | `check_iconify_json_exists` | active `SEMANTIC_ICONS_SET` not a key of `PACKAGE_MAP` |
| `icons.E002` | `check_iconify_json_exists` | the active set's `icons.json` missing in `SEMANTIC_ICONS_ICONIFY_DIR` (when usable) or in `BUNDLED_DATA_DIR` |
| `icons.E003` | `check_mapping_values_exist` | an `ICON_SETS[active].mapping` value is not in the loaded Iconify `icons` |
| `icons.E004` | `check_mapping_values_exist` | a variant-suffixed glyph (`glyph + suffix`) is missing |
| `icons.E005` | `check_overrides_exist` | override key not in `SEMANTIC_ICON_NAMES` |
| `icons.E006` | `check_overrides_exist` | override glyph not in the Iconify `icons` (hint names `SEMANTIC_ICONS_ICONIFY_DIR`) |
| `icons.E007` | `check_mapping_keys` | for **every** set in `ICON_SETS`, mapping keys equal `SEMANTIC_ICON_NAMES` exactly |
| `icons.E008` | `check_iconify_dir` | `SEMANTIC_ICONS_ICONIFY_DIR` not an absolute path to an existing directory |
| `icons.W001` | `check_variant_support` | active set lacks `outline` or `solid` in `variants` |
| `icons.W002`-`W004` | `check_deprecated_settings` | old `FREEDOM_LS_ICON_SET/OVERRIDES/BACKEND` still set; ids come from `DEPRECATION_CHECK_IDS` |

Next free IDs: `E009` onward and `W005` onward. Behaviour notes that matter:
- The checks quietly return `[]` when the data can't load (`except (ValueError, FileNotFoundError)`), deferring to E001/E002. New checks should follow the same dependency pattern.
- E003/E004 only inspect the **active** set. Note E004 uses only the default mapping, not overrides, so an override's variant forms are never checked (E006 checks only the base glyph). The spec's "every variant-suffixed glyph exists" for merged mapping widens this.
- E004 fires on tabler with bundled-only data: the manifest `freedom_ls/icons/data/manifest.json` lists 19 tabler `missing_glyphs` (for example `arrow-left-filled`, `minus-filled`), which the data tests treat as legitimately absent upstream. Check E004 currently reports on those when tabler is active; this is existing behaviour but a custom-set check built on the same logic inherits it.
- E005's check only runs when `overrides` is non-empty, and E006 fires per override even when E005 already fired for the same key.

### `backend.py`

- `_validate_svg_body(body)`: regex `<script|<foreignObject|on\w+\s*=` (case-insensitive); raises `ValueError`. Private name but the spec reuses it for host SVGs.
- `IconBackend` base (`render(semantic_name, variant, css_class, aria_label)`).
- `build_svg(set_name, lookup_name, css_class, aria_label, data_name="")`: `load_iconify_data(set_name)["icons"]`; `KeyError` if missing; width/height from entry, else file, else `DEFAULT_ICON_SIZE` (24); `role="img" aria-label=...` or `aria-hidden="true"`; `data-icon` only when `data_name` given; class is `inline <css_class>`. This is the single drawing function every path, including a host SVG, must go through. It is where an SVG-as-entry seam goes.
- `DefaultIconBackend.render`: reads `config.SEMANTIC_ICONS_SET`, `config.SEMANTIC_ICONS_OVERRIDES`; `set_config = ICON_SETS[icon_set_name]` (a `KeyError` for a custom set); `mapping = {**set_config.mapping, **overrides}`; `mapping[semantic_name]` (an unknown name raises a bare `KeyError` with only the name, **not** a dedicated error; the spec's "unknown names raise at render, loudly" needs a named exception such as `UnknownIconError`); unsupported variant raises `ValueError`; missing glyph re-raises `KeyError` with semantic-name context.
- `get_icon_backend()` is `@functools.cache`; docstring tells tests to `cache_clear()` before/after when using `override_settings(SEMANTIC_ICONS_BACKEND=...)`. Resolves `SEMANTIC_ICONS_BACKEND` via `import_string`. No `setting_changed` handling anywhere in the app.
- Tests patch module-level names: `test_course_icon.py` patches `freedom_ls.icons.render.load_iconify_data` and `freedom_ls.icons.backend.load_iconify_data`; `test_render.py::_stub_iconify` stubs datasets. A refactor that stops calling `load_iconify_data` from those modules breaks these tests; keep those import names or update the tests.

### `render.py`

- `IconResolutionError(RuntimeError)`: raised by `_render_literal` when the unsuffixed glyph exists but the variant-suffixed one doesn't.
- `_FALLBACK_RE = ^[a-z0-9_-]+:[a-z0-9_-]+$`.
- `_active_set_name()` returns `config.SEMANTIC_ICONS_SET`.
- `_render_literal(set_name, glyph, variant, css_class, aria_label)`: returns `None` if `set_name not in ICON_SETS` (so a custom set currently silently skips the literal step), raises `ValueError` for an unsupported variant, `None` if glyph absent, `IconResolutionError` if suffixed form absent, else `SafeString(build_svg(...))` (no `data_name`, so literal renders carry no `data-icon`).
- `render_icon(icon, icon_fallback="", *, default_semantic, variant, css_class, aria_label)`: five steps: empty -> default semantic; `icon in SEMANTIC_ICON_NAMES` -> `backend.render`; literal glyph in active set; `<iconset>:<glyph>` fallback if `set_name in ICON_SETS`; graceful default semantic. **Steps 2 and 4 are hard-wired to the built-in tables**: a host-added name is not in `SEMANTIC_ICON_NAMES`, so `render_icon("my_name", ...)` would fall through to literal then default. This must change to use the registry (and the `<iconset>:<glyph>` fallback regex check `set_name in ICON_SETS` must include custom sets if the spec wants that). Note step 5 swallows unknown icons by design (Course.icon authoring data); this is distinct from the backend's loud unknown-name error and the spec's "unknown names raise" applies to the semantic-name path, so state which one is meant for `render_icon` step 5.

### `loader.py`

- `IconEntry`/`IconifyData` TypedDicts; `DEFAULT_ICON_SIZE = 24`.
- `_cache: dict[tuple[str, Path | None], IconifyData]` keyed by `(set_name, usable dir)`; `_dir_cache` memoises `usable_iconify_dir()` per raw setting value.
- `BUNDLED_DATA_DIR = Path(__file__).resolve().parent / "data"`.
- `PACKAGE_MAP = {"heroicons": "heroicons", "lucide": "lucide", "tabler": "tabler", "phosphor": "ph"}`; `set_file(root, set_name) = root / PACKAGE_MAP[set_name] / "icons.json"`.
- `usable_iconify_dir()`: configured directory if absolute and `is_dir()`, else `None`.
- `load_iconify_data(set_name)`: `ValueError` for names not in `PACKAGE_MAP`; reads bundled JSON then overlays the `SEMANTIC_ICONS_ICONIFY_DIR` file glyph by glyph via `_overlay` (merged root size is the bundled file's; entries with a different effective size carry explicit width/height). A **custom set must bypass this**: it has no `PACKAGE_MAP` entry (so `load_iconify_data` raises `ValueError`), and `ICONIFY_DIR` overlay does not apply to host JSON. Decide whether a custom set is loaded from a path with no overlay.
- `clear_cache()` empties both caches.
- `SEMANTIC_ICONS_ICONIFY_DIR` is read in `loader.py` via `config`; spec 1 settled it.

### `mappings.py`

- `IconSetConfig` frozen dataclass: `mapping: dict[str, str]`, `variants: dict[str, str | None]`. This is also the natural shape for a custom set.
- Four mapping dicts `HEROICONS_MAPPING`, `LUCIDE_MAPPING`, `TABLER_MAPPING`, `PHOSPHOR_MAPPING` (63 keys each; semantic -> glyph), lines 10, 84, 158, 232.
- **Variants** are defined here: `HEROICONS_VARIANTS` (`outline: None`, `solid: "-solid"`, `mini: "-20-solid"`, `micro: "-16-solid"`), `LUCIDE_VARIANTS` (`outline` only), `TABLER_VARIANTS` (`outline`, `solid: "-filled"`), `PHOSPHOR_VARIANTS` (`outline`, `solid: "-fill"`, `bold`, `light`, `thin`). `ICON_SETS` (line 330) ties each set's mapping and variants.
- `required_glyphs(set_name)`: mapping values plus every glyph with every non-None suffix. Used by `scripts/generate_icon_subset.py` and `tests/invariants/test_bundled_data.py` (these must stay scoped to built-ins).
- `# pragma: allowlist secret` comments sit on `show_password`/`hide_password` lines; keep.

### `semantic_names.py`

`SEMANTIC_ICON_NAMES: set[str]` of 63 names, grouped by comments (Navigation, Status, Actions, Content types, User/system, Data display, Trends, Deadlines, Commerce, Misc, Audio). Consumers: `checks.py`, `render.py`, `content_engine/icon_validation.py` (lines 20, 125, 156), `content_engine/schema.py` (line 462 help text), `tests/test_semantic_names.py`, `templates/cotton/icon.html` comment, fls-dev skill.

### Templatetags and template

- `templatetags/icon_tags.py`: `@register.simple_tag icon(name, variant="outline", css_class="size-5", aria_label="")` -> `get_icon_backend().render(...)` wrapped in `SafeString`. Passes the name straight to the backend, so loud unknown-name behaviour lives in the backend, not the tag.
- `templates/cotton/icon.html`: `<c-vars name="" variant="outline" class="size-5" aria_label="" />` then `{% icon ... %}`; a comment says `name` must be in `SEMANTIC_ICON_NAMES`. That comment becomes wrong once host names exist; update it. No argument change.

### Data storage (`freedom_ls/icons/data/`)

`data/<package>/icons.json` + `LICENSE` for `heroicons`, `lucide`, `ph`, `tabler` (the `ph` dir is Phosphor's package name); `data/manifest.json` records per set `package`, `version`, `license`, `license_url`, sorted `glyphs`, and `missing_glyphs`. Format is the Iconify JSON (`prefix`, `icons: {name: {body, width?, height?}}`, `width`, `height`). Each file is a generated subset holding only the glyphs `required_glyphs()` needs. `tests/invariants/test_bundled_data.py` asserts `set(icons) | set(missing) == required_glyphs(set)` and size limits (<1 MB), keyed off `ICON_SETS`, so a registry-merged table must **not** leak into these invariants. A custom set's JSON need not live under `data/`.

### Settings: where `SEMANTIC_ICONS_*` appears

- `config/settings_base.py` line 66-73: `SEMANTIC_ICONS_SET = "heroicons"`; `SEMANTIC_ICONS_ICONIFY_DIR = BASE_DIR / "node_modules" / "@iconify-json"`. Comment at lines ~683-688 mentions `SEMANTIC_ICONS_BACKEND` as an idiom reference.
- `config/settings_dev.py` and `config/settings_prod.py`: no icon values. (`settings_dev` is the pytest settings, `pyproject.toml` `DJANGO_SETTINGS_MODULE = "config.settings_dev"`.) No separate "test settings" or "demo settings" module exists; demo content lives in `demo_content/`.
- `freedom_ls/icons/tests/standalone_settings.py`: minimal settings; `INSTALLED_APPS = ["django_cotton.apps.SimpleAppConfig", "freedom_ls.icons"]`, no icon values, no staticfiles app. Run with `standalone_pytest.ini` (tested by `invariants/test_standalone_run.py`, which asserts no other `freedom_ls.*` module is loaded).
- `freedom_ls/contrib/conformance/test_theme.py` lines 22-29: reads `icons_config.SEMANTIC_ICONS_SET`, asserts it is in `ICON_SETS` (**would reject a registered custom set** if one is made the FLS active set) and renders `render_icon("", default_semantic="home")`.
- `docs/product/configuration-and-extension.md` lines 9, 144-145 documents `SEMANTIC_ICONS_SET` and `SEMANTIC_ICONS_ICONIFY_DIR` in a settings table; add the new three there too (not named in the idea's scope, but it is the product config doc).
- `claude_plugins/fls-dev/resources/testing.md` lines 64-65: test rules about pinning `SEMANTIC_ICONS_SET`.

### Test conftest fixtures and helpers

- `freedom_ls/icons/tests/conftest.py`: autouse `_fresh_icon_cache` (calls `loader.clear_cache()` before and after each test); `bundled_data_only` (sets `SEMANTIC_ICONS_ICONIFY_DIR = None`); `iconify_dir` (sets it to `tmp_path`). Uses `pytest_django.fixtures.SettingsWrapper`.
- `tests/helpers.py`: `write_icon_set(root, set_name, data)` writes `root/<PACKAGE_MAP[set]>/icons.json`; it relies on `PACKAGE_MAP`, so a custom-set helper is needed.
- Existing tests: `test_checks.py` (classes per check; `test_default_settings_produce_no_icons_check_output` asserts no output at defaults, must stay true), `test_backend.py`, `test_render.py`, `test_loader.py`, `test_mappings.py`, `test_semantic_names.py` (parametrised per set x name; calls `get_icon_backend.cache_clear()` itself), `test_config.py`, `test_app_settings.py`, `components/test_icon.py`, `invariants/test_import_guard.py`, `invariants/test_bundled_data.py`, `invariants/test_standalone_run.py`.
- `invariants/test_import_guard.py`: every `.py` under `freedom_ls/icons/` (tests included) must import no other `freedom_ls.*` module and never read `BASE_DIR`. So the registry, new tests and any FLS-demo test **cannot live in `freedom_ls/icons/`** if they import another FLS app, and the registry cannot use `BASE_DIR`. An FLS app registration test (demonstrating `AppConfig.ready()` registration) must live in an FLS app outside `icons/`. Because the standalone run loads only `freedom_ls.icons`, new tests inside `icons/` must also work with no staticfiles app and no DB (`DATABASES = {}`).
- Other FLS tests that touch icon internals: `content_engine/tests/test_course_icon.py` (clears `get_icon_backend`, patches `load_iconify_data`), `content_engine/tests/test_icon_validation.py`, `accounts/tests/test_legal_doc_view.py` (imports `clear_cache`), `base/tests/components/test_panel_form_golden_markup.py` and `educator_interface/tests/panels/common/test_table_toolbar_markup.py` (reference `SEMANTIC_ICONS_*`), `base/tests/invariants/test_no_font_awesome.py` (`importlib.util.find_spec("freedom_ls.icons")`), `educator_interface/tests/invariants/test_framework_copies_match_base.py`.

### Panel framework icon host contract

- Defined by the installed package, not FLS: `panel_framework/checks.py`: `REQUIRED_ICON_NAMES` (28 names: add, boolean_false, boolean_true, check, close, download, dropdown, error, filter, info, loading, menu, more_options, next, open_page, previous, quick_view, retry, search, settings, sort_asc, sort_desc, sort_neutral, success, trend_down, trend_up, user, warning). `check_icon_names` renders `<c-panel-icon name="X" />` for each, reporting `panel_framework.E010` (cannot render) and `W003` (renders empty).
- FLS meets it with `freedom_ls/base/templates/cotton/panel-icon.html`: `<c-vars name="" class="size-5" aria_label="" />` then `<c-icon :name="name" :class="class" :aria_label="aria_label" />`. All 28 names are among the 63 built-ins, so the package shipping all 63 keeps the contract met with no host registration. `panel_framework` does not depend on the icons app. A host that overrides `c-panel-icon` to a name from `SEMANTIC_ICONS_NAMES` is the use case the idea describes; the panel framework's check will only pass if the registry resolves that name through `<c-icon>`, and an unknown name now raising at render shows up as `panel_framework.E010` only if the exception type is among `TemplateDoesNotExist, TemplateSyntaxError, LookupError, ValueError, OSError` (checks.py lines 147-153). **`KeyError` is a `LookupError`, but a new `UnknownIconError` that subclasses `RuntimeError` (like `IconResolutionError`) would escape that check as a crash.** Make the new error subclass `LookupError` (or `KeyError`) so the framework check reports it as E010.
- Roadmap/idea say 21 names; the installed package has 28 (see recommendation 9).

### `fls-dev:icon-usage` skill

- `claude_plugins/fls-dev/skills/icon-usage/SKILL.md`: states the 63-name set lives in `SEMANTIC_ICON_NAMES`, "If nothing fits, add a semantic name" linking to configuring-icons, describes `REQUIRED_ICON_NAMES`/`panel-icon.html` and `data-icon`. Needs a note that names come from the merged registry, not only `SEMANTIC_ICON_NAMES`. (Line 15 also describes the check IDs E010/W003.)
- `resources/configuring-icons.md`: sections "Switching the icon set", "Supported variants per icon set", "Overriding individual icons" (states overrides names must be valid glyph names in the active set; key must be built-in), "Where the icon data comes from" (`SEMANTIC_ICONS_ICONIFY_DIR`), "Adding a new semantic name" (a 3-step **edit-the-app** recipe: edit `semantic_names.py`, all four mapping dicts, regenerate bundled data), "Architecture reference" (five-layer list). This spec must add sections for `SEMANTIC_ICONS_NAMES`, `SEMANTIC_ICONS_SVG`, `SEMANTIC_ICONS_SETS`, the registry call, precedence and the new check IDs, and rewrite "Adding a new semantic name" so the host-settings route is primary and the in-app recipe is for built-ins only. Also `resources/custom-icon-backend.md` (mentions `SEMANTIC_ICONS_*` 3 times) should be re-read for backends that call `ICON_SETS` directly.

### Conflicts and risks with adding the new settings and the registry

1. **Hard-coded name checks** in `render.py` step 2 and `content_engine/icon_validation.py` (`validate_course_icon_fields`: `icon in SEMANTIC_ICON_NAMES`, and the error text listing `sorted(SEMANTIC_ICON_NAMES)`) will treat a host-added name as an unknown literal glyph. `icon_validation.py` is a foreign app importing icons internals (`ICON_SETS`, `SEMANTIC_ICON_NAMES`, `load_iconify_data`), and it validates `Course.icon` at content-load; it should read the registry's name set. This touches FLS outside `freedom_ls/icons/` and is a real scope item. Its `ICON_SETS`-loops (lines 43, 135) also decide whether a custom set's glyphs count for `Course.icon` and `icon_fallback`.
2. **`ICON_SETS` and `PACKAGE_MAP` as closed built-in tables** are read by checks E001 (`PACKAGE_MAP`), E003/E004/W001 (`ICON_SETS`), loader `load_iconify_data` (raises `ValueError` for unknown), `render._render_literal`, `DefaultIconBackend.render`, `contrib/conformance/test_theme.py`. All need a registry accessor that includes custom sets.
3. **E007** compares each `ICON_SETS` mapping with `SEMANTIC_ICON_NAMES`; it should stay scoped to built-in sets with built-in names. A custom set must instead be checked against the merged registry (coverage requirement), under a new ID.
4. **Check ID allocation.** Free IDs: `E009+`, `W005+`. The idea leaves IDs open. The mapping from old checks to the merged registry: E003/E004/E006 apply to the merged mapping; E005 key against registry; new errors for host-added name with unknown set, name with neither glyph nor SVG, SVG not found/unparsable/unsafe, custom set JSON invalid or incomplete, registration collision (shadow built-in or another app), `SEMANTIC_ICONS_SETS` shape errors. Check IDs go in the module docstring of `checks.py` (the list at the top) and in the skill.
5. **Existing check tests** assume active-set lookups from `ICON_SETS` and `bundled_data_only`; `test_default_settings_produce_no_icons_check_output` demands zero messages at defaults, so the new checks must be silent when none of the three new settings is used and no app registered.
6. **Silent-failure rule vs `render_icon` step 5**: see `render.py` note above.
7. **Naming collision**: both `config.IconsConfig` and `apps.IconsConfig` exist; keep distinct when adding code.
8. **Standalone constraint**: no foreign `freedom_ls` imports, no `BASE_DIR`, no DB, no staticfiles app in `standalone_settings.py`. Staticfiles finders work there (defaults), but test settings must supply `STATICFILES_DIRS`. Alternatively resolve a host SVG against a settable directory (the open question): a directory setting would need `SEMANTIC_ICONS_*` naming and an E008-like check, and finders avoid that; the finder-based approach reuses `STATICFILES_DIRS` that FLS already sets.
9. **`_validate_svg_body` is regex-only** (no XML parsing). A host SVG is a whole `<svg>` document: the spec needs a parse step to extract inner body, viewBox/width/height and strip `width`, `height`, `class`, `id`, metadata, `<?xml`, `<!DOCTYPE>` (an XML entity or DOCTYPE is a hazard if parsed with the stdlib; prefer `defusedxml` if available in the dependency set, or a stricter regex route; check `pyproject.toml` before choosing). The existing regex also does not block `javascript:` hrefs, `<style>`, `<use>` with external refs, or `xlink:href`; consider tightening for host files, but `_validate_svg_body` is shared with built-ins and its tests.
10. **Caching**: loader `_cache` is keyed by `(set_name, Path | None)`. Custom-set data and parsed SVGs need cache keys that include file path (and ideally mtime in dev, or accept process lifetime); `clear_cache()` must clear them.
11. **Generated data tooling** `scripts/generate_icon_subset.py` and `tests/test_generate_icon_subset.py` import `ICON_SETS`/`required_glyphs` from the built-ins; must not see host sets.

## Reference locations

- `freedom_ls/icons/{config,app_settings,apps,checks,backend,render,loader,mappings,semantic_names}.py`
- `freedom_ls/icons/tests/` (conftest, helpers, standalone_settings, invariants)
- `freedom_ls/content_engine/icon_validation.py`, `course_icon.py`, `templatetags/content_tags.py`
- `freedom_ls/base/templates/cotton/panel-icon.html`
- `.venv/lib/python3.13/site-packages/panel_framework/checks.py`
- `claude_plugins/fls-dev/skills/icon-usage/SKILL.md`, `resources/configuring-icons.md`, `resources/custom-icon-backend.md`
- `config/settings_base.py` lines 66-73, 294-305; `docs/product/configuration-and-extension.md` lines 9, 144-145
- Django `django/test/signals.py` (static finders cache clearing on `setting_changed`)

status: ok
