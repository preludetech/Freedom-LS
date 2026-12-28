# Configuration and extension

FLS is installed into a host Django project, as a git submodule, and the host keeps override priority at every layer. Each app declares its settings and their defaults in its `config.py`, listed under [Settings](#settings).

## Theming tiers

Use the lowest tier that does the job. The three combine. [Theming FreedomLS](../how%20tos/theme-fls.md) has the detail.

- **Tier 1, CSS tokens.** Override colour, shape and type tokens in the theme's stylesheet. This covers most branding, with no template change.
- **Tier 2, component slots and classes.** The course card and course row take `eyebrow` and `footer` slots and a mergeable `class`, which changes their content and layout without forking their logic.
- **Tier 3, whole-file shadowing.** A file at the same relative path in the theme's template directory replaces an FLS template. A component keeps its styling in its own template, so shadowing that one file is the normal way to restyle a widget. Keep the [structural hooks](../how%20tos/theme-fls.md#structural-hooks-an-override-must-keep) that FLS's tests rely on.

`FLS_THEME` picks the theme (`default` or `first_class` ship) for both the Tailwind build and template resolution, so changing it needs a Tailwind rebuild.

No setting controls the footer. Add a link with a `footer_links` [page part](#overriding-fls-from-a-host-project); for other changes, replace `freedom_ls/base/templates/partials/footer_bar.html`.

The cohort report takes its palette from the built theme stylesheet, apart from its page and table backgrounds, which stay white and light grey because a tinted surface reads as a panel on paper. It names no font family of its own: a project brands it with font files and the `REPORTS_FONT_*` settings.

## Branding, icons and admonitions

- Logos, favicon and display name: `SiteAwareModelsConfig.declared_settings` in `freedom_ls/site_aware_models/config.py`. `HEADER_TITLE` also names the installation in emails and reports, and `HEADER_LOGO_ON_DARK_STATIC_PATH` is the logo on the report's cover band.
- Icons are referenced by semantic name. A host adds names, SVG files or whole Iconify sets through `freedom_ls/icons/config.py`. FLS ships the glyphs its own mappings use; other glyphs for courses or callouts need `SEMANTIC_ICONS_ICONIFY_DIR` pointed at the full Iconify data.
- Admonition callout types: the default `ADMONITION_TYPES` in `config/settings_base.py`. A host adds or overrides types with no template or migration change. The setting is required and holds the whole dictionary: settings that import FLS's base merge into it, as `config/settings_dev.py` does, and other hosts copy it first. The `default` entry is required: an unknown type renders in it.

## Course access

Each course's content file sets its access configuration and visibility. The backend named by `COURSE_ACCESS_BACKEND` decides self-enrolment, application, content access and the call to action.

- The setting has no built-in default, so a host must set it. `config/settings_base.py` picks the application-gated backend. `FreeOnlyCourseAccessBackend` (`freedom_ls/course_access/backends.py`) removes the apply flow, its call to action and its dashboard panel.
- A new access model is a backend class plus a settings change, with no template, view or migration work. A backend can override `get_access_for_request` to recognise a visitor with no account, as the application backend does for anonymous applicants.
- A backend with its own configuration keys validates them in `validate_course_config`; the default `COURSE_ACCESS_CONFIG_VALIDATOR` delegates to the active backend. After a backend swap, `manage.py check` reports each course whose stored configuration the new one rejects.
- `get_course_access_backend` (`freedom_ls/course_access/loader.py`) wraps every backend in visibility and deadline enforcement. A custom backend handles neither, and cannot opt out.
- Visibility (`published`, `coming_soon`, `hidden`) is independent of access type. A coming-soon course is listed but closed to enrolment; a hidden one is unlisted and returns not-found. Registered learners keep their access under both. Retired courses, and courses outside the user's [organisation audience](./multi-tenancy-and-isolation.md#organisations), are closed too.

Two dev and staging switches, `OVERRIDE_COURSE_VISIBILITY_TO_VISIBLE` and `OVERRIDE_COURSE_ACCESS_TO_FREE`, preview courses as launched or free without writing to the database. A system check warns, without blocking, when either is on with `DEBUG` off.

## Deadline policy

`DEADLINE_POLICY_DEFAULTS` sits beneath the policy settings administrators choose per site, organisation, course, cohort and registration. `DEADLINE_POLICY` replaces how the layers combine. Both default in `freedom_ls/deadlines/config.py`. The same policy decides whether learners may pause their own course.

## Overriding FLS from a host project

- List a host app **before** the `freedom_ls.*` entries in `INSTALLED_APPS` for its templates, static files and management commands to override FLS's: Django takes the first match. The host's template directories are searched before any app's.
- To add to the header, user menu, footer or page head, call `register_page_part` (`freedom_ls/base/page_parts.py`) from the host app's `AppConfig.ready()`; no template override is needed. The places are the `{% page_parts %}` tags in `freedom_ls/base/templates/_base.html` and `partials/`, so an override that drops a tag loses every app's parts there.
- To add a section to the account area, call `contribute_section` (`freedom_ls/accounts/contributions.py`). To open a page to signed-in users who have not finished registering, call `exempt_from_registration_gate` (`freedom_ls/accounts/middleware.py`). Call both from `AppConfig.ready()`.
- To add a count column to the educator course list, call `register_course_list_count` (`freedom_ls/content_engine/course_list_counts.py`) from `AppConfig.ready()`. The count covers every organisation on the site, unlike the learner and cohort counts beside it, so register only a relation whose total any organisation's educators may see. Viewers who cannot see cohorts do not get the column.
- `register_page_link` (`freedom_ls/base/page_links.py`) and `register_notification_url` (`freedom_ls/comms/notification_urls.py`) keep the last registration, and `ready()` runs in `INSTALLED_APPS` order. To redirect a name FLS registers, register from an app listed after the FLS app that registers it, so a host app listed before `freedom_ls.*` cannot do it.
- For a notification category, a `url_builder` set in `NOTIFICATION_CATEGORIES` wins over any registration. `url_builder=None` means "use the registered builder"; for no link, name a function that returns `None`.
- `freedom_ls.base_roles` is a required app: it registers the base roles with `role_based_permissions`, and without it reading them raises `ImproperlyConfigured` (`freedom_ls/role_based_permissions/loader.py`).
- List `freedom_ls.accounts` before `allauth` and `freedom_ls.accounts.allauth_config.AllauthAccountConfig`, or allauth's own login, signup and password pages show.
- The educator interface and account pages are built on [`django-panel-framework`](https://github.com/preludetech/django-panel-framework), a separate dependency. Its templates are overridden by path too.
- A host adds content widgets through the markdown tag allowlist: see [custom content widgets](../how%20tos/custom-content-widgets.md).
- The `blog` app is optional. Without it, article links render as plain text and article cards render nothing.
- `hr_attributes` is optional. `registration_rules` is a second optional app that requires `hr_attributes` and `course_recommendations`.
- `public_profiles` is optional. A host that installs it also includes `freedom_ls.public_profiles.urls`, and each site's public profiles stay off until its `SitePublicProfileConfig` enables them.
- **The cohort report's at-risk rules are the exception.** They are the fixed list `AT_RISK_RULES` in `freedom_ls/reports/at_risk.py`, with no setting or database configuration, so a project that needs its own rule or inactivity threshold forks.

## Conformance suite

`freedom_ls/contrib/conformance/` answers whether a host has wired FLS up correctly, catching what passes Django's checks and fails for a learner. A host imports it into its own tests (opt-in); run it before a deploy. It needs no database connection or network. It covers:

- FLS's URL wiring, including the sitemap and robots routes a host supplies.
- That the configured course access backend loads and instantiates.
- That the active theme and icon set resolve.
- That models and migrations agree.
- That the admin registry survives an `INSTALLED_APPS` override.

It skips probes for apps the host has not installed. `conformance.drop(...)` turns off a probe for a page the host customised; probes for routes other FLS code depends on stay on.

## Boot-time system checks

Each app's `checks.py` reports wiring mistakes. An error stops `runserver`, `migrate` and `check`; a WSGI server runs no system checks, so run `check --deploy` in the deploy sequence. A required setting left unset and an access backend from an uninstalled app are errors. A sitemap route without `django.contrib.sitemaps`, and a production task backend that runs inside the request or not at all, are warnings. `SILENCED_SYSTEM_CHECKS` accepts one deliberately.

A theme that does not resolve, and a missing production `SECRET_KEY` or `WEBHOOK_ENCRYPTION_SALT`, fail at settings import, whatever the server.

## Settings

Each file's `declared_settings` holds the names and defaults.

- `freedom_ls/accounts/config.py`: signup, required name and terms, registration forms, legal documents manifest, client IP header. A site's own signup policy overrides the signup defaults.
- `freedom_ls/api/config.py`: API throttle and page size.
- `freedom_ls/audit_log/config.py`: extra audit actions, [audit log](./security-and-data-handling.md#audit-log) retention.
- `freedom_ls/base/config.py`: email CSS inlining, visitor country header.
- `freedom_ls/blog/config.py`: blog URL prefix and name.
- `freedom_ls/comms/config.py`: notifications, messaging switch and policy, polling. `NOTIFICATIONS_ENABLED` only shows the bell: notifications are recorded either way.
- `freedom_ls/content_engine/config.py`: admonitions, course media storage, currency and price locale (prices are display only, FLS takes no payment), article bylines.
- `freedom_ls/course_access/config.py`: access backend, preview overrides.
- `freedom_ls/deadlines/config.py`: deadline policy.
- `freedom_ls/deployment/config.py`: Sentry, PostHog, worker heartbeat, housekeeping windows.
- `freedom_ls/dev_tools/config.py`: developer tools switch.
- `freedom_ls/form_engine/config.py`: quiz declaration text.
- `freedom_ls/google_tag/config.py`: Google Analytics and Ads.
- `freedom_ls/health/config.py`: readiness checks.
- `freedom_ls/icons/config.py`: icon set, names, SVGs.
- `freedom_ls/learner_management/config.py`: learner import row cap, bulk record retention.
- `freedom_ls/mail/config.py`: email queue, retries, retention.
- `freedom_ls/markdown_rendering/config.py`: allowed markdown tags.
- `freedom_ls/messaging_policy/config.py`: who learners may message by default, offered educator roles.
- `freedom_ls/meta_pixel/config.py`, `freedom_ls/tiktok_pixel/config.py`: ad pixel IDs.
- `freedom_ls/organisations/config.py`: organisation logo storage.
- `freedom_ls/referral_tracking/config.py`: attribution cookie, window, rate limits, retention.
- `freedom_ls/registration_rules/config.py`: rule kinds, batch size.
- `freedom_ls/reports/config.py`: report storage, size caps, fonts.
- `freedom_ls/revision/config.py`: revision sessions.
- `freedom_ls/role_based_permissions/config.py`: permission modules.
- `freedom_ls/site_aware_models/config.py`: site pinning, branding.
- `freedom_ls/webhooks/config.py`: webhook event types.
- `panel_framework/config.py` (installed package): table page size, bulk action background threshold.

`DJANGO_ADMIN_URL` (read in `config/urls.py`) moves the admin off its default path, which cuts automated discovery in production. Email backend variables are in `config/settings_prod.py`; see [background tasks](./deployment.md#background-tasks).
