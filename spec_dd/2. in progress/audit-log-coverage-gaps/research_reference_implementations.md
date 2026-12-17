# Research: reference implementations of audit logging

Topic: how reference systems audit admin edits, exports, role changes and automated changes. Applied to FreedomLS at the end.

Verification: items marked (verified) were read from the linked docs in this run. Items marked (from memory) were not re-checked; confirm before the spec relies on them.

## 1. Django core admin (the hook point)

Source: https://docs.djangoproject.com/en/5.2/ref/contrib/admin/ (page truncated in fetch; log_* sections not read)

- `ModelAdmin.log_addition(request, obj, message)` and `log_change(request, obj, message)` write `django.contrib.admin.models.LogEntry` with `ADDITION`/`CHANGE` flags. `message` is a JSON-able list from `construct_change_message(form, formsets, add)` (`django.contrib.admin.utils`), e.g. `[{"changed": {"fields": ["Title"], "name": ..., "object": ...}}]`. Only field labels, never values. (from memory)
- Django 5.1 added `ModelAdmin.log_deletions(request, queryset)` and deprecated `log_deletion(request, obj, object_repr)` (removed in 6.0). It writes one `LogEntry` per object in bulk via `LogEntry.objects.log_actions(user_id, queryset, action_flag, change_message="", *, single_object=False)`. In Django 6 only `log_deletions` exists to override. (from memory; check the 5.1 release notes and the 6.0 removal list)
- `delete_queryset(request, queryset)` is the hook that does the bulk delete for the "delete selected" action (verified). `delete_selected` calls `log_deletions` first, then `delete_queryset`. A single-object delete from the change form goes through `delete_model` and `log_deletions` with a one-row queryset (from memory).
- Consequence for FLS: overriding `log_addition`/`log_change`/`log_deletions` on `SiteAwareModelAdmin` sees every admin write, including inline edits and bulk deletes. It does not see queryset `.update()` calls inside custom admin actions, or `save_model` side effects that write elsewhere. Those need their own `record_entry` calls (as `api_admin/admin.py` does).
- `log_deletions` receives a queryset evaluated before deletion, so labels are still available. After deletion the `pk` is gone, so the entry must capture the label and pk at this point.
- Existing admin `LogEntry` has `change_message` as a string/JSON with field names only, is editable in the admin, and has no tenant column. This matches the idea's description of why a separate log is needed.

## 2. django-auditlog

Sources: https://django-auditlog.readthedocs.io/en/latest/usage.html (verified), internals page not read.

- Registration per model: `auditlog.register(Model, include_fields=[...], exclude_fields=[...], mask_fields=[...], mapping_fields={...}, m2m_fields={...}, serialize_data=..., serialize_kwargs=..., serialize_auditlog_fields_only=...)`. `exclude_fields` wins over `include_fields` (verified).
- Masking: `mask_fields` replaces the first half of the value with asterisks by default. Custom `mask_callable`, or global `AUDITLOG_MASK_CALLABLE` (verified). Masked fields stay masked in `serialized_data`. Masking still stores half the value, which is the wrong default for secrets; FLS should store no value at all.
- `LogEntry.changes` is a JSON dict `{"field": [old, new]}`; it also has `actor`, `remote_addr`, `additional_data`, `cid` (correlation id), `action` (create/update/delete/access) and `content_type`/`object_pk`/`object_repr`. (from memory)
- Actor for system actions: `set_actor` context manager attaches an actor outside a request, e.g. in a Celery task (verified). Without it the actor is null. Middleware sets the actor from `request.user` for web requests.
- Bulk: `disable_auditlog` context manager silences logging, e.g. loading fixtures (verified). `cid` groups entries from one request or run (from memory). Queryset `.update()` and `bulk_create` are not captured since it works on signals.
- Access/export logging: `LogAccessMixin` for views, or sending the `accessed` signal manually from function views (verified). Closest analogue to `report.exported`.
- Event codes: only four generic actions (create, update, delete, access). No specific codes.
- Tenant scoping: none built in.
- Takeaway: opt-in allow/deny per model, with `include_fields` as the safe option. This matches the answer "allowlist per model".

## 3. django-simple-history

Source: https://django-simple-history.readthedocs.io/ (from memory)

- Per-model shadow table (`HistoricalX`) with a row per save: full field copy, `history_user`, `history_date`, `history_type` (+, ~, -), `history_change_reason`.
- `excluded_fields=[...]` per model removes fields from the history table. Fields are all copied by default, so it fails open (denylist).
- Actor from `HistoryRequestMiddleware`, or `_history_user` set on the instance. System actions have `history_user=None`.
- Bulk: `bulk_create_with_history` and `bulk_update_with_history` utilities exist because signals are skipped by bulk operations. `.update()` is not captured.
- Admin integration: `SimpleHistoryAdmin` shows an object history page. Not a cross-model log.
- Not a fit: one table per model, stores values, no cross-model feed or event codes.

## 4. django-reversion

Source: https://django-reversion.readthedocs.io/ (from memory)

- `Revision` (user, date_created, comment) groups `Version` rows (serialised object state, per model). One revision can hold many objects, which is how it handles bulk runs and related inlines: `with reversion.create_revision(): ...`, `set_user`, `set_comment`.
- `RevisionMiddleware` wraps a request in one revision. `VersionAdmin` hooks the admin.
- `follow=[...]` pulls related objects into the same revision. `ignore_duplicates` skips no-op revisions.
- Goal is restore/rollback, so it stores full serialised state including secrets, so it is the wrong shape for an audit log of administrative actions. Useful idea: one Revision per request/run groups many entries, equivalent to FLS `run_id`.

## 5. django-easy-audit

Source: https://github.com/soynatan/django-easy-audit (from memory)

- Three tables: `CRUDEvent` (event_type create/update/delete/m2m, `object_json_repr`, `changed_fields`, user, datetime), `LoginEvent` (login/logout/failed) and `RequestEvent` (url, method, query string, user).
- Settings: `DJANGO_EASY_AUDIT_WATCH_MODEL_EVENTS`, `..._WATCH_AUTH_EVENTS`, `..._WATCH_REQUEST_EVENTS`, `..._UNREGISTERED_CLASSES_EXTRA`, `..._REGISTERED_CLASSES`, `..._UNREGISTERED_URLS_DEFAULT`, `..._CRUD_DIFFERENCE_CALLBACKS`, `..._REMOTE_ADDR_HEADER`.
- Signal-based; denylist by default (all models logged unless unregistered), so it fails open for new sensitive fields. Records logins and requests, which FLS has decided to leave out.
- Lesson: logging all requests gives access coverage but huge, noisy tables. FLS chose to log administrative changes only.

## 6. django-pghistory

Source: https://django-pghistory.readthedocs.io/ (from memory)

- Postgres triggers (via django-pgtrigger) write events in the database, so changes by `.update()`, `bulk_create`, raw SQL and shell are captured. This is the only option that closes the "bypasses the service functions" gap in the idea's out-of-scope list.
- `pghistory.track(pghistory.InsertEvent(), pghistory.UpdateEvent(), pghistory.DeleteEvent(), fields=[...], exclude=[...], obj_field=..., model_name=...)` creates an event model per tracked model. `pghistory.Tracker`, `pghistory.ManualEvent`, and a context middleware `pghistory.middleware.HistoryMiddleware` that stores request context (user, url) in a Postgres session variable, written to a `Context` table (`pghistory.context(...)` also usable in tasks).
- Labelled events: `label="rule_added"` on a trigger gives named event types.
- Trade-off: DB-level, very reliable, but per-model event tables and no tenant concept. Actor for system runs set explicitly with `pghistory.context(actor="system")`. Mentioned as a rejected alternative; the project's existing `record_entry` service approach already is the model, and the idea's out-of-scope excludes direct DB bypass.

## 7. django-import-export

Source: https://django-import-export.readthedocs.io/en/latest/api_admin.html (verified for method names)

- `ExportMixin` (verified): `export_action(request)` handles the form and file; `get_export_queryset(request)` returns the filtered changelist queryset (so applied search and filters are reflected); `get_export_data(file_format, request, queryset, **kwargs)` produces the file; `has_export_permission(request)`; `get_export_form_class()`; `to_encoding`.
- `ExportActionMixin` (verified): `export_admin_action(request, queryset)` for the "export selected" action; `get_actions(request, action_location=None)`.
- Hook for audit: override `get_export_data` (it has `request`, `queryset`, `file_format`), or `export_action`. `get_export_data` is called once per export, sees the final queryset, so `queryset.count()`, `request.GET` filters (changelist params) and `file_format.get_title()` can go into `details`. Overriding `export_admin_action` needs a second hook for the selected-rows path. Check whether `ExportActionMixin.export_admin_action` also routes through `get_export_data` in the installed version.
- Signals: import-export defines `post_export` and `post_import` in `import_export.signals` (from memory; not on the fetched page, and unverified how/when the admin sends them). Prefer a method override over the signal unless the installed source confirms it.
- Resource-level hooks (`before_export`, `after_export`, `get_export_queryset` on `Resource`) exist (from memory).
- Import-export does not log by itself except via the admin `LogEntry` for imports (`IMPORT_EXPORT_SKIP_ADMIN_LOG`, `IMPORT_EXPORT_SKIP_ADMIN_ACTION_EXPORT_UI`; and `SKIP_ADMIN_EXPORT_UI`). Exports write no admin LogEntry by default (from memory; verify the "export" LogEntry in the installed version).

## 8. Moodle logging

Source: https://docs.moodle.org/dev/Event_2 and https://docs.moodle.org/dev/Logging_2 (from memory)

- Everything is an event class: `\core\event\base` subclasses with a namespaced name like `\core\event\user_updated`, `\core\event\role_assigned`, `\core\event\course_viewed`, `\core\event\report_viewed`. Fields: `eventname`, `component`, `action`, `target`, `objectid`, `crud` (c/r/u/d), `edulevel` (teaching, participating, other), `contextid`/`contextlevel`/`contextinstanceid`, `userid`, `relateduserid`, `realuserid` (logged-in-as), `other` (array), `origin` (web/cli/ws/restore).
- Each event class is specific, with its own required `other` keys validated in `validate_data()`. Report views and exports are explicit events (`report_viewed`, `\core\event\user_list_viewed`, grade export events such as `\gradeexport_xls\event\grade_exported`).
- Actor for automated changes: `origin = 'cli'` and `userid = 0` for cron; `realuserid` for impersonation. Tenant-equivalent: `contextid` hierarchy (system, category, course, module), so a course admin sees only events in their context.
- Log stores are pluggable (`logstore_standard`, `logstore_database`); events are observed through `db/events.php` observers.
- Lesson: one class per event gives readable text per code and validated payload, but needs a class per event. FLS's registry of `noun.verb` codes with a test (`test_vocabulary.py`) is the equivalent. A generic code for unmapped admin edits is the pragmatic version. Moodle also records `origin` (web vs cli), which maps to the idea's "note that the change was made in the Django admin" (a structured `details.source = "django_admin"` is an alternative to prose).

## 9. Canvas audit logs

Source: https://canvas.instructure.com/doc/api/ (Authentications Log, Course Audit, Grade Change, Admin Audit logs APIs) (from memory)

- Separate typed stores: authentication, course (events like created/updated/deleted/published, with `event_data` old/new for some), grade change, and "Admin" (account-level) logs through the Account Audit endpoints.
- Each event carries `event_type`, `event_source` (`manual`, `api`, `sis`, `xml`, `import`) and `links` (user, course, `page_view`). `event_source` distinguishes human, API and automated imports, with an actor still recorded (the SIS or API user).
- Scoped by account (tenant) with sub-account inheritance. Queried by course, account, user or assignment endpoints.
- Lesson: an explicit source field separating manual vs automated; and per-target query endpoints, matching FLS's History (target) and Audit log (organisation) views.

## 10. GitLab audit events

Source: https://docs.gitlab.com/ee/administration/compliance/audit_event_types.html and https://docs.gitlab.com/ee/user/compliance/audit_events.html (from memory)

- Scopes: instance, group (and subgroup), project, user. Instance events are shown only to instance admins; group events to group owners, and group view includes its projects. Matches the answer "site-level entries shown in each organisation's log to site admins only" in spirit (instance admin sees instance-level events on a separate screen in GitLab).
- Typed events: audit event types are declared in YAML (`config/audit_events/types/*.yml`) with `name`, `description`, `feature_category`, `milestone`, `saved_to_database`, `streamed`. Each call is `Gitlab::Audit::Auditor.audit(name:, author:, scope:, target:, message:, additional_details:)`. An undeclared name is rejected. Equivalent to the FLS registry + vocabulary test.
- Actor for system: `Gitlab::Audit::UnauthenticatedAuthor` ("An unauthenticated user") and `Gitlab::Audit::DeployKeyAuthor`/`DeployTokenAuthor` classes, so system and token actions have a named non-user author.
- Bulk: `Auditor.audit` accepts a block and multiple events can be batched (`Auditor.new(...).multiple_audit`), each is its own row.
- Streaming to external destinations (HTTP, Google Cloud, AWS S3) gives tamper-resistance outside the database.
- Exports: "audit events exported as CSV" is itself recorded as an event; `compliance_report_downloaded`-style event types exist (from memory).
- Sensitive values: `additional_details` holds only what the caller passes (e.g. `from`/`to` for a few settings); secrets are not captured automatically (allowlist in effect, by constructing details at each call site).

## 11. Auth0 and Okta system logs

Sources: https://auth0.com/docs/deploy-monitor/logs/log-event-type-codes and https://developer.okta.com/docs/reference/api/system-log/ (from memory)

- Auth0: short event type codes (`s` success login, `f` failed login, `sapi` success API operation, `fapi` failed API operation, `sce` success change email, `scp` success change password, `sdu` success delete user, `ss` success signup, `limit_wc`, etc). Generic `sapi`/`fapi` capture management API operations, with `details.request` and `details.response` bodies. Passwords are stripped from request bodies by the platform. Each log has `tenant_name`, `client_id`, `user_id`, `ip`, `date`.
- Okta: `eventType` strings like `user.lifecycle.create`, `group.user_membership.add`, `user.account.privilege.grant`, `system.api_token.create`, `policy.lifecycle.update`. Hierarchical dotted names, which are the same shape as FLS `noun.verb`. Fields: `actor` (id, type `User`/`SystemPrincipal`/`PublicClientApp`), `client`, `outcome`, `target[]`, `authenticationContext`, `transaction.id` (groups events of one request/job), `debugContext.debugData`.
- System actor: Okta uses actor type `SystemPrincipal` (id e.g. `pfd...`, displayName "Okta System") for automated actions such as lifecycle jobs. Good model for FLS "system" actor.
- `target` is a list, so one event can reference several objects. FLS has one target per entry plus `run_id`.
- Sensitive: Okta redacts secrets from `debugData`; masking is done by the platform, not the caller.
- Tenant scoping: one log per org/tenant; Auth0 per-tenant logs, streamed via log streams.

## Cross-cutting comparison

| Concern | Generic vs specific codes | Masking | System actor | Bulk | Tenant |
|---|---|---|---|---|---|
| Django admin LogEntry | 3 flags | field names only | none | one row per object | none |
| auditlog | 4 generic actions | `mask_fields` (half), include/exclude | `set_actor`, else null | `cid`, no `.update()` | none |
| simple-history | 3 types | `excluded_fields` | null user | `bulk_*_with_history` | none |
| reversion | n/a | none (full state) | null | one Revision per run | none |
| easy-audit | 3 CRUD + login + request | denylist | null | none | none |
| pghistory | labelled triggers | `fields`/`exclude` | context | catches bulk | none |
| Moodle | one class per event | by payload design | `userid 0`, `origin=cli` | per event | context hierarchy |
| Canvas | typed stores | n/a | `event_source` | per event | account tree |
| GitLab | declared YAML types | caller builds details | named author classes | multi-audit | instance/group/project |
| Okta/Auth0 | dotted or short codes + generic `sapi` | platform redaction | `SystemPrincipal` | `transaction.id` | per tenant |

## Patterns that apply to FLS

1. Hybrid codes are standard. Auth0 has specific codes plus generic `sapi`; auditlog and Django have only generic actions; Moodle and GitLab have only specific ones. FLS's mapped-code-else-`record.*` fallback follows Auth0's pattern. Keep the generic code's `details` structured (`model`, `object`, `fields`, `source`) so it can be searched.
2. Allowlist for values is what GitLab does in effect (caller builds details) and what auditlog's `include_fields` supports. Denylist tools (easy-audit, simple-history, auditlog `exclude_fields`) fail open. Always record changed field names; record values only for allowlisted fields. If a masked value is wanted, store a marker rather than half the value.
3. Hook `log_addition`/`log_change`/`log_deletions` in the base admin (Django core hook; `log_deletions` is the Django 5.1+ and 6 name). Capture `object_repr`/pk before the delete. Custom admin actions using `.update()` bypass this and need explicit entries.
4. System actor: Okta `SystemPrincipal`, GitLab named author classes, Moodle `userid 0` with `origin`. All give automation a visible non-user actor, and record the cause in the payload (rule name). Matches the idea's "as the system with the rule's name in details".
5. Bulk runs: group by one id (`run_id` here; Okta `transaction.id`, auditlog `cid`, reversion Revision) with one summary entry. Row-per-object is not the norm for large runs.
6. Exports: log the export itself with filter and count (GitLab, Moodle `grade_exported`, auditlog `accessed`). In import-export, `get_export_data` (and the export-action path) is the single point with queryset, request and format. Verify `export_admin_action` goes through it.
7. Scoping: GitLab (instance/group) and Canvas (account tree) show broader-scope events to higher roles only, which matches "site-level entries shown to site admins in each organisation's log".
8. Records of origin (`source`: web/cli/api/admin) are common (Moodle `origin`, Canvas `event_source`). A structured `details["source"]="django_admin"` is more machine-readable than a prose note.
9. Logins are separate stores in nearly every system (Canvas, easy-audit, Auth0). Keeping them out of the administrative log is consistent.
10. "History starts on <date>" marker entries are not seen in these tools; they simply start empty. The marker is a new but low-risk choice.

## Open points to check in code before the spec commits

- Django 6 `ModelAdmin.log_deletions` exact signature and that `delete_selected` calls it before `delete_queryset`.
- Whether `SiteAwareExportModelAdmin` uses `ExportMixin` or `ExportActionMixin` and which of `get_export_data`/`export_admin_action` each path reaches in the installed django-import-export version.
- Whether the installed import-export sends `post_export`.

## References

- https://docs.djangoproject.com/en/5.2/ref/contrib/admin/ (read, truncated)
- https://django-auditlog.readthedocs.io/en/latest/usage.html (read)
- https://django-import-export.readthedocs.io/en/latest/api_admin.html (read)
- https://django-simple-history.readthedocs.io/
- https://django-reversion.readthedocs.io/
- https://github.com/soynatan/django-easy-audit
- https://django-pghistory.readthedocs.io/
- https://docs.moodle.org/dev/Event_2
- https://docs.moodle.org/dev/Logging_2
- https://canvas.instructure.com/doc/api/
- https://docs.gitlab.com/ee/user/compliance/audit_events.html
- https://docs.gitlab.com/ee/administration/compliance/audit_event_types.html
- https://auth0.com/docs/deploy-monitor/logs/log-event-type-codes
- https://developer.okta.com/docs/reference/api/system-log/

status: ok
