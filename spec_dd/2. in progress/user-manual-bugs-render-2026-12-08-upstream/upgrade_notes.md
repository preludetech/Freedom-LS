---
requires_migrations: false
requires_template_review: false
changed_template_paths: []
requires_settings_change: false
changed_settings: []
requires_package_upgrade: true
changed_packages:
  - django-unfold==0.112.0
requires_npm_install: false
changed_npm_packages: []
requires_tailwind_rebuild: false
---

# Upgrade notes: user-manual-bugs-render-2026-12-08-upstream

FLS now requires `django-unfold>=0.112.0` (it was `>=0.83.0`, locked at 0.87.0). No other package moved in `uv.lock`.

## Breaking changes

These affect a downstream project only where its own code uses unfold directly:

- `unfold/admin.py` is now the package `unfold/admin/`, and `unfold.mixins` moved to `unfold.admin.mixins`. An import from `unfold.mixins` fails at startup. `from unfold.admin import ModelAdmin, TabularInline, StackedInline` still works.
- Unfold's `get_actions_detail(self, request, object_id)` now types `object_id` as `int | str`. An override annotated `object_id: str` fails mypy or pyright, and any call such as `unquote(object_id)` needs `unquote(str(object_id))`. FLS's own overrides in `freedom_ls/api_admin/admin.py`, `freedom_ls/deadlines/admin.py` and `freedom_ls/mail/admin.py` show the change.
- Unfold 0.111.0 moved its admin to HTMX 4. A project admin template that adds its own `hx-` attributes or loads HTMX 2.x on an admin page needs checking against HTMX 4.
- Below the `lg` breakpoint, unfold 0.112.0 renders changelists as scrolling tables instead of stacked cards. FLS dropped the card-layout rules from `freedom_ls/site_aware_models/static/site_aware_models/css/admin.css`. A project that copied or shadowed that stylesheet should drop the same `#result_list` rules.

## Manual steps

1. Run `uv sync` (or `uv lock --upgrade-package django-unfold`) so the project resolves django-unfold 0.112.0.
2. Run `uv run manage.py check` and your type checker. Fix any `unfold.mixins` import or `get_actions_detail` signature they report.
3. If the project has its own admin templates, open each affected admin page once. Unfold's redesign (sidebar, colours, icons) is expected; an error page or a console error is not.

No migrations, settings, npm or Tailwind changes.
