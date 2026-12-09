---
requires_migrations: false
requires_template_review: true
changed_template_paths:
  - freedom_ls/base/templates/cotton/dropdown-menu.html
  - freedom_ls/base/templates/partials/header_bar.html
  - freedom_ls/base/templates/partials/header_bar_user_menu.html
  - freedom_ls/comms/templates/comms/partials/messages_button.html
  - freedom_ls/comms/templates/comms/partials/notification_bell.html
requires_settings_change: false
changed_settings: []
requires_package_upgrade: false
changed_packages: []
requires_npm_install: false
changed_npm_packages: []
requires_tailwind_rebuild: false
---

# Upgrade notes: user-manual-bugs-message-a-learner

The header's Messages panel, notification bell panel and account menu now open in the browser's top
layer as `popover="manual"` elements, so they paint above the educator quick view.

## Breaking changes

None for a project that does not override the templates listed above.

A project that overrides any of them keeps the old behaviour (the menu opens under the quick view)
until it takes the new markup:

- `comms/partials/messages_button.html` and `comms/partials/notification_bell.html`: the panel is
  `popover="manual"` with the `top-layer-popover` class and no `x-show`, `x-cloak` or
  `x-transition`; Escape is `x-on:keydown.escape.window.capture="onEscape"`; the wrapper adds
  `x-on:resize.window="onResize"`. The Alpine components `messagesPanel` and `notificationBell` now
  call `showPopover()` on that panel, so an override that keeps the old `x-show` panel breaks.
- `partials/header_bar.html`: now holds the `<style>` block that defines `.top-layer-popover`. An
  override must keep that block, or the popover panels show the browser's default popover styling.
- `partials/header_bar_user_menu.html`: passes `top_layer="true"` to `<c-dropdown-menu>`.
- `cotton/dropdown-menu.html`: gains an optional `top_layer` attribute. Without it the component
  renders as before.

The comms Alpine components now use `setPopoverOpen` and `positionBelowTrigger`, globals defined in
`freedom_ls/base/static/base/js/alpine-components.js`. A project that replaces that script must keep
both functions.

## Manual steps

If you override any template listed in `changed_template_paths`, re-apply your customisations on
top of the new FLS version. Otherwise, no action needed.
