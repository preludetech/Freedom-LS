# Research: reference implementations of host-extensible icon registries

Topic `reference_implementations`. Complements `research_comparable_icon_packages.md` (not repeated). Sources were fetched as documentation or source summaries. Where a fetch returned 404/403 or a summary left something out, it is marked "not verified".

## Recommendation

1. **Use Django admin's `register` shape for the app registry**: one explicit call in `AppConfig.ready()`, collisions raise a dedicated exception (`AlreadyRegisteredIcon`-style, with a message naming the existing owner), and the same condition is also surfaced by `manage.py check`. Do not copy Wagtail, which never detects collisions.
2. **Keep one merged, process-cached registry built after apps are ready**, as Wagtail does with `lru_cache` on `get_icons()`. Add a content hash only if the app ever serves a sprite. Tests invalidate it via `setting_changed` (the existing `cache_clear()` pattern).
3. **Resolve the three layers in a fixed order** (host, then apps, then built-ins). This ordering is the project's own: no reference has a host-wins-over-app layering. Wagtail is flat and last-writer-ambiguous, and Django admin is first-come with an error.
4. **Locate a host SVG through `staticfiles` finders** (`find()` or `findstatic`-equivalent), as django-includecontents does. Wagtail uses template paths, which is a worse fit: it needs the template engine, and it does `str.replace` on markup.
5. **Parse and sanitise an own SVG with a real XML parser, once, at registry build.** Strip width, height, class, id, namespaced editor attributes, comments and metadata (includecontents list). Add an allowlist or script/event-handler rejection, which neither includecontents nor Wagtail does (Wagtail does no parsing at all). Here the existing safety check supplies that.
6. **Model a custom set as an Iconify-format JSON plus a name-to-glyph mapping, and validate it in the strictness style of `validateIconSet`.** The structure must be sound, each icon needs a string `body`, each alias needs a `parent` that exists, and the first problem is named. Run it in `check` with no auto-fix: a `fix: true` mode that silently deletes entries contradicts "loud, never silent".
7. **Resolve aliases with the `getIconData` algorithm** if custom sets may carry Iconify `aliases`: direct icon first, else walk the parent chain, merge child over parent, then top-level defaults, return `None` when missing, and guard against cycles. Cycle handling is not verified in the source I could read, so add an explicit guard.
8. **Treat an unknown name as an error at render.** Most references return null or empty (`getIconData` returns `null`, includecontents returns an empty string, astro-icon renders a fallback box). That is exactly what the idea file rejects. Take their "fail at build" half only, which here is Django checks.

## Per-reference findings

### Wagtail `register_icons` hook
Source: `wagtail/admin/icons.py` (https://github.com/wagtail/wagtail/blob/main/wagtail/admin/icons.py).

- **Call shape:** a hook function takes the running list and returns it.
  ```python
  @hooks.register("register_icons")
  def register_my_icons(icons):
      icons.append("myapp/icons/rocket.svg")
      return icons
  ```
- **Data shape:** a list of template paths. Each is `render_to_string`'d. The icon's id is the file name stem, derived from the template.
- **Build:** `xmlns` is removed and `svg` replaced with `symbol` by plain string replace, and comments are stripped by regex. The result is concatenated into one sprite template. No parsing, no validation, no script stripping. Icons are trusted code.
- **Collisions:** none detected. The list is sorted and not deduplicated, so a duplicate id gives two `<symbol>`s with the same id and the browser picks one. A host can override a built-in only by this accident.
- **Unknown names:** a missing symbol reference simply renders nothing in the browser. There is no server-side check.
- **Caching:** `get_icons()` is `lru_cache(maxsize=None)`, so it is process-lifetime. A SHA-1 prefix of the sprite goes in the URL as `?h=` for browser cache busting. Changes need a restart.
- **Takeaway:** the cheapest possible design, and the evidence for why this spec needs explicit collision rules.

### Django admin `AdminSite.register`
Source: `django/contrib/admin/sites.py` (https://github.com/django/django/blob/main/django/contrib/admin/sites.py).

- **Call shape:** `site.register(model_or_iterable, admin_class=None, **options)` accepts one or many. `unregister()` and `get_model_admin()` raise `NotRegistered`. `is_registered()` is the shared lookup.
- **Collisions:** `if self.is_registered(model): raise AlreadyRegistered(msg)` before anything is stored. The message names the existing owner (`"already registered with <class>"` or `in app <label>`). Other guards raise `ImproperlyConfigured` (abstract or composite-pk models). Swapped models are silently skipped.
- **Timing:** registration happens in `admin.py`, loaded by `autodiscover()` from `AdminConfig.ready()`. The error is therefore at startup, not at request.
- **Takeaway:** the model for "an app may not shadow a built-in or another app's name". A deliberate override is an explicit `unregister` first. Here the host's settings layer plays that role, so no `unregister` is needed.

### django-includecontents icons
Docs: https://smileychris.github.io/django-includecontents/3.1/icons. I could not fetch the repo source, so the implementation detail below comes from the docs only.

- **Config shape:** `INCLUDECONTENTS_ICONS["icons"]` is a list. Entries are Iconify ids (`"tabler:home"`) or local SVG paths. A tuple `("nav", "tabler:navigation")` sets the component name, which gives `<icon:nav>`. Without a tuple the name derives from the Iconify name after the colon, or the SVG filename.
- **Local SVG lookup:** Django `staticfiles` finders. Files must sit in `STATICFILES_DIRS` or an app's `static/`. An `IconSpriteFinder` must be first in `STATICFILES_FINDERS` so source SVGs are not also served individually. Debugging: `python manage.py findstatic icons/logo.svg`.
- **Sanitising:** done when added to the sprite. Metadata, comments and editor elements are removed. `width`, `height`, `x`, `y`, `class`, `id` are stripped, and so are namespaced attributes (`inkscape:*`, `sodipodi:*`). `style` is kept only when it contains CSS variables. Drawing elements, `defs`, gradients and filters are kept. Whether scripts or event handlers are removed is not stated (not verified).
- **Build check:** no dedicated command is documented. "Strict validation" fails the build on a missing icon.
- **Unknown names:** `as`-variable form renders an empty string rather than broken HTML.
- **Collisions:** only "custom names avoid conflicts" is documented. No detection rule was found.
- **Caching:** only the Iconify API fetch is cached. It is one JSON file per icon under `api_cache_root`, read back from static via `api_cache_static_path`, with `cache_timeout`. Local SVG caching is not documented.
- **Takeaway:** copy the finder lookup and the stripped attribute list. Do not copy the silent empty string.

### Iconify `@iconify/utils`
Sources: `icon-set/get-icon.ts` (summary of `getIconData`) and `icon-set/validate.ts` (https://github.com/iconify/iconify/tree/main/packages/utils/src). The first fetch URL I tried (`icon/get-icon.ts`) was a 404, the second one worked.

- **`getIconData(data: IconifyJSON, name: string): ExtendedIconifyIcon | null`:** if `data.icons[name]` exists, merge with defaults. Otherwise `getIconsTree(data, [name])[name]` yields the alias parent chain. The result is the icon or alias for `name`, merged over each tree entry in order, merged over top-level defaults. Returns `null` if absent. Cycle protection lives in `getIconsTree`, which I could not read.
- **`validateIconSet(obj: unknown, options?: {fix?, prefix?, provider?}): IconifyJSON`:**
  - Always throws on a non-object, a missing `icons` object, an empty or missing prefix, no icons and no `not_found`, or an icon without a string `body` or an alias without a string `parent`.
  - With `fix: true` it deletes bad entries (invalid names, non-array `not_found`, bad `chars` entries, unknown or wrong-typed icon properties). Otherwise it throws.
  - It returns the same, possibly mutated, object. It throws on the first problem found.
  - It does not check that an alias's parent exists, or that the set's glyph names are covered by any consumer mapping. That is the "every mapped glyph exists" check this spec already plans, and it stays ours.
- **Custom collections:** a host's own set is simply an `IconifyJSON` object, `{prefix, icons: {name: {body, width?, height?}}, aliases?, width?, height?}`. This matches `research_icon_data_distribution.md`'s stored shape. `addCollection` itself (in `@iconify/iconify`, not utils) was not fetched.
- **Takeaway:** use the data shape unchanged, and borrow the validation order and "first error, named" messages. Skip `fix`.

### unplugin-icons custom collections
Source: https://github.com/unplugin/unplugin-icons README (fetched through its raw copy).

- **Declaration:** `Icons({ customCollections: { name: <loader> } })`. A loader is an object `{icon: '<svg>…</svg>'}`, an object of lazy functions (`() => fs.readFile(...)`), or a function `(iconName) => svgString`. A helper `FileSystemIconLoader(dir, transform?)` maps every `.svg` in a directory to an icon named by file. `ExternalPackageIconLoader(pkg)` loads a package's `icons.json` in IconifyJSON form. `transform(svg, collection, icon)` rewrites each custom SVG (e.g. adds `fill="currentColor"`).
- **Use:** `~icons/{collection}/{icon}`. Auto-import needs collection names listed again in `IconResolver`.
- **Unknown names and caching:** not documented. File loaders are lazy, and HMR picks up changed files in dev.
- **Takeaway:** supports offering both "a directory" and "an Iconify JSON" as two declared forms. One transform hook on custom SVGs is a precedent for the sanitising step.

### astro-icon
Sources: https://github.com/natemoo-re/astro-icon, README at https://cdn.jsdelivr.net/npm/astro-icon@1.2.0/README.md.

- **Declaration:** convention over configuration. Local SVGs live in `src/icons/` (change with `iconDir`) and are referenced by file name, with a subfolder prefix for nested files. The `include` option only filters bundled Iconify sets, and does not apply to local files as far as I can tell.
- **Sanitising:** local SVGs are optimised with `svgo` (`svgoOptions` to customise).
- **Unknown names:** the README is silent. Issues report a fallback black box. A new SVG in a subfolder needs a dev-server restart, so the file list is read once at start.
- **Takeaway:** the cautionary example. A silent fallback box and a restart-only cache are what this spec rules out.

### django-cotton and django-components
Not fetched. Neither is an icon registry. Both register components by file discovery (cotton from the templates directory, django-components via `ComponentRegistry` with a duplicate-name error). Nothing here changes the recommendation.

## Comparison

| Reference | Add call | Data shape | Collision | Unknown name | Cache |
|---|---|---|---|---|---|
| Wagtail | hook returns list | list of template paths | none (duplicate symbol ids) | silent blank in browser | `lru_cache`, hash in URL |
| Django admin | `site.register(...)` in `ready()` | model to admin instance | `AlreadyRegistered` | `NotRegistered` | the registry dict |
| includecontents | settings list, tuple aliases | Iconify id or file path | undocumented | empty string; strict build fails | Iconify files on disk |
| Iconify utils | n/a (JSON object) | `IconifyJSON` | n/a | `null` | caller's |
| unplugin-icons | `customCollections` dict | svg string, lazy fn, dir loader, JSON | n/a | undocumented | lazy, HMR |
| astro-icon | folder convention, `iconDir` | files on disk | n/a | fallback box | read at start |

## How this feeds the open questions in the idea file

- **SVG location:** staticfiles finders (includecontents precedent, `findstatic` as the debugging tool).
- **Where the parsed SVG is cached:** in the merged registry, built once, with the same invalidation hook as the backend cache. No Wagtail-style process-lifetime-only cache without a test hook.
- **Registry API:** a `register(names, *, app_label)`-style call, `site.register`-shaped, raising on collision. A declarative module-level form has no reference in these systems except settings-as-data, so it can be left out.
- **Custom set shape:** Iconify JSON as is, referenced by path or by a dotted module attribute, with a mapping dict. Run a `validateIconSet`-like structural check first, then the project's glyph-coverage checks.
- **Check IDs:** the Django admin precedent is for registration collisions to raise at `ready()` and also to be reported as a check. Both must use the same underlying test.

## References

- https://github.com/wagtail/wagtail/blob/main/wagtail/admin/icons.py
- https://github.com/django/django/blob/main/django/contrib/admin/sites.py
- https://smileychris.github.io/django-includecontents/3.1/icons
- https://github.com/iconify/iconify/tree/main/packages/utils/src (`icon-set/get-icon.ts`, `icon-set/validate.ts`)
- https://github.com/unplugin/unplugin-icons
- https://github.com/natemoo-re/astro-icon
- https://cdn.jsdelivr.net/npm/astro-icon@1.2.0/README.md

status: ok
