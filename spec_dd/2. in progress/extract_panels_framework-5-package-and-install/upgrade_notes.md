---
requires_migrations: true
requires_template_review: true
changed_template_paths:
  - panel_framework/reference/base.html
  - cotton/panel-back-link.html
  - cotton/panel-button-group.html
  - cotton/panel-button.html
  - cotton/panel-callout.html
  - cotton/panel-chip.html
  - cotton/panel-date.html
  - cotton/panel-datetime.html
  - cotton/panel-dropdown-menu-separator.html
  - cotton/panel-dropdown-menu.html
  - cotton/panel-icon.html
  - cotton/panel-page.html
  - cotton/panel-pagination.html
  - account/password_set.html
  - accounts/panels/name.html
  - accounts/partials/name_form.html
  - accounts/partials/password_form.html
  - accounts/partials/profile_picture_form.html
  - educator_interface/panels/cohort_name.html
  - educator_interface/partials/cohort_name_form.html
  - educator_interface/partials/inline_record_form.html
  - educator_interface/partials/learner_name_form.html
  - educator_interface/panels/learner_courses.html
requires_settings_change: true
changed_settings:
  - INSTALLED_APPS          # hard: "freedom_ls.panel_framework" no longer exists
  - SILENCED_SYSTEM_CHECKS  # optional: only if the project silenced a freedom_ls_panel_framework.* check
requires_package_upgrade: true
changed_packages:
  - django-panel-framework @ git+https://github.com/preludetech/django-panel-framework.git@v0.5.0
requires_npm_install: false
changed_npm_packages: []
requires_tailwind_rebuild: true
---

# Upgrade notes: extract_panels_framework-5-package-and-install

The panel framework has left FLS. It is now the `django-panel-framework` package
(github.com/preludetech/django-panel-framework, MIT), which FLS depends on by git tag `v0.5.0`.

## Breaking changes

- `freedom_ls/panel_framework/` is gone. The import prefix is now `panel_framework`
  (for example `from panel_framework.models import RunStatus`), and the app label is
  `panel_framework` instead of `freedom_ls_panel_framework`.
- System check ids are now `panel_framework.E001` to `panel_framework.E010`, renamed from
  `freedom_ls_panel_framework.<code>` with the same codes.
- `freedom_ls_educator_interface` migration `0004_drop_legacy_panel_framework` drops the
  `freedom_ls_panel_framework_bulkactionrun` table, its `django_migrations` rows and its content
  types (deleting rows that cascade from them, such as permissions and admin log entries). Bulk
  action run history from before the upgrade is not carried over. Audit log entries that pointed
  at the old content type are moved to the `panel_framework` one. Migrations `0001` to `0003` of
  the same app are now no-ops.
- Templates the project may override:
  - The framework templates in `changed_template_paths` (`cotton/panel-*.html`,
    `panel_framework/reference/base.html`) now come from the installed package. Overrides still
    work by path, as long as the overriding app sits before `"panel_framework"` in
    `INSTALLED_APPS`. Compare each override with the package's copy at `v0.5.0`.
  - Deleted from FLS, so an override of them no longer renders anywhere:
    `accounts/panels/name.html`, `accounts/partials/name_form.html`,
    `accounts/partials/password_form.html`, `accounts/partials/profile_picture_form.html`,
    `educator_interface/panels/cohort_name.html`,
    `educator_interface/partials/cohort_name_form.html`,
    `educator_interface/partials/inline_record_form.html` and
    `educator_interface/partials/learner_name_form.html`. Those panels are now rendered by the
    framework's inline record form.
  - New: `account/password_set.html` in `freedom_ls/base/templates/` overrides allauth's
    set-password page. A project with its own `account/password_set.html` should check which wins.
  - `educator_interface/panels/learner_courses.html` (the learner Courses tab) is now the
    registrations table. Quiz results and completed items moved to a new learner course page.

## Manual steps

1. Run `uv lock` and `uv sync`. The package arrives through `freedom_ls`, so the project's
   `pyproject.toml` needs no entry. The install needs `git` wherever dependencies are installed,
   including Docker build stages.
2. In `INSTALLED_APPS`, replace `"freedom_ls.panel_framework"` with `"panel_framework"` in the
   same place, after `"freedom_ls.base"`.
3. Change any `include("freedom_ls.panel_framework.urls")` to `include("panel_framework.urls")`.
4. Rename any `freedom_ls_panel_framework.*` entry in `SILENCED_SYSTEM_CHECKS` to
   `panel_framework.*`, and any `freedom_ls.panel_framework…` dotted value in the project's own
   settings to `panel_framework…`. Then grep the project for `freedom_ls.panel_framework` and
   `freedom_ls_panel_framework`; nothing should remain.
5. Make the Tailwind build read the framework from the installed package: run
   `uv run manage.py write_panel_framework_css` before every build and `@import` the file it
   writes (FLS uses `tailwind.panel_framework.css`). Replace any `@import` or `@source` that
   pointed at `freedom_ls/panel_framework/`. `[x-cloak]` and the selection bar's
   `[data-selection-bar-pending]` rule now come from that import; remove project copies if they
   duplicate it. If Tailwind builds in a Node-only Docker stage, feed it the installed
   `panel_framework` directory from a Python stage that ran first.
6. Rebuild Tailwind, then run `uv run manage.py migrate` and `uv run manage.py check`.
7. Only for a project that loads FLS's Claude Code plugins from `claude_plugins/`: load the new
   `plugin-base` plugin the same way the project loads the others, then run `/sdd:init`. Every
   plugin's init now runs through `plugin-base`. `/sdd:init` adds a `## Plugin` section with a
   `Plugin directory` key to `.claude/sdd/config.md`. The `sdd` commands now find their scripts
   through that key, so until it is set `/sdd:finish_worktree`, `/sdd:do_qa`, `/sdd:qa_fix`,
   `/sdd:register_design` and the pre-step rebase cannot find them. Init changes nothing else
   already in the file.
8. For the same projects, when they use `fls-dev`: run `/fls-dev:init` as well. It adds a
   `## Plugins` section to `.claude/fls-dev/config.md` with `sdd directory`, `ds directory` and
   `xpkg directory`, and fills each from where that plugin sits. `fls-dev` now finds the other
   plugins through those keys. Until `ds directory` is set, `install_dev.sh` stops with a message
   naming the key, and `/fls-dev:update_upgrade_notes`, `/fls-dev:update_product_docs` and the
   other `fls-dev` commands cannot find the `sdd` files they read. `xpkg directory` stays blank in
   a project with no extracted packages.
