---
requires_migrations: false
requires_template_review: true
changed_template_paths:
  - freedom_ls/base/templates/_base.html
  - freedom_ls/base/templates/_base_interface.html  # deleted
  - freedom_ls/base/templates/cotton/page.html
  - freedom_ls/base/templates/panel_framework/reference/base.html
  - freedom_ls/base/templates/partials/analytics_events.html
  - freedom_ls/accounts/templates/accounts/_account_shell.html
  - freedom_ls/accounts/templates/accounts/account_page.html
  - freedom_ls/accounts/templates/allauth/layouts/manage.html
  - freedom_ls/blog/templates/blog/article_detail.html
  - freedom_ls/course_applications/templates/course_applications/application_status.html
  - freedom_ls/course_applications/templates/course_applications/check_your_answers.html
  - freedom_ls/course_applications/templates/course_applications/form_page.html
  - freedom_ls/educator_interface/templates/educator_interface/_shell.html
  - freedom_ls/educator_interface/templates/educator_interface/interface.html
  - freedom_ls/educator_interface/templates/educator_interface/standalone_page.html
  - freedom_ls/learner_interface/templates/learner_interface/_course_base.html
  - freedom_ls/learner_interface/templates/learner_interface/_exam_runner_base.html
  - freedom_ls/learner_interface/templates/learner_interface/all_courses.html
  - freedom_ls/learner_interface/templates/learner_interface/course_detail.html
  - freedom_ls/learner_interface/templates/learner_interface/dashboard.html
  - freedom_ls/learner_interface/templates/learner_interface/partials/player_breadcrumbs.html
requires_settings_change: true
changed_settings:
  - PANEL_FRAMEWORK_SHELL_PARENT  # hard: must be "_base.html"; no check enforces it, pages lose the FLS site header and footer without it
  - TEMPLATES  # hard: add panel_framework.context_processors.shell_parent; panel_framework.W004 warns at boot when it is missing
requires_package_upgrade: true
changed_packages:
  - django-panel-framework  # from v0.8.1 to the release after v0.9.0; take the pin from FLS's pyproject.toml
requires_npm_install: false
changed_npm_packages: []
requires_tailwind_rebuild: true
---

# Upgrade notes: panel-framework-shell-adoption

FLS's educator, account and learner course layouts now render in the panel framework's own page
shell (`panel_framework/shell/base.html`), which extends FLS's `_base.html`. FLS's copy of that
shell, `_base_interface.html`, is gone. Pages look the same.

## Breaking changes

- **`freedom_ls/base/templates/_base_interface.html` is deleted.** A template that extends it must
  extend `panel_framework/shell/base.html` instead, or one of FLS's layouts
  (`educator_interface/_shell.html`, `accounts/_account_shell.html`,
  `learner_interface/_course_base.html`).
- **Blocks renamed in `_base.html`:** `extra_head` is now `head_extra`, and
  `extra_alpine_components` is now `alpine_components`. Django silently drops a block the parent
  doesn't define, so an override that still fills the old name renders nothing and raises no error.
- **Shell blocks renamed.** An override of a page under the three layouts that fills an old shell
  block must use the new name:

  | Old block | New block |
  | --- | --- |
  | `shell_class` | `wrapper_class` |
  | `sidebar_mobile_only_attr` | `wrapper_attrs` |
  | `sidebar_class` | append its classes to `grid_class` |
  | `sidebar_storage_key` | `navigation_storage_key` |
  | `sidebar_presentation` | `navigation_variant` |
  | `sidebar_heading_aria` | `navigation_label` |
  | `sidebar_body_class` | `navigation_body_class` |
  | `sidebar_body_top_pad` | removed |
  | `sidebar_content` | `navigation_content` |
  | `quick_view_host`, `modal_host` | `overlays` |

  `grid_class` and `main_class` keep their names. The learner course layout still defines
  `content_header_top`, `panel_toggle`, `panel_toggle_label`, `panel_toggle_icon`, `breadcrumbs`,
  `header_extra`, `page_title` and `header_width`.
- **Templates under the three layouts must not fill `body`, `pre-content` or `extra_body`.** The
  shell fills `_base.html`'s new `document_body` block, which wraps `<main class="grow">` and those
  blocks, so a fill of them no longer renders on a shell page.
- **One `<main>` per shell page.** On shell pages the `main` landmark is now `#interface-main`, the
  content column, not the whole shell. CSS or tests that select `main` on those pages may need
  updating.
- **The scope announcer renders once, from the shell's `overlays` block.** Remove any include of
  `panel_framework/partials/announcer_host.html` from an override of a shell page's `content` or of
  `allauth/layouts/manage.html`, or `#scope-announcer` renders twice.
- **Back link (panel framework v0.9.0).** An override of `educator_interface/interface.html` or
  `accounts/account_page.html` passes `breadcrumbs=breadcrumbs` in its `main_template_name`
  include. A host main template that doesn't extend `panel_framework/views/_main_base.html`
  includes `panel_framework/partials/breadcrumbs.html` in its own header, or the back link no
  longer shows. The out-of-band `#breadcrumbs` swap and the `oob` argument of
  `partials/breadcrumbs.html` are removed.
- **`partials/analytics_events.html`** is no longer included inside the educator and account
  `#interface-main`; the include at the end of `_base.html` covers those pages. The learner course
  layout includes it at the top of its `content_header` fill.

## Manual steps

1. Upgrade `django-panel-framework` to the version FLS's `pyproject.toml` pins, then `uv sync`.
2. If your settings don't inherit FLS's `config/settings_base.py`, set
   `PANEL_FRAMEWORK_SHELL_PARENT = "_base.html"` and add
   `"panel_framework.context_processors.shell_parent"` to `TEMPLATES[0]["OPTIONS"]["context_processors"]`.
   Then run `uv run manage.py check`: `panel_framework.W004` means the processor is missing.
3. Search your templates for `_base_interface.html`, `extra_head`, `extra_alpine_components` and the
   old shell block names above, and rename or repoint each one. Review overrides of the templates
   listed in `changed_template_paths`.
4. Rebuild Tailwind with `npm run tailwind_build`. It runs `manage.py write_panel_framework_css`,
   which now adds an `@import` of the package's `side_panel.css`; the side-panel rules that lived
   in `_base_interface.html`'s inline `<style>` blocks come from there now.
