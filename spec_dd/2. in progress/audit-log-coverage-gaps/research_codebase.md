# Research: codebase (audit-log-coverage-gaps)

What the existing FreedomLS code touches, reuses or conflicts with for this work. Paths are under
the repo root. Line numbers are as of branch `audit-log-coverage-gaps` at commit 8f832173d.

## Headline findings

1. **Most of the "Django admin edits" examples in the idea are not admin-registered.** There is no
   `learner_management/admin.py`. `Cohort`, `CohortMembership`, `LearnerCourseRegistration`,
   `CohortCourseRegistration`, `StaffMember`, the role assignment models, `CohortDeadlineOverride`
   and `LearnerDeadlineOverride` have no ModelAdmin. `LearnerAdmin` (`learner_progress/admin.py:69`)
   is read-only apart from force delete. So "use the existing code where it matches (cohort renamed,
   registration deactivated, role assigned)" has almost no admin target today. The existing codes
   that can match an admin edit are narrow (see "Existing codes vs admin-editable models").
2. **`log_change` and `log_addition` carry no old values.** Django calls them after the save, with
   the new object and a message list (`construct_change_message`, which holds field names only).
   Old values for an allowlisted field must be captured earlier, in `save_model(request, obj, form,
   change)` from `form.initial` / `form.changed_data`, or by re-reading the row.
3. **Both gaps of "no organisation" and "bulk run" interact badly.** `record_run_summary` requires a
   non-null `Organisation` and only accepts `bulk_action.completed` / `import.committed`
   (`audit_log/writer.py:103-146`). The organisation log hides every entry that has a `run_id` but
   is not a summary (`educator_interface/panels/audit_log/data_tables.py:383-385`). A site-wide admin
   bulk delete (for example webhook endpoints) has no organisation, so its per-object entries would
   carry a `run_id` and show nowhere in the educator interface.
4. **The glossary has every verb needed, and no `record` or `report` noun.** `created`, `exported`,
   `changed`, `deleted` all exist. `record` and `report` do not.
5. **Org-less entries are filtered out in three places**, not one (see "Site-level entries").
6. **Admin actions that call `queryset.update()` bypass every `log_*` hook** (see "Bypass paths").

## `freedom_ls/audit_log/`

### Model (`models.py`)
- `AuditLogEntry(SiteAwareModel)` (`:74`). Fields: `created_at`, `organisation` (FK, `null=True`,
  `PROTECT`), `actor` (FK `null=True`, `on_delete=set_null_by_instance`), `actor_label`, `action`
  (max 100), `target_content_type` + `target_object_id` (CharField, so UUID or int pks), `target_label`
  (unbounded), `subjects` (`ArrayField(CharField(300))`, first item is the target's own key, GIN
  indexed), `reason` (max `REASON_LENGTH` = 500), `details` (JSON), `run_id` (UUID, null).
- Indexes: `(organisation, -created_at)`, `(organisation, actor)`, `run_id`, GIN `subjects`.
- Append-only guards: `AuditLogEntryQuerySet.update/delete/bulk_update` raise `AppendOnlyError`
  (`:40-71`); `save()` on an existing row and `delete()` raise (`:138-144`); the admin allows no
  add/change/delete (`audit_log/admin.py:38-49`). `prune_before(cutoff)` is the only delete path.
- `objects` is the site-aware manager; `unscoped` ignores the request site and is `base_manager`.
- Migrations: `0001_initial`, `0002_alter_auditlogentry_options`, `0003_unbounded_labels`,
  `0004_actor_index_and_delete_handler`, `0005_rename_member_audit_codes` (a data migration that
  renames `member.*` to `staff_member.*` through `AuditLogEntry.objects...update()` on the historical
  model, so the guards do not apply). No existing marker, "first entry" or "history starts" concept
  anywhere under `audit_log/` or `educator_interface/` (searched).

### Writer (`writer.py`)
- `record_entry(*, action, actor, target, target_label, organisation, subjects=(), reason="",
  details=None, run_id=None, site=None)` (`:62`). Validates the code against the registry
  (`ValueError` for unknown), trims and length-checks `reason`, opens **no transaction**. The site
  comes from `site=` or `_site_for(target)`, which accepts only `Site` or a `SiteAwareModelBase`
  and raises `TypeError` otherwise (`:56-59`). So a target that is not site-aware (allauth
  `EmailAddress`, `mail.OutboundEmail`, django-guardian rows, `SystemRoleAssignment`) needs
  `site=` passed. `User` is a `SiteAwareModelBase` (`accounts/models.py:110`), so it works as a target.
- `actor_label` is `actor.display_name` at write time; `actor=None` is "System".
- `acting_user(request)` (`:26`) returns `request.user` or raises `PermissionDenied`; used by
  `api_admin/admin.py:174` and `api_admin/views.py:70`.
- `record_run_summary(...)` (`:103`): requires an `Organisation`, `counts` with
  `changed/skipped/failed`, at most `RUN_ROWS_KEPT = 50` rows, `action in SUMMARY_ACTIONS`
  (`bulk_action.completed`, `import.committed`). It targets the organisation, so it shows on the
  organisation's Audit log. `details["bulk_action"]` names the action code (README example uses
  `learner.deactivated`).
- `JSONValue` (`audit_log/types.py`) is the details value type; no `Any` allowed by project rules.

### Action registry (`actions.py`)
- `AuditAction(code, label, describe=None, group="Other")` (`:35`); `FLS_AUDIT_ACTIONS` tuple
  (`:247-414`); `AUDIT_ACTION_GROUPS` (`:20-31`). `audit_actions()` merges `AUDIT_LOG_EXTRA_ACTIONS`
  (`config.py`, settings) under group "Other"; `validate_action` raises for unknown codes. FLS codes
  win collisions. A system check `freedom_ls_audit_log.E001` (`checks.py`) rejects extra codes that
  collide or are not `noun.verb`.
- `describe` is a callable taking the entry; it produces the one-line "details" text. The existing
  generic precedent for a list of changed fields is `_describe_organisation_change` (`:93-110`),
  reading `details["fields"]` items `{field, label, old, new}` or `{field, label, change: set|cleared}`.
  `organisation.changed` already stores that shape, so a `record.changed` renderer can reuse the same
  shape.
- Entry rendering: `entry.label` and `entry.description` (`models.py:150-157`).
- Webhook coupling: every non-`WEBHOOK_ONLY` event type must also be an audit action with the same
  label (`test_vocabulary.py:125-143`). The reverse is not required, so audit-only codes
  (`record.*`, `report.*`) are fine.

### Existing writers (who calls `record_entry`)
27 files import it. The service functions that matter here:
- `learner_management/learner_actions.py`: `record_learner_entry(learner, action, actor, *, reason,
  subjects, details)` (`:75`); `register_for_course` (`:314`) writes `registration.added` /
  `registration.reactivated` via `_ensure_registration` (`:333`); `deactivate_registration` (`:396`)
  writes `registration.deactivated`; `self_register` (`:362`) writes `registration.reactivated` as the
  system with `self_service: True` and writes nothing for a new self-registration.
- `learner_management/utils.py`: `record_cohort_entry(cohort, action, actor, *, reason, details)`
  (`:174`); `register_cohort_for_course` (`:195`) writes `cohort_registration.added/reactivated`
  (`:225-227`); cohort deactivate/reactivate at `learner_actions.py:153`.
- `role_based_permissions/utils.py`: `_record_role_change` (see roles below).
- `learner_progress/force_delete.py`: `user.deleted` (organisation `None`, subjects = the user's
  learners) and `learner.removed`, written inside `transaction.atomic()`.
- `api_admin/admin.py:176` and `api_admin/views.py:81`: `api_key.issued` / `api_key.revoked`,
  `organisation=None`, details from `api_admin/audit.py: key_details` (name, prefix, scopes,
  expires_at; no key text or hash, asserted by `api_admin/tests/test_admin.py:107-129`).
- Educator-interface panel actions: `panels/cohort/actions.py` (`cohort.renamed` `:168`,
  `cohort.deleted` `:283`), `panels/cohort/config.py:72` (`cohort.created`),
  `panels/learner/actions.py:189` (`learner.renamed`), `panels/organisation_settings/actions.py`
  (`organisation.changed`, `messaging_config.changed`).

### Reading the log in the educator interface
- `educator_interface/panels/audit_log/config.py`: `AuditLogConfig` (`view_capability =
  "freedom_ls_audit_log.view_auditlogentry"`, `table_key = "audit_log"`). `get_export_queryset`
  (`:40-44`) starts from `AuditLogEntryTable.get_queryset(request)` and `before_export` records an
  `audit_log.exported` entry.
- `panels/audit_log/data_tables.py`:
  - `AuditLogEntryTable.get_queryset` (`:217-220`): `AuditLogEntry.objects.filter(organisation=
    organisation)` where `organisation` is `request.organisation`.
  - `OrganisationAuditLogTable.get_queryset` (`:379-385`): additionally `.exclude(Q(run_id__isnull=
    False) & ~Q(action__in=SUMMARY_ACTIONS))`. Its `get_rows` (`:387-429`) pulls per-object run entries
    with `AuditLogEntry.objects.filter(organisation=organisation, run_id__in=run_ids)`; that is a
    **fourth** place that filters on `organisation=`.
  - `_record_export` (`:341-373`) writes `audit_log.exported` targeting the organisation and returns
    `rows.exclude(pk=entry.pk)`. `details`: `scope`, `scope_label`, `count`, `filters` (the
    applied filter chip text). This is the closest precedent for the admin-export entry
    (`record.exported` with count and filters).
- `panels/audit_log/filters.py:49`: the Who filter choices read
  `AuditLogEntry.objects.filter(organisation=scoped.organisation)` directly. This is a **third**
  `organisation=` filter. `AuditActionFilter` (`:69-87`) lists every registered action grouped.
- `panels/audit_log/data_table_panels.py`: `HistoryPanel` (learner and cohort History tabs) filters
  `subjects__contains=[subject_key(instance)]` on top of the panel's queryset. `report.*` entries
  targeting the cohort would show there if the cohort is the target (the target's key is always the
  first `subjects` item).
- Permission: `freedom_ls_audit_log.view_auditlogentry` is held by `site_admin`, `cohort_admin`
  (object scope, History tabs) and `organisation_admin` (`role_based_permissions/roles.py:27, 72,
  114`); `docs/product/educator-interface.md:193` says only site and organisation admins see the
  Audit log section. Superusers pass `can()`.
- "Site admins only" for org-less entries: `learner_management/queries.py:1331 site_level_admins(site)`
  (superusers plus active `site_admin` holders) and `learner_management/role_assignment.py:78
  is_site_level_admin(user, site)` are the existing definitions; `educator_interface` may import
  `learner_management`, but `audit_log` may import only `accounts`, `base`, `organisations`,
  `site_aware_models` (`audit_log/README.md:221-225`), so the check belongs in `educator_interface`.
- Entries with `organisation=None` today: `api_key.issued/revoked`, `user.deleted`, site role
  `role.assigned/deactivated` (because `organisation_of(Site)` is `None`,
  `organisations/utils.py:13-23`), and anything that would be written for a model with no
  `organisation` attribute (`organisation_of` returns `getattr(target, "organisation", None)` only if
  it is an `Organisation`).

## Vocabulary: `audit_log/tests/invariants/test_vocabulary.py` and the glossary

Note the test lives at `freedom_ls/audit_log/tests/invariants/test_vocabulary.py`, not `tests/invariants/`.
- `NOUNS` (`:12-36`): learner, cohort, cohort_membership, registration, cohort_registration, role,
  staff_member, user, course, deadline, question, mark, bulk_action, import, conversation, api_key,
  audit_log, application, extra_attempts, organisation, messaging_config. **No `record`, no `report`.**
- `VERBS` (`:38-68`): created, added, deactivated, reactivated, restarted, removed, deleted,
  assigned, moved, renamed, resent, completed, committed, signed_up, viewed, issued, revoked,
  paused, resumed, extended, **exported**, approved, rejected, moderated, given, **changed**, missed.
  So `record.created/changed/deleted/exported`, `report.created/exported` need only the two new
  nouns added to `NOUNS`.
- Checks that bite a new code: `test_every_audit_action_uses_a_glossary_noun_and_verb`;
  `test_an_actions_group_follows_its_noun` (`:112-115`) requires `action.group == NOUN_GROUPS.get(noun,
  "Other")`, so `record.*` and `report.*` are group "Other" unless `NOUN_GROUPS` (`:78-92`) gains an
  entry and the group exists in `AUDIT_ACTION_GROUPS`; `test_no_code_uses_a_word_the_glossary_has_
  retired` (`unregister, suspend, revoke, granted, reregister`).
- Glossary: `claude_plugins/fls-dev/skills/domain-glossary/SKILL.md`, "Changes" section at `:235-282`.
  The noun list sentence is at `:243-245`; the verb table at `:247-267`. Relevant rows:
  `created` (`:249`) "A standalone object now exists: cohort.created"; `deleted` (`:253`)
  "A standalone object was deleted"; `exported` (`:265`) "A copy of records left the system as a
  file: audit_log.exported. Not downloaded"; `changed` (`:266`) "A field or setting of an existing
  object took a new value ... Not names, which stay renamed". `report.exported` fits `exported`.
- Collision risk for `record`: the glossary and code use "record" loosely and in fixed phrases
  ("course progress record", "form progress record", "extra attempts entry ... a bare 'entry' means an
  AuditLogEntry", `record_entry`, "records edited directly in the Django admin"). A noun `record` meaning
  "any admin-edited row" must be defined once in the glossary's noun list and "Words that are already
  taken" so it does not become a third sense. `report` collides with `GeneratedReport` / "cohort
  report" (product docs `docs/product/reports.md`); the noun would stand for a `GeneratedReport`.
- The README action table (`audit_log/README.md:75-119`) must gain rows, and the README says codes
  follow the glossary (`:143-145`).

## `site_aware_models/admin.py` and the admin classes

### Inheritance
- `SiteAwareModelAdmin(ModelAdmin)` (`:26`, unfold's `ModelAdmin`): `exclude = ["site"]`, a `Media` CSS.
  No hooks today. This is where `log_addition`, `log_change`, `log_deletions` and (for old values)
  `save_model` overrides would go.
- `SiteAwareExportModelAdmin(ExportActionMixin, SiteAwareModelAdmin)` (`:55`): `skip_export_form =
  True`, `skip_export_form_from_action = True`, `show_change_form_export = False`, fixed
  `FormulaSafeCSV` format, export gated on `has_view_permission` (`:80-82`).
- `GuardedSiteAwareModelAdmin(ModelAdmin, GuardedModelAdmin)` (`:85`): **not** a `SiteAwareModelAdmin`
  subclass. Only `OrganisationAdmin` uses it. Hooks on `SiteAwareModelAdmin` do not reach it.
- `SiteAwareEmailAddressAdmin(EmailAddressAdmin)` (`accounts/admin.py:57`): neither; allauth's admin,
  `EmailAddress` is not site-aware (so `record_entry` needs `site=`), queryset filtered by
  `User.objects.all()`.
- `ReadOnlyAdminMixin` (`:35`) denies add/change/delete, so hooks never fire for admins using it.
  `ReadOnlyInline` likewise.

### Every admin class in `freedom_ls/`
Writable on `SiteAwareModelAdmin` (hooks would fire):
`SiteTimeZoneConfigAdmin` (`site_aware_models/admin.py:107`), `SiteSignupPolicyAdmin`
(`accounts/admin.py:91`), `ApiKeyAdmin` (`api_admin/admin.py:37`, delete denied, add/revoke already
write `api_key.*`), `CourseInterestAdmin` (`course_interest/admin.py:9`), `RecommendedCourseAdmin`
(`course_recommendations/admin.py:9`), `_DeadlineConfigAdmin` and its six subclasses
(`deadlines/admin.py:468-533`: Site, Organisation, Course, Cohort, CohortCourseRegistration,
LearnerCourseRegistration deadline configs), `ListEntryAdmin` for `JobTitle/Department/Location`
(`hr_attributes/admin.py:26`) plus the `OrganisationHRSettingsInline` added to `OrganisationAdmin`
(`hr_attributes/admin.py:95`), `SiteMessagingConfigAdmin` (`messaging_policy/admin.py:18`),
`RegistrationRuleAdmin` (`registration_rules/admin.py:135`, with `AttributeRuleConditionsInline`),
`GeneratedReportAdmin` (`reports/admin.py:24`: add and change denied, delete allowed),
`WebhookEndpointAdmin` (`webhooks/admin.py:23`), `WebhookSecretAdmin` (`:270`),
`WebhookEventAdmin` / `WebhookDeliveryAdmin` (`:178`, `:202`: add denied for the event at least),
`AnonymousApplicantAdmin` (`course_applications/admin.py:213`: add and change denied, delete allowed
through `erase_anonymous_applicant`), `AuditLogEntryAdmin` (`audit_log/admin.py:9`: fully read-only,
and must never write an entry about itself), `revision/admin.py:_ReadOnlyAdmin` (`:9`; read-only by
its name, check it denies add/change/delete before relying on it), `CohortRegistrationPickerAdmin`
(`learner_management/admin_forms.py:187`, a base "Not registered itself").

Writable on `SiteAwareExportModelAdmin` (hooks plus export hook): `UserAdmin`
(`accounts/admin.py:137`, delete denied; extended by `learner_progress/admin.py:56 UserAdmin
(ForceDeleteAdminMixin, AccountsUserAdmin)`, which unregisters and re-registers `User`),
`ReferralCodeAdmin` (`referral_tracking/admin.py:164`).

Read-only on `SiteAwareExportModelAdmin` (only the export hook matters): `CourseApplicationAdmin`
(`course_applications/admin.py:72`; has_add/has_change false), `SignupAttributionAdmin` (`:59`),
`AttributionTouchAdmin` (`:82`), `ConversionAdmin` (`:113`), `FirstTouchCountAdmin` (`:143`),
`ReferralCodeHitAdmin` (`:275`).

Read-only on `SiteAwareModelAdmin` via `ReadOnlyAdminMixin` (no hook ever fires):
`CoursePauseAdmin`, `DeadlineExtensionAdmin` (`deadlines/admin.py:264, 370`), `FormProgressAdmin`,
`QuestionAnswerAdmin`, `QuestionAnswerFileAdmin` (`form_engine/admin.py`), `LearnerAdmin`,
`TopicProgressAdmin`, `CourseProgressAdmin`, `CourseFormAttemptAdmin`, `ExtraAttemptEntryAdmin`,
`AutoExitAdmin` (`learner_progress/admin.py`). `LearnerAdmin` and `UserAdmin` add force delete, which
already writes `learner.removed` / `user.deleted`.

Not on any site-aware base (out of scope per the answers): `OrganisationAdmin`
(`organisations/admin.py:31`, `GuardedSiteAwareModelAdmin`), `SiteAwareEmailAddressAdmin`,
`OutboundEmailAdmin(ModelAdmin)` (`mail/admin.py:50`, calls `self.log_change` directly at `:205`).

### What the spec must still decide for the two named admins
- `OrganisationAdmin`: edits `name` and slug (readonly) and, via contributed inlines, the HR settings
  `registration_rules_enabled` switch. This is the one admin where an existing code partly applies:
  `organisation.changed` (field/old/new shape) exists, but is documented as the educator
  interface's organisation settings (logos, bio, messaging). `docs/product/educator-interface.md` and
  the glossary note that `Organisation.name` "stays in the admin". Organisation creation has no code
  (`organisation.created` is not in the registry; `record.created` would be the generic fallback).
  Leaving `GuardedSiteAwareModelAdmin` out means organisation renames, the most
  consequential admin edit, stay unlogged; including it means the hooks must be factored into a mixin
  rather than living only on `SiteAwareModelAdmin`.
- `SiteAwareEmailAddressAdmin`: edits users' email addresses and their `verified`/`primary` flags.
  Account-takeover relevant. Needs `site=` and an `EmailAddress` target label (the address itself is
  PII; README says "never put email addresses in details beyond the labels").

### Hook mechanics (Django 6, `.venv/.../django/contrib/admin/options.py`)
- `log_addition(request, obj, message)` (`:936`), `log_change(request, obj, message)` (`:952`),
  `log_deletions(request, queryset)` (`:968`). Django 6 has `log_deletions` (plural, takes a
  queryset or list); there is no per-object `log_deletion`. Their return values are the created
  `LogEntry` rows.
- Call sites: change form add/change at `:1859/:1862`, inside `transaction.atomic(using=
  router.db_for_write(self.model))` (`:1801`); `list_editable` bulk change `:2083`, atomic at `:2072`;
  single delete view `:2203` inside atomic at `:2167`; the `delete_selected` action
  (`actions.py:49`) calls `modeladmin.log_deletions(request, queryset)` then `delete_queryset`
  **without** an atomic block around the action, and settings have no `ATOMIC_REQUESTS`
  (searched `config/`). So a failure in `delete_queryset` after `log_deletions` can leave an entry for
  a delete that did not happen unless the override wraps both or the entry is written in
  `delete_queryset`.
- `log_deletions` runs **before** the delete, so it can read the rows; a `queryset` passed there is
  lazy and must be evaluated (and labels read) before `delete_queryset` runs. Cascaded child rows
  (for example `RuleRegistration` rows of a deleted rule, `AttributeRuleConditions` inline rows) are
  deleted without any log call.
- The `message` for add/change is the structure from `construct_change_message` (`:1228`):
  `[{"added": {...}}]` / `[{"changed": {"fields": [...], "name":..., "object":...}}]`, including
  inline formset entries. Field names only, labels in a translated form. A password change through
  `user_change_password` also ends in `self.log_change(...)`, so the hook sees password changes
  and must write no values for them.
- Because Django's own `LogEntry` write happens inside `super().log_*`, the override should call
  `super()` first and then write the audit entry, in the same transaction.

### Bypass paths (not caught by `log_addition/change/deletions`)
- Admin actions using `queryset.update()`: `ListEntryAdmin.deactivate_selected/activate_selected`
  (`hr_attributes/admin.py:53, 68`), `WebhookEndpointAdmin.enable_endpoints/disable_endpoints`
  (`webhooks/admin.py:117, 123`; the latter also resets `failure_count`/`disabled_at`).
  `RegistrationRuleAdmin` and others may have actions too (check each `actions =` list).
- `AnonymousApplicantAdmin.delete_model/delete_queryset` (`course_applications/admin.py:296-303`)
  call `erase_anonymous_applicant`, but `log_deletions` still fires before them in Django's flow; the
  cascade (application, sitting, answers, files) is silent.
- Custom views: `api_admin` revoke view (`api_admin/views.py:63-90`, already audited),
  force delete views (already audited), `reports` generate/download views, webhook "send test"
  views, `mail/admin.py:205` direct `self.log_change`.
- `ApiKeyAdmin.save_model` (`:163-183`): on add it records `api_key.issued`; Django's changeform
  then calls `log_addition`, so a generic hook would write a second entry (`record.created`) for the
  same add. A key's name change (`change=True`) goes through plain `super().save_model`, which is the
  one place an existing ApiKey admin edit is unaudited today. The test
  `api_admin/tests/test_admin.py:141-146` asserts zero entries after an invalid add and
  `assert_entry` tests for the issued entry; the double write needs deliberate handling (the issued
  code replaces the generic one).

### django-import-export export seam (`.venv/.../import_export/admin.py`)
- Two entry points, both ending in `_do_file_export(file_format, request, queryset, export_form=None)`
  (`:850`): the changelist Export button `export_action` (`:750`, queryset from
  `get_export_queryset(request)` at `:651`, which respects the applied search and filters via a
  `ChangeList`) and the action-menu / detail path `export_admin_action` (`:919`, selected rows).
  Because `skip_export_form` and `skip_export_form_from_action` are True, both go straight to
  `_do_file_export`. It calls `get_export_data(file_format, request, queryset, ...)` (`:718` in
  `ExportMixin`, `mixins.py:264`), builds a full in-memory `HttpResponse` (not streamed), then sends
  `post_export`.
- A single override point for "who took what": `SiteAwareExportModelAdmin._do_file_export` (private
  name, so pin the django-import-export version; check `uv.lock`) or `get_export_data` (public, but
  `get_export_data` is also called by `export_admin_action`'s non-skip branch). The queryset can be
  counted and the applied filter text read from `request.GET`. `has_export_permission` is already
  overridden (`:80`).
- The filter chips text used by `audit_log.exported` come from the panel framework's
  `table.applied_filter_text`; the Django admin has no equivalent. `request.GET` params and
  `cl.get_filters_params` are the raw source, and may contain values like `q=<email>`, which README
  forbids in details ("beyond the labels"); the spec must decide whether to store search text.
- `UserAdmin` export uses `UserResource` (`accounts/resources.py`), which may include email, names,
  `is_staff`; the entry stores model, count and filters, not the rows.

## System roles (`role_based_permissions/utils.py`)
- `_record_role_change(action, actor, user, target, role, reason="")` (`:257-283`): calls
  `site_of(target)`, `get_role_config(site.name)`, then `record_entry(action, actor, target=user,
  target_label=user.display_name, organisation=organisation_of(target), subjects=(target,),
  details={"role", "role_label", "scope": str(target)}, reason, site=site)`. Target is the **user**;
  the role's scope object is a subject.
- Object and site role functions call it inside `transaction.atomic()` only when the row changed
  (`assign_object_role :286-320`, `deactivate_object_role :323-350`, `assign_site_role :353-389`,
  `deactivate_site_role :392-441`); `delete_role_rows_for (:37-65)` writes `role.removed`.
- `assign_system_role` (`:444-468`) and `deactivate_system_role` (`:471-485`) have no
  `transaction.atomic()`, no change detection (the deactivate `update()` result is ignored) and carry
  literal `# TODO: AuditLog entry ...` comments at `:467` and `:485` (do not delete these unless
  completed). `SystemRoleAssignment` is **not** site-aware (`role_based_permissions/models.py:9-14`,
  BigAutoField, no `site`), so `_record_role_change`, which needs `site_of(target)`, does not fit as
  is: there is no scope object, and the entry's site has to come from somewhere (the user's site,
  `user.site`, since `User` is site-aware; or the current site). `get_role_config(site.name)` and the
  `scope` label need a value for "system" (for example "the system"). `organisation` is `None`.
- Callers: only the role README (`role_based_permissions/README.md:25-43`) and tests
  (`tests/test_utils.py:508-558, 762-766, 882-886, 1127`). No production caller exists (the
  system role has no UI and "grant nothing yet" per the roadmap), so the entry is for the future
  and for shell or data-migration paths. `deactivate_system_role` can be a no-op on an already
  inactive or missing row, so writing the entry needs a change check as the site version has.
- Roles are not admin-registered (`SiteRoleAssignment`, `ObjectRoleAssignment`,
  `SystemRoleAssignment` have no ModelAdmin), so no admin hook can produce `role.assigned`.
- Existing role entries for a site role are written with `organisation=None`, which is gap 6.
- `role.assigned` / `role.deactivated` render via `_describe_role` ("<role label> on <scope>").

## Registration rule activity (`registration_rules/evaluation.py`)
- `engine_writes()` (`:50-57`) is a `ContextVar` marker; `is_engine_write()` (`:60`). It is used
  only around `_set_is_active` (`:475-484`) for reactivate and retract so the `pre_save` receiver
  `detach_rule_on_foreign_is_active_change` (`signals.py:196-225`) does not treat the engine's flip as
  staff overriding the rule. The new-registration path (`apply_rule_changes :251-275`) does not use
  `engine_writes()` at all: it creates `LearnerCourseRegistration(site_id=rule.site_id, learner_id,
  course_id, is_active=True, self_registered=False)`, `registration.save()` under a per-row
  `transaction.atomic()` savepoint, then `RuleRegistration._base_manager.create(site_id, registration,
  rule, rule_name)`.
- `apply_rule_changes(rule, changes)` (`:240-328`), three write blocks:
  1. **register**: `changes.register` learner pks, per-row savepoint, `IntegrityError` skips
     (a row someone else made in between), appends to `registered`.
  2. **reactivate**: `_set_is_active(..., True)` on retracted rule-owned rows, then
     `RuleRegistration...update(rule=rule, rule_name=rule.name, is_retracted=False)`.
  3. **hand over**: `RuleRegistration.update(rule_id=..., rule_name=...)` moving ownership to another
     rule. This is neither added, deactivated nor reactivated, so none of the three codes names it.
     (Spec decision: write nothing, or a note on the learner's History.)
  4. **retract**: `_set_is_active(..., False)` for rule-owned active rows whose learner no longer
     matches and has not started the course; `RuleRegistration.update(is_retracted=True)`.
  Returns `EvaluationResult(registered, reactivated, retracted, ...)` of learner pks;
  `reactivated` is `changes.reactivate` (the plan), not what was actually written. A reactivation
  whose row has since changed may be overstated; entries should be written from the rows actually
  saved (`_set_is_active` returns them for the retract path; for reactivate its return value is
  discarded).
- Transactions: the caller `_run_in_batches` (`:536-563`) wraps each batch in `transaction.atomic()`
  and re-reads the rule under `select_for_update`, so `record_entry` inside `apply_rule_changes` rolls
  back with the batch. Batch size `config.REGISTRATION_RULE_BATCH_SIZE`. `evaluate_learner`
  (`:584-616`) is atomic per learner. No `request`, no actor: tasks in `registration_rules/tasks.py:18-28`
  (`evaluate_rule`, `evaluate_learner`, `evaluate_organisation`) are enqueued by signals
  (`signals.py:62`), so the actor is the system (`actor=None`).
- Existing educator code writes the codes through `record_learner_entry`
  (`learner_management/learner_actions.py:75`) with `details={"course": course.title}`. The engine
  can reuse that helper with `actor=None` and `details={"course": rule.course.title, "rule":
  rule.name}`; `_describe_course` (`actions.py:146-150`) shows `details["course"]` plus
  "(self-registered)" and has no slot for a rule name, so it needs a new key handled in `describe`
  (for example `rule`), as `self_service` was added for self-registration. `registration.added` is
  also fired as a webhook by the `post_save` receiver in `learner_progress`
  (`audit_log/README.md:154-157`), independent of the audit entry.
- Rule recommendations (`apply_recommendation_changes :414-472`, `RecommendedCourse` rows) are a
  separate outcome and are not registrations; the idea only names registrations. `RecommendedCourse`
  is a model with its own admin (`course_recommendations/admin.py`), which gap 1 would cover for
  admin edits only.
- Scale: `record_entry` per learner makes one INSERT plus a `ContentType.objects.get_for_model`
  (cached) per entry, and `record_learner_entry` reads `learner.user.display_name` and
  `learner.organisation`, so `classify_rule_changes` / `apply_rule_changes` would need
  `select_related("user", "organisation")` to avoid N+1. "Large reconciles use a run summary":
  `record_run_summary` is organisation-scoped and takes `bulk_action` text, so `bulk_action.completed`
  with a `bulk_action` such as `registration.added` is possible, but the action's group and the
  organisation-log display folds per-object entries under the summary, exactly what the log does
  for educator bulk actions (`data_tables.py:379-429`).
- Rule changes themselves: `RegistrationRuleAdmin` is writable (`registration_rules/admin.py:135`);
  `docs/product/roadmap.md:56` lists "no audit log of rule changes". Gap 1 covers add/change/delete of
  the rule, but conditions changed through the inline (`AttributeRuleConditionsInline`) and the M2M
  pickers appear only as changed-field names in the inline's message; evaluation is queued from
  `post_save` / `m2m_changed` receivers, so the admin edit and the engine writes it triggers are
  separate transactions (task) and separate entries, linked only by the rule name in details.

## Reports (`freedom_ls/reports/`, `educator_interface/panels/cohort/`)
Note: the idea cites `educator_interface/views.py: cohort_report_download`; it actually lives at
`educator_interface/panels/cohort/report_download.py:33`.
- `GeneratedReport(SiteAwareModel)` (`reports/models.py:42`): `cohort`, `requested_by`
  (`SET_NULL`), `status`, `requested_at/started_at/finished_at`, `error_message`, `file`.
  `UniqueConstraint(fields=["cohort"], condition=pending/running)` means at most one in-flight report
  per cohort.
- **Generate**, one service for both entry points: `reports/services.py: request_cohort_report(cohort,
  user)` (`:71-101`). It fails stalled reports, returns `None` when one is in flight, else in
  `transaction.atomic()` creates the `GeneratedReport` with `requested_by=user` and enqueues
  `_generate_cohort_report_task` in `on_commit`. Callers: `reports/views.py:65 generate_report_view`
  (admin) and `educator_interface/panels/cohort/report_panels.py:107` (the Generate report button). The
  task `reports/tasks.py` has no user; the actor is already `requested_by`. So `report.created` belongs
  inside `request_cohort_report` in the same atomic block (only when a row was created; `None` means
  nothing was requested). The target is the cohort (`organisation=cohort.organisation`), with the report
  id as a `details` value, and the report is a candidate subject. The cohort's History tab and the
  organisation log both show it. `reports` imports `learner_management` already
  (`services.py:15`) and `audit_log` imports neither, so no cycle.
- **Download**, one service for both: `reports/services.py: report_file_response(report)` (`:104-122`)
  returns a `FileResponse` or raises `Http404`; callers are `reports/views.py:83 download_report_view`
  (admin; permission via `can(... download_cohort_report, report.cohort)`) and
  `educator_interface/panels/cohort/report_download.py:44`. Neither passes the user to
  `report_file_response` today, so `report.exported` needs `actor` (or the callers write it after
  the permission check and before returning). Write it only on success of opening the file (the
  `Http404` paths write nothing). Not a `transaction.atomic()` view; it is a plain read, so the
  entry is written before the streaming response and a failed stream still leaves an entry (same
  trade-off the existing `_record_export` makes).
- `GeneratedReportAdmin` (`reports/admin.py:24`): add/change denied, delete allowed (scoped to
  cohorts the user can view, `:88-95`), `download` link to `admin:freedom_ls_reports_generatedreport_
  download` (`:101-108`) and a Generate action. With the hooks, deleting a report in the admin would
  write `record.deleted` for a `GeneratedReport`; the spec decides whether to keep that or also write
  a `report.*` code (a `deleted` verb exists).
- Housekeeping: `deployment/housekeeping.py:172-207` marks orphaned running reports failed; no audit
  concern (system, no change to who has data).
- Docs that state this today: `docs/product/security-and-data-handling.md:161` and
  `docs/product/reports.md` (generated reports are PDFs with learner names and scores);
  `docs/product/roadmap.md:104` says "report downloads are not logged"; `educator-interface.md:209`
  describes the Report tab.

## Existing codes vs admin-editable models

Models that have a writable admin and a plausibly matching existing code:

| Admin | Edit | Existing code that could match |
| --- | --- | --- |
| `OrganisationAdmin` (guarded, not on `SiteAwareModelAdmin`) | name change | none for rename (`organisation.changed` is the settings change shape, `organisation.renamed` does not exist and is not in `VERBS` pairing) |
| `OrganisationAdmin` HR inline | `registration_rules_enabled` flip | none |
| `UserAdmin` | `is_active` flip | none (`learner.deactivated` is for `Learner`, glossary `is_active` note says the verb is deactivated/reactivated on "any model that has one", but the noun `user` is only used with `user.deleted`; `user.deactivated` is not registered) |
| `UserAdmin` | name change | `learner.renamed` is for a learner and writes via the educator action, not for a user's own name |
| `UserAdmin` | `is_staff`, `is_superuser`, groups, user permissions | none; the highest-value fields to record |
| `ListEntryAdmin` (job title, department, location) | `is_active` | none |
| `RegistrationRuleAdmin` | `is_enabled`, name, conditions | none |
| `SiteMessagingConfigAdmin` | flags | `messaging_config.changed` exists (details `owner`, `flags` with `flag, label, old, new`); `_describe_messaging_change` reads exactly those keys. Written by `educator_interface/panels/organisation_settings/actions.py` with `owner = "organisation"` only; `SiteMessagingConfig` is the site-level row ("`SiteMessagingConfig.offered_educator_roles` ... stays in the admin") |
| `Deadline*Config` admins | grace window, pauses, reminders | none |
| `ApiKeyAdmin` | add / revoke | `api_key.issued`, `api_key.revoked` (already written); a change of name |
| `GeneratedReportAdmin` | delete | none |

Admin-edit mapping that the user's first answer ("cohort renamed, registration deactivated, role
assigned") expected does not exist in this repo's admin: those models are educator-interface only.
Net effect: in practice the admin hooks will write mostly generic `record.*` entries, with at most
`messaging_config.changed` and `api_key.*` as existing-code mappings. The spec should say so rather
than build a large mapping table; a per-admin `audit_action_for(obj, form)` override hook is
sufficient.

Service functions that write the existing codes (reusable if a mapping is wanted):
`record_learner_entry` / `record_cohort_entry` (above), `_record_role_change`,
`organisation_settings/actions.py` (the `organisation.changed` and `messaging_config.changed` writers
with field/old/new item shape).

## Sensitive fields on admin-registered, site-aware models (allowlist vs denylist)

Field names are always stored; values only for a per-model allowlist (the user's decision). Fields a
denylist would have to catch, found by searching models for `secret|token|password|api_key|key_hash|
credential|ip_address|headers_template`:
- `accounts.User`: `password` (admin fieldset field, `accounts/admin.py:196`), plus `is_superuser`,
  `is_staff` (security-relevant but not secret: good candidates for an allowlist), `profile_picture`
  (a file, read-only), `email`, `first_name`, `last_name` (PII; README forbids email in details).
- `allauth EmailAddress.email` (PII).
- `api.ApiKey`: `key_hash` (`editable=False`), `key_prefix`, `issued_key` (transient attribute set in
  `ApiKeyAdmin.save_model`, not a field); `key_details` (`api_admin/audit.py`) already shows what is
  safe: name, prefix, scopes, expires_at.
- `webhooks.WebhookEndpoint`: `secret` (`editable=False`, `:52`), `headers_template` and
  `body_template` (can hold `{{ secrets.* }}` references or pasted tokens), `url` (may contain
  tokens), `auth_type`; `webhooks.WebhookSecret`: `name`, `encrypted_value` (admin
  `WebhookSecretAdmin`, `webhooks/admin.py:270`). `WebhookEvent.payload` and `WebhookDelivery`
  response bodies hold user data.
- `accounts.LegalConsent.ip_address` and `course_applications.AnonymousApplicant.consent_ip_address`
  (read-only admins).
- `referral_tracking`: `key_hash` on `FirstTouchCount` and `Conversion` (read-only admins).
- `mail.OutboundEmail` (not in scope): bodies include single-use links.
Safe allowlist candidates are booleans and enums: `is_active`, `is_staff`, `is_superuser`,
`is_enabled`, `outcome`, `allow_signups`, `require_*`, deadline policy values, time zone, names of
list entries and rules. An allowlist per model could live on the admin as a class attribute (for
example `audit_value_fields: tuple[str, ...] = ()`), defaulting to empty so a new sensitive field
fails closed.

## Transactions, bulk deletes and other risks

- Add/change/single-delete hooks run inside Django's `transaction.atomic()`; the entry rolls back with
  the change. The bulk `delete_selected` action does not (see Hook mechanics).
- `queryset.delete()` bypasses Django's `log_deletions` only if an admin overrides `delete_queryset`
  to skip it; stock `delete_selected` calls `log_deletions` first. Force-delete views delete with
  `_base_manager...delete()` directly and write their own entries (`user.deleted`,
  `learner.removed`), and their admins' `has_delete_permission` stays False, so they never reach
  `log_deletions`.
- `AuditLogEntryQuerySet.delete()` raises. Admin or cascade deletion of a model that is the
  `target_content_type` of entries does not delete entries (generic FK, no cascade), but deleting an
  `Organisation` (denied in admin, `PROTECT` on `AuditLogEntry.organisation`) or a `ContentType`
  (`PROTECT`) is blocked by existing entries.
- Deleted objects: entries store `target_label` and `target_object_id` at write time, so a
  `record.deleted` entry reads after the object is gone. `subjects` keys also remain.
- `record_entry` raises `TypeError` for a non-site-aware target without `site=`; the admin hook should
  pass `site=` explicitly (from `request`'s host site or `obj.site`), as `api_admin` does not need to
  (its target is site-aware). `acting_user(request)` raises `PermissionDenied` for a non-`User`
  (for example an anonymous request cannot reach the admin anyway).
- Existing tests that may conflict: `api_admin/tests/test_admin.py:141-146` (zero entries after an
  invalid add) and any test that counts `AuditLogEntry` after an admin save; `audit_log/tests/
  invariants/test_own_account_saves.py` (a user's own account change writes none; personal-details
  panels are not admin and unaffected); `educator_interface` tests that count entries in an
  organisation. `qa_helpers` commands that create entries with `AuditLogEntryFactory`.
- Own entry: the admin hook must not fire for `AuditLogEntryAdmin` (no writable actions, so it does
  not) and must not write an entry about writing an entry.
- Unfold: `unfold.admin.ModelAdmin` is the base; no `log_*` overrides there (searched
  `site-packages/unfold` not done; verify no unfold override before relying on `super()` order).
- Multi-database or multi-site: the hook writes for `request`'s host site through `obj.site`; the
  admin's `get_queryset` is already site-filtered (`site_aware_models`), but a superuser on one host
  sees only that site's rows, so an entry's site matches.

## Site-level entries (gap 6) and the "history starts" marker (gap 7)

Where the educator interface reads the log and would change to show `organisation IS NULL` entries to
site admins in each organisation's Audit log:
1. `panels/audit_log/data_tables.py:217-220` `AuditLogEntryTable.get_queryset` (base for the table,
   `OrganisationAuditLogTable`, the export queryset at `config.py:44` and the History panels' base);
   the History panels filter by subjects on top of it, so adding org-less rows to the base would also
   put them on a History tab if their subjects match (for example `user.deleted` lists the user's
   learners as subjects, and `role.*` site entries list the `Site`).
2. `panels/audit_log/data_tables.py:407-409` run-entry fetch in `OrganisationAuditLogTable.get_rows`.
3. `panels/audit_log/filters.py:49` Who filter choices.
4. `panels/audit_log/data_tables.py:341-373` `_record_export` counts `rows.count()`; fine once the
   queryset is right.
The check for "site admins only" is per request, so the queryset function needs the user:
`request.user` is on the request, and `is_site_level_admin(request.user, site)`
(`role_assignment.py:78`) or `site_level_admins(site)` (`queries.py:1331`, includes superusers)
answers it. The educator-interface panel code already imports `learner_management`. An organisation
admin who is not site-level would see nothing new. Note that "shown in every organisation's log"
means the same org-less entry appears under each organisation; the CSV export, the Who filter
and per-organisation counts all include them. The entry's `organisation` stays `None`.
`AuditLogEntry.organisation` has `PROTECT` and index `(organisation, -created_at)`; a
`Q(organisation=org) | Q(organisation__isnull=True)` filter loses the partial-index selectivity for the
NULL half but the table is small per site.

Also `educator_interface/panels/audit_log/targets.py` renders the target column and person subjects
(`target_parts`, `target_text`, `attach_person_subjects(entries, site_id=...)`); a `record.*` entry
whose target is a non-person object (an `OrganisationDeadlineConfig`, a webhook endpoint) renders as
plain text through the "not a person" branch, since `_PERSON_TARGETS` is `User, Learner,
StaffMember` only. A `record` entry targeting a `User` (user admin edits) is a person target and links
to the person.

"History starts on <date>" marker:
- No existing concept. Entries are per-site (`site` FK, `PROTECT`), so an "installed" marker is per
  site and `AuditLogEntry` requires `target_content_type`, `target_label`, `subjects` and a target
  object; a `Site` target works (`_site_for` accepts `Site`; `organisation_of(Site)` is `None`).
  A data migration cannot call `record_entry` (needs real model classes and `validate_action`), would
  write through the historical model and `ContentType` rows that may not yet exist in a fresh
  database (post-migrate creates them), and runs once per existing site, so a site created later has
  no marker. The marker would also itself be an org-less entry, and a registered action code
  (`audit_log.started`? needs a verb the glossary lacks; `created` on `audit_log` would be
  `audit_log.created`).
- A derived alternative needs no migration: the Audit log can read "History starts on <date>" from
  the earliest `created_at` among the site's entries (`AuditLogEntry.unscoped.filter(site=...)
  .aggregate(Min("created_at"))`), but that changes meaning if entries are pruned
  (`prune_audit_log`, retention). A stored marker survives pruning only if it is itself exempt from
  `prune_before`, which currently deletes everything older than the cutoff.
- The migration number would be `0006` (latest is `0005_rename_member_audit_codes`).

## Docs the idea cites
- `docs/product/roadmap.md:98-104` (Role-Based Access Control): "The audit log has gaps ... system
  administrator role changes and records edited directly in the Django admin are not [recorded].
  Nothing before the audit log was introduced is recorded, and report downloads are not logged."
  Also `:56` "no audit log of rule changes" under Registration Rules. Both to be edited when closed.
- `docs/product/educator-interface.md:177-203`: History tabs (`:181`), Audit log (`:193`: "Only site
  admins and organisation admins see the Audit log"), and `:203`: "Not recorded: anything before the
  feature was installed (there is no backfill), logins, and records edited directly in the Django
  admin." Also `:209` (Reports tab text) and `:7`, `:18` summary bullets.
- `docs/product/security-and-data-handling.md:21` ("Built: administrative changes are recorded ...")
  and the Audit log section anchor `#audit-log-built`; `:161` generated cohort reports; `:104`
  "Limits of the trail".
- `docs/product/admin-interface.md:26, 70` (force delete audited; "shows in the audit log of every
  organisation the user belonged to", which is how `user.deleted` is written today, as an entry with
  no organisation plus a `learner.removed` per organisation).
- `freedom_ls/audit_log/README.md` (the action table `:75-119`, "Audit actions and webhook event
  types" `:147-165`, "Dependencies" `:221-225`) and `freedom_ls/role_based_permissions/README.md:25-43`
  (the system role examples) are the in-repo docs to update.
- User manual pages that mention history or logins: `docs/user_manual/reference/about-custom-roles.md:73`
  mentions "History" as a permission label (a different concept).

## Reuse summary
- Reuse: `record_entry`, `record_run_summary`, `acting_user`, `record_learner_entry`,
  `record_cohort_entry`, `_record_role_change` (extended for system scope), `request_cohort_report`
  and `report_file_response` as single service seams for both admin and educator report paths,
  `_record_export`'s details shape (`scope`, `count`, `filters`) as the model for admin exports,
  `_describe_organisation_change`'s `fields` shape for `record.changed`, `key_details` as the example
  of a safe-fields-only details builder, `site_level_admins` / `is_site_level_admin`.
- Conflict or care: `ApiKeyAdmin` double entry on add; `GuardedSiteAwareModelAdmin` outside the base
  class; `SystemRoleAssignment` has no site; `record_run_summary` organisation-only; org-less run
  entries hidden by the run filter; bulk action `delete_selected` not atomic; `queryset.update()`
  admin actions bypass hooks; cascaded deletes unlogged; PII in admin export filter text;
  `SiteAwareEmailAddressAdmin` and `OrganisationAdmin` the two high-value edits sit outside the base
  class the user chose; four `organisation=` filters to change for gap 6; glossary and
  `NOUNS` / `NOUN_GROUPS` / README table / action registry / product docs all must change together,
  glossary first.

status: ok
