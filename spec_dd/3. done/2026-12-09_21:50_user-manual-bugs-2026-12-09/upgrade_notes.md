---
requires_migrations: false
requires_template_review: true
changed_template_paths:
  - freedom_ls/base/templates/partials/messages.html
  - freedom_ls/learner_interface/templates/learner_interface/_course_base.html
  - freedom_ls/learner_interface/templates/learner_interface/course_detail.html
requires_settings_change: false
changed_settings: []
requires_package_upgrade: false
changed_packages: []
requires_npm_install: false
changed_npm_packages: []
requires_tailwind_rebuild: false
---

# Upgrade notes: user-manual-bugs-2026-12-09

## Breaking changes

None.

## Manual steps

Review these templates if your project overrides them:

- `freedom_ls/base/templates/partials/messages.html`: the toast stack now skips every callout
  message through the `is_callout_message` filter (from `base_tags`) instead of checking for the
  `auto_exit` tag. An override that still checks only `'auto_exit' not in message.tags` shows the
  new `locked_item` message as a toast as well as the callout on the course player. Replace that
  check with `not message|is_callout_message`.
- `freedom_ls/learner_interface/templates/learner_interface/_course_base.html`: the `page_title`
  block now includes `learner_interface/partials/locked_item_notice.html` first. An override of
  that block needs the same include, or a learner sent on from a locked item gets no notice.
- `freedom_ls/learner_interface/templates/learner_interface/course_detail.html`: the acquisition
  heading and subtext now show only when `is_registered` is false. Apply the same condition in an
  override.

No migrations, settings, packages or CSS rebuild.
