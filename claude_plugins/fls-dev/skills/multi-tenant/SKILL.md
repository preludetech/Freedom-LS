---
name: multi-tenant
description: Django Sites framework, SiteAwareModel and site isolation in FreedomLS. Use when creating or modifying a model (is it site-aware?), writing queries (automatic site filtering), debugging cross-site data leakage, configuring a site-aware admin, or when the user mentions "site", "multi-tenant" or "SiteAwareModel".
allowed-tools: Read, Grep, Glob
---

# Multi-Tenancy

## Key Rules

- Extend `SiteAwareModel` for models that need site isolation (UUID pk + site FK).
- Extend `SiteAwareModelBase` for site isolation with a custom primary key.
- The manager's `get_queryset()` filters by current site automatically; never filter manually.
- On save, `site_id` auto-populates from the current request; never set it manually.
- `panel_framework.BulkActionRun` is a plain model, not a `SiteAwareModel`: `objects` is unfiltered, create passes `site=`, reads use `.for_request(request)` or `.for_site(site_id)`. See `Skill(panel-framework:actions-and-bulk-actions)` for the scoping rule.
- A test that needs a site takes the `mock_site_context` fixture, or `current_site` in an app that may not use `site_aware_models`. See "`mock_site_context` fixture" in `Skill(fls-dev:testing)`.

Full details: `${CLAUDE_PLUGIN_ROOT}/resources/multi_tenant.md`.
