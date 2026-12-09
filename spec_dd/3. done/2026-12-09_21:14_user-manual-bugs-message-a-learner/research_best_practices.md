# Research: best practices for header dropdowns in the top layer (Popover API)

Topic: `best_practices`. Written from knowledge of the specs and MDN/web.dev/APG material, not a fresh crawl. Items marked **verify** should be checked against the live reference before the spec relies on them. Browser-support claims are as understood at the 2026-12-09 knowledge horizon.

Context: the educator quick view is a non-modal `<dialog>` opened with `show()`, z-index 40, deliberately above the sticky header (z-index 30). The Messages panel is inside the header, so it is trapped under the quick view. The chosen fix is to render header dropdowns as popovers in the top layer and leave the quick view open.

## 1. Why the top layer fixes this

- The top layer is a browser-managed layer above the whole document. Its elements paint above everything in normal flow, whatever their z-index or their ancestors' stacking contexts. It also escapes `overflow: hidden` clipping from ancestors. (MDN: Top layer)
- A `<dialog>` opened with `show()` is **not** in the top layer. Only `showModal()` puts a dialog there. So a popover shown while the quick view is open always paints above it, with no z-index race. This matches the chosen fix.
- Within the top layer, the element added last paints on top. This matters only if the drawer is ever changed to `showModal()` (see section 6).
- Stacking-context pitfalls the top layer removes: a parent with `position` plus `z-index`, `transform`, `filter`, `opacity < 1` or `isolation` traps its children's z-index. The sticky header (z-index 30) is exactly such a trap. Popovers need no `z-index` and no `x-teleport` to `<body>`.
- Pitfall that remains: the popover's DOM position still matters for tab order, for ancestor-aware light dismiss and for inherited CSS (fonts, colour, CSS custom properties). Cascade inheritance still follows the DOM tree even though painting does not.

## 2. Popover API essentials

- Markup: `<button popovertarget="messages-panel">` plus `<div id="messages-panel" popover>`. No JavaScript is required for open and close. `popovertargetaction="toggle|show|hide"` is available. JS API: `showPopover()`, `hidePopover()`, `togglePopover()`, and the `beforetoggle` and `toggle` events (both carry `oldState` and `newState`).
- Support: Baseline widely available since about 2024 (Chrome/Edge 114, Safari 17, Firefox 125). No polyfill is needed for an evergreen-only FLS. Check caniuse "Popover API". (**verify** the exact "widely available" label.)
- `popover="auto"` (the default for a bare `popover` attribute):
  - Light dismiss: a click outside, or Escape, closes it.
  - Opening one auto popover closes other unrelated auto popovers. This is the behaviour wanted for a header with Messages, Notifications and Account menus: only one is open at a time, with no Alpine bookkeeping.
  - Ancestor-aware: a popover opened from inside another popover does not close its parent.
  - Focus returns to the previously focused element (normally the invoker) when it closes via Escape or toggle.
- `popover="manual"`: no light dismiss, no Escape, no auto-closing of others. Use it only for toasts or pinned panels. It is wrong for menus.
- `popover="hint"` (newer, used with hover or interest triggers) is for tooltips. Not relevant here.
- Open popovers get the `:popover-open` pseudo-class. The UA stylesheet hides non-open popovers with `display: none`.
- Light-dismiss clicks that land on the open quick view (a non-modal dialog) close the popover and still deliver the click to the quick view. That is the expected, desirable behaviour.
- Tailwind: v4's `open:` variant also matches `:popover-open` (**verify** the exact v4 minor version). Otherwise use an arbitrary variant such as `[&:popover-open]:flex`.

### Popover UA styles to reset
A popover gets `position: fixed; inset: 0; margin: auto; border; padding; background: Canvas; color: CanvasText; overflow: auto; width/height: fit-content`. Without resetting these, it renders centred in the viewport. Set `margin: 0` and `inset: auto`, or use anchor positioning, plus your own background, border and shadow classes. Setting `display: flex` or `display: block` unconditionally on the popover defeats the `display: none` hiding. Scope `display` to `:popover-open`. This is a common bug.

### Animation
Use `@starting-style` plus `transition-behavior: allow-discrete` on `display` and `overlay`. This is optional and not needed for the bug fix.

## 3. Positioning relative to the trigger

- CSS anchor positioning: `anchor-name: --msg-btn` on the trigger, `position-anchor: --msg-btn` on the popover, then `position-area: bottom span-left` (or `top: anchor(bottom)` / `right: anchor(right)`), plus `position-try-fallbacks: flip-block, flip-inline` for viewport collisions. A popover with an invoker also gets an implicit anchor (**verify** support for implicit-anchor `anchor()` use without `anchor-name`; naming the anchor explicitly is safest).
- Support: Chrome/Edge 125 (2024), Safari 26 (2025), Firefox 147 (early 2026). By late 2026 this should be Baseline "newly available". (**verify** on caniuse "CSS Anchor Positioning" and MDN browser-compat.) Because FLS targets evergreen browsers, native anchor positioning is a reasonable primary choice. Add an `@supports (anchor-name: --x)` guard if older browsers matter.
- Anchor names are document-scoped unless `anchor-scope` is used. Header menus are single instances, so unique names (`--header-messages`, `--header-account`) are fine. If a name is repeated, the last one wins.
- Fallback if anchor positioning is unavailable or unwanted:
  - A small JS handler on `beforetoggle` or `toggle` that reads `trigger.getBoundingClientRect()` and sets `top` and `right` on the popover. Top-layer popovers are `position: fixed` relative to the viewport, so viewport coordinates apply directly with no scroll offset.
  - Or Floating UI `computePosition` with `strategy: 'fixed'`.
  - Reposition on window resize and scroll while open, or close on scroll.
- The sticky header means the trigger does not scroll away, so a fixed-position popover stays aligned in practice.

## 4. Using popovers with Alpine.js

- Do not mix `x-show` with `popover`. `x-show` toggles inline `display`, which fights the UA `display: none` rule and the browser's own state. The result is a popover that is "visible" but not in the top layer, or one that is stuck open. Also avoid `x-transition` on the same element.
- Recommended split: the browser owns open/closed state (`popovertarget`, light dismiss, Escape). Alpine is used only to react to it:
  - `@toggle="open = $event.newState === 'open'"` on the popover. `toggle` does not bubble, so attach it on the popover element itself.
  - Use Alpine state for things like the trigger's icon or an unread-badge style, not for visibility.
  - For programmatic control from Alpine: `$refs.panel.showPopover()` / `.hidePopover()`.
- Alpine's `x-anchor` plugin (Floating UI) is the JS positioning option. It positions with `position: absolute` by default; in the top layer a popover is `position: fixed`, so check that the plugin's strategy suits it before adopting. Native CSS anchor positioning avoids the plugin and the extra dependency. (**verify** x-anchor's default strategy in the installed Alpine version.)
- `x-teleport="body"` is an alternative that escapes the header's stacking context, but it still races on z-index with the drawer. It is not a fix for this bug, and the popover is the correct tool.
- Existing Alpine dropdowns in the header must be converted to a single consistent pattern, so that a future dropdown copies it. Candidate: a shared Cotton component (for example `<c-header-popover>`) wrapping trigger plus popover, which keeps the ARIA and positioning in one place (project rule: avoid repeating code).
- HTMX: lazy-load content when opened with `hx-get` and `hx-trigger="toggle[newState=='open']"` on the popover. Swapping content inside the popover keeps it open. Avoid swapping the popover element itself with `outerHTML`, which closes it and loses top-layer state.
- Alpine and HTMX re-initialisation: if the popover is inside an `hx-swap`ped region, a re-render resets popover state. Keep header popovers outside swapped targets.

## 5. Accessibility

- Choose semantics by content, per WAI-ARIA APG:
  - A Messages panel containing a list of conversations plus a "See all messages" link is a **disclosure** (a button that shows and hides a region of links), not an ARIA `menu`. APG warns that `role="menu"` and `menuitem` imply application-style menus with arrow-key navigation and a roving focus contract. Using them on a list of links misleads screen reader users.
  - The account menu (Profile, Sign out) is also normally a disclosure of links, as in APG's "Disclosure Navigation Menu" example. Use `role="menu"` only if you implement the full Menu Button keyboard model (Arrow keys, Home/End, type-ahead). That is more work and not needed.
- `popovertarget` gives the invoker an implicit expanded/collapsed state and a relationship to the popover in the accessibility tree. Browsers expose this natively, so adding `aria-expanded` by hand is redundant and can drift out of sync. If Alpine or other code also toggles the popover, keep any explicit `aria-expanded` in sync via `toggle`. Prefer not to maintain both. (**verify** current accessibility-tree mapping in the target screen readers, since this was still being refined.)
- `aria-controls` has poor screen-reader support; include it only as a harmless hint, not as the mechanism.
- Give the invoker an accessible name (`aria-label="Messages"`) for icon-only buttons, and put an unread count in the name or in a visually hidden span.
- Give the popover an accessible name if it is a region: `aria-label="Messages"`, optionally `role="region"` (avoid `role="dialog"` unless it behaves as one).
- Focus management:
  - Opening via `popovertarget` does not move focus unless an element inside has `autofocus`. For a disclosure, leaving focus on the invoker is acceptable. The next Tab should enter the panel. Chromium supplies a focus-navigation relationship from the invoker to its popover, but keeping the popover **immediately after its invoker in the DOM** is the portable way to guarantee a sensible Tab order. (**verify** across browsers.)
  - Escape closes the popover and returns focus to the invoker.
  - Light dismiss by clicking elsewhere does not force focus back.
  - Tabbing past the last link: with popover="auto" focus leaves the popover; focus does not close it in all browsers. Consider closing on `focusout` leaving the popover only if QA shows stale open panels.
- Forced-colours and reduced-motion: keep a visible border on the panel, because box-shadow alone is dropped in forced colours.

## 6. Interaction with the non-modal dialog and Escape

- Non-modal `<dialog>` via `show()`: not in the top layer, not inert-making, and it does not close on Escape by default (only modal dialogs get the close-request behaviour). The drawer therefore currently closes only via its own handlers. (**verify** against the FLS drawer implementation, which was not read for this topic.)
- Escape ordering: popovers and modal dialogs use "close watchers". Escape closes the most recently opened watcher first. With a popover open over the drawer, Escape closes the popover only. The `keydown` event still bubbles to the document, so a drawer `@keydown.escape.window` handler would close the drawer **as well**. Fix by scoping the drawer's Escape handler to the drawer (`.self` or an element-level listener), or by checking `document.querySelector(':popover-open')` and ignoring the event. This is the main interaction risk to test.
- Light-dismiss clicks on the drawer: the first click outside the popover closes it and is still delivered to the drawer. Auto-popover light dismiss does not swallow the click. Check no accidental action (for example a click on a message bubble) fires. A user who dismisses by clicking a drawer control gets both effects. That is normal for popovers.
- If the drawer is ever changed to `showModal()`: the drawer joins the top layer and makes everything outside it inert, including header popovers. A header popover is then unreachable while the drawer is open (unless the popover is inside the dialog). The current `show()` decision is exactly what keeps the header usable, so the spec should state that the drawer must stay non-modal.
- A popover opened from inside the drawer (if any future one is) would be ancestor-linked to it and should work.
- Nesting an `auto` popover does not close an open non-modal dialog. The two are independent, which is the requirement: "leaving the drawer open".

## 7. Testing guidance (Playwright, pytest)

- Assert on state, not pixels: `locator.evaluate("el => el.matches(':popover-open')")`.
- Reproduce the bug at 1280x800: open the quick view, click the Messages invoker, then click **See all messages** and assert navigation. Playwright's actionability check fails with "element intercepts pointer events" if something still covers it, which makes it a good regression test.
- Add a test per header menu (Messages, notifications, account) with the drawer open, as the answers file requires.
- Test Escape: with both open, Escape closes only the popover and the drawer stays open.
- Test keyboard: Tab from the invoker reaches the first link in the panel.
- Light-dismiss: click on the drawer closes the popover.

## 8. Recommended approach summary

1. Convert every header dropdown to `popover="auto"` plus `popovertarget` invokers. Drop `x-show` and z-index hacks for these.
2. Position with CSS anchor positioning (`anchor-name`, `position-anchor`, `position-area`, `position-try-fallbacks`), with a small JS fallback only if needed. Reset UA popover styles (`margin`, `inset`, `border`, `background`).
3. Use disclosure semantics (plain buttons and links), not `role="menu"`.
4. Keep Alpine only for reacting to `toggle`, not for open state. Keep the popover adjacent to its invoker in the DOM.
5. Scope the drawer's Escape handling so Escape closes only the popover first.
6. Put the pattern in one shared Cotton component so all header menus behave the same.
7. Keep the drawer non-modal.

## References

- MDN, Popover API: https://developer.mozilla.org/en-US/docs/Web/API/Popover_API
- MDN, Using the Popover API: https://developer.mozilla.org/en-US/docs/Web/API/Popover_API/Using
- MDN, `popover` global attribute: https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Global_attributes/popover
- MDN, Top layer: https://developer.mozilla.org/en-US/docs/Glossary/Top_layer
- MDN, `:popover-open`: https://developer.mozilla.org/en-US/docs/Web/CSS/:popover-open
- MDN, `<dialog>` (show vs showModal): https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/dialog
- MDN, CSS anchor positioning: https://developer.mozilla.org/en-US/docs/Web/CSS/CSS_anchor_positioning
- MDN, Using CSS anchor positioning: https://developer.mozilla.org/en-US/docs/Web/CSS/CSS_anchor_positioning/Using
- web.dev, The Popover API: https://web.dev/blog/popover-api
- Chrome for Developers, CSS anchor positioning: https://developer.chrome.com/docs/css-ui/anchor-positioning-api
- Chrome for Developers, Popover API: https://developer.chrome.com/blog/introducing-popover-api
- Open UI, Popover explainer: https://open-ui.org/components/popover.research/
- WHATWG HTML, Popover API: https://html.spec.whatwg.org/multipage/popover.html
- WHATWG HTML, Close requests and close watchers: https://html.spec.whatwg.org/multipage/interaction.html#close-requests-and-close-watchers
- WAI-ARIA APG, Disclosure Navigation Menu example: https://www.w3.org/WAI/ARIA/apg/patterns/disclosure/examples/disclosure-navigation/
- WAI-ARIA APG, Menu Button pattern: https://www.w3.org/WAI/ARIA/apg/patterns/menu-button/
- WAI-ARIA APG, Disclosure pattern: https://www.w3.org/WAI/ARIA/apg/patterns/disclosure/
- caniuse, Popover API: https://caniuse.com/mdn-api_htmlelement_popover
- caniuse, CSS anchor positioning: https://caniuse.com/css-anchor-positioning
- Alpine.js, Anchor plugin: https://alpinejs.dev/plugins/anchor
- Alpine.js, x-teleport: https://alpinejs.dev/directives/teleport
- Floating UI, `strategy`: https://floating-ui.com/docs/computePosition#strategy

Note: URLs are cited from established knowledge and were not all re-fetched in this run. Confirm the ones tagged **verify** before quoting them in the spec.

status: ok
