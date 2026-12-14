---
requires_migrations: false
requires_template_review: true
changed_template_paths:
  - panel_framework/partials/scope_switcher.html
requires_settings_change: false
changed_settings: []
requires_package_upgrade: true
changed_packages:
  - django-panel-framework==0.12.0
requires_npm_install: false
changed_npm_packages: []
requires_tailwind_rebuild: true
---

# Upgrade notes: user-manual-bugs-open-a-cohort-report-2026-12-09-upstream

## Breaking changes

None for a project that does not override the Organisation switcher.

The educator Organisation switcher now draws each organisation's `profile_logo`, else its `logo`,
else its initials. FLS does this through `EDUCATOR_SCOPE.image_url_of`
(`freedom_ls/educator_interface/scoping.py`, set to `organisation_mark_url`), which
django-panel-framework 0.12.0 supports.

The 0.12.0 partial marks the logo image `data-scope-image`, not `data-scope-logo`. A project test
that looks for `data-scope-logo` fails until it is updated.

## Manual steps

1. Install django-panel-framework 0.12.0 (`uv sync`) and rebuild the Tailwind CSS bundle.
2. If your project shadows `panel_framework/partials/scope_switcher.html` to draw organisation
   logos, delete that override and the template tag that supplied the logo URL. The framework
   partial now draws the logo itself. Change any test that checks for `data-scope-logo` to check
   for `data-scope-image`.
3. If your project shadows `panel_framework/partials/scope_switcher.html` for another reason, diff
   your override against the 0.12.0 partial and re-apply your changes to it.

No migrations and no settings changes.
