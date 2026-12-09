# Research: UX patterns for header menus over a non-modal side drawer

Topic: `ux_patterns`. Context: the educator **Learners** page has a learner quick view (non-modal side drawer, page stays usable). Opening a header menu (Messages panel with "See all messages", account menu, notifications) must put the menu on top.

Sourcing note: this was written from knowledge of the cited guidelines, with no live fetch. Check the URLs against the current docs before quoting them in a spec. The sources agree on the points below, but the exact wording differs.

## Summary of recommendations

1. Layering: the most recently opened, most transient surface sits highest. Transient menus and popovers sit above persistent or non-modal panels such as side sheets, and modal dialogs sit above both. Header menus go above the quick view. This matches the answers file (top layer).
2. Opening a header menu should leave the non-modal drawer open. The drawer holds the user's context, and a menu is a short detour. Closing the drawer would destroy that context and any typed text.
3. Escape closes only the topmost layer. Outside-click on the page closes the menu. Whether that same click also closes the drawer is a policy choice. The safer default is that it closes only the menu.
4. Focus returns to the control that opened the menu (the header icon). If the menu closed because of an outside click on another focusable element, focus goes to that element instead.
5. On phones, a full-screen panel is a new navigation layer. It stacks above the bottom sheet, and Back or Close returns to the sheet exactly as it was.
6. A message dropdown is a short preview list (about 5 to 10 recent items) with an unread indicator and a footer "See all" link that goes to the full page.

## 1. Layering order between header menus and side drawers or sheets

- Material 3 separates **modal** side sheets (with a scrim, above the page) from **standard** side sheets. A standard side sheet is non-modal and shares the page with content. Menus, which are transient and anchored, appear above both. Material's menu guidance says a menu "appears above all other content" and is dismissed on outside click.
  - https://m3.material.io/components/side-sheets/overview
  - https://m3.material.io/components/menus/overview
- Apple HIG treats popovers and menus as transient views that appear on top of the current context. They are dismissed by a tap outside them. A sidebar or inspector is persistent, so it is not above a menu.
  - https://developer.apple.com/design/human-interface-guidelines/popovers
  - https://developer.apple.com/design/human-interface-guidelines/menus
- Primer (GitHub) puts overlays (menus, dialogs, tooltips) in a defined z-index order above page chrome. Its ActionMenu and Overlay components are portalled to the top of the document, so no parent stacking context can trap them.
  - https://primer.style/components/action-menu
  - https://primer.style/components/overlay
- Polaris (Shopify) uses a documented z-index scale in which popovers and modals are above the sticky header and page content. Popovers render in a portal.
  - https://polaris.shopify.com/components/overlays/popover
- Engineering consequence, which fits the answers-file decision: a menu nested inside a sticky header is trapped by the header's stacking context. Z-index changes do not escape it. The robust fix is to render the menu outside that context. The browser **top layer** (the HTML `popover` attribute or `<dialog>.show()`) does this by construction. Items in the top layer always paint above everything outside it, in the order they were opened.
  - https://developer.mozilla.org/en-US/docs/Glossary/Top_layer
  - https://developer.mozilla.org/en-US/docs/Web/API/Popover_API
  - https://developer.mozilla.org/en-US/docs/Web/API/Popover_API/Using

Note: if the quick view is itself in the top layer, for example a `<dialog>` opened with `show()` or a popover, top-layer order is the order the elements were opened. A header popover opened later then wins automatically. If the quick view is a plain fixed element with z-index 40, any top-layer element beats it.

## 2. Should opening a header menu leave the drawer open?

- Yes, for non-modal drawers. Material's standard side sheet exists so users can interact with the page and the sheet together. Opening a menu is not a reason to dismiss it. Closing it would also lose scroll position, any half-typed message and the selected learner.
- NN/g guidance on transient UI: keep context, and avoid destroying the user's place. A short detour (preview messages) should not cost the user their working state. See NN/g on dismissible overlays and user control:
  - https://www.nngroup.com/articles/popups/
  - https://www.nngroup.com/articles/ten-usability-heuristics/ (user control and freedom)
- Counter-pattern: modal drawers or dialogs make the rest of the page inert (WAI-ARIA APG `aria-modal`). A header menu cannot be opened while one is open. This does not apply here, because the quick view is explicitly non-modal.
  - https://www.w3.org/WAI/ARIA/apg/patterns/dialog-modal/

## 3. Escape and outside-click when both are open

- WAI-ARIA APG: Escape closes the menu or popup and returns focus to the invoking element. It closes one layer at a time, the topmost one. (APG menu button and disclosure patterns.)
  - https://www.w3.org/WAI/ARIA/apg/patterns/menu-button/
  - https://www.w3.org/WAI/ARIA/apg/patterns/disclosure/
  - https://www.w3.org/WAI/ARIA/apg/patterns/dialog-modal/ (Escape closes the dialog)
- The native `popover="auto"` gives this by default, called "light dismiss". Escape closes the most recently opened popover. A click outside closes it. Opening an unrelated auto popover closes other auto popovers that are not ancestors. Per the HTML spec, Escape closes one popover per press.
  - https://developer.mozilla.org/en-US/docs/Web/API/Popover_API/Using#auto_state_and_light_dismiss
  - https://html.spec.whatwg.org/multipage/popover.html
- `<dialog>` opened via `show()` (non-modal) does not get light dismiss. Escape handling on a non-modal dialog is not provided by the browser, so it must be wired by script. This matters if the quick view is a non-modal dialog. In that case a header-menu Escape handler must not also close the quick view.
  - https://developer.mozilla.org/en-US/docs/Web/HTML/Element/dialog
- Recommended behavior:
  - Escape with menu open and drawer open: close the menu only. A second Escape may close the drawer, if the drawer already closes on Escape.
  - Outside-click on a blank page area: close the menu only. The drawer remains, because the click's purpose was to dismiss the topmost layer. Material and Primer both dismiss only the topmost overlay.
  - Click inside the drawer while the menu is open: close the menu and let the click also act on the drawer, as is normal for light dismiss. Avoid swallowing the click.
  - Selecting "See all messages" navigates away, so both layers go with the page. Under HTMX partial navigation, close the menu explicitly.

## 4. Focus return

- APG: when a menu or popup closes (Escape or selection with no navigation), focus returns to the element that opened it. The native popover API does this automatically for light-dismiss closes and Escape.
  - https://www.w3.org/WAI/ARIA/apg/patterns/menu-button/
  - https://developer.mozilla.org/en-US/docs/Web/API/Popover_API/Using#popover_focus_management
- For an outside-click, the browser focuses what was clicked. Do not steal focus back to the trigger in that case.
- Do not move focus into the drawer when the menu closes. If the drawer holds focus when the menu opens, return focus to the header trigger, not the drawer, because the trigger opened the menu. A keyboard user reaches the drawer again via Tab order or a skip control.
- Non-modal drawers should not trap focus. Only modal ones do (APG modal dialog). So no focus-trap conflict arises between the menu and the drawer.
- Polaris and Primer both document returning focus to the activator on close.
  - https://primer.style/components/action-menu/accessibility
  - https://polaris.shopify.com/components/overlays/popover#accessibility

## 5. Phones: bottom sheet drawer and full-screen messages panel

- Material: bottom sheets can be modal or standard. On compact widths, side sheets are generally presented full-screen or as bottom sheets. A full-screen dialog or panel is a separate destination with its own close or back control, and it sits above everything.
  - https://m3.material.io/components/bottom-sheets/overview
  - https://m3.material.io/components/dialogs/overview (full-screen dialog)
- Apple HIG: sheets stack. A new sheet or full-screen presentation shown over a sheet fully covers it. Dismissing returns to the prior sheet in its prior state.
  - https://developer.apple.com/design/human-interface-guidelines/sheets
  - https://developer.apple.com/design/human-interface-guidelines/modality
- Recommended behavior on a phone:
  - The full-screen Messages panel is above the bottom sheet. The sheet stays mounted underneath, with state and scroll preserved.
  - The panel has an explicit Close or Back control at the top, with a 44px or larger target (Apple HIG: 44pt; Material: 48dp).
  - The Back gesture and Escape close the panel first. The sheet is untouched.
  - While the full-screen panel is open, lock background scroll so the sheet does not scroll behind it.
  - Respect safe-area insets at the bottom, so "See all messages" is not hidden by the browser's toolbar or the home indicator.
  - Because top-layer popovers fill the screen with `inset: 0` styling when wanted, one element can serve as an anchored dropdown on desktop and a full-screen panel on phones. This is a CSS change only.
- Bug-specific note: on a phone, a bottom sheet that is taller than the panel could cover the panel's footer link for the same reason as on desktop. Top-layer rendering fixes both cases.

## 6. Message and notification dropdown patterns

- Common pattern (GitHub notifications, Slack, Gmail, Material app bars, Shopify admin): an icon in the header with an unread badge. It opens a short list of recent items (sender, one-line preview, relative time, unread marker), then a footer link "See all messages" or "View all notifications" to the full page.
  - NN/g on notification and badge design: https://www.nngroup.com/articles/indicators-validations-notifications/
  - NN/g on menu design and mega-dropdown size limits: https://www.nngroup.com/articles/menu-design/
  - Primer notification patterns: https://primer.style/product/ui-patterns/notification-messaging/
  - Polaris notification patterns: https://polaris.shopify.com/patterns/notification-and-confirmation
- Details worth keeping:
  - Keep the list short and scrollable inside the panel. The footer link stays pinned and always visible (sticky footer). This bug hid exactly that link.
  - Make the footer link keyboard-reachable and the last Tab stop in the panel.
  - Use `aria-expanded` and `aria-controls` on the trigger. Give the panel an accessible name. Announce the unread count in the trigger's label (for example "Messages, 3 unread").
  - Prefer a disclosure-style popup over `role="menu"` when the content is a list of links and rich previews. APG reserves `role="menu"` for application-style command menus.
    - https://www.w3.org/WAI/ARIA/apg/patterns/disclosure/
    - https://www.w3.org/WAI/ARIA/apg/practices/menu-and-menubar/ (guidance on when not to use menu roles)
  - Selecting an item or the "See all" link navigates, and the panel closes with the page change.
- The account menu is a true command list. `popover` plus a menu-button pattern is suitable (APG menu button). Notifications and Messages are disclosure panels.

## Implications for the spec

- Move every header dropdown (Messages, account menu, notifications, any other) into the top layer. This confirms the answers-file decision, "Top layer" for "All header menus". Leave the quick view alone, with no z-index change.
- Add a test for each header menu: with the quick view open, the menu's last control (for example "See all messages") is the element returned by a hit test at its centre (`elementFromPoint`), and it is clickable.
- Behavior to specify and test:
  - The drawer stays open when a menu opens.
  - Escape closes the menu only.
  - Outside-click closes the menu only.
  - Focus returns to the header trigger on Escape.
  - At phone width, the menu or panel covers the bottom sheet, and closing it reveals the sheet unchanged.
- Check for traps: header menus implemented with Alpine `x-show` or similar inside the sticky header need a new approach. The `popover` attribute needs the menu moved out of its stacking context, or anchor positioning, or manual positioning from the trigger's rect. CSS anchor positioning is supported in current Chromium and Safari and in recent Firefox. Check the project's browser baseline before relying on it.
  - https://developer.mozilla.org/en-US/docs/Web/CSS/CSS_anchor_positioning
  - https://developer.mozilla.org/en-US/docs/Web/API/Popover_API (browser compatibility table)

status: ok
