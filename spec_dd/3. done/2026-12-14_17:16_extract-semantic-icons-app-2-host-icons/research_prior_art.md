# Research: prior art for host-customisable icons

Topic `prior_art`. Question: what has already been tried for host-customisable icons, in FLS and
elsewhere, and what happened?

Limits: this worker had no shell, so `git log` for `freedom_ls/icons` was not run. The FLS history
below comes from the done specs, QA reports and upgrade notes instead. The "Elsewhere" section is a
light web pass: no tracker thread was found about name collisions in any of these projects.

## Recommendation (first)

1. **Treat the open-set design in the idea as sound and build it on the registry the earlier research
   recommended.** Nothing FLS has tried contradicts it. Every earlier FLS spec avoided host extension
   on purpose (closed name set, `force` removed, E005 rejects unknown override keys), and each one
   left a documented hole that this spec now fills. The 63-name closed set is a deliberate
   constraint carried from the 2026-04 override spec, not an accident.
2. **Do not copy the Wagtail model for names.** Wagtail's `register_icons` hook is a flat list of
   file paths where "override" means remove-then-append, and the sprite id is parsed out of the SVG
   text. That caused a real bug (single-quoted `id`, issue 11895, a 500 on the style guide) and has
   no collision check. The idea's rule (an app may not shadow a built-in or another app's name, checked
   at startup) is stricter and better. Take Wagtail's good part only: validate the SVG's required
   attributes up front, as the idea's sanitising step does, and document them.
3. **Make the render path for host SVGs identical to built-ins** (the idea already says so). The
   QA history shows the one icon bug class FLS has not fixed is a render path that skips `data-icon`
   (B1, literal glyphs). A host SVG, a host-added name and a custom set must each be asserted for
   `data-icon`, `role="img"` and `aria-label` in tests, not just "renders".
4. **Decide the literal/`<set>:<glyph>` question for custom sets early.** First-Class already works
   around it by calling `render_icon` with raw Phosphor glyph names. Whatever the spec decides for
   custom sets there decides whether First-Class can drop that workaround.
5. **First-Class is the acceptance test.** It needs three things today that the closed set cannot
   give it (brand logos, an inline social SVG component, a name guard). Section "First-Class" lists
   them. Use them as the first demonstrable host case alongside FLS's own test settings.
6. **Fix the stale doc example while here.** The 2026-04 upgrade guide tells hosts to add
   `"my_custom_icon": "..."` to `FREEDOM_LS_ICON_OVERRIDES`. That has never worked: check E005 rejects a
   key that is not a built-in. This spec makes the example true; update `configuring-icons.md`
   so it no longer reads as a workaround.

## What FLS already tried

### 2026-03-01 open-source-icons (the move off Font Awesome)

`spec_dd/3. done/2026-03-01_22:40_open-source-icons/`

- Decided: one closed vocabulary of semantic names, templates call `<c-icon name="...">` only, never
  raw SVG, FA classes or Unicode glyphs. The icon-usage skill says "adds new semantic names to
  `ICONS` dict when a new concept needs an icon". So extension meant **editing package code**
  from day one.
- No host-extension story existed. This is the origin of the closed set.

### 2026-04-01 allow override icons (pluggable backend)

`spec_dd/3. done/2026-04-01_09:27_allow override icons/` (`1. spec.md`, `qa_report.md`,
`upgrade-guide.md`)

Decided (three layers): `FREEDOM_LS_ICON_SET`, `FREEDOM_LS_ICON_OVERRIDES`, `FREEDOM_LS_ICON_BACKEND`.
Four shipped sets as Python mapping dicts; Iconify JSON read from `node_modules`; `force` removed;
`django-heroicons` removed; system checks at startup.

Why overrides accept only built-in keys: the spec says an override "re-points" an existing semantic
name to a glyph in the active set, and the check validates the glyph exists. The hole is stated
in the spec's own rationale for removing `force`: "need a specific icon? add it to overrides". It
is only true for icons already in a shipped set, and only under an existing name.

What went wrong or was left open:

- **The escape hatch is all-or-nothing.** The backend setting bypasses "the built-in Iconify
  pipeline, mappings, and overrides". The coupling audit confirms a host that wants one custom SVG
  loses `build_svg`, the literal-glyph path and every check by taking it.
- **The upgrade guide contradicted the checks.** `upgrade-guide.md` suggests adding
  `"my_custom_icon": "the-actual-icon-name"` to overrides, but E005 rejects any override key that is
  not in `SEMANTIC_ICON_NAMES`. It also lists check ids (E001 to E003, W001) that differ from what the
  QA run printed (`freedom_ls.E003` for a bad override, `freedom_ls.W001` for variant), and from the
  `icons.E001` to `E007` ids used today. Docs for check ids drifted twice, so tests should assert ids,
  and the guide for this spec should be generated from or checked against them.
- **QA passed 12 of 12** with no failures. It tested sets, overrides, a11y (`role="img"`, `aria-label`)
  and checks, but never a host-added name, because none could exist. There is no QA precedent for the
  new paths. Test 9 showed W001 fires for `lucide` + `solid`, so the "skip unsupported variants for
  custom SVGs" rule in the idea needs its own test.
- Variant model: each set maps `outline`/`solid` to a suffix, `None` means no suffix, undeclared is a
  W001 warning, never a silent fallback. The "custom SVGs ignore `variant`" rule is a new exception to
  that principle, so state it in the docs.

### 2026-11-03 hide-messages-icon-in-toolbar-for-some-users

`spec_dd/3. done/2026-11-03_06:12_hide-messages-icon-in-toolbar-for-some-users/`

Not about icon customisation: it hides the messages toolbar entry. A grep of its spec for "icon"
found nothing relevant. No constraint to carry forward.

### 2026-11-21 extract-semantic-icons-app-1-standalone-app (spec 1 of 4)

`spec_dd/3. done/2026-11-21_18:15_extract-semantic-icons-app-1-standalone-app/`
(`1. spec.md`, `answers.md`, `qa_report.md`, `upgrade_notes.md`, `research_*.md`)

Decided and now constraints on this spec:

- **Settings:** `SEMANTIC_ICONS_SET`, `_OVERRIDES`, `_BACKEND`, `_ICONIFY_DIR`, read through the app's
  own `AppSettings` copy (byte for byte from `freedom_ls/base/app_settings.py`, enforced by a
  `SAME_SOURCE` invariant test). New settings in this spec must go through that same class, and the
  `required_settings_errors` cut stays.
- **Deprecation shim:** old `FREEDOM_LS_ICON_*` names still work and raise check warnings
  `icons.W002` (set), `W003` (overrides), `W004` (backend). Announced by system checks, not
  `warnings.warn`, because Python hides library `DeprecationWarning`s and a check can be silenced by
  id. The shim is read in `IconsConfig.__getattr__` for the three renamed names only. New names in this
  spec have no old names, so they need no shim entry. Check ids `W002` to `W004` and `E008` are taken:
  new check ids for this spec start at `E009` and `W005` (the idea's open question on ids).
- **`icons.E002` changed meaning** (now "set file missing from the configured directory, or from bundled
  data when unset"). `E006` hints at the bundled-data limit.
- **Data bundling:** `freedom_ls/icons/data/<pkg>/icons.json`, a generated subset holding exactly the
  glyphs each set's mapping names (plus every variant suffix), with `manifest.json` and per-set `LICENSE`.
  `required_glyphs(set_name)` in `mappings.py` drives both generator and test. The configured
  `SEMANTIC_ICONS_ICONIFY_DIR` overlays bundled data icon by icon. Tabler lacks `-filled` for 16
  mapped glyphs, so `icons.E004` already fires for `tabler` + solid and is recorded as `missing_glyphs`.
  **Consequence for a custom set:** a host-added glyph in a shipped set is outside the bundled
  subset, so it only renders if the host sets `SEMANTIC_ICONS_ICONIFY_DIR`. A host-added name that maps
  to a glyph in a built-in set needs full data, or a custom set, or an SVG. Document that
  clearly, and make the check message for it say so (E006 already gives the hint for overrides).
- **Standalone constraint:** the app imports nothing from `freedom_ls.*` outside itself and reads no
  `BASE_DIR`. An AST import guard enforces it. New code (registry, SVG loader, set loader) must stay
  inside that boundary, and a registry must not import `content_engine`.
- **Caches:** loader cache keyed on `(set_name, resolved directory)` with a public `clear_cache()`;
  nothing outside `loader.py` touches `_cache`. The research on known complaints said to also wire
  `setting_changed`. The idea's "merged registry built once and cached, invalidated on setting change"
  should follow the same pattern and key its cache so `override_settings` never serves stale data.
- **Tests run in both the main run and a standalone run** (`standalone_pytest.ini`, standalone settings
  with only cotton and the icons app). New tests must pass under both. The standalone settings leave
  `SEMANTIC_ICONS_ICONIFY_DIR` unset, so tests needing glyphs outside the bundled subset must stub
  the loaded data or use the fixture that pins the data source.
- **Out of scope in that spec, hence in scope here:** host-added names, host SVGs, custom sets, a
  registry API. The spec said the four mappings and 63 names "stay as they are".

QA findings from that run (`qa_report.md`):

- **B1, unresolved:** literal (authored) glyphs render without `data-icon`, because `_render_literal`
  calls `build_svg` without `data_name`. It predates the extraction. The spec's author left it as a
  decision: emit the glyph name (may collide with semantic names such as `check`), emit
  `<set>:<glyph>`, or fix the QA plan. **Constraint for this spec:** a host SVG and a host-added name
  both have a semantic name, so `data-icon` is unambiguous for them. A custom set reached through a
  literal or `<iconset>:<glyph>` fallback hits B1 again. Decide before shipping that path, or
  explicitly leave it out.
- **B2, fixed (311a8a6dd):** open course part showed a right chevron. A template issue, not the mapping.
  No bearing here beyond "icon names need review in context".
- The run verified 63 names x sets only through real pages. Hosts adding names will not have that
  coverage, which is why startup checks must be exhaustive.
- Test `3-more-options` was skipped because no page renders that icon. Names with no page
  coverage are only caught by checks, another reason to run checks over the merged registry.

### 1. next: parent idea, coupling audit and `social-icon-component`

- `spec_dd/1. next/extract-semantic-icons-app/research_coupling_audit.md` is the source of the
  three "closed registry" problems this spec solves: `SEMANTIC_ICON_NAMES` (a constant imported by
  `content_engine/icon_validation.py:125,156`, `content_engine/schema.py:414`, and First-Class's
  `lp_tags.py`), `PACKAGE_MAP`/`ICON_SETS` (closed), and no hook for a project SVG. It sized the
  registry work L. Its proposed shape (registry API, host-supplied extra Iconify JSON or SVG body dict)
  matches the idea. Open question 4 there (host names need a mapping for every set, or only the
  active set) is answered by the idea: active set only for host and app names, full coverage only
  for built-ins and custom sets.
- **Every consumer must call a function, not import a constant.** `SEMANTIC_ICON_NAMES` is imported
  as a constant in at least `render.py`, `checks.py`, `content_engine/icon_validation.py`,
  `content_engine/schema.py` and First-Class `apps/landing_pages/templatetags/lp_tags.py:19`. If the
  spec keeps the constant for compatibility, it will silently be the built-in 63 and ignore host
  names. Either remove it or make it a lazy view of the merged registry, and say which. Also
  `claude_plugins/fls-content/validate/schema.py:728` names it in text.
- The coupling audit's note 9: `educator_interface/.../course_outline_title.html:4` passes
  `object.icon` straight to `c-icon`, so a literal glyph there would raise. Unconfirmed in that
  research and not part of this spec, but a custom name or SVG used for `Course.icon` would hit the
  same path.
- Panel framework host contract (21 names, planned check not yet built): the audit said the check
  should call a public helper such as `icon_names_missing(names)` against the registry, "not a
  re-render". Spec 2 is where openness lands, since the panel framework spec listed an open-ended
  registry as out of scope for itself.
- `social-icon-component` idea: brand logos (LinkedIn, X, Instagram, ...) are "not semantic icons",
  today each project inlines its own SVGs, and the likely home is `base`, not `icons`. That is
  a product decision made independently of this spec. It means brand logos are **not** a reason to put
  them into the semantic name set, but the host-SVG path would let a project do so by choice.

## First-Class (`/home/sheena/workspace/first_class/First-Class-LMS.git/main`)

Current use, found by grep:

| Where | What | Relevance |
|---|---|---|
| `config/customisation.py:42,57` | `SEMANTIC_ICONS_SET = "phosphor"`, `SEMANTIC_ICONS_OVERRIDES = {}` | Uses only set and empty overrides. No name added, no SVG. The comment lists names by hand and points into `submodules/Freedom-LS/freedom_ls/icons/semantic_names.py`. After extraction this list goes stale, so documentation should point to a command or API, not a file path. |
| `config/settings_base.py:45` | `SEMANTIC_ICONS_ICONIFY_DIR = BASE_DIR / "node_modules" / "@iconify-json"` | Needs full Iconify data for literal glyphs. |
| `apps/lead_forms/templatetags/whatsapp_tags.py:17-61` | `BRAND_GLYPHS = {"whatsapp": "whatsapp-logo", "tiktok": "tiktok-logo"}`; `brand_icon` tag calls `freedom_ls.icons.render.render_icon(glyph, default_semantic="message", ...)` | **A host working around the closed set.** Comment: "`<c-icon>` takes semantic names only, and these are other companies' marks rather than meanings". It reaches into the literal-glyph path of `render_icon`, a function the idea does not change but that the extraction renames (`freedom_ls.icons.render` becomes `semantic_icons.render`, spec 3). It also depends on the full Phosphor data (`whatsapp-logo` is not in the bundled subset). Under this spec, it could be `SEMANTIC_ICONS_SVG` or a host name `whatsapp`, with the glyph in its active set. That moves it to the supported API and off `ICONIFY_DIR`. |
| `templates/cotton/social-icon.html` | Raw inline Phosphor SVG paths, switched on `platform`, for LinkedIn, X, Instagram, Facebook, TikTok, YouTube, Mastodon and a link glyph | Raw SVG in a template, which the icon-usage skill forbids for standard icons. It is the "raw SVG in templates" case and the reference for FLS's `social-icon-component` idea. It does not use `c-icon` because brand marks have no semantic name. `fill=currentColor` and `1em` sizing differ from `c-icon` (`size-*` classes), so converting it needs `class` support to match. Do not force it into this spec. |
| `apps/landing_pages/templatetags/lp_tags.py:19,128-136` | `from freedom_ls.icons.semantic_names import SEMANTIC_ICON_NAMES`; `lp_icon_name(name, fallback)` returns `fallback` if name not in the set | **Host code that depends on the constant.** Markdown authors supply icon names and `<c-icon>` raises on unknown names, so First-Class guards. With a registry, a host name added through settings would be rejected by this guard until it switches to a public `is_registered(name)`-style helper. The spec should provide that helper (coupling audit open question 8 asked for a single validate function), and spec 3 should note the First-Class edit. |
| `conftest.py:43` | `load_iconify_data(settings.SEMANTIC_ICONS_SET)` | Uses the loader directly. Keep it public and stable. |
| `pyproject.toml:146-150` | Comment about `FREEDOM_LS_ICON_SET` and `override_settings(FREEDOM_LS_ICON_SET=...)` against a faked set | Stale name in a comment, a spec-3 install item. |
| `README.md:111-112` | Documents "Icons" as set plus overrides | Update when custom names and SVGs exist. |
| Spec `2026-09-15_12:35_landing_page_basics` (done) | Stated: `<c-icon>` accepts only 46 names and "`FREEDOM_LS_ICON_OVERRIDES` cannot add names"; brand logos "defer" the need; option (c) was reaching past `<c-icon>` with `render_icon` | **First-Class explicitly wanted extensible names and deferred it.** The 46 figure is stale (63 now). Its decision D-1 is that the closed set should not grow per project; this spec removes the reason. |
| `.claude/fls-content/widgets/c-lp.*.md` | Widget docs list icon attributes | Mention only semantic names. |

What First-Class wants, inferred from the above:

1. Brand logos through the proper path (`whatsapp`, `tiktok`, probably the social set), in the
   active Phosphor set where possible, or its own SVG otherwise.
2. A safe way to accept an author-supplied icon name in markdown (`lp_icon_name`).
3. To stop depending on `SEMANTIC_ICONS_ICONIFY_DIR` for things it could declare itself.

Nothing in the First-Class code adds a name, an own SVG or a custom set today, so it is **not** a
source of requirements beyond those three. FLS's own test/demo settings stay the primary proof.

## Elsewhere

Light pass. No tracker evidence about collisions was found in any of these. Where the search
found nothing, the section says so.

### Wagtail (`register_icons` hook)

- Docs: https://docs.wagtail.org/en/v7.4/advanced_topics/icons.html.md
  (also the older copies at `docs.wagtail.org/en/6.3/_sources/advanced_topics/icons.md.txt`, with `v5.0` and `v6.2.1` copies listed by search.)
- Shape: save an SVG in a template folder, return its path from a `register_icons` hook that receives
  and returns the list of icon template paths. The SVG must carry `id="icon-<name>"` (lowercase letters,
  digits, hyphens), `xmlns`, a `viewBox`, and no `width` or `height`; `fill` must be removed or
  `currentColor`; a `class="icon--directional"` marks mirroring for RTL. Names then work in the `{% icon %}`
  tag, which the docs restrict to the admin. A sprite is built from the registered files.
- Overriding a built-in: remove the original path from the list and append the replacement in the hook,
  or put a same-named SVG in `<app>/templates/wagtailadmin/icons/` with the app listed before Wagtail in
  `INSTALLED_APPS` ("first match wins").
- What went wrong: bug **#11895** (https://github.com/wagtail/wagtail/issues/11895). A registered icon
  whose `id` used single quotes (`id='icon-ban'`) was not recognised by the `all_icons` context variable
  (the id is read out of the SVG text), so the style guide gave a 500. Fixed in PR #11903 and shipped in
  Wagtail 6.1.2 and 6.2 (reported against 6.0.2, present since 5.0). Related: user bar icons need a
  template override and an `icons` block, i.e. custom icons did not work everywhere automatically.
- Lessons: (a) a name's validity should come from a structured declaration or a real parse
  (the idea's `SEMANTIC_ICONS_SVG` is a dict keyed by name plus a parse, which avoids the regex problem);
  (b) "override by removing from a list" and "template shadowing by `INSTALLED_APPS` order" give no
  collision errors, which is the failure mode the idea's startup rule rejects; (c) the docs scope the
  feature to one surface. The idea says every `<c-icon>` call site works the same, which is a stronger
  promise, so it needs the render tests per path.

### django-icons (zostera)

- Docs: https://django-icons.readthedocs.io/en/latest/ and https://pypi.org/project/django-icons/.
- Custom icon sets: subclass `IconRenderer`; release notes mention a demo custom SVG renderer (0.0.2) and
  a test for a custom `ImageRenderer` (1.0.0). Semantic aliases live in a settings dict.
- Issue tracker (https://github.com/zostera/django-icons/issues) was not fetched. A web search for
  "missing icon" complaints returned no thread, so no evidence either way.
- Lesson: aliases in a settings dict with no registry means a reusable app cannot add names. Already
  reflected in the earlier research.

### Iconify (custom sets) and wrappers

- Docs: https://iconify.design/docs/iconify-icon/add-collection (`addCollection` adds a whole
  IconifyJSON set; a provider can be passed, then the id becomes `@provider:prefix:name`).
- Nuxt Icon replaced `addCollection(collection)` with a loop of `addIcon(prefix + ":" + name, data)` and
  only supports kebab-case icon names until an opt-in for case-sensitive custom collections (v1.10).
  Source: https://github.com/nuxt/icon (commit notes found via search; not re-verified in the commits).
- Iconify JSON tools note a set without a `prefix` or an icon without a `body` fails.
  Source: https://github.com/iconify/json-tools.php.
- Lessons for a custom set: check the JSON has a `prefix` and every icon has a `body`; decide the
  naming rule (kebab-case) and state it; fail at check time, not render time. This is the idea's
  "checked as the shipped sets are" extended with structural checks (prefix present, `body` present,
  width/height defaults) that the existing E001 to E007 checks do not cover.
- Prefix collisions: none documented in the search results. FLS's own set names are keys of `ICON_SETS`
  (`phosphor` maps to npm package `ph`), so a custom set whose key equals a built-in set must be a
  check error, same as the name rule. The idea does not say this. Add it.

### Other

- `django-includecontents` (https://smileychris.github.io/django-includecontents/3.1/icons) and
  Rails `inline_svg` (https://github.com/jamesmartin/inline_svg) are covered in
  `research_comparable_icon_packages.md`: both resolve host SVGs from static finders, clean
  width/height/class/id/metadata, and offer a missing-file policy. Not re-researched here.
- Search results suggest WordPress 7.1 added an icon registration API
  (https://make.wordpress.org/core/2026/07/24/registering-and-rendering-svg-icons-in-wordpress-7-1/,
  seen only as a search title, not read). Not used.

## Constraints carried forward (checklist for the spec)

- New settings go through the app's own `AppSettings` copy and are flat `SEMANTIC_ICONS_*`.
- No `freedom_ls.*` import and no `BASE_DIR` inside the app; the registry cannot import
  `content_engine`.
- New check ids: `E008`, `W002` to `W004` are taken. Use `E009` onward and `W005` onward.
- Tests pass under both the main settings and `standalone_settings.py`, with data pinned by the
  icons tests fixture, and stub glyphs outside the bundled subset.
- Host-added names mapped into a built-in set need `SEMANTIC_ICONS_ICONIFY_DIR` full data for glyphs
  outside the bundled subset. Say so in the check hint.
- `SEMANTIC_ICON_NAMES` must not stay a plain constant that ignores the registry.
- Literal / `<set>:<glyph>` rendering has an open `data-icon` bug (B1). Do not extend that path to
  custom sets without deciding it.
- A custom set key that equals a shipped set key is an error (not in the idea).
- Update `configuring-icons.md`, the stale `my_custom_icon` override example in the 2026-04 guide
  is historical, so leave it, but make sure the new doc does not repeat it.
- Upgrade notes for First-Class: `lp_tags.py` should move to a public registry helper, and
  `whatsapp_tags.py` can move to a host name or SVG. Both land through spec 3's install, not here.

## Sources

- https://docs.wagtail.org/en/v7.4/advanced_topics/icons.html.md
- https://github.com/wagtail/wagtail/issues/11895
- https://pypi.org/project/django-icons/
- https://django-icons.readthedocs.io/en/latest/
- https://iconify.design/docs/iconify-icon/add-collection
- https://github.com/nuxt/icon
- https://github.com/iconify/json-tools.php
- https://smileychris.github.io/django-includecontents/3.1/icons
- https://github.com/jamesmartin/inline_svg
- https://make.wordpress.org/core/2026/07/24/registering-and-rendering-svg-icons-in-wordpress-7-1/ (title only)

status: ok · reason: FLS and First-Class history read in full; git log not run (no shell); web pass was light and found no collision threads
