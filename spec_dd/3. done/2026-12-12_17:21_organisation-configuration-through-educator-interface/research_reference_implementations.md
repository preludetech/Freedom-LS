# Research: reference implementations of cascading settings

Note: written from prior knowledge of each product's documented behaviour. URLs were not re-fetched in this run, so verify details before quoting them in the spec.

## Summary of patterns

| System | Hierarchy | Storage | Inherit display | Override/reset | Locking |
|---|---|---|---|---|---|
| Moodle | site, category, course, activity | `config` / `config_plugins` tables (site); per-course columns; admin presets | Course form shows site default as the initial value. There is no live inheritance. | Course value is a copy. Reset means re-picking. | Site "locked" and "advanced" flags on admin settings; capabilities gate editing |
| Canvas | root account, sub-account, course | `accounts.settings` serialized hash, with a per-setting `{value, locked}` pair | Sub-account UI shows the inherited value. Locked settings are disabled. | Child override; "inherit" via unset | Parent `locked: true` forces all descendants |
| Canvas Theme Editor | root, sub-account | `brand_config` records (md5-keyed, shared), `parent_md5` | Sub-account theme starts from the parent's | Reset to the parent's theme | Root can disable sub-account themes |
| Open edX | site, org, course | Site Configuration / `SiteConfiguration` JSON, ConfigurationModel (history), course advanced settings | Fallback chain in code | Remove key | Mostly none; staff-only |
| Discourse | site, category | `site_settings` rows, plus category custom fields / `category_settings` | Category form shows defaults, "reset to default" link | Per-setting reset arrow | `hidden`/`shadowed_by_global` settings |
| GitLab | instance, group, project | `application_settings`, `namespace_settings`, `project_settings` columns | Child form shows the effective value and "inherited from" | Override; "lock" via `lock_*_enabled` | "Enforce for all subgroups" lock columns |
| Google Workspace | org-unit tree | Policy per OU with an "inherited" or "overridden" state | Shows "Inherited from X" | "Inherit"/"Override" button | Top-level override; some policies are not delegable |
| Slack Enterprise Grid | org, workspace | Org-level policies, workspace-level overrides | Org policy shown as an enforced banner | Workspace can set only if the org allows | Org policies override workspaces |

## Moodle
- Site admin settings are stored in `mdl_config` (core) and `mdl_config_plugins` (per plugin). Course defaults are columns on `course` and are copied at creation time from site defaults ("course default settings").
- Inheritance is copy-on-create: changing the site default does not change existing courses. This is the main contrast with a live cascade.
- Admin settings can be flagged "advanced" (the UI hides them behind a "Show more" link, with `set_advanced_flag_options`) and "locked" (`set_locked_flag_options`). Locked defaults mean teachers cannot change the value in the course form.
- Permissions are through capabilities in a context tree (system, category, course). Roles are assigned and overridden at each context level.
- Docs: https://docs.moodle.org/en/Admin_settings , https://moodledev.io/docs/apis/subsystems/admin , https://docs.moodle.org/en/Course_default_settings , https://docs.moodle.org/en/Capabilities

## Canvas LMS (open source, instructure/canvas-lms)
- Account settings live in a serialized `settings` hash on `Account`. Inheritable settings are declared with `add_setting :name, boolean: true, root_only: ..., default: ..., inheritable: true`. Each stored as `{value:, locked:}`.
- `account.settings[:x]` resolves up the `parent_account` chain: a locked ancestor wins; otherwise the nearest explicit value wins; otherwise the default.
- UI: the sub-account settings page shows the setting with the inherited value. A locked setting is disabled with a "locked by parent account" note. A lock checkbox next to the setting is visible to admins who may lock.
- Branding: the Theme Editor creates a `BrandConfig` (variables JSON, logo/favicon/images, optional CSS/JS overrides), keyed by md5 and compiled to CSS. Sub-accounts may inherit `brand_config_md5` from the parent. A "Reset" link returns to the parent's brand. Sub-account branding is gated by the root account setting "Allow sub-account branding". Admins can preview, then apply and later revert.
- Permissions: account-scoped permissions (`manage_account_settings`, `manage_account_branding`-like) via roles granted at an account node and inherited downward.
- Source/docs: https://github.com/instructure/canvas-lms/blob/master/app/models/account.rb , https://github.com/instructure/canvas-lms/blob/master/app/models/brand_config.rb , https://community.canvaslms.com/t5/Admin-Guide/How-do-I-create-a-theme-for-an-account-using-the-Theme-Editor/ta-p/1068 , https://canvas.instructure.com/doc/api/accounts.html

## Open edX
- `SiteConfiguration` (JSON values, per Django Site) overrides Django settings; `configuration_helpers.get_value(key, default)` checks site config, then settings. Org-level overrides use `get_value_for_org(org, key, default)` and `SiteConfiguration`-based org-to-site mappings.
- Branding of logos is by theme (comprehensive theming) plus site config; there is no inheritance UI, only the Django admin JSON editor.
- Course "Advanced settings" are a per-course JSON-ish field set with defaults from the XBlock fields.
- Lesson: the code-level fallback chain is simple and easy to reason about. The admin UX of raw JSON is weak and is the thing to avoid.
- Docs: https://docs.openedx.org/en/latest/site_ops/install_configure_run_guide/configuration/ , https://github.com/openedx/edx-platform/blob/master/openedx/core/djangoapps/site_configuration/helpers.py

## Discourse
- `site_settings` table: `name`, `data_type`, `value`; absent row means default. Admin UI shows a "reset to default" arrow (an undo icon) appearing only when the value differs from default, which makes override state visible without an explicit inherit toggle.
- Category-level overrides of site settings (for example `category_settings` and per-category "default" options) show the global default and let a category set its own value.
- Permissions: only admins edit site settings. Category moderation is per category.
- Docs: https://meta.discourse.org/t/understanding-site-settings/ , https://github.com/discourse/discourse/blob/main/app/models/site_setting.rb

## GitLab
- Three tiers of columns: `application_settings` (instance), `namespace_settings` (group), `project_settings`. Effective value is computed with helpers like `namespace.<setting>?` that walk ancestors.
- Lock pattern: for a setting `x`, a group has `lock_x` (the group "enforces" it on subgroups and projects). Child forms render the field disabled with the text "This setting has been enforced by an owner of <parent group>".
- Instance-level "default" settings (for example default project visibility) only apply to new objects. This is the Moodle copy-on-create model. The group/project tiers are a live cascade.
- Permissions: roles (Owner, Maintainer) per group, inherited by subgroups; Owner can change group settings.
- Docs: https://docs.gitlab.com/ee/development/cascading_settings.html (the "cascading settings" dev guide describes the exact pattern: `CascadingNamespaceSettingAttribute`, `_locked_by_ancestor?`, `_locked_by_application_setting?`, and a shared `cascading_setting` Haml/ViewComponent that shows the inherited value and the lock reason), https://docs.gitlab.com/ee/user/group/manage.html

This is the closest match to the FLS requirement and the best template for the implementation.

## Google Workspace / Slack
- Google Admin console: org-unit tree. Each setting shows "Inherited" or "Overridden", with an "Override" button and an "Inherit" button to revert. The panel shows which ancestor supplies the value. Some settings are group-scoped (Groups for Business) and outrank OU settings only for certain products.
  - https://support.google.com/a/answer/4352075 , https://support.google.com/a/answer/2405986
- Slack Enterprise Grid: org-wide policies can be enforced and so greyed out in workspaces; workspace owners set the rest. https://slack.com/help/articles/115004155306-Slack-Enterprise-Grid-organization-owners-and-admins

## Django packages
- `django-constance` (flat, DB-backed settings; no hierarchy): https://github.com/jazzband/django-constance
- `django-dynamic-preferences` (global, per-user, and custom "sections"/registries; per-instance preferences via a model with a `preferences` manager; no inheritance by default): https://github.com/agateblue/django-dynamic-preferences
- `django-solo`, `django-siteconfig`-type singletons, and `django-treebeard`/`django-mptt` for trees (the cascade can be implemented over `ancestors`): https://github.com/django-treebeard/django-treebeard
- None offers a ready-made "inherited value, override, reset, lock" UI. A custom resolver is the norm.

## Cross-cutting design lessons for FLS
1. **Data model.** Two viable shapes.
   - Sparse overrides: one row per (scope, key) holding only explicit overrides. Absence means inherit. This makes "reset" a delete and "inherited from" a lookup. It is what Discourse and Canvas (a missing key in the hash) do.
   - Nullable typed columns on each level (GitLab). Null means inherit. This is type-safe and easy to query but needs a migration per new setting.
   - Moodle's copy-on-create makes later changes at the parent invisible to the children. This is the wrong choice for a live cascade.
2. **Resolver.** A single function `resolve(setting, scope_chain)` that returns `(value, source_scope, locked_by)`. The UI and the runtime both use it, so what the admin sees is what runs (GitLab, Canvas).
3. **UI.** For each field show: effective value, a label "Inherited from <level>" or "Set here", an Override/Reset control (Google, Discourse), and a disabled state with a reason when locked (GitLab, Canvas).
4. **Locking.** Optional, asymmetrical: only a higher level can lock, and a lock applies to all descendants. Defer if the idea does not ask for it, but leave room in the resolver.
5. **Permissions.** Edit rights at a level follow the role on that node, inherited downward (Canvas, GitLab, Moodle contexts). An educator should see inherited values read-only for levels above their own.
6. **Branding.** Treat a theme or logo set as a bundle with one "inherit the whole bundle or override the whole bundle" switch, plus a reset (Canvas BrandConfig). Per-field overrides for images are confusing. Preview before applying helps.
7. **Notifications.** Per-recipient opt-outs typically sit in a separate layer: the org sets the default and whether the learner may change it (a lock), and the learner sets a preference only if allowed (Slack, Canvas notification preferences, Discourse user notification options).

## Sources
- https://docs.gitlab.com/ee/development/cascading_settings.html
- https://github.com/instructure/canvas-lms/blob/master/app/models/account.rb
- https://github.com/instructure/canvas-lms/blob/master/app/models/brand_config.rb
- https://canvas.instructure.com/doc/api/accounts.html
- https://docs.moodle.org/en/Admin_settings
- https://moodledev.io/docs/apis/subsystems/admin
- https://github.com/openedx/edx-platform/blob/master/openedx/core/djangoapps/site_configuration/helpers.py
- https://meta.discourse.org/t/understanding-site-settings/
- https://support.google.com/a/answer/4352075
- https://github.com/jazzband/django-constance
- https://github.com/agateblue/django-dynamic-preferences
- https://github.com/django-treebeard/django-treebeard

status: ok
