---
name: admin-interface
description: "`SiteAwareModelAdmin` is mandatory for every FLS admin class (multi-tenant admin). Use alongside ds:admin-interface when creating or modifying admin classes in the FreedomLS repo."
allowed-tools: Read, Grep, Glob
---

# Admin interface (FreedomLS overlay)

Read `Skill(ds:admin-interface)` first. It routes to one resource per theme; FLS sets `Admin theme: unfold` and `Object permissions (django-guardian): enabled` in `.claude/ds/config.md`, so the files that apply are the `ds` plugin's `admin_unfold.md` and `admin_guardian.md`, never `admin_standard.md`. This overlay adds the one-home rule and the site-aware requirement.

Full patterns and examples: `${CLAUDE_PLUGIN_ROOT}/resources/admin_interface.md`.

## FLS key rules

- **One home.** Anything scoped to an organisation, cohort, learner or registration lives only in the educator interface, never also in the admin. A model of that kind gets no admin page; a page for one that exists is a bug to move, not copy. The admin is for what has no organisation to scope it:
  - site-wide settings (one row per site, such as `SiteSignupPolicy`, `SiteDeadlineConfig`, `SiteMessagingConfig`, `SiteTimeZoneConfig`, `SitePublicProfileConfig`);
  - platform operations (API keys, webhooks, outbound mail, login lockouts, background tasks, referral tracking);
  - superuser-only tools no educator role may hold (user accounts and their flags, force delete, erasing an anonymous applicant).

  An organisation-scoped screen that needs an admin lookup (an `autocomplete_fields` target) is the one reason to keep an admin class on such a model, and it stays view-only. The educator-side homes are in `Skill(fls-dev:educator-interface)`.
- All admin classes extend `SiteAwareModelAdmin` (not plain `ModelAdmin`).
- Use Unfold's `ModelAdmin` as the base; `SiteAwareModelAdmin` re-exports it.
- Inlines extend Unfold's `TabularInline` or `StackedInline` (`from unfold.admin import TabularInline`), not Django's `admin.TabularInline`. Example: `CoursePauseInline` in `freedom_ls/deadlines/admin.py`, through its `ReadOnlyInline` base. There is no site-aware inline base, so `SiteAwareModelAdmin`'s `exclude` does not reach inlines: an inline on a site-aware model keeps `site` out itself with an explicit `fields` list or `exclude = ["site"]`.
- An admin that needs a CSV export extends `SiteAwareExportModelAdmin` (same module) and declares `resource_classes` with a `SiteAwareModelResource` subclass from `freedom_ls/site_aware_models/admin_exports.py`. Never set `IMPORT_EXPORT_FORMATS` or `IMPORT_EXPORT_ESCAPE_FORMULAE_ON_EXPORT`: the base fixes the format in code so formula escaping and the BOM cannot be lost.
- Never display or allow editing of the `site` field. `SiteAwareModelAdmin` excludes it automatically; a base that doesn't inherit from it (e.g. `GuardedModelAdmin`) needs a manual `exclude = ["site"]`, as does every inline.
