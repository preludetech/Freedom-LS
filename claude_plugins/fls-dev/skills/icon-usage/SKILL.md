---
name: icon-usage
description: Icons in FreedomLS templates via `<c-icon>` and semantic names. Use when adding or changing an icon, sizing or labelling one, toggling one with Alpine, or configuring the icon set.
allowed-tools: Read, Grep, Glob
---

# Icon usage

Every icon is a `<c-icon />` Cotton component referenced by **semantic name** (`"success"`, `"next"`, `"home"`). The active icon set (Heroicons by default) resolves the semantic name to a concrete glyph, so templates stay the same when the set changes. `<c-icon>` is the only entry point: the `{% icon %}` tag is its internal implementation, and a raw Font Awesome class, hand-coded SVG or Unicode glyph bypasses the icon set entirely.

## Choosing a semantic name

The valid names are the registry's: the built-in `SEMANTIC_ICON_NAMES` in `freedom_ls/icons/semantic_names.py` (grouped by purpose) plus every name a host or app adds through `SEMANTIC_ICONS_NAMES` or `register_names`. `registered_names()` in `freedom_ls/icons/registry.py` returns the full set. Read the built-ins before choosing, and check the host's settings for more. If nothing fits, add a semantic name: see [resources/configuring-icons.md](resources/configuring-icons.md).

An icon a panel-framework template draws by a fixed name is listed in `REQUIRED_ICON_NAMES` in `checks.py` of the installed `panel_framework` package. A template inside that package draws its icons with `<c-panel-icon>`, the framework's own primitive, and never with `<c-icon>`; every other FLS template uses `<c-icon>`. FLS's wrapper `freedom_ls/base/templates/cotton/panel-icon.html` forwards `<c-panel-icon>` to `<c-icon>`, so both draw from the active icon set. `uv run manage.py check` renders each listed name through `c-panel-icon` and reports E010 for a name it cannot render and W003 for one that renders empty. Renaming or removing a semantic name in that list fails the check.

## Rendering

```html
<c-icon name="next" class="size-5 text-blue-500" />
<c-icon name="success" variant="solid" class="size-6" />

{# Name from a template variable: use :name #}
<c-icon :name="activity.icon" class="size-5" />
```

`class` replaces the component's default `size-5` rather than adding to it, so any `class` you pass carries its own size.

## Sizing

- `size-3`: inside badges
- `size-4`: lists, small UI elements
- `size-5`: buttons, most UI (the default)
- `size-6`: emphasis, e.g. modal close buttons
- `size-8`: loading spinners
- `size-12`: lightbox close
- `size-16`: hero, e.g. success/error result pages

## Accessibility

An icon is decorative by default: with no `aria_label` it renders `aria-hidden="true"`, so an icon beside a label or inside a named control adds nothing to what a screen reader says. An icon that is the only thing conveying its meaning (a yes/no mark, a status with no text beside it) takes `aria_label="Completed"` and renders as `role="img"` with that name. For an icon-only button or link, put `aria-label` on the control, not the icon. The svg carries `data-icon="<semantic name>"` for tests that need to know which icon was drawn.

## Toggling with Alpine.js

`<c-icon>` renders server-side, so toggle `x-show` on wrapper spans:

```html
<span x-show="expanded" x-cloak><c-icon name="expand" class="size-4" /></span>
<span x-show="!expanded"><c-icon name="collapse" class="size-4" /></span>
```

For a directional flip, rotate a wrapper:

```html
<span :class="sidebarOpen ? '' : 'rotate-180'">
    <c-icon name="menu_close" class="size-5" />
</span>
```

## Changing how icons render

- Switching the icon set, overriding one icon, or adding a semantic name (host or built-in): [resources/configuring-icons.md](resources/configuring-icons.md)
- Building a custom icon backend: [resources/custom-icon-backend.md](resources/custom-icon-backend.md)

The icons app's tests also run on their own; `Skill(fls-dev:testing)` gives the command. Settings are named `SEMANTIC_ICONS_*`, and the data lookup is in the configuring page.
