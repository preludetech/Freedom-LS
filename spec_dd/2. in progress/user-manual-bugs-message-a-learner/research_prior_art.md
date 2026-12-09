# Research: prior art (header dropdowns under the quick view)

Limits: this run had no shell, so `git log --grep` was not run; the search was done with file
grep over `spec_dd/`, `claude_plugins/` and the panel-framework source. No spec in
`spec_dd/1. next`, `2. in progress` or `3. done` is about this stacking bug, and none records a
layering rule beyond the decisions below.

## Here: what was decided and why

1. Header is `sticky top-0 z-30`. Spec `3. done/2026-05-30_13:27_header-bar-upgrades` (`1. spec.md`
   l.255, 384; `2. plan.md` l.177-179; `research_scroll_header.md` l.182): z-30 is "above general
   content, below modals", modals at `z-50`+. Written before any quick view sat beside the page.
   Sidebar drawer `z-40` with a `z-30` backdrop below the header (`2026-03-16 bugfix-expandable-sidebar`
   plan, qa_report l.40): the header is never covered by the sidebar.
2. Quick view is `z-index: 40` by design. Source: the panel framework's
   `panel_framework/templates/panel_framework/partials/quick_view_host.html` l.31-33 (repo
   `/home/sheena/workspace/software_factory/django-panel-framework.git/main`). Comment: "A non-modal
   dialog never reaches the top layer, so it must out-rank the sticky site header (.header's z-30)
   by hand." It is opened with `show()` at every width, never as a modal, so the page stays usable
   beside it (l.10-16). So the drawer deliberately beats the header, and the header's dropdowns
   (inside the header's stacking context at z-30) cannot beat it by raising their own z-index. The
   modal host in the same package uses `z-index: 50`.
3. In-header panels today:
   - Messages panel `comms/templates/comms/partials/messages_button.html` l.48: `fixed inset-0 z-50
     ... sm:absolute sm:right-0 sm:top-full`, Alpine `x-show` + `x-on:click.away`. Notification bell
     `notification_bell.html` l.40 is identical in shape. Both are `absolute`/`fixed` children of
     the z-30 header, so their `z-50` only ranks inside the header. This is the bug.
   - `cotton/dropdown-menu.html` (the generic menu, `panelDropdownMenu`/`dropdownMenu` Alpine)
     uses `z-[9999]`, `fixed`, placed by `positionMenu()`. Pinned by tests
     `educator_interface/tests/panels/common/test_table_toolbar_markup.py` l.110, 259 (the literal
     markup string includes `z-[9999]`). A popover migration of this component changes those
     expected strings. A bigger z-index never helps against the quick view when the menu sits in
     the header, for the same reason as above.
   - It has an `@claude` comment (l.29-33) about close-on-scroll with the sticky header; keep it.
4. Earlier "popover" work in FLS is not the HTML `popover` attribute: the organisation switcher
   (`3. done/2026-12-08_16:13_panels-framework-add-organisation-switcher`) is a fixed-position Alpine
   panel "popover" from `lg` and in flow below; Playwright tests
   `educator_interface/tests/playwright/test_organisation_switcher_flow.py` and
   `test_mobile_navigation_flow.py` assert its position under the trigger (its prior fixes were
   about a fixed popover landing off-screen with many options). Those tests are the model for
   position assertions.
5. Top layer was already recommended in a queued spec:
   `1. next/educator-interface-helptext-and-plugin-hygene/research_help_patterns.md` l.56-101:
   `popover="auto"` is Baseline Widely available (April 2024), gives top layer, light dismiss, Esc
   close and focus return to the invoker, and avoids clipping by sticky headers and overflow-hidden
   panels. `popover="hint"`/`interestfor` is Chrome-only (142), treat as optional. CSS anchor
   positioning support was "not checked" there. `1. next/educator-interface-helptext-and-plugin-hygene-1-help-widget/idea.md`
   l.50 leaves "native popover or Alpine-only" open. No FLS template uses `popover` yet, so this
   spec would be the first; the help-widget spec should reuse whatever helper is built.
6. Package uses the CSP Alpine build (`x-data` values are registered names); any inline
   `x-on:...` expression must be a method on a registered component. Rule file:
   `claude_plugins/fls-dev/skills/alpine-js/SKILL.md` l.54 (panel framework owns `quickView`,
   `panelDropdownMenu`, `sidePanel` etc.).
7. No rule or memory file records a z-index scale or layering policy (only
   `.claude/agent-memory/ds-code-reviewer/MEMORY.md` l.38 on table sticky z-30/20/10).

Implication for the fix: because the quick view is a non-modal dialog (not top layer), a top-layer
popover from the header beats it regardless of z-index. If the quick view ever moved to `showModal()`
it would enter the top layer too and ordering would then be by when each opened (later on top,
unless a popover is opened inside the dialog), so the current `show()` choice is what makes the
chosen fix work.

## Elsewhere: migrations to the Popover API and what went wrong

Few first-hand migration write-ups exist; most findings are WebKit/Chrome bug reports and guides.
I did not find a GitHub (Primer) or Bootstrap account of migrating dropdowns to `popover`:
Primer View Components' ActionMenu still uses an `anchored-position` element with `popover="manual"`
and absolute positioning; a Primer React PR adds an anchor-positioned `[popover]` base but not an
ActionMenu migration. Shoelace/Web Awesome not verified. Atlassian has an `@atlaskit/top-layer`
package (not read in detail).

Reported pitfalls:
- Safari does not implement `overlay: auto`, so a popover stays at its normal layout position until
  positioned explicitly (WebKit bug 295322). https://onbugs.webkit.org/show_bug.cgi?id=295322
- A popover can lose top-layer stacking during a `transition-behavior: allow-discrete` close in
  Safari, so page content overlaps it while fading out (WebKit bug 299081).
  https://bugs.webkit.org/show_bug.cgi?id=299081
- Anchor tracking fails for anchors moved with `transform`/`translate` in Safari and Firefox
  (WebKit bug 309921). https://bugs.webkit.org/show_bug.cgi?id=309921
- Focus handling inside shadow-DOM popovers is unreliable in Firefox and Safari (compat tracker;
  not relevant unless FLS uses shadow DOM, which it does not).
- A popover does not trap focus; opening it makes the next tab stop inside it. Use `<dialog>` when
  a trap is wanted. https://developer.mozilla.org/en-US/docs/Web/API/Popover_API/Using
- Without CSS anchor positioning a popover centres in the viewport by default (UA style
  `inset: 0; margin: auto`), so a dropdown must set its own `position`/`inset`/`margin` (FLS's
  existing `positionMenu()` JS can keep doing this). The oddbird polyfill does not support implicit
  anchors or `position-area` on popovers; use explicit `anchor()` insets.
  https://developer.chrome.com/docs/modern-web-guidance/guides/ui-atoms/viewport-aware-dropdowns
- Chrome's guide recommends `popover="auto"` for top-layer dropdowns, with anchor positioning
  tethering them to a trigger outside the top layer.
  https://developer.chrome.com/blog/introducing-popover-api

Other references: https://developer.mozilla.org/en-US/docs/Web/API/Popover_API ,
https://github.com/primer/react/pull/8168/files ,
https://cdn.jsdelivr.net/npm/@atlaskit/top-layer@1.8.1/README.md

Not found / not verified (flag for the spec): Playwright-specific accounts (Playwright's
`toBeVisible` and `:popover-open` work normally; clicks hit-test the top layer, so a failing
"covered by" check is exactly how this bug would be caught: assert `elementFromPoint` at
"See all messages" returns it with a quick view open); how Alpine `x-on:click.away` behaves for a
top-layer element (clicks inside it are still DOM descendants of the wrapper only if the popover is
not moved; native `popover="auto"` light dismiss may replace it); interplay between `popover="auto"`
light dismiss and Alpine `x-show`/`aria-expanded` state (use the `toggle` event to sync);
a `popover="auto"` open closes other auto popovers that are not ancestors, so opening Messages would
close an open Notifications panel (probably desirable) but must not close the quick view (a dialog,
not a popover, so it stays).

status: ok
