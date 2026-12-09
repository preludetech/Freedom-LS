# Research: known complaints (header menus in the top layer with the Popover API)

Scope: common user and developer complaints about dropdowns hidden behind overlays and about popover-API menus, for the fix "render the header's Messages panel (and the other header menus) as popovers in the top layer". Findings come from web search results; I did not read every linked page in full. Where no source was found, the text says so and marks the point as inference.

## 1. Dropdowns hidden behind other overlays (the original bug)

- This is the classic z-index war. A menu inside a sticky header lives in the header's stacking context, so it cannot beat a drawer that sits in a higher context, whatever z-index the menu gets. Raising numbers only escalates the race.
- The top layer is the browser's answer. A shown popover has `display: none` removed and is put into the top layer, "so it will sit on top of all other page content" (MDN, Chrome).
- Overriding `display` yourself does not promote an element to the top layer (Chrome blog). Only the browser's show-popover step does.
- Newer top-layer elements sit above older ones. A modal `dialog` or another popover opened later will cover the menu. Open order matters, not z-index.

## 2. Popover-API menus: what developers hit

- **Light dismiss closes other popovers.** `popover="auto"` closes other auto popovers when it opens, except ancestors. Two header menus (or a menu and a quick view built as a popover) will close each other. This is wanted for menus, but an unwanted surprise if the quick view is also an auto popover and "stays open beside" the Messages panel. Use `popover="manual"` for the quick view, or keep it a non-popover.
- **Manual popovers do not light-dismiss.** Click-outside and Escape then need your own code.
- **Close signals are broad.** Clicking outside, keyboard-navigating to another element, or pressing Esc all close an auto popover (Chrome blog).
- **Layout in the top layer.** If you use flex or grid on the popover element, `display` set on the popover selector shows it even when hidden. Developers are told to wrap the content in an inner element, or scope the rule to `:popover-open` (Chrome blog, web.dev).
- **Popover and dialog top-layer ordering.** There is an advent-calendar piece titled "Top layer troubles: popover vs. dialog" (htmhell), which I only saw as a title. It indicates the two interact in ways people find confusing.
- **Moving or removing the node closes it.** Chrome's guidance on persistent top-layer UI says removing and re-inserting the element resets state and "causes open modals, popovers, and fullscreen elements to close abruptly". It recommends the atomic `moveBefore()` to reparent. Inference, not sourced: an HTMX swap that replaces an open popover's element (outerHTML or innerHTML of an ancestor) will close it and lose the open state. Mitigation to test: keep the popover outside the swapped target, or swap only the inside of the popover body.
- **Alpine `x-show` conflict.** No GitHub issue or Stack Overflow thread found. Mechanics (inference): Alpine docs say `x-show` sets inline `display: none` when false, while the browser's popover state also controls display. Two owners of visibility can disagree, leaving the element hidden while the popover is open, or visible without being in the top layer. Safer pattern: let the popover attribute own visibility and read state through the `toggle` event (`@toggle="open = $event.newState === 'open'"`), not `x-show`.
- **Alpine `@click.outside`.** No source found. Inference: it duplicates native light dismiss, and a click on the invoker can fire both, so the menu closes then reopens on one click. Drop `@click.outside` when using `popover="auto"`.
- **Invoker toggle race.** Clicking the invoker while an auto popover is open: the browser closes it on light dismiss and then `popovertarget` toggles again, which the spec handles for native invokers. A custom Alpine `@click` that calls `showPopover()` is where double-toggles come from (inference).

## 3. Positioning

- A popover in the top layer is no longer positioned relative to the header's containing block. It is `position: fixed`-like with UA default margins (`margin: auto`, inset 0). Developers must set `inset`/`margin` or use anchor positioning.
- **Anchor positioning support.** Chrome and Edge 125, Firefox 147, Safari 26 per Chrome's docs. Older browsers need the `@oddbird/css-anchor-positioning` polyfill, feature-detected with `CSS.supports("anchor-name: --a")`. Chrome says anchor positioning works well with top-layer popovers and can tether them to elements that scroll.
- **Firefox bug.** Mozilla bug 2014997: an absolutely positioned popover fails to anchor to a fixed-position element in Firefox 147 to 149 and renders at the top left. Using `position: fixed` on the popover is the reported workaround. Directly relevant, because the header is sticky or fixed.
- **Safari.** WebKit bug 295322 reports that top-layer boxes do not use the initial containing block as their static position, and that `overlay` is not implemented. Do not depend on static position; always set explicit inset.
- **Drift on scroll and resize.** Without anchor positioning, a JS-positioned popover (measured once from `getBoundingClientRect`) does not follow a sticky header or scrolling page, and needs recomputing on scroll and resize. No specific issue found; this is the general reason libraries like Floating UI exist. For a header menu that opens at a fixed spot under a sticky header, a fixed `top`/`right` offset avoids drift.
- Keep the Alpine anchor plugin in mind as an alternative (https://alpinejs.dev/plugins/anchor), though it is JS-based.

## 4. Browser quirks

- **Safari, Escape.** WebKit bug 276864: Escape fails to close a popover or dialog if focus is in a search input (Safari only). Relevant if a menu contains an input.
- **Safari, shadow DOM.** WebKit bug 263081: a popover inside complex shadow DOM breaks light-dismiss calculation. Not relevant to server-rendered light DOM.
- **Nested top-layer elements.** WebKit 269928 and Mozilla 1878708 (fixed in Firefox 124) tracked nesting behaviour. Check the minimum browser versions you support.
- **Mozilla light-dismiss tests** show nuances between `auto` and `hint` nesting (WPT popover-light-dismiss-hint). Not needed for plain auto menus.
- **Older browsers** lack `popover` entirely. Chrome suggests loading the OddBird popover polyfill when `popover` is not on `HTMLElement.prototype`. Without it the element is just visible, or hidden by UA style, depending on setup.

## 5. Escape closing the wrong layer

- Escape is handled by the browser's close-watcher stack: the topmost popover or dialog closes first. If the quick view is a non-popover panel with its own Escape handler (Alpine `@keydown.escape.window`), one keypress can close both the Messages panel and the quick view. Inference, no source: use `.stop` or check `document.querySelector(':popover-open')` in the Alpine handler, or make the quick view ignore Escape while a popover is open.
- Expected user behaviour: Escape closes only the topmost layer (the Messages panel), leaving the quick view open, which matches the answers.md choice that the quick view stays open.
- Focus return: when a popover closes, focus goes back to the invoker (spec behaviour for popovers shown via the invoker). Verify this after the HTMX content load.

## 6. Phones

- No complaint-specific source found. Known issues from general experience (inference): a header popover wider than the viewport overflows because top-layer elements ignore parent width; use `max-width: calc(100vw - 1rem)`. Light dismiss on touch fires on the tap that lands elsewhere, which can swallow the first tap on a link underneath. The on-screen keyboard shrinks the visual viewport, so fixed offsets move.
- The quick view on a phone likely covers the whole screen. Opening Messages over it is then a stacked full-screen layer; check that the close affordance is reachable.

## 7. Screen readers

- The popover API sets an implicit `aria-details` and `aria-expanded` relationship between invoker and popover (MDN). Browsers and screen readers do not yet expose this consistently, so keep an explicit `aria-expanded` (Chrome guidance). WebKit bug 257666 was about exposing expanded state on `popovertarget`; it is marked fixed, but the Safari version was not stated.
- `role="menu"` is risky. The spec and Hidde de Vries's posts say arrow-key navigation and menuitem behaviour are left to authors. A "menu" role with no roving focus is worse than a plain list of buttons and links. The Messages panel is a list of conversations plus a link, so use no `menu` role.
- The OddBird polyfill needs `aria-expanded` set manually and can clash with other code that sets it. If Alpine also sets `:aria-expanded`, make one of them own it.
- A popover is not modal: focus is not trapped and the page behind stays reachable. This is fine for a header menu, but sighted users see the quick view still open beside it, and screen-reader users hear both regions.

## 8. Implications for this spec

1. Use `popover="auto"` for the header menus so they light-dismiss and replace each other. Keep the quick view out of auto popover handling, or make it `manual`, so opening Messages does not close it.
2. Drop `x-show` and `@click.outside` from the converted menus. Read state from the `toggle` event if Alpine needs it.
3. Position with an explicit `position: fixed` offset (or anchor positioning with feature detection), not static position. The Firefox 147 to 149 bug makes `position: fixed` the safer pick under a sticky header.
4. Do not swap an open popover's element with HTMX. Swap only its inner content, or confirm the target sits outside the popover.
5. Test Escape with the quick view open: only the Messages panel should close.
6. Test in Firefox and Safari, and at phone width, not Chrome alone.
7. Check every other header menu under an open quick view, per answers.md.

## References

- https://developer.mozilla.org/en-US/docs/Web/API/Popover_API/Using
- https://developer.chrome.com/blog/pop-ups-theyre-making-a-resurgence
- https://developer.chrome.com/blog/introducing-popover-api
- https://developer.chrome.com/docs/modern-web-guidance/guides/ui-behaviors/persistent-top-layer-ui.md.txt
- https://developer.chrome.com/docs/css-ui/anchor-positioning-api
- https://developer.chrome.com/docs/modern-web-guidance/guides/ui-atoms/viewport-aware-dropdowns.md.txt
- https://html.spec.whatwg.org/multipage/popover.html
- https://open-ui.org/components/popup.research.explainer
- https://web.dev/learn/css/popover-and-dialog
- https://htmhell.dev/adventcalendar/2025/1
- https://bugzilla.mozilla.org/show_bug.cgi?id=2014997
- https://bugzilla.mozilla.org/show_bug.cgi?id=1878708
- https://bugs.webkit.org/show_bug.cgi?id=295322
- https://bugs.webkit.org/show_bug.cgi?id=276864
- https://bugs.webkit.org/show_bug.cgi?id=263081
- https://bugs.webkit.org/show_bug.cgi?id=269928
- https://bugs.webkit.org/show_bug.cgi?id=257666
- https://hidde.blog/popover-accessibility/
- https://hidde.blog/popover-semantics/
- https://alpinejs.dev/plugins/anchor
- https://unpkg.com/@oddbird/popover-polyfill@0.7.1/README.md

Gaps: no Alpine or htmx GitHub issue was found on `x-show` plus `popover`, `@click.outside` plus light dismiss, or HTMX swaps of an open popover; those points are inference and need a quick manual test.

status: ok
