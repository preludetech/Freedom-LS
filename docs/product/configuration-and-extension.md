# Configuration and Extension

_Last updated: 2026-12-22_

## Summary

- Branding (logo, favicon, header title, email logo) is set through configuration — no template editing needed.
- Theming works at three increasing depths: override CSS tokens, fill slots inside components, or replace whole template files.
- Two themes ship (`default`, `first_class`), selected by `FLS_THEME`. Four icon sets are available, selected by `SEMANTIC_ICONS_SET`, and a deployment can add its own icons or icon set without changing FLS.
- Course access is a pluggable backend, so a deployment can offer free enrolment, application-gated courses, or a model of its own.
- [Deadline consequences](#deadline-policy) have a deployment-wide default, and the policy that decides them can be replaced.
- [Direct messaging](../user_manual/reference/about-messaging-settings.md) is off until `MESSAGING_ENABLED` is set. Who may message whom is decided by a swappable messaging policy; out of the box learners may message their educators and peer messaging stays closed.
- FLS is designed to be installed into a host Django project, which retains override priority at every layer.
- An opt-in conformance suite lets a downstream project verify it has wired FLS up correctly.
- Common wiring mistakes are reported by Django's configuration checks at boot, rather than as a runtime error on a learner's first request.

## Branding

These settings control visual and email branding without any template change. All are optional; FLS ships with defaults.

| Setting | Effect |
|---|---|
| `HEADER_LOGO_STATIC_PATH` | Logo in the navigation bar |
| `HEADER_LOGO_ON_DARK_STATIC_PATH` | Reversed logo variant, used where the platform mark sits on a strong colour fill — today, the [cohort report](../user_manual/educator/open-a-cohort-report.md) cover band |
| `FAVICON_STATIC_PATH` | Browser tab favicon |
| `HEADER_TITLE` | The installation's display name — shown in the navigation bar and the site footer's copyright line, and used in outbound email subject lines and bodies and on [cohort reports](../user_manual/educator/open-a-cohort-report.md) |
| `HEADER_TITLE_STYLE` | Inline CSS applied to the header title |
| `EMAIL_LOGO_STATIC_PATH` | Logo embedded in outbound emails |

## Three-Tier Theming

Each tier is independent and they can be combined.

**Tier 1 — CSS tokens.** Override colour, shape, and typography tokens in the active theme's stylesheet. No template changes. This covers most branding work: brand colours, fonts, rounded versus sharp corners.

**Tier 2 — component slots.** Course card and course row components expose named slots (`eyebrow`, `footer`) a downstream template can fill without forking the component, and accept a mergeable `class` attribute for layout tweaks. Changes content and layout within a component while leaving its logic alone.

**Tier 3 — whole-file shadowing.** Any FLS template can be replaced entirely by placing a file at the same relative path in the downstream project's theme template directory, which the template loader searches first. A replacement file is expected to preserve the small set of structural markers FLS's shipped tests rely on; they are listed in the [theming how-to](../how%20tos/theme-fls.md).

Each component carries its own styling in its own template, so one file is the whole component: shadowing it replaces the markup and the look together. That makes Tier 3 the normal way to restyle an individual component — a content widget, say — rather than a last resort. Only a handful of shared primitives the whole interface draws on are still styled centrally, through the theme stylesheet; the [theming how-to](../how%20tos/theme-fls.md) names them.

The site footer is one such component: a downstream project wanting different footer copy or links replaces that one file rather than forking the page shell around it. No setting controls footer content. By default it shows a copyright line and links to the site's terms of service and privacy policy.

**Report typography.** The [cohort report](../user_manual/educator/open-a-cohort-report.md) follows a similar model for typefaces and most of its colour: it names no font family of its own, and takes most of its palette from the built theme stylesheet so it matches whichever theme is active. Its page and table backgrounds are the one exception — they stay a fixed white and light grey whatever the active theme, because on paper a tinted surface colour reads as a panel laid over the page rather than as the page itself. A downstream project rebrands the report by supplying its own font files and overriding the font settings — no template changes needed. The settings are listed [below](#settings-reference).

## Themes and Icons

Two themes ship: **`default`** (the standard FLS style) and **`first_class`** (an alternative). The active one is chosen by `FLS_THEME`, which is read both at Tailwind build time — to decide which theme's CSS to compile — and at runtime for template resolution. **The Tailwind build must be re-run whenever `FLS_THEME` changes**; it cannot be switched at runtime alone.

Icons are referenced by semantic name (`lock`, `check`, `arrow-right`) rather than library-specific glyph names, and those names are mapped onto the active library. Four icon sets are implemented — `heroicons`, `lucide`, `tabler`, and `phosphor` — selected by `SEMANTIC_ICONS_SET`. A deployment can also, through settings alone, add icon names of its own (`SEMANTIC_ICONS_NAMES`), draw any name with its own SVG file (`SEMANTIC_ICONS_SVG`), or register a whole icon set it ships as Iconify data (`SEMANTIC_ICONS_SETS`) and make it the active set. Added names work wherever a built-in name does, including a course's icon. The glyphs those mappings use ship with FLS, so icons need no front-end packages; a deployment whose authors pick other glyphs for courses or callouts points `SEMANTIC_ICONS_ICONIFY_DIR` at the full Iconify icon data.

## Configurable Admonition Types

Course content can include typed "admonition" callout panels — *Note*, *Tip*, *Warning*, *Key Takeaways* and so on. The available set is configurable per deployment via `ADMONITION_TYPES`: a downstream project can add its own types, each with a label, a status colour, and an icon, or override the built-ins — with no template edits, database changes, or migrations. An unrecognised type falls back to a default style rather than failing.

For example, an aviation course might add a type for regulations; a parenting course might add "try this with your child".

How authors write them is covered by the `fls-content` authoring plugin.

## Pluggable Course Access

Each course carries an access configuration controlling what a learner may do — self-enrol, apply, view content — and what call-to-action they see. The active backend is chosen by `COURSE_ACCESS_BACKEND`.

FLS's reference configuration selects the application-gated backend, so both free and application-gated courses work out of the box. A deployment that does not want course applications points `COURSE_ACCESS_BACKEND` at the free-only backend instead; the apply flow, its call-to-action, and its dashboard panel all belong to the backend, so switching removes them entirely — there is nothing left behind on any core screen. The setting has no built-in fallback value: a downstream project must set it.

Adding a future access model — a subscription, a per-course purchase — is a new backend class and a settings change, with no template, view, or migration work. A backend can also recognise a visitor who has no account but whose browser session holds an application, which is how the application-gated backend lets an anonymous applicant return to their application; a backend that decides by user alone needs nothing extra.

Like course visibility, the end of access under a [deadline policy](#deadline-policy) is enforced around whichever backend is configured, so a custom backend needs no deadline handling of its own.

`COURSE_ACCESS_CONFIG_VALIDATOR` names the validator that checks each course's access configuration when content is loaded. A custom backend introducing its own configuration keys points this at its own validator; most deployments never set it.

Access configuration is authored per course, in the course's content file.

## Course Visibility

Course **visibility** (published, coming soon, or hidden) is orthogonal to access: the two compose freely, so an application-gated course can also be coming soon. Visibility is enforced uniformly across every backend — including any custom one a deployment adds — with no per-backend configuration and no way to opt out. It is also outside access-configuration validation entirely, so the two remain separate pipelines.

A coming-soon course is listed but cannot be enrolled in. A hidden course is listed nowhere, and its page returns "not found" to anyone not already registered. A learner who is already registered is unaffected by either. Visibility is authored in the course's content file.

## Messaging Policy

[Direct messaging](../user_manual/reference/about-messaging-settings.md) is off by default; `MESSAGING_ENABLED` turns it on. Who may message whom comes from `MESSAGING_POLICY`, which a deployment can point at a policy of its own. The shipped policy lets learners message their educators and keeps messaging between learners closed. The policy also decides who sees the header Messages button: a user with no one to message and no existing conversation does not see it. `MESSAGING_DEFAULT_FLAGS` sets the deployment-wide defaults, and `MESSAGING_OFFERED_EDUCATOR_ROLES` names the staff roles learners can message (cohort admins by default). Site admins override both in the admin; see [admin interface](../user_manual/admin/choose-who-learners-can-message.md).

## Deadline Policy

What a missed deadline leads to follows the same pattern. `DEADLINE_POLICY_DEFAULTS` sets the deployment-wide default, beneath the per-site, organisation, course, cohort and registration settings administrators choose in the admin; see [admin interface](../user_manual/admin/set-a-deadline-policy.md). The shipped default only shows the Missed deadline mark: nothing closes and no access ends. The same settings decide whether learners may pause their own course, how many times and for how long; by default learners may not, so a deployment opts in. `DEADLINE_POLICY` lets a deployment point at a policy of its own to replace how those settings are combined.

## Preview Overrides (Dev and Staging Only)

Two settings let a dev or staging deployment preview coming-soon, hidden, or access-gated courses as they will behave once launched, without editing course data:

- `OVERRIDE_COURSE_VISIBILITY_TO_VISIBLE` — every course presents as fully published: no "Coming soon" badge, no "I'm interested" prompt, and the enrol action self-registers the learner.
- `OVERRIDE_COURSE_ACCESS_TO_FREE` — every course shows a "Free" badge and is freely self-registerable and enterable, whatever its configured access type.

Both default to off and neither writes to the database — stored visibility and access configuration are untouched, only presentation changes. Because leaving either on in production would be damaging, a system check warns (without blocking) whenever either is on while debug mode is off. They are intended only for settings modules that also run in debug mode, and no shipped settings module enables them in production.

## Custom-App Extension Model

FLS is designed to be installed into an existing Django project as a git submodule. The host project keeps control:

- **App priority.** Apps listed after FLS's own can override FLS behaviour through Django's standard app-override mechanisms.
- **Template priority.** The host project's template directories are searched first, so any FLS template can be replaced by providing a file at the same path.
- **The panel framework is a separate package.** The educator interface and the account pages are built on `django-panel-framework`, an MIT-licensed open-source package ([github.com/preludetech/django-panel-framework](https://github.com/preludetech/django-panel-framework)) that FLS installs as a dependency and that another Django project can use without FLS. Its templates are overridden by path like FLS's own.
- **Content widget registration.** A downstream project can register additional content widgets by adding them to the markdown tag allowlist, making them available in that installation's authored content. See the [custom content widgets how-to](../how%20tos/custom-content-widgets.md).
- **The public blog is optional.** An installation that does not want a public article blog can leave that app out. Article links in content then show as plain text and article cards show nothing, rather than breaking.
- **HR attributes and registration rules are optional.** An installation that does not need to record a learner's job title, department, location and start dates can leave the HR attributes app out; nothing else in FLS changes. Registration rules, which register learners for a course from those attributes, are a second optional app that requires the first. Their limits are in the [roadmap](./roadmap.md#registration-rules).

FLS is not a black box; the host project has override capability at every layer.

**One stated exception — the report's at-risk rules.** The rules that flag learners as needing attention in the [cohort report](../user_manual/educator/open-a-cohort-report.md) are a fixed, ordered list in code. There is no setting pointing at a downstream rule list and no database-backed configuration, so a project needing a rule of its own — or a different inactivity threshold — must fork until rule selection moves into the database. See the [roadmap](./roadmap.md).

## Conformance Suite

Because FLS is meant to be installed, extended, and partially overridden, a downstream project can wire it up wrongly in ways that pass Django's own configuration checks yet still fail for a learner at runtime — a required setting left unset, a URL include quietly missing. The conformance suite is an importable module a downstream project brings into its own test suite to answer one question: *have I wired FLS up correctly?*

It is opt-in, so it never runs unannounced in a project that has not asked for it, and FLS is its own first user, so it is proven green against FLS's reference configuration before any downstream relies on it.

It follows the same override philosophy as the rest of FLS: it checks only the seams a downstream actually chose to keep. Remove an FLS app entirely and its checks are skipped rather than failed. Keep an app but customise one of its own pages and that individual check can be turned off, while the checks covering routes other parts of FLS depend on keep enforcing that the integration has not silently broken.

The suite confirms that:

- FLS's page and feature wiring resolves, including the sitemap and robots wiring every deployment is expected to provide.
- The configured course-access backend actually loads and can be created, not merely that a setting exists.
- The active theme and icon set resolve to real, usable assets.
- The database schema and the code's data model are in step, with no model change left un-migrated.

The checks need no database connection or network access, so they are cheap enough to run in an ordinary test run. A concrete project should run them as a pre-launch check — see [deployment](./deployment.md).

## Boot-Time System Checks

Some wiring mistakes are caught without opting in to anything: FLS reports them when the application starts, rather than letting them surface later as a broken page for a learner.

- A required setting left unset, or a course-access backend belonging to an app the project does not install, stops start-up.
- A missing piece of sitemap wiring is flagged as a warning, not a blocker — a deployment that supplies its own is fine.
- A production deployment whose background tasks would run inside the request or not at all is warned, because the larger bulk actions an educator runs need a [worker](./deployment.md#background-tasks).

A deployment that has a good reason to accept one of these can silence it individually. Removing an FLS app removes its checks along with it.

## Settings Reference

| Setting | Effect |
|---|---|
| `FLS_THEME` | Active theme. Read at Tailwind build time and runtime; requires a rebuild to change. |
| `SEMANTIC_ICONS_SET` | Active icon set: `heroicons`, `lucide`, `tabler`, `phosphor`, or one the deployment registers. |
| `SEMANTIC_ICONS_NAMES` | Icon names the deployment adds, each mapped to a glyph per icon set. Empty by default. |
| `SEMANTIC_ICONS_SVG` | Icon names drawn from the deployment's own SVG files instead of an icon set. Empty by default. |
| `SEMANTIC_ICONS_SETS` | Icon sets the deployment ships as Iconify data, each selectable by `SEMANTIC_ICONS_SET`. Empty by default. |
| `SEMANTIC_ICONS_ICONIFY_DIR` | Directory of full Iconify icon data, for glyphs beyond the ones FLS ships. Unset by default; the reference configuration sets it. |
| `ADMONITION_TYPES` | The admonition callout types available to content authors. |
| `COURSE_ACCESS_BACKEND` | Selects the course-access backend. Must be set; the reference configuration uses the application-gated backend. |
| `COURSE_ACCESS_CONFIG_VALIDATOR` | Validator for each course's access configuration at content-load time. |
| `DEFAULT_CURRENCY` | Currency used when a course price omits one. Prices are for display only: FLS takes no payment. |
| `PRICE_LOCALE` | Locale prices are formatted in; defaults from the site language. |
| `BLOG_URL_PREFIX` | Path the public article blog is served under; defaults to `articles`. |
| `BLOG_NAME` | Name the blog's pages show for it; defaults to "Articles". |
| `ARTICLE_SHOW_DATE` | Whether article bylines show the date; on by default. An article can override it with `show_date`. |
| `ARTICLE_SHOW_AUTHOR` | Whether article bylines show the author; on by default. An article can override it with `show_author`. |
| `OVERRIDE_COURSE_VISIBILITY_TO_VISIBLE` | Dev/staging preview override — every course presents as published. |
| `OVERRIDE_COURSE_ACCESS_TO_FREE` | Dev/staging preview override — every course presents as free. |
| `ALLOW_SIGN_UPS` | Installation-wide signup toggle; a site's own signup policy takes precedence. |
| `REQUIRE_NAME` | Installation-wide default for requiring a name at registration. |
| `REQUIRE_TERMS_ACCEPTANCE` | Installation-wide default for requiring terms acceptance. |
| `FORCE_SITE_NAME` | Pins FLS's own pages to one site instead of resolving by host. Outside development, the admin and sign-in pages still find the site by host; see [multi-tenancy and isolation](./multi-tenancy-and-isolation.md). |
| `TRUSTED_PROXY_IP_HEADER` | Header to trust for the client IP behind a reverse proxy. |
| `REFERRAL_TRACKING_COOKIE_NAME` | Name of the signup attribution cookie. |
| `REFERRAL_TRACKING_COOKIE_MAX_AGE_DAYS` | How long the attribution cookie, and so the first-touch window, lasts; defaults to 90 days. |
| `REFERRAL_TRACKING_FIRST_TOUCH_KEY_CAP` | Caps the distinct campaign combinations tallied per site per day; defaults to 1000. See [signup attribution](./security-and-data-handling.md#signup-attribution-and-referral-links). |
| `REFERRAL_TRACKING_INACTIVE_DESTINATION` | Where a deactivated referral code sends visitors when it has no fallback destination of its own; defaults to `/`. |
| `REFERRAL_TRACKING_HIT_LOG_LIMIT` | How many hits on one referral code one address may write to the hit log per window; defaults to 30. Visitors past the limit are still redirected. |
| `REFERRAL_TRACKING_HIT_LOG_WINDOW_SECONDS` | The window that limit is counted over; defaults to 3600 seconds. |
| `REFERRAL_TRACKING_ATTRIBUTION_WINDOW_DAYS` | How far back a conversion looks for the campaign touches it credits; defaults to 90 days. See [signup attribution](./security-and-data-handling.md#signup-attribution-and-referral-links). |
| `REFERRAL_TRACKING_TOUCH_RETENTION_DAYS` | How long housekeeping keeps a touch no conversion names; defaults to 365 days. It cannot be shorter than the attribution window. |
| `REFERRAL_TRACKING_HIT_RETENTION_DAYS` | How long housekeeping keeps the referral link visit log; defaults to 365 days. |
| `REFERRAL_TRACKING_MAX_COOKIE_TOUCHES` | How many later landings the attribution cookie keeps beside the first touch; defaults to 10. See [signup attribution](./security-and-data-handling.md#signup-attribution-and-referral-links). |
| `NOTIFICATIONS_ENABLED` | Shows the notification bell to signed-in users; off by default. Notifications are recorded for every user whether or not it is set. |
| `NOTIFICATION_CATEGORIES` | The kinds of notification FLS can raise; a project can add its own. |
| `NOTIFICATION_DELIVERY_BACKENDS` | Where a delivery channel beyond the bell plugs in. Empty by default, and FLS ships none. |
| `MESSAGING_ENABLED` | Turns direct messaging on; off by default. See [messaging](../user_manual/reference/about-messaging-settings.md). |
| `MESSAGING_POLICY` | Selects the policy that decides who may message whom; the shipped policy is used unless set. |
| `MESSAGING_DEFAULT_FLAGS` | Deployment-wide defaults for learner-to-educator, learner-to-cohort-peer and learner-to-course-peer messaging; learner-to-educator is open by default and the two peer settings are closed. |
| `MESSAGING_OFFERED_EDUCATOR_ROLES` | Educator roles a learner may be offered to message; defaults to cohort admins. |
| `DEADLINE_POLICY_DEFAULTS` | Deployment-wide default deadline policy, beneath the admin's per-level settings. See [Deadline Policy](#deadline-policy). |
| `DEADLINE_POLICY` | The policy that combines the deadline settings; the shipped layered policy unless set. |
| `REVISION_SESSION_SIZE`, `REVISION_DESIRED_RETENTION` | How many questions one revision session holds, and how likely a learner is to remember a question when it comes back, which sets how soon questions return. Defaults are 15 and 0.9. |
| `REGISTRATION_RULE_KINDS` | The ways a registration rule can decide who it matches; a project can add its own. Only attribute matching ships, and it is the default. |
| `REGISTRATION_RULE_BATCH_SIZE` | How many learners a rule evaluation handles at a time; defaults to 500. |
| `LEARNER_IMPORT_MAX_ROWS` | The most rows a learner import file may have; defaults to 2000. A larger file is rejected whole. |
| `BULK_BACKGROUND_THRESHOLD` | Bulk actions and imports over this many rows run in the background, so they need a [worker](./deployment.md#background-tasks); defaults to 250. |
| `BULK_RECORD_RETENTION_DAYS` | How long finished bulk actions and imports are kept; defaults to 30 days. |
| `FORM_DECLARATION_DEFAULT_TEXT` | The declaration a learner signs before a quiz that requires one and gives no wording of its own. |
| `AUDIT_LOG_RETENTION_DAYS` | Age past which the `prune_audit_log` command deletes entries. Unset by default. See [security and data handling](./security-and-data-handling.md#audit-log-built). |
| `DJANGO_ADMIN_URL` | Path the Django admin is mounted at. Moving it off the default in production reduces exposure to automated discovery. |
| `EMAIL_BACKEND` | Outgoing email is queued by default, so a message the mail host refuses for a temporary reason is retried. Set to Django's SMTP backend to send inside the request instead, with no retries. See [deployment](./deployment.md). |
| `EMAIL_UPSTREAM_BACKEND` | The email backend the worker sends through once a message is queued; SMTP unless set. See [deployment](./deployment.md). |
| `EMAIL_TIMEOUT` | Socket timeout for outgoing SMTP, recommended whether or not email is queued; left unset, a stalled mail host can hang the request or worker indefinitely. See [deployment](./deployment.md). |
| `EMAIL_MAX_ATTEMPTS`, `EMAIL_RETRY_DELAYS` | How many times a queued email is tried before FLS gives up on it, and how long it waits between tries. Both have working defaults. |
| `EMAIL_OUTBOUND_RETENTION_DAYS`, `EMAIL_FAILED_PAYLOAD_RETENTION_DAYS` | How long a record of an outgoing email is kept, and how long a failed email keeps its body so it can still be resent. See [security and data handling](./security-and-data-handling.md#queued-email). |
| `REPORTS_STORAGE_ALIAS` | Storage the cohort report PDF is written to. See [security and data handling](./security-and-data-handling.md). |
| `CONTENT_MEDIA_STORAGE_ALIAS` | Storage course file assets are written to. See [deployment](./deployment.md). |
| `ORGANISATION_LOGO_STORAGE_ALIAS` | Storage an organisation's logo is written to. See [deployment](./deployment.md). |
| `PANEL_TABLE_PAGE_SIZE` | How many rows a table in the [educator interface](../user_manual/educator/index.md) shows per page when it sets no size of its own; defaults to 10. |
| `REPORTS_MAX_LEARNERS` | Caps the cohort size a report will generate for, bounding render time and memory. |
| `REPORTS_MAX_QUIZ_COLUMNS` | Caps how many quiz columns a course's landscape summary table carries before splitting into a continued table. |
| `REPORTS_SCREEN_CACHE_SECONDS` | How long the educator interface's on-screen [reporting](../user_manual/educator/open-a-cohort-report.md) figures are kept before being recalculated; defaults to five minutes. Longer eases database load on busy pages, shorter shows new progress sooner. |
| `REPORTS_FONT_FACES` | The font files embedded in the report PDF. |
| `REPORTS_FONT_DISPLAY` | Font stack for the report's headings. |
| `REPORTS_FONT_BODY` | Font stack for the report's body text. |
| `REPORTS_FONT_MONO` | Font stack for the report's monospace text. |

Branding settings are listed [above](#branding). Deployment and storage settings are covered in [deployment](./deployment.md). Each site can override the signup defaults with its own policy in the admin, which can also add registration forms a new user must complete before reaching any other page.
