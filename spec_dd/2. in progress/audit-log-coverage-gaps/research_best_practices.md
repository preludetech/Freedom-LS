# Research: best practices for closing audit log coverage gaps

Topic: `best_practices`. Written for the spec `audit-log-coverage-gaps`.

Sourcing note: the standards and library points below come from my knowledge of the named documents. I did not re-fetch the pages in this run, so check the URLs before quoting any wording in the spec. Points about FLS come from `idea.md` and `answers.md`.

## 1. What the standards and guidance say

**OWASP Logging Cheat Sheet** (https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html)
- Log who, what, when and where: user or system identity, event type, timestamp, source, object, outcome.
- It lists events to log. These include authorisation and permission changes, administrative functions, data export or bulk access to sensitive data, and changes to the logging configuration.
- Never log secrets: passwords, session tokens, access tokens, keys, and sensitive personal data. Remove, mask, hash or encrypt them instead.
- Protect log integrity: restrict access, keep logs append-only, and record when a log is viewed or changed.
- Log administrative actions even when they come through a different channel from normal use. An action through a back door such as the Django admin should leave the same trace.

**NIST SP 800-92** (https://csrc.nist.gov/pubs/sp/800/92/final) and **SP 800-53 Rev 5, AU family** (https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final)
- AU-2 Event Logging: decide which event types to log, and review that list. Write down why other events are excluded. This supports the decision to leave out successful logins and to say so in the docs.
- AU-3 Content: event type, time, place, source, outcome, identity. AU-3(1) adds extra detail, such as old and new values where it matters.
- AU-9 Protection: restrict who can modify or delete audit information. This matches the append-only guards. The idea explicitly leaves DB-level tamper-proofing out of scope, so say that plainly.
- AU-12 Generation: audit record generation must cover every component that handles the audited events. In practice this means hooking the shared layer (the base admin class), not each admin class.
- AU-10 Non-repudiation and AC-2(4): account and role changes are audited. System administrator role changes are the clearest case.

**SOC 2** (AICPA Trust Services Criteria, CC6 logical access, CC7 system operations: https://www.aicpa-cima.com/resources/landing/system-and-organization-controls-soc-suite-of-services)
- Auditors look for evidence that privileged-access changes and administrative actions are logged and reviewable. They also look for evidence of completeness: no unlogged route to the same change.
- A documented list of exceptions is acceptable but weaker than none. That fits the idea's aim of a log "without a list of exceptions beside it".

**GDPR accountability** (Art. 5(2), Art. 30, Art. 32; https://gdpr-info.eu/art-5-gdpr/ and https://gdpr-info.eu/art-32-gdpr/)
- The controller must be able to show how personal data was handled. GDPR does not say "log exports". Regulators and DPAs do expect access and disclosure records for bulk personal data. A PDF with learner names and answers counts.
- The log entry itself holds personal data. Store identifiers and counts rather than copies of the data. Set a retention period for audit entries. Don't put exported content in `details`.
- Data minimisation also applies to field values: store only what is needed to understand the change.

## 2. Recording field diffs safely

- **Allowlist (fail closed)** is the established recommendation for sensitive systems. A new field is unlogged until someone adds it, so the failure is a missing value, not a leaked secret. Django's own `LogEntry` and libraries such as django-auditlog (https://django-auditlog.readthedocs.io/, `exclude_fields`/`mask_fields`) and django-simple-history (https://django-simple-history.readthedocs.io/, `excluded_fields`) lean on denylists. That is the fail-open pattern the idea warns about.
- The answers choose: always record changed field **names**, record **values** only for allowlisted fields per model. That is the safest combination. Names alone leak little (a name like `password` only says it changed).
- Practices that make an allowlist workable:
  - Declare it on the admin class or model (`audit_value_fields = (...)`), next to the fields, so reviewers see it in the same diff.
  - Add a test that fails if a model with admin coverage has no allowlist declaration (an empty tuple is a valid explicit choice). It also helps to fail when an allowlisted field name looks secret (`password`, `token`, `key`, `secret`).
  - Add a defensive denylist as a second layer: even an allowlisted field matching a secret pattern is dropped.
  - Record "changed" without values for long text, files and foreign keys that point to personal records. For foreign keys store the id and a label.
  - Truncate long values. Store old and new as strings to avoid JSON type surprises.
- Generic changed-field detection: compare `form.initial` to `form.cleaned_data` through `form.changed_data`. This is what `construct_change_message` does.

## 3. Actor attribution for automated and system actions

- Standard guidance (NIST AU-3, OWASP): the actor must always be identifiable. For automated actions record a **distinct system actor** (a service identity, not null and not the last human), and keep the **cause** next to it.
- Pattern: `actor = system`, plus `details` naming the trigger. For the rule engine this is the rule name, and ideally the rule id and the event that caused the run (for example "learner joined group X").
- When a background task runs for a person (report generation), record the **requesting person** as actor, not the worker. The idea already says this. Pass the user id into the task, and write the entry at request time in the web process, which is simpler and cannot be lost if the task fails.
- Keep human and system actors distinguishable in the UI ("by rule Drivers: Road Safety", not a blank user).
- If one human action causes a cascade (a rule firing after an educator edit), consider recording the originating entry id or `run_id` so the chain can be traced. This is optional.

## 4. Logging exports and downloads of personal data

- Log at the moment the file is produced or served, not when the link is shown. Each download is its own event, so repeats show up.
- Record: actor, time, what was exported (model or report), the **scope** (filters, cohort or organisation), the **row count**, and the format. Do not record the content.
- Log successful and denied attempts. Denied attempts are usually covered by the permission layer. Only successful exports belong in this audit log, per the idea.
- Cover **every route** to the same data. The PDF can be reached through `reports/views.py`, `cohort_report_download` and the admin link. A shared helper called by all three beats three copies. The same goes for CSV export and django-import-export.
- Make the entry target the object that scopes the data (the cohort), so it shows in that object's History and in the organisation's log.

## 5. Bulk operations

- Established pattern, already in FLS: one **summary entry** plus per-object entries, tied by a shared `run_id`. Auditors need the count and the actor at a glance, and investigators need the individual rows.
- For very large runs (rule reconciles, admin "delete selected" on thousands of rows) per-object entries can flood the log. Options: cap per-object entries and say so in the summary, or write only the summary with counts and ids in `details`. State the chosen threshold in the spec.
- Write the audit rows in the same transaction as the change when possible. Then a rolled-back change leaves no phantom entry, and a committed one always has an entry. Use `transaction.on_commit` only if the entry needs the final state.
- Bulk ORM operations (`QuerySet.update()`, `bulk_create`, `delete()` on a queryset) skip signals and `save()`. Hooking `save()` or signals misses them, so hook the call sites that do the bulk work.

## 6. Hooking the Django admin

Facts about Django's admin logging (https://docs.djangoproject.com/en/stable/ref/contrib/admin/#django.contrib.admin.ModelAdmin.log_addition, https://docs.djangoproject.com/en/stable/ref/contrib/admin/#django.contrib.admin.models.LogEntry):

- `ModelAdmin.log_addition(request, obj, message)`, `log_change(request, obj, message)` and `log_deletions(request, queryset)` are the supported extension points. `log_deletion` (singular) was deprecated in favour of `log_deletions` (Django 5.1). Check the Django 6 docs before relying on the exact signatures.
- `log_deletions` receives the queryset **before** deletion and is called by `delete_queryset` flows (the "delete selected" action and the single-object delete view). The queryset is evaluated lazily, so evaluate and copy labels and ids first. Pitfall: after deletion `str(obj)` and related lookups can fail, so capture labels in the hook, which runs before the delete.
- `log_change`'s `message` is a list of dicts built by `construct_change_message` (`{"changed": {"fields": [...]}}`, `{"added": {}}`). It holds field **names only**, translated labels, and formset changes as nested dicts. Parse it to get the changed field names, or compute your own from `form.changed_data`. `log_change` does not receive the old values. To record old values you must capture them earlier, in `save_model` (before `super().save_model`) or `construct_change_message(request, form, formsets)` with the original loaded from the DB.
- `LogEntry` limitations (all in the idea): field names only, no values, rows are editable and deletable by anyone with the model permission (it is registered in the admin read-only by default but not append-only at the model level), truncated `object_repr` (200 chars), and it's not site-scoped. So it can't be the audit log. Keep it, and write FLS entries beside it. Don't rewrite it.
- The three hooks are not called for: admin actions that call `queryset.update()`, custom admin views that save directly, inline-only edits where the parent isn't changed (inline changes are reported through the parent's `log_change` message), and changes made through `list_editable` (these do go through `log_change`, one per row). Test each path: add, change, change via `list_editable`, delete single, delete via action, inline add/delete, and custom actions.
- Where `ModelAdmin` is shared (`SiteAwareModelAdmin`), the override sits in one place and all subclasses inherit it. That is the AU-12 "generate at every component" pattern. A subclass that overrides `log_change` without calling `super()` silently drops coverage, so add a test that every registered site-aware admin resolves these methods to the base implementation.
- Mapping to existing action codes (the answers' decision): keep an explicit per-model registry (model plus field diff to an existing code, for example `Cohort.name` changed to the cohort-renamed code). Fall back to `record.*` when no mapping matches. Keep the registry small and tested. Admin edits that change several things at once can write one generic entry rather than guess.
- Set the actor from `request.user` and mark the origin (`via: django_admin`) in `details`, as the idea says. `acting_user(request)` already exists in `api_admin/admin.py`. Reuse it, don't copy it. Impersonation: if FLS supports acting as another user, record the real user.
- Transaction behaviour: the admin wraps the change view in `transaction.atomic`. Entries written in the hooks join it, so a failed save leaves no entry.

## 7. django-import-export export hooks

(https://django-import-export.readthedocs.io/en/latest/api_admin.html, https://django-import-export.readthedocs.io/en/latest/changelog.html)
- `ExportMixin` / `ExportActionMixin` give an export view and an "export selected" action. The relevant hooks are `get_export_queryset(request)`, `get_export_data(file_format, request, queryset, **kwargs)`, `export_action` (the `ExportActionMixin` action), and `export_admin_action`. `get_export_data` is where the dataset is produced and is the best single place to log, because both the export view and the action funnel through it in recent versions. Check the installed version: names and signatures changed between 3.x and 4.x (for example `get_export_data` versus `get_data_for_export`, and the 4.x change that moved to `export_queryset`).
- Log after the dataset is produced successfully, so the row count is real: `len(queryset)` or `dataset.height`. Record the model, count, format, and the filters (`request.GET` for the changelist filters, or the form's cleaned data for the export form fields). Filter values may contain personal data (a search for an email). Store the filter **keys** and non-sensitive values, or hash or truncate free text. This is a decision for the spec.
- The export's selected-fields option in 4.x lets the user choose which columns to export. Record the column list, since exporting an email column is different from exporting just a name.
- `SiteAwareExportModelAdmin` is the right place for a single override. Test with the export view (POST), the action, and an export of zero rows.
- `import` is also a write path. The idea doesn't list it, but imports through django-import-export create and change records. If import is enabled anywhere, check whether it goes through `save_model` (it doesn't) and either log it with a summary entry or state it is out of scope.

## 8. Marking when logging started

- Established practice (NIST AU-2 documentation and SOC 2 evidence of completeness): state the **coverage period**, do not backfill guesses. Reconstructed history looks like fact when it isn't.
- Write a marker entry (`audit_log.started`-style code, actor `system`) in a data migration or on first use, with the date and the version or spec name. Make it idempotent and make it exist for each site, since the log is multi-tenant.
- Show "History starts on <date>" at the end of the list, taken from the marker so it can't drift from the data. Placing it in the list as the oldest row is the simplest option: it's a real entry and needs no extra query.
- There is a trap: the log itself may already hold older entries (educator interface entries from before this spec). The honest statement is **per source**: the log started on date A, and Django admin edits, system roles, reports and exports are covered from date B. Consider one marker per coverage extension (one for the original log, one for this spec), or a single marker with a list of what became covered. The idea speaks of one marker. The spec should decide whether the existing-log start date is also shown. Query the earliest existing entry per site for it.
- Put the marker in the invariants too: the vocabulary test rejects unknown codes, so the code goes into the glossary first (the idea notes this).

## 9. System-level versus tenant-level events

- Multi-tenant guidance (OWASP, SOC 2 for service providers) is to **tag every entry with its tenant** and keep platform-level events separately visible to the platform operator. A tenant admin sees their tenant's entries. They must not see another tenant's. Platform-level entries (system admin role changes) affect all tenants, and each tenant's admin has a legitimate interest in knowing who holds platform-wide power over their data.
- The answers choose: entries with no organisation appear in every organisation's log, for site admins only. That is the "site-wide entries are visible to site admins" pattern. Practical points for the spec:
  - Decide whether "site" here means the Django `Site` (the FLS tenant). The entries carry `organisation=None` but should still carry the site, so a query for "this site's entries with no organisation" is possible. Check that `record_entry` stores `site`.
  - System administrator role changes are global, not per site. A system admin acts across sites. Decide whether the entry is written once with `site=None` and shown to site admins everywhere, or once per site. Writing once is simpler and honest. The UI filter must then handle `site IS NULL` safely so one tenant's site admin can't be shown another tenant's site-level entries. Add a cross-tenant leak test.
  - Mark these rows visibly in the list (a "Site-wide" label), as they would otherwise appear under whichever organisation is selected and look like that organisation's events.
  - Pagination and counts: if site-level entries are merged into each organisation's list, filters and exports of the log must treat them the same way.
- Superuser edits on non-site-aware models are out of scope per the answers. Say in the docs that platform configuration (sites, content types, auth tables) is not covered, which is the NIST "documented exclusion" pattern.

## 10. Summary of recommendations for the spec

1. Hook at the shared base class (`SiteAwareModelAdmin`, `SiteAwareExportModelAdmin`), then add tests that every registered admin inherits the hooks and none bypasses them.
2. Per-model value allowlist with a fail-closed default, a secret-name guard, and a completeness test. Always record changed field names.
3. Capture old values before save (in `save_model` or a `construct_change_message` override), not from `LogEntry`.
4. Capture object labels and ids before deletion in `log_deletions`.
5. Use a system actor with the cause in `details` for rule-driven changes. Use the requesting person for report generation.
6. One shared helper for report `exported` entries, called from all three download routes. Log the count, scope and format, never the content.
7. Log exports after the dataset is produced, with row count, column list and filter keys. Treat filter values as possibly personal.
8. Bulk work: summary plus per-object entries with a `run_id`. Set a threshold above which only the summary is written, and note the bulk-ORM blind spot.
9. Write entries in the same transaction as the change.
10. Marker entry for the start of coverage, shown as "History starts on <date>". Decide between a single marker and one per coverage extension.
11. Documented exclusions: logins, non-site-aware admin models, shell and data-migration changes, DB-level tampering, imports (unless in scope).

## Open points the spec should settle (from this research)

- Whether django-import-export imports are in scope.
- The bulk threshold for per-object entries.
- Whether filter values in export entries are stored, or only filter keys.
- One marker or one per coverage extension, and whether to show the original log's start date.
- Whether site-level entries are written once with `site=None` or per site, and the cross-tenant visibility test.
- The installed django-import-export and Django 6 hook signatures (verify against the installed packages).

## References

- https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html
- https://csrc.nist.gov/pubs/sp/800/92/final
- https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final
- https://www.aicpa-cima.com/resources/landing/system-and-organization-controls-soc-suite-of-services
- https://gdpr-info.eu/art-5-gdpr/
- https://gdpr-info.eu/art-32-gdpr/
- https://docs.djangoproject.com/en/stable/ref/contrib/admin/
- https://django-import-export.readthedocs.io/en/latest/api_admin.html
- https://django-auditlog.readthedocs.io/
- https://django-simple-history.readthedocs.io/

status: ok
