# Research: known complaints about audit logs of this kind

Topic `known_complaints`. Question: what do users and admins commonly complain about with audit logs like FreedomLS's (Django admin `LogEntry`, django-auditlog, django-simple-history, home-grown)?

Method note: this was a short pass with three web searches. Items marked **[sourced]** come from a page the search returned. Items marked **[general]** are well-known patterns from experience and the library docs' own caveats, not confirmed here by a specific thread. The spec author should treat [general] items as design prompts, not cited evidence.

## 1. Django admin `LogEntry`

- **[sourced] Deletions logging has churned.** Django ticket #34462 ("Deletions in admin panel create N + 1 queries") led to admin log writes being made in bulk and `ModelAdmin.log_deletion()` / `LogEntryManager.log_action()` being deprecated in favour of the plural forms (`log_deletions`, `log_actions`). Ticket #36217 then reported `post_save` was not sent for Deletion `LogEntry` rows, because bulk_create sends no signals; it was fixed by restoring signal emission. Lesson: hook the plural `log_additions`/`log_changes`/`log_deletions` forms the idea names, check the installed Django 6 signatures, and do not rely on `post_save` of `LogEntry` as the hook.
  - https://code.djangoproject.com/ticket/34462
  - https://code.djangoproject.com/ticket/36217
  - https://forum.djangoproject.com/t/log-actions-changes-in-v5-new-interface-is-unclear/24989
- **[sourced] Queryset `delete()` bypasses model code.** Ticket #10751 documents that `QuerySet.delete()` does not call each model's `delete()`; the same holds for signals-free paths like `bulk_create`/`update`. So an audit hook on the admin only covers what goes through admin views and actions. Anything done with `.update()`, `.delete()` on querysets or `bulk_*` in code (like the rule engine under `engine_writes()`) needs explicit writes. https://code.djangoproject.com/ticket/10751
- **[general] `change_message` is a field-names-only JSON blob.** It records "Changed name and email", with no old or new values, and is rendered per-locale. Admins complain they can see that something changed but not what it changed from. The idea already plans old/new values for allowlisted fields; this confirms that is the thing users want.
- **[general] Editable and deletable.** `LogEntry` is a normal model with admin permissions, so a superuser can edit or delete rows. Common advice is to make it read-only. FreedomLS's append-only guards already address this for its own table.
- **[general] No "view" outside the admin.** Tenant admins who never see the Django admin never see its log; the idea's gap 1 is exactly this.

## 2. django-auditlog / django-simple-history

- **[sourced] Bulk operations flood or miss the log.** For django-auditlog a blog warns bulk operations create thousands of rows and recommends the `disable_auditlog` context manager; M2M changes still log unless disabled. For django-simple-history the docs say bulk operations (`bulk_create`, queryset `update`) send no signals and save no history unless you use `bulk_create_with_history` with a `batch_size`. Two opposite complaints from the same cause: noise when everything is hooked, silent gaps when writes bypass signals. Lesson: gap 5 (rule engine) needs a run summary entry, plus a decision on per-row entries for large reconciles. Do not hook every row signal for system jobs.
  - https://django-auditlog.readthedocs.io/en/latest/usage.html
  - https://django-simple-history.readthedocs.io/en/stable/common_issues.html
  - https://github.com/django-commons/django-simple-history/issues/1323
  - https://medium.com/@djangowiki/django-activity-logs-performance-9bc352ce69ea
- **[sourced] Table growth.** A dev.to post reports an audit table reaching 10 million rows in a week on one project (anecdotal) and fixed it with partitioning and selective logging. jazzband/django-auditlog issue #560 discusses indexing the timestamp column (composite index with id). Lesson: index `(organisation, timestamp)` for the per-organisation list; decide retention explicitly (spec should say "no retention" or give one); log selectively.
  - https://dev.to/uaslimcreate/building-audit-logs-that-dont-destroy-your-database-a-production-pattern-316g
  - https://www.github.com/jazzband/django-auditlog/issues/560
- **[sourced] Secrets in the log.** django-auditlog added `mask_fields` and the `AUDITLOG_MASK_TRACKING_FIELDS` setting (3.1.0) and `exclude_fields` precisely because tracked models leaked passwords and tokens into diffs. This is a denylist approach. The user's answer (per-model allowlist for values, names always) is the safer inverse and matches the reason those features exist. Lesson: an allowlist needs a test that fails when a model is registered with no allowlist entry, or when a new field on an allowlisted model is added, so it does not rot silently. Field **names** in the log may still hint at secrets; accept that.
  - https://django-auditlog.readthedocs.io/en/latest/usage.html
- **[general] "Record changed" entries are unreadable.** Generic diffs ("field X: 3 -> 5") show foreign keys as IDs, choices as raw codes and deleted objects as `object (12)`. Admins want a human label captured at write time (the idea's "object's label" and "verbose name" in `details` is right; store the label as text, since the object may be gone later).
- **[general] Missing or wrong actor.** Signal-based loggers get the actor from middleware thread-locals, so management commands, Celery/background tasks and the shell log `None`. Reports of "System" or blank actors are common. Lesson: for the rule engine and report background task, the actor must be explicit (system actor for rules; the requesting user for reports, as the idea says) and the UI must render a system actor as such, not blank.
- **[general] Impersonation and API keys.** Entries made through an API key or by a user acting on behalf of another are often attributed to the wrong party. FreedomLS already has `acting_user(request)`; reuse it for all admin hooks.

## 3. Coverage and trust complaints (generic across products)

- **[general] Export and download events missing.** Compliance reviewers (SOC 2 / GDPR style) ask "who took a copy of learner data". Most home-grown logs record writes only. The idea's gaps 3 and 4 address this. Include row count and filters, and record the attempt even if the file is empty.
- **[general] Tenant admins cannot see platform-level changes.** Site-level and system-level changes (role grants, API keys) are stored with no tenant and so appear in no tenant's view. This is gap 6. The answer (show them in each organisation's log, site admins only) works, but note a site admin will then see the same site-level entry repeated in every organisation's log; the spec should say whether that is acceptable or should be deduplicated or labelled "Site-wide".
- **[general] Logs that look complete but started late.** Users assume the empty past means nothing happened. The "History starts on <date>" marker is the standard fix. Also consider that coverage dates differ per gap: Django admin edits will only be logged from the release of this work, so the marker date should be the first-installed date and the docs should name the date each source began, or at least say "some changes before this date were not recorded here".
- **[general] Log flooded by automation.** Sync and rule jobs create many low-value rows that bury human actions. Lesson: summary entry with a `run_id`, and an Audit log filter or visual separation for system-actor entries so educators can hide them.
- **[general] Silent failures of the logger.** If writing the entry raises inside the admin save, either the save fails (admin angry) or the entry is dropped silently (auditor angry). The spec should decide: write the audit entry in the same transaction as the change so they commit or roll back together. The CLAUDE.md rule against silent failures points the same way.
- **[general] Vocabulary drift.** Free-form action strings get misspelt and cannot be filtered. FreedomLS's `test_vocabulary.py` invariant already prevents this; keep every new code in the glossary first.

## 4. Lessons for the spec

1. Hook the plural admin methods (`log_additions`, `log_changes`, `log_deletions`) and verify them against Django 6.x source; write a test that bulk admin deletes produce one entry per object plus a summary under a shared `run_id`.
2. Cover non-admin bulk paths explicitly (rule engine, queryset updates): signals and admin hooks do not see them.
3. Allowlist for values, names always; add an invariant test so a new sensitive field on an allowlisted model cannot be stored unnoticed, and test that password/token/secret fields never appear in `details`.
4. Store human-readable labels at write time (verbose name, object label, FK and choice display values) because the row may be deleted later.
5. Explicit actors: system actor for rule engine, requesting user for reports, `acting_user(request)` for admin. Show system entries distinctly and allow filtering them out.
6. Run summaries for large reconciles to avoid flooding; decide whether per-row entries are also written.
7. Write the audit entry in the same transaction as the change.
8. Record exports with model, row count and filters; record both `report.created` and `report.exported` (per answers).
9. Site-level entries shown in each organisation's log to site admins: label them "Site-wide" and consider repeated display.
10. Marker entry plus "History starts on <date>"; docs should note logins and non-site-aware models are out of scope (per answers) so the "no list of exceptions" promise is stated honestly.
11. Add an index on the organisation and timestamp columns for the list view; state the retention policy (none) explicitly.

## Limits of this research

Only three searches were run; no forum threads were found that specifically complain about `change_message` readability or about tenant-admin visibility. Those points are [general] knowledge. Further research could search Django forum and GitHub issues for "LogEntry change_message old value" and "audit log actor celery".

status: ok
