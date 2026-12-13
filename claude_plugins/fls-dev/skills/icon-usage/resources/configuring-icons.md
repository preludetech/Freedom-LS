# Configuring Icons

The old `FREEDOM_LS_ICON_SET`, `FREEDOM_LS_ICON_OVERRIDES` and `FREEDOM_LS_ICON_BACKEND` names still work but raise the warnings `icons.W002`, `icons.W003` and `icons.W004`. Use the `SEMANTIC_ICONS_*` names.

## Switching the icon set

Set `SEMANTIC_ICONS_SET` in your Django settings. Supported values: `"heroicons"` (default), `"lucide"`, `"tabler"`, `"phosphor"`.

```python
SEMANTIC_ICONS_SET = "lucide"
```

### Supported variants per icon set
- **Heroicons**: `outline` (default), `solid`, `mini`, `micro`
- **Lucide**: `outline` only
- **Tabler**: `outline` (default), `solid`. A glyph with no filled form draws its outline for `solid`
- **Phosphor**: `outline` (default), `solid`, `bold`, `light`, `thin`

A variant the active set lacks draws the set's `outline` glyph, and `icons.W001` warns when the set lacks `outline` or `solid`. A variant no set has raises `ValueError`.

## Overriding individual icons

Use `SEMANTIC_ICONS_OVERRIDES` to swap specific semantic names to different concrete icon names within the active set, without changing the entire set.

```python
SEMANTIC_ICONS_OVERRIDES = {
    "success": "star",  # Use star icon instead of check-circle for success
}
```

Overrides apply to the active set only. Override values must be valid icon names in the active icon set's Iconify JSON data. Names outside the bundled glyphs need `SEMANTIC_ICONS_ICONIFY_DIR`.

## Where the icon data comes from

The app ships its own data in `freedom_ls/icons/data/`: for each set, only the glyphs the four mappings need. With no other setting, that is all it reads.

`SEMANTIC_ICONS_ICONIFY_DIR` is an absolute path to a directory laid out like `node_modules/@iconify-json`. Its icons overlay the bundled data icon by icon, so an override can name any glyph in the full upstream set. FLS sets it to `BASE_DIR / "node_modules" / "@iconify-json"` in `config/settings_base.py`.

```python
SEMANTIC_ICONS_ICONIFY_DIR = BASE_DIR / "node_modules" / "@iconify-json"
```

A value that is not an absolute path to an existing directory fails with `icons.E008`. `icons.E002` means the active set's `icons.json` is in neither the configured directory nor the bundled data.

After changing a mapping or upgrading an `@iconify-json` package, regenerate the bundled data with `uv run python scripts/generate_icon_subset.py`. `--check` reports drift without writing.

## Adding names from the host: `SEMANTIC_ICONS_NAMES`

`SEMANTIC_ICONS_NAMES` registers new semantic names without editing FLS. It is a dict of `name -> {set name: glyph}`. Give a glyph for every set the project can activate; a name with no glyph in the active set and no override or own SVG fails with `icons.E010`.

```python
SEMANTIC_ICONS_NAMES = {
    "invoice": {"heroicons": "document-text", "lucide": "receipt", "tabler": "receipt", "phosphor": "receipt"},
}
```

- Set names are the shipped sets or `SEMANTIC_ICONS_SETS` keys. An unknown set name fails with `icons.E009`.
- A key that is already a built-in or app-registered name is ignored and fails with `icons.E014`. To restyle an existing name, use `SEMANTIC_ICONS_OVERRIDES` or `SEMANTIC_ICONS_SVG`.
- A value that is not a dict of `name -> {set: glyph}` fails with `icons.E017`.

## Your own SVG files: `SEMANTIC_ICONS_SVG`

`SEMANTIC_ICONS_SVG` maps a registered name (built-in, app or host) to the path of an SVG file. The file replaces the name's glyph in every set and every variant.

```python
SEMANTIC_ICONS_SVG = {
    "invoice": BASE_DIR / "static" / "icons" / "invoice.svg",
    "home": "icons/home.svg",
}
```

A path is an absolute path, or a relative path the staticfiles finders can find. A relative path may not contain `..`. The file is read once per value; with `DEBUG` on, a changed file is read again.

Colour rule: draw with `currentColor` for `fill` and `stroke`, so the icon takes the text colour of its container. The loader does not check colours. A hard-coded colour renders as written and ignores the text colour.

The loader reads the file, then sanitises it before inlining it:

- It needs a `viewBox`, or a numeric `width` and `height`.
- It refuses `DOCTYPE` and `ENTITY` declarations.
- It allows only these elements below the root: `g`, `path`, `circle`, `ellipse`, `line`, `polyline`, `polygon`, `rect`, `defs`, `linearGradient`, `radialGradient`, `stop`, `clipPath`, `mask`, `use`. Anything else (`style`, `image`, `text`, `a`, `symbol`, a nested `svg`) is an error. `title`, `desc` and `metadata` are dropped.
- It refuses `<script`, `<foreignObject`, `on*` event-handler attributes, `javascript:` and `data:` values, an `href` that is not a `#fragment` and a `url()` that points outside the file.
- It drops attributes in other namespaces (except `xlink:href`).
- Of the root's own attributes, only `fill`, `stroke`, `stroke-*`, `fill-rule`, `clip-rule` and `opacity` survive, moved onto a wrapping `g`. `class`, `style`, `width` and `height` are dropped; the size comes from the `class` the template gives `<c-icon>`.
- It prefixes every `id` and each reference to one, so two inlined icons never share an id.

A bad value fails with `icons.E011` (empty, or file not found), `icons.E012` (cannot be parsed or fails sanitising; the message gives the first reason) or `icons.E013` (the key is not a registered name). A value that is not a dict of `name -> file path` fails with `icons.E017`.

## Your own icon set: `SEMANTIC_ICONS_SETS`

`SEMANTIC_ICONS_SETS` adds a whole icon set. Make it active with `SEMANTIC_ICONS_SET`.

```python
SEMANTIC_ICONS_SETS = {
    "acme": {
        "data": "icons/acme/icons.json",
        "mapping": {"success": "tick-circle", "next": "arrow-right"},
        "variants": {"outline": None, "solid": "-solid"},  # optional; default {"outline": None}
    },
}
SEMANTIC_ICONS_SET = "acme"
```

- The key uses lowercase letters, digits, `_` and `-`, and may not be a shipped set name (`heroicons`, `lucide`, `tabler`, `phosphor`).
- `data` is a path to an Iconify JSON file, resolved like a `SEMANTIC_ICONS_SVG` path. The file is flat JSON: a `prefix`, a root `width` and `height` (positive integers) and an `icons` object whose entries have a string `body` and optional `width`, `height`, `left` and `top`.
- No aliases and no transforms. `rotate`, `hFlip` and `vFlip` are refused; bake a transform into the icon body. Do not rely on `aliases`.
- Keep the file to the glyphs the mapping uses. Do not ship a whole upstream set. The generator for the bundled data (`scripts/generate_icon_subset.py`) does the same for the shipped sets.
- `mapping` is `name -> glyph`. It must cover every built-in name, except names that have their own entry in `SEMANTIC_ICONS_SVG` (and, for the active set, names in `SEMANTIC_ICONS_OVERRIDES`). A gap fails with `icons.E016`. Host and app names take their glyph from their own `{set: glyph}` entry, or fall back to the set's `mapping`.
- `variants` maps a variant name to a glyph-name suffix, or `None` for no suffix. It must include `outline`, the variant drawn by default.
- `SEMANTIC_ICONS_ICONIFY_DIR` does not apply to a custom set. A missing data file for the active set fails with `icons.E002`.

A malformed entry (bad or shipped name, no `data` or `mapping`, a missing data file on an inactive set, a file that is not Iconify JSON, or a glyph the renderer cannot draw) fails with `icons.E015`. A mapped glyph missing from the data fails with `icons.E003`, and a variant-suffixed one with `icons.E004`. A value that is not a dict of `set name -> definition` fails with `icons.E017`.

## Names from a reusable app: `register_names`

A reusable app registers its names from `AppConfig.ready()`:

```python
from freedom_ls.icons.registry import register_names

class BillingConfig(AppConfig):
    name = "billing"

    def ready(self) -> None:
        register_names(
            "billing",
            {"billing_invoice": {"heroicons": "document-text", "lucide": "receipt"}},
        )
```

- Prefix every name with the app label (`billing_invoice`). A name that is already built-in or registered by another app raises `ImproperlyConfigured`.
- Registering after the registry has been read raises `ImproperlyConfigured`; call it only from `ready()`. Registering the same names again from the same app is accepted.
- Either every name in one call is registered or, on a conflict, none is.
- A name that gives no glyph for the active set fails with `icons.E010` unless the host adds an override or an own SVG. A set name that does not exist fails with `icons.E009`.
- In tests, wrap code that registers in `registry.isolated_registrations()`.

## Precedence

For a name and the active set, the first match draws:

1. `SEMANTIC_ICONS_SVG` entry (every set).
2. `SEMANTIC_ICONS_OVERRIDES` entry (the active set only).
3. The name's own `{set: glyph}` entry (host or app names).
4. The set's `mapping`.

A name drawn by `SEMANTIC_ICONS_SVG` or `SEMANTIC_ICONS_OVERRIDES` is restyled. A name with none of the four fails with `icons.E010`. Owners of a name: built-in first, then apps, then the host; a later owner of a taken name is refused (`register_names` raises, a `SEMANTIC_ICONS_NAMES` key fails with `icons.E014`).

## System check IDs

| ID | Fires when |
| --- | --- |
| `icons.E001` | The active set is neither shipped nor a `SEMANTIC_ICONS_SETS` key |
| `icons.E002` | The active set's `icons.json` is missing (a custom set's `data` file, or the shipped file in the configured directory and the bundled data) |
| `icons.E003` | A mapped glyph is not in the set's Iconify JSON |
| `icons.E004` | A variant-suffixed glyph is not in the set's Iconify JSON. Tabler's `solid` is exempt |
| `icons.E005` | An override key is not a registered name |
| `icons.E006` | An override glyph, or one of its variant-suffixed forms, is not in the active set's Iconify JSON |
| `icons.E007` | A shipped set's mapping keys do not match the built-in names |
| `icons.E008` | `SEMANTIC_ICONS_ICONIFY_DIR` is not an absolute path to an existing directory |
| `icons.E009` | A host or app name entry names an icon set that does not exist |
| `icons.E010` | A host-added or app-registered name has no glyph in the active set and no override or own SVG |
| `icons.E011` | A `SEMANTIC_ICONS_SVG` value is empty or names a file that cannot be found |
| `icons.E012` | A `SEMANTIC_ICONS_SVG` file cannot be parsed or fails sanitising |
| `icons.E013` | A `SEMANTIC_ICONS_SVG` key is not a registered name |
| `icons.E014` | A `SEMANTIC_ICONS_NAMES` key is already a built-in or app-registered name |
| `icons.E015` | A `SEMANTIC_ICONS_SETS` entry is malformed or its data is not usable Iconify JSON |
| `icons.E016` | A custom set misses built-in names that have no own SVG |
| `icons.E017` | `SEMANTIC_ICONS_NAMES`, `SEMANTIC_ICONS_SVG`, `SEMANTIC_ICONS_SETS` or `SEMANTIC_ICONS_OVERRIDES` has the wrong shape |
| `icons.W001` | The active set does not support the common variants (`outline`, `solid`) |
| `icons.W002` to `icons.W004` | An old `FREEDOM_LS_ICON_*` setting name is still set |

## Adding a new semantic name

Start in the host, with `SEMANTIC_ICONS_NAMES` (see above), or `register_names` from a reusable app. Add a glyph for every set the project can activate. Reach for the app edit below only when the name is a built-in FLS itself uses.

Built-in names only:

1. Add the name to `SEMANTIC_ICON_NAMES` in `freedom_ls/icons/semantic_names.py`
2. Add a corresponding entry in **all four** mapping dicts in `freedom_ls/icons/mappings.py` (heroicons, lucide, tabler, phosphor)
3. Regenerate the bundled data (see above) so the new glyphs are included
4. Add the new heroicons glyph to `static/icons/dev_demo_set.json`. FLS's dev settings map every built-in name onto that file, so `manage.py check` fails with `icons.E003` under `config.settings_dev` until it holds the glyph

## Architecture reference

1. **Semantic names** (`freedom_ls/icons/semantic_names.py`): Set of abstract icon names like `"success"`, `"next"`, `"home"`
2. **Mappings** (`freedom_ls/icons/mappings.py`): Each icon set has a dict mapping semantic names to concrete icon names
3. **Loader** (`freedom_ls/icons/loader.py`): Reads and caches Iconify JSON data: the bundled `freedom_ls/icons/data/{pkg}/icons.json`, overlaid with the same file from `SEMANTIC_ICONS_ICONIFY_DIR` when set
4. **Renderer** (`freedom_ls/icons/render.py`): Resolves semantic name + variant and renders inline SVG HTML
5. **Registry** (`freedom_ls/icons/registry.py`): Merges built-in, app and host names and resolves each name to an own SVG or a glyph
6. **Own SVG loader** (`freedom_ls/icons/svg.py`): Reads and sanitises `SEMANTIC_ICONS_SVG` files
7. **Backend** (`freedom_ls/icons/backend.py`): Entry point that supports custom backends
