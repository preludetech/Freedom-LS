# Research: UX patterns for a developer configuring the icons app

Audience: a developer who adds names, points names at own SVGs, registers a custom set, and reads startup errors.

## Recommendation (first)

1. **Settings shape.** Keep the idea's flat `SEMANTIC_ICONS_*` dicts. Each is a plain `{key: value}` that maps one-to-one onto one task: `NAMES = {name: {set: glyph}}`, `SVG = {name: file}`, `OVERRIDES = {name: glyph}`. For `SEMANTIC_ICONS_SETS`, name the set and its JSON by **file path**, and declare mapping/variants inline in the same entry. Do not also offer a dotted-module form in this spec (see section 1).
2. **Error messages.** Every check error names (a) the setting, (b) the offending key/value, (c) the valid choices, (d) the fix in `hint`. Add did-you-mean via `difflib.get_close_matches` for names, sets and glyphs. Put the setting name first so a developer can grep for it. Keep `Error` for things that stop a page rendering. Never use one error to report many problems: one message per bad key.
3. **Unknown name at render.** Raise one dedicated exception (subclass of `LookupError` or the existing `IconResolutionError` family) with the name, the active set, a did-you-mean list, and where to register a name. It should read as a code/config bug, not a content problem.
4. **Custom SVG accessibility.** Run own SVGs through the same `build_svg` output contract as Iconify icons. Normalise at load time: strip `width`, `height`, `class`, `id`, `style`, metadata and `<title>`; keep `viewBox` (error if missing and no width/height to derive it from); force `fill`/`stroke` to `currentColor` only when the file does not already use `currentColor`, and treat that as a documented rule rather than rewriting colours silently (see section 4). Then apply the wrapper's attributes (class, `data-icon`, and the accessible-name pair) so a custom icon cannot differ from a shipped one.
5. **Introspection command.** Not worth building in this spec: the idea says "don't build unrequested features" and `manage.py check` already covers the stated outcome. Make it cheap to add later by exposing `registry.entries()` returning `(name, source)` where `source` is `host-svg | host-override | host-name | app:<label> | builtin`. Mention a `list_icons` command only as a follow-up candidate. Provenance lives in the data, not in a command. It then also feeds error messages (section 2, "defined by").

## 1. Settings shapes

| Question | Pattern seen elsewhere | Fit here |
|---|---|---|
| Flat vs nested | Flat prefixed names are the norm for small apps (`DJANGO_ICONS`-style single dict is the common alternative: django-icons uses one nested `DJANGO_ICONS` dict; django-includecontents uses a directory convention; django-cotton none). Nested dicts group related options but a typo in a nested key is invisible unless validated. | Flat, as settled. Each flat name can be validated and silenced independently, and error messages can quote the exact setting name. |
| Path vs dotted module | Django itself uses dotted paths for importable things (`TEMPLATES["BACKEND"]`, `AUTHENTICATION_BACKENDS`) and filesystem paths for data (`STATICFILES_DIRS`, `TEMPLATES["DIRS"]`). Rule of thumb: dotted path = code, filesystem path = data. | Icon JSON and SVG files are data, so file paths (`Path`/str, resolved against static finders or a base dir). Dotted paths only for code (a future backend). |
| Declare a set in a module | Mirrors "settings point to a module" patterns (`ROOT_URLCONF`). Costs: import-time side effects in settings, two ways to say one thing. | Defer. One inline entry covers the need; a module form can be added without breaking the inline one. |

Suggested custom set entry (illustrative, for the spec to decide):

```python
SEMANTIC_ICONS_SETS = {
    "acme": {
        "iconify_json": BASE_DIR / "icons" / "acme.json",
        "mapping": {"course": "book-open", ...},
        "variants": {"outline": "", "solid": "-solid"},
    },
}
```

Developer-experience rules that apply:
- Validate **shape** first (a dedicated check per setting: not a dict, wrong value type) before validating contents, so the developer never sees a `KeyError`/`AttributeError` traceback from a check. Django's own checks follow this shape check then content check order.
- Accept `str | Path` for file settings; relative paths should be an error with a hint ("use an absolute path or a static-finder name"), matching how E008 already treats `SEMANTIC_ICONS_ICONIFY_DIR`.
- Use the same key spelling everywhere: a semantic name is `snake_case` in `NAMES`, `SVG`, `OVERRIDES`. Validate name format on registration (lowercase, `[a-z0-9_]`) so `Course-Icon` fails at startup, not silently.

## 2. Error message design for system checks

Django's rules (docs: https://docs.djangoproject.com/en/5.2/topics/checks/): the message states the problem; `hint` gives the fix; `id` is `<app_label>.<E|W><n>` and is stable because users silence by id with `SILENCED_SYSTEM_CHECKS`; `Error`/`Critical` block commands, so reserve them for real faults. `obj=` names what the check is about.

Today's messages (`freedom_ls/icons/checks.py`) are mixed: E008, E002 and W002-W004 have fix hints; E003, E004, E005, E007 have none, and E005 does not list the valid names. The new checks should all follow the E008 / W002 style.

Pattern for every new error:

```
icons.E0xx: SEMANTIC_ICONS_NAMES['cuorse'] declares a name for set 'heroicons'
            that is not a known icon set.
        HINT: Known sets: ['heroicons', 'lucide', 'phosphor', 'tabler', 'acme'].
              Did you mean 'heroicons'?
```

What to name, per error class:

| Error | Name in the message | Hint |
|---|---|---|
| Override key is not a registered name | setting, key, active set | did-you-mean from registered names, or "add it via SEMANTIC_ICONS_NAMES" |
| Glyph not in Iconify JSON | setting + key, glyph, set, JSON path | did-you-mean glyph from the set's `icons` keys (`get_close_matches(glyph, icons, n=3)`), plus the variant-suffix expectation for E004 |
| Host name for unknown set | name, set | known sets, did-you-mean |
| Registered name with no glyph and no SVG | name, **defined by** (host / app label), active set | "add `{set: glyph}` under SEMANTIC_ICONS_NAMES[name], or a file under SEMANTIC_ICONS_SVG" |
| SVG missing / unparsable / unsafe | name, resolved path, which of the three failed, the first reason | finder search locations tried (missing); parser error line (bad XML); the offending element/attribute (safety) |
| App registration collision | the name, **both** owners ("app `courses` and built-in") | "prefix the name with your app label, e.g. `courses_badge`" (the idea already encourages prefixes) |
| Custom set missing registered names | set, count missing, first N names listed with "and K more" | which setting to extend |

Design points:
- **Did-you-mean**: `difflib.get_close_matches(word, possibilities, n=3, cutoff=0.6)` is in the standard library, and it needs no dependency. Cap the list at 3 to 5 and say "Did you mean" only when there is a match. Otherwise print the valid list, truncated with a count when long (63 built-in names is too many to dump in one hint).
- **Sort** all listed names so output is stable and diff-able in CI logs.
- **Truncate** long lists ("... and 12 more") but keep the first few.
- **One finding per message**, reported in a deterministic order, so a developer can fix them one at a time and the count matches reality.
- **Avoid cascade noise**: the existing checks already return `[]` when an upstream check (E001/E002/E008) will report ("E001 will catch this"). Keep that rule for the merged-registry checks: if the active set is unknown, report once.
- **Use `obj=`** only if there is a real object; for settings, the setting name in the text is better than `obj`, since Django prints `obj` as a prefix (`?:` when none).
- Severity: runtime-breaking = `Error`; the "host name covers active set but not other supported sets" case is `Info`-level or skipped. The idea says a host name missing a glyph for a known, non-active set is not reported, so the cheapest consistent choice is to skip it. If shipped, make it `Warning`-free `Info` (Django hides `Info` below the default silence level, which is acceptable).
- IDs: continue the existing sequence for the same concern (E005, E006 are reused with wider meaning); new IDs from E009 up (E008 is taken). Keep W001 semantics. Document each ID in the module docstring as today and in the configuring-icons skill resource. Never reuse an ID for a different meaning once released.
- Tags: register under a tag only if needed; defaults run on `manage.py check` and `runserver`. Do not use `deploy=True` for these: the idea requires misconfiguration to fail the normal check.

## 3. Unknown names at render

Today's render path (`render.py`): a non-semantic, non-glyph string falls through to step 5 and renders the `default_semantic` icon with no signal. The idea settles "unknown names raise at render, loudly". Message pattern:

```
UnknownIconError: Unknown icon name 'cuorse'. Active set: 'heroicons'.
Did you mean: 'course', 'courses'?
Registered names come from: built-ins, SEMANTIC_ICONS_NAMES, apps' ready() registrations.
To add one, declare it in SEMANTIC_ICONS_NAMES or register it from AppConfig.ready().
```

Rules:
- Name the exact string passed (use `repr`), so stray whitespace and case are visible.
- Subclass a built-in (`LookupError`/`KeyError` is wrong because `KeyError` reprs its message with quotes; use `LookupError` or `ValueError`-derived custom class), and let it inherit from the existing `IconResolutionError` so one `except` covers both.
- Template-context hint: when raised from `<c-icon>`, Django/Cotton wraps errors in the template traceback and shows the template line; do not duplicate the template name in the message.
- Keep the message short enough to fit a log line; the did-you-mean list is capped at 3.
- Distinguish from "valid literal glyph in the active set" (step 3) and `<iconset>:<glyph>` fallback (step 4): those are intentional escape hatches and must not trigger the error. The spec must decide whether step 5's graceful default still exists; the idea's wording ("never falls back silently") implies it is removed for unregistered names, while `default_semantic` for an empty `icon` stays as step 1. Flag this for the spec: the `default_semantic` parameter then only serves the empty case.
- A name that is registered but whose glyph is missing for the active set should have been caught by checks; if it still reaches render (checks silenced, test override), raise the same family with a different message ("registered by X but has no glyph in set Y and no SVG"). Do not fall back.

## 4. Accessible, consistent rendering of custom SVGs

Goal: the same output envelope for shipped glyphs and own SVGs, so `class`, `data-icon`, and accessible name behave identically (the idea states this).

Current contract: `build_svg(set_name, lookup_name, css_class, aria_label)` plus `aria_label` that defaults to the resolved name (see `render_icon`). I did not read `backend.py` in this pass; the checklist below assumes the spec reuses whatever envelope it emits.

Checklist for the own-SVG path (sources: W3C/Deque guidance; see references):

| Concern | Pattern | Detail |
|---|---|---|
| Decorative vs meaningful | Decorative icon: `aria-hidden="true"` (and `focusable="false"` for old IE/Edge). Meaningful standalone icon: `role="img"` plus an accessible name. | Same decision as for shipped icons: if `aria_label` is given use `role="img"` + name; if not, decide once for all icons. Today `aria_label` defaults to the resolved name, so the current behaviour makes every icon meaningful. Spec should state this rather than change it. |
| Accessible name | `aria-label="..."` on `<svg role="img">`, or `<title>` + `aria-labelledby`. | Deque's SVG pattern tests found `role="img"` + `<title>` (+ `aria-labelledby`) the most reliable across screen readers; plain `<text>` unreliable. Whichever the existing backend uses, the custom path must use the same. Strip any `<title>`/`<desc>` shipped inside the user's file so the wrapper controls the name (a file's own `<title>` would give two names). |
| Colour | `fill="currentColor"` (filled icons) or `stroke="currentColor"` (outline icons) on the root `<svg>`. | Needed so Tailwind `text-*` classes colour the icon. Rule for own files: if they hard-code `fill="#000"` etc. on paths, they will not follow text colour. Options: (a) document that own SVGs must use `currentColor` and warn/error on literal colours; (b) rewrite colours. Recommend (a) plus a check warning for hard-coded fill/stroke colour values other than `none`/`currentColor`, because rewriting changes multi-colour art. This is opt-out-able through `SILENCED_SYSTEM_CHECKS` like W002-W004. |
| viewBox | Preserve it. | Without `viewBox` CSS sizing scales the box not the art. If missing but `width`/`height` exist, derive `viewBox="0 0 w h"`; if neither, error at check time. |
| Sizing | Via class (`size-5`), not `width`/`height` attributes. | Strip `width`/`height` from the file's root so the Tailwind class controls size. Default class stays `size-5` as today. |
| Strip | `id` (duplicate-id clashes when an icon is inlined many times), `class`, `style` on root, `<script>`, event handlers, `<metadata>`, editor namespaces (`inkscape:`, `sodipodi:`), XML declaration and doctype. | The safety check already rejects dangerous content; sanitising is the extra tidy step the idea lists as open. django-includecontents' approach (strip width, height, class, id, metadata) is the reference. |
| `data-icon` | Set to the semantic name, as for shipped icons. | Lets tests and CSS target by name. |
| `variant` | Ignored for own SVGs (settled). | The W001 variant warning skips them. Do not silently accept a `variant` that is meaningless: nothing to say at render, since the idea says variants are ignored. |
| Caching | Parse and normalise once, store the final inner markup and root attributes. | Same cache invalidation as the backend cache for tests. |

## 5. Listing / introspection commands

Comparable patterns: Django's `manage.py check --list-tags`, `showmigrations`, `diffsettings`, and `django-icons`-style packages offering no list command. Icon libraries usually rely on docs or a cheat-sheet page; a "which source won?" listing is the only form that pays off for a registry with precedence (host, then app, then built-in), because precedence bugs are the confusing part.

Decision: **do not build `manage.py list_icons` in this spec.** Reasons:
- The idea defines the deliverable as settings, a registry call, and startup checks, and its out-of-scope list excludes extras such as an icon picker UI. Project instructions forbid building unrequested functionality.
- Checks already answer "is my config valid" and the did-you-mean text answers "what names exist" at the moment of the error.
- The spec's tests can read the registry directly.

Do instead (zero extra surface): record a `source` on each registered entry because the collision error needs it anyway ("defined by app `courses`"), and keep the registry iterable. A later command, if asked for, is then a ten-line loop printing `name  source  glyph-or-svg-path`. If the spec wants one concession for the developer, make the unknown-name error list sources compactly rather than adding a command.

## Open points this research hands to the spec

- Whether step 5 (graceful `default_semantic`) survives for non-empty unknown names. The idea reads as removal, the current code keeps it.
- Whether the own-SVG path warns on hard-coded colours (recommended: a warning with a stable ID).
- Whether to emit an `Info` for host names not covering other known sets (recommended: skip).
- Not verified: `backend.py` output envelope (aria attributes) and `config.py` settings-class behaviour; the spec should read them before fixing the SVG contract.

## References

- Django system check framework (message, hint, id format, silencing, severity): https://docs.djangoproject.com/en/5.2/topics/checks/ (fetched)
- Deque, creating accessible SVGs (role=img + title, aria-labelledby most reliable; avoid `<text>`): https://www.deque.com/blog/creating-accessible-svgs/ (fetched)
- Python `difflib.get_close_matches`: https://docs.python.org/3/library/difflib.html#difflib.get_close_matches (from background knowledge, not fetched)
- django-includecontents (SVG sanitising reference named in the idea): https://github.com/JaapJoris/django-includecontents (not fetched; cited via the idea)
- Iconify JSON format: https://iconify.design/docs/types/iconify-json.html (not fetched)
- MDN on `currentColor` and SVG `viewBox`: https://developer.mozilla.org/en-US/docs/Web/SVG/Attribute/viewBox (not fetched)
- Local: `freedom_ls/icons/checks.py` (E001-E008, W001-W004 message styles), `freedom_ls/icons/render.py` (5-step resolution, silent step 5).

status: ok
