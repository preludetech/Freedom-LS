---
requires_migrations: false
requires_template_review: false
changed_template_paths: []
requires_settings_change: true
changed_settings:
  - SEMANTIC_ICONS_NAMES  # optional: add icon names without editing freedom_ls
  - SEMANTIC_ICONS_SVG  # optional: draw a name with the project's own SVG file
  - SEMANTIC_ICONS_SETS  # optional: register a whole Iconify icon set the project ships
requires_package_upgrade: false
changed_packages: []
requires_npm_install: false
changed_npm_packages: []
requires_tailwind_rebuild: false
---

# Upgrade notes: extract-semantic-icons-app-2-host-icons

A project can now add icon names, draw names with its own SVG files and register its own icon
set, all through settings, without editing `freedom_ls`. A reusable app can add names by calling
`freedom_ls.icons.registry.register_names(app_label, names)` from its `AppConfig.ready()`. All
three new settings default to `{}`, so a project that sets none of them sees no change.

## Breaking changes

- An unknown icon name now raises `freedom_ls.icons.backend.UnknownIconError`, a subclass of
  `LookupError`. It used to raise a bare `KeyError`. Code that catches `KeyError` around
  `<c-icon>`, `{% icon %}` or `get_icon_backend().render(...)` must catch `LookupError` (or `UnknownIconError`)
  instead.
- The `icons.*` system checks now also cover names added by the host or by apps.
  `icons.E003`/`E004` check every glyph in the active set's merged mapping, and `icons.E005`
  and `icons.E006` accept an override for any registered name. `icons.E006` now also requires
  every variant-suffixed form of an override's glyph, as `icons.E004` does for mapped glyphs.
  An override that names a variant-specific glyph, such as phosphor's `star-fill`, now fails
  with `icons.E006`: point the override at the base glyph (`star`) instead.
- A variant the active set lacks now draws the set's `outline` glyph. It used to raise
  `ValueError`, so `variant="solid"` crashed on `lucide`. A variant no set has still raises.
- The `tabler` set now passes `manage.py check`. A tabler glyph with no `-filled` form draws its
  outline for `variant="solid"`; it used to fail with `icons.E004` and raise `KeyError`.

## Manual steps

- Run `manage.py check`. The new checks `icons.E009` to `icons.E017` report a malformed or
  inconsistent `SEMANTIC_ICONS_NAMES`, `SEMANTIC_ICONS_SVG` or `SEMANTIC_ICONS_SETS`, and
  `icons.E017` also reports a `SEMANTIC_ICONS_OVERRIDES` that is not a dict of strings. With none of
  these settings and no app registrations they print nothing.
- Code that tests whether a name exists against `freedom_ls.icons.semantic_names.SEMANTIC_ICON_NAMES`
  sees only the built-in names. Switch it to `freedom_ls.icons.registry.is_registered(name)`, which
  also knows host- and app-added names. First-Class's `lp_tags.py` guard is one such case.
- An icon a project draws in its own template tag (First-Class's `whatsapp_tags.py`, for example)
  can move to a `SEMANTIC_ICONS_NAMES` entry or a `SEMANTIC_ICONS_SVG` file and render through
  `<c-icon>`. This is optional.
- The settings, the SVG sanitising rules and the meaning of each check are documented in
  `claude_plugins/fls-dev/skills/icon-usage/resources/configuring-icons.md`.
