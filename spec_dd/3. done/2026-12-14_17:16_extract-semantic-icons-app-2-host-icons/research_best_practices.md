# Research: best practices for host extension of a reusable icon app

Scope: Django registry patterns, system checks, file lookup, safe SVG inlining, Iconify JSON, caching. The package survey is in `research_comparable_icon_packages.md` and is not repeated.

## Recommendation (first)

Answers to the idea's "Open until the spec" list, in order.

1. **`SEMANTIC_ICONS_SETS` shape.** A dict `{set_name: definition}`. A definition is either an inline dict or a dotted path to one (loaded with `import_string`, lazily). The dict has three keys.
   - `"data"`: the Iconify JSON file. An absolute `Path` or `str` is used as-is. Any other string goes through the same finder lookup as `SEMANTIC_ICONS_SVG`, so one resolver serves both.
   - `"mapping"`: `{semantic_name: glyph}`.
   - `"variants"`: `{variant: suffix | None}`, the shape the shipped sets already use.
   - `set_name` must match `[a-z0-9_-]+`, because the `<iconset>:<glyph>` fallback regex already requires it. It must not equal a shipped set name. A set `data` file is data, not a static asset, so an absolute path is the normal form (`BASE_DIR / "icons" / "acme.json"`).
   - Offer the dotted-path form because a mapping of 60+ names is unwieldy inline. It is the Django idiom for large config (`import_string`, as `SEMANTIC_ICONS_BACKEND` already does). It needs no new mechanism.
2. **`SEMANTIC_ICONS_SVG` lookup.** Use `django.contrib.staticfiles.finders.find()` for a relative string. Also accept an absolute `pathlib.Path` verbatim as an escape hatch. Do not use template loaders or a new settable directory. Parse and sanitise once and cache per resolved path in-process. Key the cache on `(path, mtime_ns)` only when `DEBUG` is true, so dev edits show without a restart. Clear the cache on `setting_changed`.
3. **Own SVG: separate entry point or in-memory set?** Neither as a pseudo-set. Have the SVG loader produce an `IconEntry`-shaped value (`body`, `width`, `height`, plus `viewBox` if needed). Split `build_svg` into "look up an entry" and "build markup from an entry". Then the one render path is `resolve(name, variant) -> entry -> markup_from_entry`. Shipped sets, custom sets and own SVGs all feed it. A pseudo-set would need `PACKAGE_MAP`, variants and `<iconset>:<glyph>` semantics that make no sense for one fixed drawing, and it would leak into the literal-glyph step.
4. **Literal-glyph step and custom sets.** Treat a custom set exactly like a shipped one. It is a member of the merged `ICON_SETS`, so step 3 and the `<iconset>:<glyph>` fallback work with no special case. Step 2 (`icon in SEMANTIC_ICON_NAMES`) must test the merged registry, not the constant. A registered name still beats a literal glyph of the same spelling, as today. A custom set's glyphs are reachable through the fallback. Cost: none beyond `load_iconify_data` and `PACKAGE_MAP` keying on the merged set table.
5. **Registry API.**
   - Module: `<package>/registry.py`.
   - Call: `register(app_label: str, names: Mapping[str, Mapping[str, str]]) -> None`, for example `register("panels", {"panels_pin": {"heroicons": "map-pin"}})`.
   - Take `app_label` as an explicit argument rather than inferring it from the call stack.
   - Raise `ImproperlyConfigured` immediately on a collision (a built-in name, or another app's name). The same-app, same-name case is a harmless re-register only if the glyphs are identical, otherwise an error.
   - Do not add a declarative module form. A module-level dict passed to `register()` already is one. Django's `autodiscover_modules("icons")` (the admin pattern) is the idiomatic upgrade path if it is ever wanted, but the idea says explicit call only.
6. **Check IDs.** See the table below. Keep all existing IDs unchanged and number new ones from E009 (E008 is taken by `SEMANTIC_ICONS_ICONIFY_DIR`). Do not ship the info-level "covers the active set but not other sets" message: the idea says to report nothing there, and it is un-requested functionality.
7. **Sanitising an own SVG.** Parse, allowlist, re-serialise. Do not extend the regex. Details in the SVG section. The existing `_validate_svg_body` regex stays as a last-line guard on every body, but it is not a sanitiser.

## 1. Django registry patterns: timing and collisions

- **Admin site.** `admin.site.register()` raises `AlreadyRegistered` immediately on a duplicate model, and `NotRegistered` on unregister. Registration happens in module import: `AdminConfig.ready()` calls `autodiscover()`, which imports each installed app's `admin` module. Lesson: collisions fail at registration time with the colliding name in the message, not later at use. Our `register()` should do the same and name both parties (app label of each).
- **Checks framework.** `register()` of a check is a side effect of importing a module the app already loads (`checks.py` imported from `ready()` or at app import). Checks are not collision-checked: the same function registered twice runs twice. The model is "registry is a plain collection; the checks do the validation". Matches our "register fails fast on collisions, checks validate the merged result" split.
- **Signals.** `Signal.connect` with the same `dispatch_uid` is idempotent, and receivers are silently ordered by connection time. No collision concept. A useful rule from signals: use a stable key (`app_label + name`) so a module imported twice (autoreload, test reimport) does not double-register. Make our `register()` idempotent for an identical `(app_label, names)` call.
- **Timing.** Django runs `ready()` in `INSTALLED_APPS` order, so the icons app's `ready()` can run before or after another app's. Therefore:
  - `register()` must work any time before the first lookup, not only after the icons app is ready.
  - Build the merged registry lazily on first use (or first check), then cache it. Do not build it in the icons app's own `ready()`: that would miss later apps.
  - Once built, a late `register()` raises, because silently ignoring it is the worst outcome. Give tests a context manager or reset helper.
  - Never call a lookup inside any `ready()`.
  - `manage.py check` runs after every `ready()` has finished, so a check is the right place to force the merge and surface host-versus-app problems before any page renders. A process that skips checks (for example gunicorn) still fails loudly, on the first render.
- **Precedence with the host.** Host settings are read at lookup time through the settings object (`config`), so they are never "registered late". Layer them at merge time, host last.

## 2. System checks best practice

Source: https://docs.djangoproject.com/en/5.2/topics/checks/ (fetched this session).

- **IDs.** Format `<app_label>.<E|W|I|D|C><nnn>`: the letter mirrors severity, the number is unique and stable. IDs are what `SILENCED_SYSTEM_CHECKS` matches, so never renumber or reuse one. This repo already follows it (`icons.E001`..`E008`, `W001`..`W004`).
- **Severity.**
  - Error and Critical fail `runserver`, `migrate`, `test` (the check run) and `manage.py check`.
  - Warning (the default `--fail-level` is `ERROR`) is reported but does not stop a command.
  - Info and Debug are shown as lower-level messages and do not fail.
  - Use Error for anything that would make a render raise (unregistered override key, missing glyph, unreadable SVG). Use Warning only for "works but probably unintended". Silence-ability matters: a deprecation or a missing optional variant is a Warning with a hint naming the ID to silence, as the existing W002-W004 do.
- **Signature and kwargs.** Every check takes `app_configs` and `databases` (or `**kwargs`). Our checks are global to the project, so ignore `app_configs`. They must not use a DB connection (`databases` is irrelevant; do not touch it).
- **Tags.** `@register("icons")` gives a custom tag so `manage.py check -t icons` runs only these. Cheap to add and helps host debugging. Do not put the new checks behind `deploy=True`: a bad icon config is a startup failure, not a production-hardening nicety. `deploy=True` is for settings that are legitimate in development (DEBUG, secret key).
- **Reading files in checks.** Django has no rule against it, but checks run on `runserver` (twice, with the autoreloader), `test` and `migrate`. Keep it cheap: reuse the per-path caches the render path uses, so the file is read once. The existing E003 and E006 already call `load_iconify_data` for the same reason. Wrap the load in `except (ValueError, FileNotFoundError, json.JSONDecodeError)` and report one error, not a traceback. Existing checks already return `[]` when an earlier ID (E001, E002, E008) already explained the cause. Keep that cascade rule (one cause, one message), or a bad path produces ten errors.
- **Testing checks.** Messages compare by value, so assert on `Error(..., id="icons.E010")` lists directly, or use `call_command("check")` with `SystemCheckError` for integration (the docs' own advice). One test per new ID.
- **Granularity.** Existing practice splits checks by concern, not one giant function. Keep one registered function per concern, each returning its IDs, as `checks.py` does.

### Proposed IDs

| ID | Severity | Condition |
|---|---|---|
| E001, E002, E003, E004, E006, E008, W001-W004 | unchanged | E003/E004/E006 now run over the merged mapping of the active set (including a custom set) |
| E005 | Error | Override key is not a registered name (key source changes to the registry) |
| E007 | Error | A shipped set's mapping keys differ from the built-in names. Scope stays the built-ins (package invariant) |
| E009 | Error | Host `SEMANTIC_ICONS_NAMES` or an app registration names a set that is not a known set (shipped or custom) |
| E010 | Error | A registered name has neither a glyph for the active set nor an SVG |
| E011 | Error | `SEMANTIC_ICONS_SVG` file cannot be found (finders/absolute path) |
| E012 | Error | SVG file cannot be parsed or fails sanitising |
| E013 | Error | Registration collision (host name vs built-in, app vs built-in, app vs app). Raised at `register()`, also re-reported by the check from the registration log so `manage.py check` shows it for host-versus-built-in collisions found at merge |
| E014 | Error | Custom set definition invalid: name collides with a shipped set or is malformed, `data` missing or unparsable, no `prefix` or `icons`, an alias with a missing parent |
| E015 | Error | Custom set mapping does not cover every registered name (those with an SVG are exempt), and it is the active set. If the spec wants it checked even when inactive (the idea says it "can be chosen", so it must cover everything), make it unconditional |
| E016 | Error | `SEMANTIC_ICONS_SVG` key is not a registered name |

W001 is unchanged and already about set variants, so it skips SVG names by construction. Host `NAMES` entry colliding with an existing registered name is E013, and the hint tells the host to use `SEMANTIC_ICONS_OVERRIDES` to remap. Host-added names missing from a non-active known set report nothing (settled). Skip the info message.

## 3. Reading files: finders versus template loaders versus a directory

Sources: https://docs.djangoproject.com/en/5.2/ref/contrib/staticfiles/ (fetched this session) and Django's `STATICFILES_FINDERS` documentation.

- **Staticfiles finders (recommend).** `finders.find("icons/logo.svg")` searches `STATICFILES_DIRS` and each installed app's `static/` directory (the default finders). That is how a host file in its project and a file shipped inside a reusable app are both found, with the same precedence rules the rest of the project already uses. It works without `collectstatic` in development and in tests, since it reads source dirs, not `STATIC_ROOT`. django-includecontents resolves local icons this way.
  - Risk: a production image that carries only the collected `STATIC_ROOT` and not the source `static/` dirs will not find the file. The deploy then fails at `manage.py check`, which is the right place for it, and the hint should say to use an absolute `Path` or ship the source dirs. A hashed manifest name (`ManifestStaticFilesStorage`) is irrelevant because finders see unhashed source names.
  - `find(path, all=False)` returns an absolute path string, or `None` or `[]` when not found. Treat falsy as E011.
- **Template loaders.** These return `Template` objects through the engine and are wrong for raw files: no raw-file API, the cached loader wraps results, and `get_template` would try to parse `{{`/`{%` in the SVG. django-includecontents uses finders for SVG for this reason. Do not use them.
- **Configured directory.** The simplest to explain, but it adds a setting nobody asked for and it cannot see files an app ships. The app already has `SEMANTIC_ICONS_ICONIFY_DIR` for set data, so a second directory setting would overlap. Cover the "I just have a file" case with the `Path` escape hatch instead.
- **Safety.** The path is host-supplied in settings, so it is trusted. Still reject `..` segments in the relative form before calling `find()`, because `safe_join` already prevents escape from a static directory. Do not follow a relative path out of `STATICFILES_DIRS`. Finder results are real files in a static dir, so symlink handling is the host's responsibility.

## 4. Safely inlining a host-supplied SVG

Context: `render_icon` wraps results in `SafeString`, so whatever markup the sanitiser lets through reaches the page as trusted HTML. The SVG is host-trusted (settings, committed file), but SVGs are often copied from the web, so this is defence against supply-chain and copy-paste hazards, not a user-upload model. The existing `_DANGEROUS_SVG_PATTERN` (`<script`, `<foreignObject`, `on\w+\s*=`) is a regex blocklist. It is not enough on its own.

**What the current guard misses** (all are well-known SVG XSS or leak vectors; nothing here was web-sourced this session, treat as general knowledge to verify in the spec):
- `javascript:` or `data:` in `href`/`xlink:href` on `<a>`, `<use>`, `<image>`.
- `<animate>`/`<set>` targeting `href` to set a script URL at runtime.
- `<style>` blocks (CSS `url()` fetches, and rules that leak out to the host page since inline SVG shares the document stylesheet).
- `<iframe>`, `<embed>`, `<object>`, `<image>` with external URLs (tracking, SSRF-style fetch from the browser).
- External `<use href="https://...#x">`.
- `<!DOCTYPE>` with `<!ENTITY>` (entity expansion, XXE) and CDATA tricks.
- Mismatched markup such as `</svg><script>` (the body is concatenated inside the wrapper `<svg>`; only a real parse and re-serialise prevents closing tags from the file escaping into HTML).
- The regex has no word boundary on `on\w+\s*=`, so it can also false-positive on harmless attributes. Do not rely on it for correctness.

**Recommended pipeline** (parse once at load, cache the result):
1. Reject files containing `<!DOCTYPE` or `<!ENTITY` outright, then parse with `xml.etree.ElementTree` (or `defusedxml` if the package may add a dependency). A parse error becomes E012.
2. Require the root element to be `svg` in the SVG namespace.
3. **Allowlist elements** (drop or reject everything else): `svg`, `g`, `path`, `circle`, `ellipse`, `line`, `polyline`, `polygon`, `rect`, `defs`, `linearGradient`, `radialGradient`, `stop`, `clipPath`, `mask`, and `use` only with a local `#fragment` reference. Drop `title` and `desc` (the wrapper owns the accessible name through `aria-label`). Reject `script`, `style`, `foreignObject`, `image`, `a`, `animate*`, `set`, `iframe`, `embed`, `object`.
4. **Allowlist attributes** per element (geometry, `d`, `points`, `transform`, the presentation attributes). Drop any `on*`, `style`, `class`, `id` (see below) and any `href`/`xlink:href` that does not begin with `#`. Reject any value containing `javascript:`/`data:`, and any `url(...)` whose target is not `#fragment`.
5. **Strip from the root:** `width`, `height`, `class`, `id`, `style`, `xmlns` and `xmlns:*`, `role`, `aria-*`, `version`, `x`, `y`, and metadata or editor namespaces (`sodipodi`, `inkscape`, comments, processing instructions). This matches django-includecontents and is needed anyway: `build_svg` owns size, class, role and aria, and two roots would conflict.
6. **Keep the root's presentation attributes, don't drop them.** Many outline icons (Lucide and others) put `fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"` on the root `<svg>`, not on the children. Our wrapper has none, so wrap the sanitised children in `<g>` carrying those attributes (a short allowlist: `fill`, `stroke`, `stroke-*`, `fill-rule`, `clip-rule`, `opacity`). Without this, a pasted icon renders solid black or invisible.
7. **Size.** Derive `width` and `height` from `viewBox` (`0 0 w h`). `build_svg` writes `viewBox="0 0 {w} {h}"` and a non-zero min-x/min-y would be lost, so either carry the viewBox through to the wrapper or reject non-zero origins with a clear E012 message. A missing viewBox with `width`/`height` attributes is acceptable (use them), neither is E012.
8. Serialise children with a registered default namespace (`ET.register_namespace("", "http://www.w3.org/2000/svg")`) or the output gets `ns0:` prefixes. Strip the `xmlns` from the output children so they inherit the wrapper's.
9. Keep `_validate_svg_body` as a final pass on the serialised body, so the shipped-set and custom-SVG paths share one last guard.

**Id collisions when the same icon is inlined many times.** `<linearGradient id="a">` and `clip-path="url(#a)"` inside two icons, or the same icon twice on a page, give duplicate ids in one document. Browsers resolve `url(#a)` to the first element with that id, so a different icon's gradient can win, or a hidden first copy can break the second. Recommended policy, cheapest first:
- Most icons have no ids. Strip `id` where nothing references it (the common case).
- If an id is referenced (by `url(#…)`, `href="#…"`), rewrite it to `i-<hash8>-<id>`, where `hash8` is a hash of the sanitised file content, and rewrite every reference. Identical drawings then produce identical ids and identical definitions, so a duplicate is harmless. Different icons never collide.
- Alternative: reject referenced ids and let the host flatten the SVG. Simpler to implement, harsher on hosts. Pick the rewrite if gradients matter; otherwise reject with E012 and a hint. Either is better than leaving ids as they are.
- One caveat to document: if the first copy is inside a `display:none` ancestor, some browsers fail to resolve gradients and masks defined there. Do not hide icon wrappers with `display:none`.

## 5. Iconify JSON essentials and validation

Source: https://iconify.design/docs/types/iconify-json.html (fetched this session).

- **Required.** `prefix` (string, one per file, all icons in the file share it) and `icons` (object: name to icon). Each icon requires `body` (an SVG fragment, the children only). Nothing else is required.
- **Optional on the icon.** `left`, `top` (default 0), `width`, `height` (default 16), `rotate` (number of 90-degree turns), `hFlip`, `vFlip`. Root-level `width` and `height` are defaults for icons without their own; an icon's value wins. Note the default is 16 in the spec, while `loader.DEFAULT_ICON_SIZE` is 24. That is fine for the shipped sets (their JSON sets sizes explicitly), but a custom set that omits sizes will be drawn at 24 by this app, not the 16 of the Iconify spec. Decide and document one (recommend: custom set JSON must give a root `width`/`height`, or E014 says so, to avoid ambiguity).
- **`aliases`.** An object of alias name to `{parent, ...overrides}`. The alias has the icon properties except `body`, takes its body from the parent, a size on the alias overrides the parent's, and transforms (`rotate`, `hFlip`, `vFlip`) combine with the parent's (two hFlips cancel, rotations add mod 4). Whether an alias may point at another alias is not stated on the docs page, so require the parent to be a direct entry in `icons`.
- **What this app does today.** `load_iconify_data` and `build_svg` read `icons[name]` only. They never resolve `aliases`, `left`/`top`, `rotate`, `hFlip` or `vFlip`. Shipped sets are fine because the data is pre-resolved at bundling. For a custom set the spec must choose: (a) require the JSON to be flat (no aliases, no `left`/`top`/transform), which is the cheapest and checked by E014, or (b) resolve aliases at load. Recommend (a) for now. A host with an alias-heavy set can run a flattening tool such as `@iconify/tools` once. Whichever is chosen, mapping a name to an alias glyph must fail in a check, not render blank (an alias is not in `icons`, so E003 already catches it, and the hint should say so).
- **Validation (our own, simple).** `prefix` is a non-empty string; `icons` is a non-empty object; every icon is an object with a non-empty string `body`; `width`/`height`, where present, are positive integers (`build_svg` calls `int()`); reject `rotate`, `hFlip`, `vFlip`, `left`, `top` non-default values under option (a); every `body` passes `_validate_svg_body`. A shipped set check sample is already in `checks.py` for mapping and variants. Do not add a JSON-schema dependency. Iconify Utils has `validateIconSet()` (named on the docs sidebar) but it is a JS tool and not needed at runtime.
- **Variants.** A variant is a name suffix inside the same file (`-solid`), already modelled by `variants`. A custom set declares `variants` and the check enforces every variant-suffixed glyph (E004) exactly as for shipped sets. A custom set with only `{"outline": None}` is legal and W001 warns about `solid`, as today.

## 6. Caching and test invalidation

- **What is cached and keyed on what.**
  - Iconify data: the existing `_cache` (`(set_name, directory)`), extended so a custom set's key includes its resolved path.
  - Own SVGs: a dict keyed by resolved path, value the sanitised entry (see the DEBUG mtime note above).
  - Merged registry: one object, built lazily on first use, holding the merged name table per set, the active-set lookup and the SVG-name table.
  - Backend: `get_icon_backend` (`functools.cache`, already there).
- **Invalidation.** Django's `setting_changed` signal (`django.test.signals`) fires when `override_settings` or `@override_settings` enters and again when it exits, with `setting` and `enter`. Django's own subsystems clear caches this way (for example the template engines, `static`/`staticfiles` storage, and the translation caches). Connect one receiver, in the icons app's `ready()` (not only in conftest, so hosts testing with this app get it for free), that on any `SEMANTIC_ICONS_*` setting clears: the merged registry, `get_icon_backend.cache_clear()`, `loader.clear_cache()` and the SVG cache. Also clear when the setting is `STATICFILES_DIRS`/`STATICFILES_FINDERS` since they change what finders resolve. A fixture that calls the clear functions manually (today's practice) can stay but should become redundant.
- **App registrations survive a clear.** The registration log (what `ready()` calls added) must not be cleared by `setting_changed`: only the merged result is. Otherwise the first test with `override_settings` would drop an app's names. Give tests an explicit context manager that adds temporary registrations and restores the log, so registration tests do not leak between tests (the late-registration error must not break it).
- **Check results are not cached.** Always recompute from the merged registry, so `override_settings` plus `call_command("check")` in a test gives a fresh answer.
- **Process model.** A module-level cache is per process, so a host changing SVG files needs a restart in production. This is normal for static-ish data. In DEBUG, use the mtime key so editing an SVG shows on refresh without restarting the dev server (the autoreloader only watches Python files).

## 7. Other recommendations that follow from the above

- Keep the "unknown name raises loudly at render" rule: raise a dedicated error with the name, and list the nearest registered names. The existing `IconResolutionError` is a `RuntimeError` for a different case. A new exception can subclass `KeyError` (for compatibility with `DefaultIconBackend`, which uses `KeyError` today). Do not add a silent switch (django-includecontents is silent at runtime only because it fails the build, which our checks already cover).
- App registration should require the `app_label` prefix only as a convention (settled: "encouraged"). Optionally add a low-severity Warning when a name does not start with `<app_label>_`. Not requested, so leave it out unless the spec asks.
- Custom set names must not shadow the four shipped set names (E014), or `ICON_SETS` merging would silently change what a shipped name means.
- Test settings should exercise all five paths from the idea (added name, own SVG, remap of an added name, custom set, app registration). The custom set can reuse a small hand-written JSON under the icons tests directory rather than a full set.

## Reference URLs

- Django system check framework: https://docs.djangoproject.com/en/5.2/topics/checks/
- Django staticfiles (finders, manifest storage): https://docs.djangoproject.com/en/5.2/ref/contrib/staticfiles/
- Iconify JSON format (prefix, icons, aliases, width/height): https://iconify.design/docs/types/iconify-json.html
- django-includecontents icons (finder-resolved local SVG, cleaning): https://smileychris.github.io/django-includecontents/3.1/icons
- Django admin registry behaviour (`AlreadyRegistered`, `autodiscover` in `AdminConfig.ready()`), `setting_changed` and `autodiscover_modules`: from general Django knowledge, not fetched this session; verify against https://docs.djangoproject.com/en/5.2/ref/contrib/admin/ and https://docs.djangoproject.com/en/5.2/ref/signals/#setting-changed
- SVG XSS vector list in section 4: general security knowledge, not web-sourced this session.

status: ok
