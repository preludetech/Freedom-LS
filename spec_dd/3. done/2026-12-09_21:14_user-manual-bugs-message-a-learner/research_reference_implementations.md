# Research: reference implementations for menus above drawers

Question: how do established implementations keep header menus above a non-modal side drawer?

Method note: written from prior knowledge of these libraries' documented behaviour. I did not re-fetch
the pages in this run. The URLs are the canonical docs. Check version-specific details (marked
"verify") against them before the plan relies on them.

## Summary

There are two ways to escape a stacking context.

1. **Portal.** Render the menu at the end of `<body>` and give it a high z-index. React libraries do this (Radix, Headless UI, Polaris, Primer's older Overlay). It still races other z-indexes, and it needs JavaScript to move nodes.
2. **Top layer.** Use `popover` or `<dialog>.showModal()`. The browser paints the element above all page content, whatever its ancestors' z-index or `overflow`. No portal is needed, and the element stays where it is in the DOM. This is the direction the platform and newer libraries are moving (Primer, Basecoat, Flowbite 2.x/3.x partly, daisyUI 5 dropdown and popover). It fits server-rendered HTML best.

The chosen fix (Popover API for header dropdowns) matches the modern consensus. Two caveats come up repeatedly.

- A top-layer element is ordered by when it entered the top layer. A later popover paints over an earlier one. If the drawer is itself a popover or a modal `<dialog>`, the header menu must open after it, or it will sit below it. A drawer that is plain `position: fixed` with a z-index is always below any top-layer element.
- A top-layer element is positioned relative to the viewport, not its trigger. Anchoring needs CSS anchor positioning, JS (Floating UI), or a fixed position computed by hand.

## Per-implementation notes

### Open UI / HTML spec (Popover API)
- Escape: top layer. `popover="auto"` and `popover="manual"` both go there.
- Dismissal: `auto` gives light dismiss (outside click, Esc) and closes other auto popovers that are not ancestors. Opening one header menu therefore closes another. `manual` gives neither.
- Focus: `auto` popovers do not trap focus. `popovertarget` buttons give implicit invoker/aria wiring. Focus returns to the invoker on close (verify per browser). Use `autofocus` on an inner element to move focus in.
- Positioning: none built in. The popover is `position: fixed` and centred by the UA stylesheet (`inset: 0; margin: auto`), so it needs `inset`/`margin` overrides. Use CSS anchor positioning (`anchor-name`, `position-anchor`, `position-area`, `position-try-fallbacks`) or `popover` + JS.
- Phone: no behaviour built in. Use a media query to make the popover a full-width sheet (`inset: 0 0 auto 0; width: 100%`).
- Support: Popover API is Baseline widely available since 2025. CSS anchor positioning is Chromium and Safari 26. Firefox shipped it later (verify the status before dropping the polyfill).
- Gotcha: light dismiss in `auto` mode would close a header menu when the user clicks the drawer. That is fine for a menu. It would be wrong for the drawer, so do not make the drawer an `auto` popover.
- URLs: https://developer.mozilla.org/en-US/docs/Web/API/Popover_API , https://open-ui.org/components/popover.research.explainer/ , https://html.spec.whatwg.org/multipage/popover.html

### GitHub Primer (Overlay, AnchoredOverlay, Popover migration)
- Primer React `AnchoredOverlay` historically used a portal (`Portal`, a root with z-index) plus its own positioning hook (`useAnchoredPosition`, Floating-UI-like). Primer has been moving `Overlay` and `ActionMenu` toward the native `popover` attribute and top layer. Primer ViewComponents (server-rendered Rails) `Primer::Alpha::Overlay` and `ActionMenu` use `popover` and the `anchored-position` web component (`@primer/behaviors`) to set `top`/`left` in JS.
- Escape: top layer in the newer path. Portal with z-index in the older path.
- Positioning: JS `getAnchoredPosition` with side/align and flip. Not CSS anchor yet (verify).
- Dismissal: native light dismiss for `auto` popovers. Esc closes. Focus returns to the invoker.
- Phone: Primer's "responsive variants" turn menus into bottom sheets under a narrow breakpoint (`variant={{narrow: 'fullscreen'|'anchored'}}`, `ActionMenu`).
- Relevance: the best server-rendered precedent. It is `popover` plus a small positioning script, no framework needed.
- URLs: https://primer.style/product/components/action-menu/ , https://primer.style/product/components/anchored-overlay/ , https://github.com/primer/behaviors , https://github.blog/engineering/user-experience/ (search "popover" for the migration write-ups)

### Shopify Polaris (Popover)
- Escape: portal (`PortalsManager`, container appended to body, z-index tokens). React only.
- Positioning: own JS (`PositionedOverlay`), with flip when it overflows.
- Dismissal: outside click, Esc, `onClose`. Focus is managed by the component.
- Phone: the Polaris popover can render full width on small screens (`fullWidth`), and Admin switches to sheets.
- Relevance: the z-index token ladder is a useful idea (one documented scale). Not directly usable with Alpine.
- URL: https://polaris-react.shopify.com/components/overlays/popover

### Radix UI / shadcn/ui (Popover, DropdownMenu)
- Escape: `<Portal>` to `document.body` by default. `Popper` uses Floating UI. z-index must beat the other layers. shadcn uses `z-50` on content.
- Positioning: Floating UI (`side`, `align`, `collisionPadding`, flip and shift, `avoidCollisions`).
- Dismissal: `DismissableLayer` handles outside pointer, focus outside, Esc. It tracks layers in a stack, so nested layers dismiss in order.
- Focus: `FocusScope` for modal menus. Return to the trigger on close. `modal={false}` for non-modal popovers.
- Phone: no built-in sheet. shadcn pairs `Drawer`/`Sheet` for mobile and Popover for desktop.
- Relevance: shows the portal pattern and the layer-stack idea. React only. Its documented bug class is the same as ours (a menu under a sheet when z-index disagrees).
- URLs: https://www.radix-ui.com/primitives/docs/components/popover , https://www.radix-ui.com/primitives/docs/components/dropdown-menu , https://ui.shadcn.com/docs/components/popover

### Headless UI (Popover, Menu)
- Escape: `Portal` is available. Since v2 the `anchor` prop positions through Floating UI and portals the panel to the body. Panels are plain elements with no top layer.
- Dismissal: outside click, Esc, focus leaving the panel (`Popover`) or item selection (`Menu`).
- Focus: `Menu` uses roving focus on items. `Popover` uses Tab flow, with an optional `focus` prop.
- Phone: none built in.
- Relevance: the API shape (button + panel, `anchor="bottom end"`) is a good model for an Alpine wrapper. React/Vue only.
- URL: https://headlessui.com/react/popover , https://headlessui.com/react/menu

### Floating UI
- Not a renderer. It computes coordinates (`computePosition`, `flip`, `shift`, `offset`, `size`, `autoUpdate`). It documents both approaches: portal (`FloatingPortal`) or top layer (works with `popover`; use `strategy: 'fixed'` or let the popover be fixed).
- Top layer guidance: with a top-layer element the containing block is the viewport, so use `strategy: 'fixed'` and no offset-parent maths. A top-layer element's ancestors' `transform` or `overflow` no longer matter.
- Phone: `size()` middleware limits the max height to the available viewport space. Apply a media query for full-width sheets yourself.
- Relevance: the JS fallback when CSS anchor positioning is missing. It is framework-agnostic vanilla JS.
- URLs: https://floating-ui.com/docs/computePosition , https://floating-ui.com/docs/popover , https://floating-ui.com/docs/platform

### Alpine.js `x-anchor` (Anchor plugin)
- Built on Floating UI. `x-anchor.bottom-end="$refs.button"` sets `top`/`left` and `position: absolute`. Modifiers: `.offset.N`, `.no-style`.
- Escape: none by itself. Alpine docs say use `x-teleport="body"` to move the element out of the stacking context. `x-teleport` is the Alpine portal.
- Top layer fit: `x-anchor` combined with `popover` works. Use `.no-style` to avoid `position: absolute` fighting `position: fixed`, or set the style yourself. Alpine's `x-anchor` writes the position as inline style (verify the exact property set in the installed version).
- Dismissal: `@click.outside`, `@keydown.escape.window`. With a native `popover="auto"`, the browser does this and Alpine only mirrors state (`@toggle` event with `$event.newState`).
- Focus: `x-trap` (Focus plugin) for modals. Not needed for a non-modal menu.
- Relevance: the closest to our stack. Pattern: native popover for layer and dismissal, Alpine for state and anchoring.
- URLs: https://alpinejs.dev/plugins/anchor , https://alpinejs.dev/directives/teleport , https://alpinejs.dev/plugins/focus

### Basecoat UI (shadcn for plain HTML + Tailwind)
- Dropdown menu, popover and select are plain HTML with a tiny vanilla JS file. They use `aria-expanded` with `data-popover`, an absolutely positioned content element. In current versions they position with CSS and a small amount of JS and do not use the top layer (verify). Escape is by z-index (`z-50`).
- Dismissal: JS outside click and Esc. Focus: roving through `role="menuitem"`.
- Phone: none.
- Relevance: a server-rendered Tailwind reference for markup and ARIA, but not a top-layer solution.
- URL: https://basecoatui.com/components/dropdown-menu/ , https://basecoatui.com/components/popover/

### daisyUI
- v5 offers `dropdown` in three flavours: `<details>`, focus-based (`tabindex`), and Popover API with CSS anchor positioning (`popover` + `anchor-name` / `position-anchor` classes). The Popover flavour is documented as the top-layer option, and it notes the browser support limits of anchor positioning.
- Dismissal: native light dismiss. Focus: native popover behaviour.
- Phone: none. Do it with Tailwind breakpoints.
- Relevance: a Tailwind-class-level example of `popover` with `anchor-name`, with a documented fallback. This is the closest to the "no JS" version of the chosen fix.
- URL: https://daisyui.com/components/dropdown/ , https://daisyui.com/components/popover/ (verify exact page names)

### Flowbite
- Dropdown and Popover use `data-dropdown-toggle` and Floating UI (Popper in older versions) with absolute positioning, no top layer. Escape by z-index (`z-10` default, raise it per case). Dismissal: outside click, Esc, configurable. Phone: none.
- Relevance: a cautionary example of the z-index approach. Its issue tracker has many "dropdown behind modal/sidebar" reports.
- URL: https://flowbite.com/docs/components/dropdowns/ , https://flowbite.com/docs/components/popovers/

### OddBird CSS anchor positioning polyfill
- `@oddbird/css-anchor-positioning` reads `anchor-name`, `position-anchor`, `position-area`, `anchor()` from stylesheets and rewrites them to computed positions (it uses Floating UI's `autoUpdate`). It supports popovers in the top layer. Not all features are covered: `position-try-fallbacks` support is partial. Stylesheets need to be same-origin or fetchable. It adds a script and a CSP concern. Dynamically inserted HTMX content needs a re-run of the polyfill (`polyfill()` call after swap). Check the README for the current limits.
- Use it only if the supported-browser list needs Firefox versions without anchor support. It is a cost to weigh against the simpler "fixed popover with a few lines of JS" route.
- URLs: https://github.com/oddbird/css-anchor-positioning , https://anchor-positioning.oddbird.net/

## Cross-cutting comparison

| Implementation | Escape method | Positioning | Dismissal | Phone layout |
|---|---|---|---|---|
| Native Popover API | top layer | none (anchor CSS or JS) | light dismiss (`auto`), Esc | media query |
| Primer (new) | top layer | JS anchored-position | native | narrow variants (sheet) |
| Polaris | portal | JS | outside, Esc | full width option |
| Radix/shadcn | portal | Floating UI | DismissableLayer stack | separate Drawer |
| Headless UI | portal (v2 `anchor`) | Floating UI | outside, Esc, blur | none |
| Alpine x-anchor | `x-teleport` or popover | Floating UI | `@click.outside` or native | none |
| Basecoat | z-index | CSS/JS | JS | none |
| daisyUI 5 | popover variant: top layer | CSS anchor | native | none |
| Flowbite | z-index | Floating UI | JS | none |

## Implications for this spec

1. Native `popover="auto"` on each header panel is the standard modern pattern. It gives top-layer painting, outside-click and Esc dismissal, and one-open-at-a-time among the header menus, with no z-index race against the quick view.
2. The quick view must not be in the top layer ahead of the menu. If it stays a `position: fixed` element at z-index 40, any popover opened after or before it still wins. Do not convert the drawer to a popover or modal dialog without re-checking the order.
3. Positioning is the real work. Options, from least to most code: (a) CSS anchor positioning with `position-area` (daisyUI approach), needing a fallback for older Firefox; (b) Alpine `x-anchor` (Floating UI) with `.no-style` or a fixed strategy; (c) hand-set `position: fixed; top: <header height>; right: <gap>` since header menus always sit at the header's right edge. Option (c) is simplest and needs no anchor library. It suits fixed header dropdowns, because the header height is known.
4. HTMX: if a panel's body is swapped in by HTMX, load into the popover's inner content and leave the popover element alone. Do not swap the popover element itself, or its open state is lost.
5. Phone: do what Primer's narrow variants do. Under the `sm` breakpoint, make the popover a full-width sheet hung from the header (`inset-inline: 0`, `max-height` from the viewport). Keep it in the top layer so the quick view, which goes full screen on phones, cannot cover it.
6. State mirroring: if Alpine tracks `open` (for the icon's active style or `aria-expanded`), listen to the `toggle` event rather than keeping a separate boolean. Otherwise the light-dismiss closes the popover without Alpine knowing.
7. Test: Playwright can assert `:popover-open` and compare `document.elementFromPoint` at the **See all messages** link to confirm the panel is on top with the quick view open.

status: ok
