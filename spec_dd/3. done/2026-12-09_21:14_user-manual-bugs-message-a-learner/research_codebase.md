# Research: codebase (user-manual-bugs-message-a-learner)

Question: what in the codebase does this work touch, reuse or conflict with?
All paths are relative to the worktree root unless they start with `.venv/`.

## 1. One header, three dropdowns, all FLS templates

Every page shell (learner, educator, account) extends `freedom_ls/base/templates/_base.html`, which
includes `freedom_ls/base/templates/partials/header_bar.html` (line 131). `_base_interface.html`
(educator and learner shell) only extends `_base.html`; `educator_interface/_shell.html` and
`accounts/_account_shell.html` add no header of their own. So there is exactly one header, and
fixing it fixes every interface.

`header_bar.html` renders `<header class="header" x-data="headerScroll">` and, for an authenticated
user, three controls in a flex row:

1. `{% messages_button %}` -> `freedom_ls/comms/templates/comms/partials/messages_button.html`
2. `{% notification_bell %}` -> `freedom_ls/comms/templates/comms/partials/notification_bell.html`
3. `{% include "partials/header_bar_user_menu.html" %}` -> `<c-dropdown-menu>` (account menu)

Template tags: `freedom_ls/comms/templatetags/comms_tags.py` (`messages_button` line 52,
`notification_bell` line 40; both `inclusion_tag` with `takes_context`, both only render when
`enabled`).

`.header` is defined in `tailwind.components.css` line 403: `bg-header text-on-header sticky top-0
z-30 shadow-md ...`. `sticky` + `z-30` makes the header its own stacking context, so any z-index
inside it (`z-50`, `z-[9999]`) is capped at 30 against the page. That is the root cause for all
three. The `first_class` theme (`freedom_ls/themes/first_class/static/themes/first_class/theme.css`
line 184) only swaps shadow for a border; its comment mentions a frosted-glass blur from a
`@layer utilities` rule (backdrop-filter on the header would also make the header the containing
block for `fixed` descendants, so a `fixed inset-0` phone panel is sized to the header, not the
viewport, unless it is in the top layer; worth checking in QA on `first_class`).

### 1a. Messages panel (`messagesPanel`)
- Markup: wrapper `<div x-data="messagesPanel" class="relative">`; trigger `<button id="messages-button"
  x-ref="trigger" x-on:click="toggle" aria-controls="messages-panel" x-bind:aria-expanded="open">`.
- Panel: `<div x-ref="panel" x-show="open" x-cloak x-transition x-on:click.away="closeOnClickAway"
  x-on:keydown.escape.window="close" class="fixed inset-0 z-50 bg-surface sm:absolute sm:inset-auto
  sm:right-0 sm:top-full sm:mt-2 sm:w-96 sm:rounded-lg sm:border sm:border-border sm:shadow-lg">`.
  Inside: `x-show="loading"` loader, `x-show="failed"` retry block, then
  `<div id="messages-panel" x-ref="content" x-show="contentVisible" hx-get="{% url 'conversations:recent' %}"
  hx-trigger="refresh" hx-swap="innerHTML" aria-labelledby="messages-panel-heading">` (htmx swaps
  its content; the panel heading id lives in the swapped HTML, in the conversations app).
- Positioning: below `sm` it is `fixed inset-0` (full-screen sheet); from `sm` it is absolutely
  positioned under the trigger, right-aligned to the `relative` wrapper, 24rem wide. Both rely on
  the wrapper/viewport as containing block, which a top-layer popover does not keep for `absolute`
  (see section 6).
- Badge: `#messages-badge` (`x-data="refreshTimer"`, hx-get unread_badge on load/refresh/
  conversationChanged), sibling of the panel, not inside it.

### 1b. Notification bell (`notificationBell`)
Structurally identical to 1a (same `headerPanel` base, same classes `fixed inset-0 z-50 ... sm:absolute
sm:right-0 sm:top-full sm:w-96`, ids `notification-bell`, `notification-panel`,
`notification-panel-heading`, badge `#notification-badge` with `x-ref="badge"`, hx-get
`comms:notification_panel`). It is the second header panel a quick view can cover. Any fix to the
Messages panel should be shared with it (both consume `headerPanel`).

### 1c. Account menu (`dropdownMenu`)
- `freedom_ls/base/templates/partials/header_bar_user_menu.html` -> `<c-dropdown-menu>` with an avatar
  trigger (`partials/header_avatar.html`), items Account, Educator Interface (conditional), Admin Panel
  (staff), Log out (`partials/logout_button.html` with `dropdown=True`).
- Component: `freedom_ls/base/templates/cotton/dropdown-menu.html`. Wrapper `relative inline-block`,
  `x-data="dropdownMenu"`; panel `x-show="open" x-cloak x-ref="menuPanel"
  x-on:click.away="close" x-on:scroll.window="closeOnScroll"
  x-on:keydown.escape.window.capture="onEscape"` + arrow/home/end focus keys + enter/leave
  `x-transition:*` classes, `style="display: none"`, class `dropdown-panel {{ panel_class }}
  bg-surface border border-border rounded-md shadow-lg z-[9999]`, default `panel_class="fixed w-40"`.
  Inner `role="menu"`.
- Positioned by JS: `dropdownMenu.positionMenu()` in `freedom_ls/base/static/base/js/alpine-components.js`
  (line 81 `Alpine.data("dropdownMenu")`, positionMenu line 178) reads the trigger's rect, sets
  `style.top/left` on the fixed panel (below, or above, clamped to the viewport), skips when
  `getComputedStyle(panel).position !== "fixed"`.
- z-index `9999` is inside the header's z-30 stacking context, so it is under the quick view too.
  Quick view (md+) starts at `--sidebar-top` (just below the header) and is 30rem wide on the right,
  so the account menu (right-aligned under the avatar) hangs over the quick view's area and is
  covered by it, the same as Messages. On phones (< 768px) the quick view is a bottom sheet
  (max 50dvh), so a short account menu is mostly clear, but a tall one could be covered.
- This component is shared app-wide: row action menus, table toolbar, selection bar More menu, and the
  framework scope/organisation switcher (`c-panel-dropdown-menu` is a thin wrapper:
  `freedom_ls/base/templates/cotton/panel-dropdown-menu.html` delegates to `c-dropdown-menu`). Changing
  the component changes all of them; to scope the fix to the header, add an opt-in
  parameter/panel_class in `header_bar_user_menu.html`, or change it globally. Dropdowns in the quick
  view / page body do not need it (no ancestor stacking-context cap).
- Other header-region menus: none. The educator sidebar scope/organisation switcher
  (`#scope-switcher .dropdown-panel`) is a `c-panel-dropdown-menu` in the sidebar, not the header; the
  quick view starts below the header and at lg+ the sidebar is on the left, so the quick view (right)
  does not cover it. On a phone the switcher is in the navigation sheet (a modal dialog).
- `base/templates/_base.html` line 160-165: debug branch badge `fixed ... z-index: 50` (dev only);
  irrelevant to the fix beyond top-layer popovers sitting above it, which is fine.

### Which a quick view can cover
| Control | Capped by header stacking context | Covered by quick view |
|---|---|---|
| Messages panel (sm+) | yes (z-50 in z-30) | yes, right-hand 30rem (the reported bug) |
| Notification bell panel (sm+) | yes | yes, same geometry (right-aligned, w-96) |
| Account menu | yes (z-9999 in z-30) | yes at md+, right-aligned under avatar |
| Messages / bell panel on phone (`fixed inset-0`) | yes | the quick view bottom sheet (z-40, up to 50dvh) covers the bottom half of the full-screen panel; same bug |

## 2. Alpine components involved

`freedom_ls/comms/static/comms/js/alpine-components.js`:
- `headerPanel(name)` (line 18): shared factory. State `open/loading/failed`; `initPanel()` hooks
  `htmx:beforeRequest/afterSwap/responseError/sendError` on `$refs.content`; one-open-at-a-time via a
  window `header-panel-opened` CustomEvent (detail = "messages" / "notifications"); `toggle`, `openPanel`
  (sets `open`, dispatches the event, dispatches `refresh` on content), `close` (sets `open=false`,
  restores focus to `$refs.trigger` if focus was in the panel or on the trigger),
  `closeOnClickAway(event)` (ignores clicks on the trigger), `retry`. Uses `$refs.panel`,
  `$refs.trigger`, `$refs.content`.
- `notificationBell` (line 97) and `messagesPanel` (line 117) are `Object.assign(headerPanel(name), {...})`.
  Comment at line 14: keep it `Object.assign` so the `contentVisible` getter stays live.
- All components are CSP-build Alpine (`@alpinejs/csp`): no inline JS expressions in templates, only
  named methods/properties (`x-show="open"`, `x-on:click="toggle"`). Any new popover wiring has to be a
  method in `Alpine.data`, not an inline `$refs.panel.showPopover()` expression. `freedom_ls/base/tests/invariants/test_csp.py`
  guards this.

`freedom_ls/base/static/base/js/alpine-components.js`: `dropdownMenu` (line 81, above); `headerScroll`
(line 49).

Panel framework (`.venv/lib/python3.13/site-packages/panel_framework/static/panel_framework/js/alpine-components.js`):
- `quickView` (line 627): `_showDialog()` calls `dialog.show()` (non-modal, never top layer; comment
  lines 819-821). Esc: a document `keydown` listener (line 776) that returns early if not open, if a
  modal dialog (`dialog[open]:modal`) is open, or if `event.defaultPrevented`; otherwise
  `_requestClose()`. The `cancel` handler (line 761) is only for modal use. `htmx:beforeHistorySave`
  closes it.
- `panelDropdownMenu` (line 1377): a copy of `dropdownMenu`, registered by the framework; FLS's
  `cotton/panel-dropdown-menu.html` overrides the framework template and uses FLS `c-dropdown-menu`, so the
  FLS `dropdownMenu` is the one in play.
- The quick view host template `.venv/.../panel_framework/templates/panel_framework/partials/quick_view_host.html`:
  `#quick-view` rule `z-index: 40` with the comment "A non-modal dialog never reaches the top layer, so it
  must out-rank the sticky site header (.header's z-30) by hand." At md+ `inset-block: var(--sidebar-top, 0px) 0`
  (starts below header), `inline-size: 30rem`; below 768px a bottom sheet, `max-block-size: 50dvh`;
  at 1280px+ the page docks beside it (`#interface-main` padding-inline-end 30rem).

## 3. Existing top-layer / popover / anchor use

- No use of the HTML `popover` attribute, `showPopover()`, `hidePopover()`, `popovertarget`, CSS
  `anchor-name`/`position-anchor` anywhere in `freedom_ls`, `config`, `claude_plugins`, `docs` or in
  `panel_framework` (grep of html/js/py/css/md). Mentions of "popover" in code are only the loose word
  (`cotton/dropdown-menu.html` doc comment "fixed popover"; test docstrings in
  `educator_interface/tests/playwright/test_organisation_switcher_flow.py` and
  `test_mobile_navigation_flow.py`). So this is a new browser primitive in the project, with no precedent
  to follow and no shared helper to reuse.
- Existing top-layer users are modal `<dialog>`s via `showModal()`: `#app-modal`, the shell side panel
  (`.side-panel-dialog` in `freedom_ls/base/templates/_base_interface.html`, which already uses
  `overlay ... allow-discrete` / `display ... allow-discrete` transitions with `@starting-style`, a
  pattern to copy for an animated popover), and `content_engine/templates/cotton/picture.html` (lightbox
  dialog). A modal dialog opened after a popover will sit above it; a popover opened after a modal
  dialog sits above that modal too (top layer is ordered by insertion), and a popover is outside a modal
  dialog's `inert` subtree only if it is a descendant of it; header controls are inert while `#app-modal`
  is modal, so the user cannot open them then.
- `docs`/skills do not describe top-layer conventions for dropdowns.

## 4. Is the fix FLS-side or panel-framework-side?

The header dropdowns are all FLS templates (`freedom_ls/comms`, `freedom_ls/base`), so the fix itself
needs no panel-framework change and no xpkg worktree. `.claude/xpkg/config.md` lists one package,
`django-panel-framework` (repo `/home/sheena/workspace/software_factory/django-panel-framework.git`,
no link worktree set). The user chose to leave the quick view open and change the header, which keeps
panel_framework untouched. Only if the spec ends up changing the quick view (e.g. dropping its z-index
hack, or having `quickView`'s Esc handler honour a header popover) would `Skill(xpkg:extracted-packages)` apply (paired package worktree, release, `/xpkg:sync_pin`). The Esc handler already
supports another layer calling `preventDefault()` first, so FLS can cooperate without a package change.

## 5. Phone layout

- Messages and bell panels: `fixed inset-0 z-50 bg-surface` below `sm` (640px), a full-screen sheet with
  no scrim, content `h-full`. Between 640 and 767px the panel is the 24rem absolute dropdown while the quick
  view is already a bottom sheet; at 768px+ the quick view becomes a right drawer.
- Quick view on phones: bottom sheet (`max-block-size: 50dvh`, z-40, no scrim); the page gets
  `padding-block-end: 50dvh`. A `fixed inset-0` panel in a z-30 header is therefore half-covered on a
  phone as well, so the top-layer fix needs to cover phone and desktop, and the phone panel must stay
  full-viewport (a UA popover default is `inset: 0; margin: auto`, which also needs resetting for the
  absolute desktop layout).
- Account menu on phones: `c-dropdown-menu` panel is `fixed w-40` placed by `positionMenu()`; same
  JS-positioned dropdown at all widths. No phone-specific layout.
- Educator mobile nav: the sidebar becomes a modal `<dialog>` (`.side-panel-dialog`) below lg; the
  header controls remain outside it.

## 6. Conflicts and design notes for a Popover API move

1. **Alpine `x-show` vs popover display.** A popover is `display: none` unless `:popover-open`; Alpine's
   `x-show` toggles inline `display`, and `x-cloak`/`style="display: none"` are also in play. They fight
   (`x-show="open"` setting `display: block` on a closed popover would show it outside the top layer,
   and `x-show` hiding does not call `hidePopover()`). The panel should be driven by `showPopover()` /
   `hidePopover()` (inside `headerPanel.openPanel/close`, via a `$watch`, or via the `toggle` event),
   with `x-show="open"` dropped on the panel element itself (inner `x-show="loading|failed|contentVisible"`
   blocks are fine). `x-transition` on the panel would have to be replaced by CSS `@starting-style` +
   `transition: ... allow-discrete` (pattern already in `_base_interface.html`).
2. **Popover mode and light dismiss.** `popover="auto"` gives native light-dismiss (outside click and
   Esc) and closes other auto popovers, duplicating `x-on:click.away` / `x-on:keydown.escape.window`
   and the `header-panel-opened` mutual exclusion; native light-dismiss on a trigger click also fires
   before the click, so the toggle would reopen it (the existing `closeOnClickAway` trigger guard exists
   for exactly this; the native equivalent is `popovertarget` or `popover="manual"`). `popover="manual"`
   keeps the current Alpine behaviour unchanged and is the lower-risk option, with the `open` flag
   the single source of truth; the `toggle` / `beforetoggle` event can sync `open` back if the browser closes it.
3. **Escape closes the quick view too.** `headerPanel` listens `keydown.escape.window` and does not
   `preventDefault()`, while `quickView`'s Esc listener closes the drawer unless `event.defaultPrevented`
   (or a modal dialog is open). Today, with both open, one Esc closes both (the same applies even with no
   z-fix). `dropdownMenu.onEscape` does it right (capture phase + `preventDefault()`, comment in the
   source references the quick view). If the spec wants the quick view to stay open when Esc dismisses a
   header panel, `headerPanel.close` on Escape needs a capture-phase handler with `preventDefault()`
   like `dropdownMenu`. Native `popover="auto"` Esc is handled by the close watcher and does not
   `preventDefault()` the keydown, so the quick view would still close with it. Decide this explicitly.
4. **Focus handling.** `headerPanel.close()` returns focus to the trigger if focus was in the panel or on the
   trigger; keep this. A popover does not trap focus and is not inert-ing the page, matching the current
   "disclosure, does not trap focus" design. `popover="auto"` would additionally restore focus itself
   on hide. `dropdownMenu` focuses items on keyboard open (`focusInitialItem` after `$nextTick`), tied to
   `x-show` revealing the panel; with `showPopover()` the panel is visible synchronously, so those
   `$nextTick`s and the comment would change.
5. **Positioning.** A popover is positioned relative to the viewport (UA: `position: fixed; inset: 0;
   margin: auto; border; padding; overflow: auto; width/height fit-content`). The `relative` wrapper plus
   `sm:absolute sm:right-0 sm:top-full sm:mt-2` stops working. Options: (a) JS positioning reusing the
   `dropdownMenu.positionMenu()` logic (the account menu already works this way, fixed + `style.top/left`;
   its `position !== "fixed"` guard is satisfied); (b) CSS anchor positioning (`anchor-name` on the
   trigger, `position-anchor`, `top: anchor(bottom)`, `justify-self`/`right: anchor(right)`), which is new to
   the project and needs a support check against the browsers FLS targets (no anchor use exists today);
   (c) `popovertarget` only gives trigger wiring, not position. UA popover styles (border, padding,
   `color`, `overflow`, `inset`) must be neutralised in Tailwind classes (e.g. `p-0 m-0 border-0` then
   re-add `sm:border`), and the existing `fixed inset-0` phone layout maps onto the popover default of a
   viewport-fixed box, so the phone case is the easiest.
6. **Tailwind and CSP/markup tests.** The Tailwind build (`npm run tailwind_build`) must be re-run
   (`tailwind.components.css` for any component rule); new utilities such as `open:`/`[popover]`-based
   rules fall under the existing `@layer components`. The `@starting-style`/`allow-discrete` pattern
   is already used.
7. **Which popover element for `c-dropdown-menu`.** It is shared, `role="menu"`, golden-markup tested
   (see section 7), has `x-on:scroll.window="closeOnScroll"` (closes on scroll, interacts with the sticky
   header) and an `htmx:afterRequest` close in `init`. Changing it app-wide is a bigger blast radius than the
   two comms panels; the user's answer ("all header menus") only requires the header instance. The
   `@claude` comment in `dropdown-menu.html` (lines 29-33, about close-on-scroll and the sticky header)
   must be kept.
8. **Stacking against other top-layer elements.** Top layer order is insertion order; `showPopover()`
   called later puts it above an already-open quick view only because the quick view is not in the top
   layer, which holds because `quickView._showDialog()` uses `show()` (never `showModal()`). If someone
   later switches the quick view to `showModal()` at any width, it would be in the top layer and the
   most-recently-shown element wins, so the popover must be shown after. Also the frosted
   `backdrop-filter` header (first_class) could be a containing block for `fixed` descendants; a
   top-layer popover escapes it, a plus.
9. **Test hooks that must keep working.** IDs `messages-button`, `messages-panel`, `messages-panel-heading`,
   `messages-button-label`, `notification-bell`, `notification-panel`, `notification-panel-heading`,
   `aria-controls`, `aria-expanded` binding, `x-ref` names `trigger/panel/content/badge`.

## 7. Existing tests touching these menus

pytest (server-rendered markup, `lxml` XPath):
- `freedom_ls/comms/tests/test_bell_tag.py`: messages button markup (`#messages-panel` hx-get/hx-trigger,
  button `aria-labelledby`, `aria-controls="messages-panel"`, no visible text, icon, accessible name
  with unread count); also covers the bell.
- `freedom_ls/messaging_policy/tests/test_messages_button.py`: which users see the button.
- `freedom_ls/comms/tests/test_views.py`, `test_messaging_views.py`, `test_messaging_policy.py`: panel views
  (`notification-panel`, `recent`), not the wrapper markup.
- `freedom_ls/base/tests/components/test_dropdown_menu_component.py` (17 hits) and
  `test_header_bar_user_menu.py` (8): account menu / component markup.
- `freedom_ls/educator_interface/tests/panels/common/test_table_toolbar_markup.py` lines ~109-114 and
  ~258-263: golden markup strings that embed the dropdown panel's exact attributes (`class="dropdown-panel fixed w-56 ... z-[9999]"
  style="display: none" x-cloak x-on:click.away="close" ... x-on:scroll.window="closeOnScroll" x-ref="menuPanel"
  x-show="open"`). Any edit to `cotton/dropdown-menu.html` breaks these; update them if the shared
  component changes.
- `freedom_ls/base/tests/invariants/test_csp.py`: CSP-safe Alpine expressions invariant.

Playwright:
- `freedom_ls/comms/tests/playwright/test_notifications_flow.py`: bell and messages panel by mouse and
  keyboard: `test_notifications_flow` (Escape closes and returns focus to bell, line 110/131),
  `test_a_failed_reopen_shows_the_error_and_try_again_recovers`, and
  `test_the_messages_panel_and_the_bell_open_one_at_a_time` (line 261, Escape returns focus to button, line 297).
  These are the nearest tests to extend with the quick-view case.
- `freedom_ls/comms/tests/playwright/test_messaging_flow.py`: inbox/thread flows on a phone and the
  messages page (`test_inbox_to_thread_and_back_on_a_phone`, `test_messages_page_new_message_flow`), no
  panel stacking assertions.
- `freedom_ls/educator_interface/tests/playwright/test_quick_view_messaging_flow.py`: opens the quick view
  on the Learners page (`Quick view: Kai Ngata` link), sends messages, phone bottom sheet geometry. This is
  the natural home for a regression: open quick view, click `#messages-button`, assert
  `get_by_role("link", name="See all messages")` is clickable (e.g. `click()` succeeds / `elementFromPoint`
  hit-test) and the quick view is still visible.
- `freedom_ls/educator_interface/tests/playwright/test_organisation_switcher_flow.py` and
  `test_mobile_navigation_flow.py`: scope switcher dropdown-panel positioning (geometry assertions on
  `.dropdown-panel`), the existing pattern for position tests of `c-dropdown-menu`.
- Quick-view-touching playwright files: `test_learner_page_flow.py`, `test_lost_access_flow.py`,
  `test_mark_moderation_flow.py`, `test_members_flow.py`, `test_cohort_management_flow.py`,
  `test_dashboard_attention_layout.py`.
- Educator quick view pytest: `educator_interface/tests/panels/{learner,staff,cohort}/test_quick_view.py`.
- No existing test asserts any header panel is on top of the quick view; no z-index test exists.

## 8. Docs that describe these menus

- `docs/user_manual/educator/message-a-learner.md`: "From the Messages page" (line 126) starts at the
  speech bubble; "From the quick view" (line 116) precedes it, which is how a reader hits the bug.
  Screenshots `docs/user_manual/images/educator-message-a-learner-0{6,7,8,9,10,11}.png` (08/09 show the
  Messages panel; 06 the quick view). Related: `docs/user_manual/educator/navigate-to-the-educator-interface.md`,
  `docs/user_manual/learner/reply-to-a-message.md`, `docs/user_manual/admin/choose-who-learners-can-message.md`.
  The manual may need a re-shoot of screenshots only if the panel's look changes.
- `claude_plugins/fls-dev/skills/alpine-js/SKILL.md` lines 19-28: component table rows for `headerScroll`,
  `dropdownMenu`, `notificationBell`, `messagesPanel` (and `threadPane`); update the `notificationBell` /
  `messagesPanel` rows ("Header disclosure panel (built on `headerPanel`)") and add a note about
  popover/top layer if added. It does not mention `headerPanel` itself.
- `claude_plugins/fls-dev/skills/notifications/SKILL.md` (bell/messaging badge behaviour); line 54 only
  about the messages badge.
- `claude_plugins/fls-dev/skills/panel-framework/SKILL.md` lines 30, 128, 144, 211-212: `c-panel-dropdown-menu`
  maps to `c-dropdown-menu`; side-panel/sheet behaviour. Check for a quick-view layering statement; the
  quick view's z-index is described only in the host template comment.
- `claude_plugins/fls-dev/skills/educator-interface/SKILL.md`: panel/quick view notes, no header-menu layering.
- `claude_plugins/fls-dev/resources/templates_and_cotton.md`: HTMX/template conventions referenced by
  CLAUDE.md (read before editing templates; not opened for this report).
- `cotton/dropdown-menu.html` carries its own usage docs in a trailing `{% comment %}`.
- Nothing documents top layer / popover conventions; a short note in `alpine-js` or `templates_and_cotton`
  would be the place.

## 9. Summary of what to touch / reuse

Touch:
- `freedom_ls/comms/templates/comms/partials/messages_button.html` and `notification_bell.html`
  (panel element becomes a popover; drop `z-50`, `x-show` on the panel).
- `freedom_ls/comms/static/comms/js/alpine-components.js` `headerPanel` (show/hidePopover, positioning,
  Escape policy), shared by both.
- `freedom_ls/base/templates/cotton/dropdown-menu.html` and/or `header_bar_user_menu.html`, and
  `freedom_ls/base/static/base/js/alpine-components.js` `dropdownMenu`, for the account menu.
- `tailwind.components.css` if a shared popover rule is added; rebuild Tailwind.
- Tests: extend `test_notifications_flow.py` / `test_quick_view_messaging_flow.py`; update
  `test_table_toolbar_markup.py` golden strings and `test_dropdown_menu_component.py` if the shared
  component changes; `test_bell_tag.py` if attributes change.
- Docs: `alpine-js` skill rows, possibly the manual page screenshots/step wording.

Reuse: `headerPanel` shared base, `dropdownMenu.positionMenu()` logic, the `@starting-style` +
`allow-discrete` transition pattern from `_base_interface.html`, the Esc-consumption protocol
(`preventDefault()` in capture phase) from `dropdownMenu.onEscape`, `quickView`'s existing
`defaultPrevented` check.

Do not touch: `.venv/.../panel_framework` (extracted package; no change needed).

status: ok
