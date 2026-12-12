---
requires_migrations: false
requires_template_review: true
changed_template_paths:
  - freedom_ls/learner_interface/templates/learner_interface/partials/course_list.html
requires_settings_change: false
changed_settings: []
requires_package_upgrade: false
changed_packages: []
requires_npm_install: false
changed_npm_packages: []
requires_tailwind_rebuild: false
---

# Upgrade notes: user-manual-bugs-render-2026-12-09-manual-render-3-upstream

## Breaking changes

None.

Two behaviours change:

- A course category's `description` now renders as inline Markdown in its section on the learner
  dashboard: bold, italic, code and links. Headings, lists and HTML are not shown. A description
  that holds literal `*`, `_` or backtick characters will read differently, so check the
  descriptions in your `course_categories.yaml`.
- The course outline marks a topic **In progress** on the first page that opens it. Before, it read
  **Not started** until the next page load.

## Manual steps

- If your project overrides
  `freedom_ls/learner_interface/templates/learner_interface/partials/course_list.html`, re-apply
  the change: add `{% load markdown_rendering_tags %}` and render the section description as
  `{{ section.description|inline_markdown }}`. A project that does not override it has no action
  needed.
