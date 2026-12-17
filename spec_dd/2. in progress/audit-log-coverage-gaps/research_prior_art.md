# Research: prior art for closing audit-log coverage gaps

Question: what has already been tried for closing audit-log coverage gaps, here (FreedomLS) or elsewhere, and what happened?

Method note: this worker had no shell, so `git log` was not run. History comes from `spec_dd/` documents, `freedom_ls/audit_log/README.md`, `docs/product/` and code greps. Web findings are from search-result summaries, not fetched primary pages, so details marked "(unverified)" need a check against Django's docs and source for the installed version (Django 6.x).

## 1. In FreedomLS

### 1.1 Every gap in the idea was a recorded, deliberate deferral

None of the seven gaps is an accident or an abandoned attempt. The audit log was built in one spec (`spec_dd/3. done/2026-10-29_08:48_educator-interface-11-audit-log/1. spec.md`, "Out" list at lines 36-51) and each gap is named there as out of scope:

| Gap in this idea | What the original spec said | Why |
|---|---|---|
| System role changes (gap 2) | Out: `assign_system_role` / `remove_system_role`; "`SystemRoleAssignment` has no site and is never changed from the educator interface. Their two `# TODO: AuditLog entry` comments stay." | No site, no organisation, no educator-interface surface to show it on. |
| Django admin edits (gap 1) | Out: "Changes made by editing models directly in the Django admin, which bypass the service functions." Decision 5: "No Django admin registers the role assignment models; edits made there would bypass the utilities." | Service-function writes were the design. The admin was assumed to be a bypass to document, not close. |
| Site-level entries invisible (gap 6) | Out: "Showing site-role entries in the educator interface. They have no organisation; the Django admin shows them." | Entries with `organisation=None` were allowed in the model (`null=True`) on purpose. |
| Backfill (gap 7) | Out: "A backfill of past actions. History starts at the upgrade." | No data to reconstruct from. |
| Logins | Out: "Login and authentication events (`django-axes` and allauth record those)." | Matches the answers already given here. |
| Report generation (gap 3) | Out: "Webhook deliveries and report generations; `WebhookDelivery` and the report models are their own record." | The report models were considered the record of generation. They record who requested it; they do not record downloads (`docs/product/security-and-data-handling.md` line 96: "report downloads are not audit-logged"). So the original reasoning holds for `report.created` only partly: the model has the requester, which is why answers.md choosing both entries is a reversal of the old stance, worth stating in the spec. |

Consequence: the two remaining `# TODO: AuditLog entry` comments are still in `freedom_ls/role_based_permissions/utils.py` (lines 467 and 485, system role assign and deactivate). They are the only TODOs left of the six placed in March 2026; the other four were completed by spec 11. They may be deleted only when the entries are written (CLAUDE.md rule).

### 1.2 Where the gaps are admitted today

- `docs/product/roadmap.md` line 104: "The audit log has gaps ... system administrator role changes and records edited directly in the Django admin are not [recorded]. Nothing before the audit log was introduced is recorded, and report downloads are not logged."
- `docs/product/roadmap.md` line 56 and `docs/product/registration-rules.md` line 59: "no audit log of rule changes".
- `docs/product/educator-interface.md` line 203: "Not recorded: anything before the feature was installed (there is no backfill), logins, and records edited directly in the Django admin."
- `docs/product/security-and-data-handling.md` line 96: "Not yet built: report downloads are not audit-logged."
- Docs to update when this lands: all four above, plus `freedom_ls/audit_log/README.md` (table of codes, the "Audit actions" glossary rule), `docs/user_manual/reference/about-audit-log-entries.md` and `docs/user_manual/educator/read-the-audit-log.md`, `docs/product/admin-interface.md`, `docs/product/reports.md`.

### 1.3 Registration rules: audit was planned, then dropped, then left waiting for this spec

- Registration-rules spec (`3. done/2026-10-23_20:02_corporate-job-course-recommendations-2-registration-rules/1. spec.md` line 50): "Audit-log entries: `educator-interface-11-audit-log` has not landed." Plan line 150: "no audit-log entries". Idea line 66 said that if spec 11 landed first, rule create, edit, enable and disable would be logged. The rules app was built first, with no entries.
- The research (`research_codebase.md` section 9) listed the rule actions that would want entries (enable, edit, disable, delete, a run that registered N learners) and noted the six TODOs.
- `1. next/bulk-run-audit-summary/idea.md` line 25 puts "run summaries for registration-rule reconciles" explicitly in this spec's scope, not its own. That idea also found that `record_run_summary` exists but only a QA seed command calls it, and the framework's `after_run` hook does not exist yet. Lesson: the run-summary machinery the rule engine would reuse is itself unfinished. This spec must either depend on `bulk-run-audit-summary` or write run summaries directly (the engine has no `BulkActionRun`, so it would need its own `run_id`, a `uuid4()` as in the README example).
- Session-recorded fact: the registration-rules work added `engine_writes()` so that rule-made registrations can bypass the guards; nothing there records the rule that caused a row. `registration.added` etc. already exist as codes, so this spec adds no new nouns for gap 5, only a new actor convention (system actor plus the rule's name in `details`).

### 1.4 Existing precedents for "an admin path writes an entry"

Code that already calls `record_entry` outside the educator service functions (from a grep of `freedom_ls/`, excluding tests): `api_admin/admin.py` (API keys, the one admin example; its `acting_user(request)` helper is the pattern for the actor), `api_admin/views.py`, `learner_progress/force_delete.py` (`learner.removed` and `user.deleted`, the superuser force-delete confirmation page in the admin), `learner_progress/mark_moderation.py`, `learner_progress/extra_attempts.py`, `messaging_policy/editing.py`, `course_applications/transitions.py`, `learner_management/*`, `educator_interface/panels/*`.

Two precedents matter:
- `user.deleted` has "the entry has no organisation" but is written per organisation the user belonged to (`docs/product/admin-interface.md` line 70: "shows in the audit log of every organisation the user belonged to"). So the pattern of an admin-originated, organisation-less-by-nature action fanning out to organisations already exists once.
- `AuditLogEntry` is itself shown read-only in the admin (`AuditLogEntryAdmin(SiteAwareModelAdmin)` with add, change and delete disabled). A generic hook in `SiteAwareModelAdmin` must not write an entry about editing an `AuditLogEntry` (it cannot be edited, but the base class applies to it) and must skip other append-only, read-only admins (`LegalConsent`, `WebhookEvent`, `WebhookDelivery`).

### 1.5 The educator-interface log is the single design everything extends

- Spec 11 decision 4: "Write only when state changed. A no-op writes nothing, and a refused or rolled-back action writes nothing because the write sits inside the action's `transaction.atomic()`." The README repeats it. Django admin saves run inside `transaction.atomic` in `changeform_view`, but `log_change` is called from `save_model`'s caller after the save, still inside that transaction; delete actions likewise (to confirm in code). Admin changes that save with no changed fields (Django still writes a "No fields changed." LogEntry) would need a skip rule or they break this principle.
- Spec 11 decision 5: raw role-utility calls with no actor are logged "as System". This is the precedent for rule-engine and system-role entries with no actor.
- Spec 11 decision 6 and README: labels are snapshotted at write time; names stay after a user is deleted. Applies to every new entry (object labels in generic `record.*` entries).
- The vocabulary invariant (`tests/invariants/test_vocabulary.py`) rejects codes outside the glossary "Changes" section, as the idea says. Precedent: `AUDIT_LOG_EXTRA_ACTIONS` is for projects, not FLS's own codes.
- Spec 11 shipped without webhook parity for several codes (README "Two differences remain"). A generic `record.*` family would fire no webhook, which is consistent, but codes matching existing ones (`cohort.renamed`, `registration.deactivated`) are named in `base/webhook_event_types.py`: an admin edit writing `registration.deactivated` as an audit entry but firing the `post_save` webhook from `learner_progress` is already the case for webhooks (they fire from the receiver whether staff or admin did it). The audit side is where parity is missing; the spec should state that admin-written entries and webhooks now agree.

### 1.6 What happened with later audit-log work (no gap closing, but lessons)

- `educator-interface-refactor-2-dashboard-and-audit-log` and `design_educator_interface_audit_log` (done) changed screens, filters and the target text (`targets.py`), not coverage. QA found no coverage gaps in the 11 QA report (`qa_report.md`: "0 bugs"); Django admin read-only was verified in §12.
- `audit-log-describe-test-flake` (done 2026-12-17) and the user-manual bug fixes were test and docs fixes. Read `3. done/2026-12-17_04:27_audit-log-describe-test-flake/1. spec.md` before adding `describe` renderers: a flake in describe tests exists, so new codes with `describe` need deterministic test fixtures.

## 2. Elsewhere

### 2.1 Hooking Django admin logging

Sources: https://code.djangoproject.com/ticket/34462 (admin logs actions in bulk; `ModelAdmin.log_deletion()` and `LogEntryManager.log_action()` deprecated in favour of the plural, bulk forms), https://code.djangoproject.com/ticket/36217 (`log_deletions` runs before the row is deleted, because the pk is cleared on delete; signals differ between the single and bulk paths), https://code.djangoproject.com/ticket/15522 (`delete_queryset` hook for "delete selected"), https://code.djangoproject.com/ticket/27218 (log methods return the created `LogEntry`), https://code.djangoproject.com/ticket/21771.

What this says (unverified for Django 6.x, confirm in source):
- `log_addition`, `log_change` and `log_deletions` are the supported hook points, and the plural deletion form is the current one. Override the plural name only; the singular is deprecated or removed in 6.x.
- Deletion logging runs before deletion; a label and details must be captured at that moment (the idea's stored-label rule already does this). A cascade deletes related rows that never reach `log_deletions`, so a cohort deleted in the admin writes one entry for the cohort, not for its memberships. FLS already handles one cascade case: a cohort deleted, its roles cleared by a `pre_delete` receiver that logs `role.removed` with no actor (spec 11 line 228). Expect the same shape for other cascades, and decide whether each needs its own entry.
- Single and bulk delete paths differ (`delete_view` vs `delete_selected` action via `delete_queryset`). Test both, and test `delete_model` overrides (for example the force-delete flow in `admin-interface.md`, which already writes its own entry; a generic hook must not also write `record.deleted` for the same action).
- Admin "save as new", inlines and list-editable changes each call the log methods per object; one form save with three inlines produces four `log_*` calls. Django-auditlog has the same per-relation noise (below), so group by `run_id` or by one entry per user-meaningful action.
- No bulk-delete hook gives you the actor: use `request.user` from the log method arguments, not thread-local state.

### 2.2 django-auditlog and django-simple-history (signals vs hooks)

From the spec 11 research (`research_prior_art.md` section 3.1, same sources): signal-based logging misses bulk paths (`bulk_create`, `bulk_update`, `QuerySet.update`) and takes the actor from middleware; many-to-many changes write one entry per add or delete; `mask_fields` exists because secrets leaked into change records; simple-history writes rows on no-op saves and needs cleanup commands. Sources: https://django-auditlog.readthedocs.io/en/latest/usage.html, https://django-simple-history.readthedocs.io/en/stable/.

Lessons for this spec:
- Hooking the admin's own log methods (the idea's direction) is an explicit-call design like FLS's, not a signal design, so it avoids the bulk-path hole for edits made in the admin. It does nothing for code paths that never go through the admin, which stay out of scope (correctly).
- `mask_fields` is a denylist and exists because denylists failed in practice; the answer already given here (allowlist of values per model, names of changed fields always) is the safer choice, and the field-name list alone can still leak the existence of a sensitive field, which is acceptable.

### 2.3 django-import-export

Sources: https://django-import-export.readthedocs.io/en/latest/release_notes.html (v4 notes: the admin creates `LogEntry` rows during imports for creates, updates and deletes; how `LogEntry` is stored changed in v4 to address a Django 5 deprecation), https://pypi.org/project/django-admin-logentry-extension/ (third-party package that says it records import and export actions; maintenance unverified).

What this says:
- Imports already write Django `LogEntry` rows (the log methods or `LogEntry.objects.log_actions`), so a hook on the log methods would also catch imports, one entry per row. A 10,000-row import could write 10,000 `record.*` entries. FLS has `import.committed` plus `record_run_summary` for the educator-interface import; the same shape (per-object entries plus one summary sharing a `run_id`) fits an admin import. Decide whether admin imports should write per-row entries or only a summary (volume, and the answers file already commits to a `run_id` for admin bulk deletes).
- Exports write nothing in django-import-export itself; no maintained package was found that logs them to a real audit log. The idea's `SiteAwareExportModelAdmin` hook is therefore original work, not a known pattern. The practical shape suggested by the sources is to override the admin's export action or view (wrap the export step) and log the request user, model, row count and applied filters, as FLS's `audit_log.exported` already does for the CSV.
- Version gotcha: v4 changed how `LogEntry` is stored for Django 5. Check what Django 6 and the pinned import-export version call, since a hook that overrides a deprecated name silently stops firing.

### 2.4 System-initiated changes (rule engines, automations)

Sources: https://jira.atlassian.com/browse/ACCESS-2437 (a generic "System" actor makes the cause impossible to trace; request to document what System means), https://ideas.gohighlevel.com/automations/p/feature-request-show-workflow-names-links-in-audit-logs-for-automation-driven-ch (automation-driven changes should name the workflow, so auditors can tell manual from automated), https://support.zendesk.com/hc/en-us/community/posts/4534180501146-The-Audit-Log-is-not-an-actual-audit-log-due-to-wrong-actor-names (no way to record that a change came from a trigger or automation; actor ambiguity), https://dev.to/umairabid/adding-a-change-log-system-without-breaking-the-one-you-have-16fe (record a system default for backend-only operations rather than inventing a person), https://blog.cloudflare.com/introducing-automatic-audit-logs (record who initiated and how they authenticated).

Lessons:
- Three separate products received feature requests because automation changes were logged under a bare "System" actor. The idea's design (system actor, rule's name in `details`) answers this; keep the rule's id and name (and a snapshot label, since rules can be renamed or deleted) in `details`, not only free text, and show it in the History line ("added by rule X").
- Record the trigger as well as the rule: a rule firing because a learner's attributes changed (staff edited an HR attribute in the admin, gap 1) is a different story from a scheduled reconcile or a rule edit. Where a user change caused the rule run, a shared `run_id` linking the staff edit and the rule's registrations answers "why did this learner get registered?", which none of the sources solved. This is optional but cheap if both writes share one `run_id`.
- Volume: a rule edit can register or retract hundreds of learners. Per-learner entries are needed so each learner's History is right (already how bulk actions work), plus one summary; follow the bulk-run pattern and cap rows at the summary's existing 50.
- Write only when state changed: a reconcile that finds nothing to do must write nothing (spec 11 decision 4).

### 2.5 Showing system-level entries to tenant admins

No source gave a proven pattern for "organisation-less entries shown to a tenant's admins". Related practice (Zendesk, Atlassian Guard, Cloudflare) separates account-wide events from per-workspace events and gives account owners the broader view. The answers file chose: show site-level entries in each organisation's Audit log to site admins only. Risks to design for:
- Duplicate visibility: a site-level entry appears in every organisation's log, so counts and CSV exports per organisation include entries that belong to none. Decide whether `audit_log.exported` and the "History starts" marker count them, and label them (for example "Site") in the organisation log.
- Privacy: system-role and site-role entries name people from outside the organisation. A site admin already sees every organisation, so there is no new exposure to site admins; confirm that organisation admins never see them (a cohort-scoped or organisation-scoped query must exclude `organisation=None` unless the viewer holds a site role).
- The Django admin continues to show everything read-only (spec 11 QA §12).

### 2.6 Before-install markers and "History starts on"

No comparable system was found that backfills; the common practice (spec 11's own conclusion, Moodle's log-store migration, Docebo) is to start from the install date. The marker entry plus the "History starts on <date>" line is a presentation choice. The existing precedent in FLS is the QA/seed pattern and `upgrade_notes.md` in spec 11 and the dashboard spec: upgrade notes live in the spec directory, and the spec should add one that says what the migration writes (a data migration writing one entry per site, because entries are site-aware). Note that a data migration writing entries must use `AuditLogEntry.unscoped` and the stored-label rule; a migration that imports the writer function pins migration code to current writer behaviour (a common upgrade bug). Write the marker with a plain `create` call in the migration instead, or with a historical-model equivalent.

## 3. Lessons that should shape this spec

1. **State the reversal.** Spec 11 explicitly put Django admin edits, system roles, report generations and site-level display out of scope for stated reasons (admin bypasses the services; no organisation; report models are their own record). The new spec should say why those reasons no longer hold: the admin is the only place rules, deadline policy and users are edited, so the log's value as "the record" depends on it. Update the "Not recorded" lines in four docs, not one.
2. **Use the plural, explicit Django hooks, not signals.** `log_addition`, `log_change`, `log_deletions` plus `delete_queryset`; handle single and bulk delete paths; capture labels before deletion; avoid the deprecated singular names. Verify against the Django 6.x source.
3. **Skip no-ops and skip other entry writers.** Do not write an entry for a save with no changed fields, for read-only append-only admins (`AuditLogEntryAdmin`, legal consent, webhook records), or for admin flows that already write their own entry (API keys, force delete, existing precedents). A test should fail if a site-aware admin writes two entries for one action.
4. **Allowlist, not denylist, for values** (already decided). Names of changed fields are always safe-ish; values only on an allowlist per model. Add a test that fails when a new field on an allowlisted model is added without a decision, and a test that no `record.*` entry in the fixtures contains a value for a field named like `password`, `token`, `secret`, `key`.
5. **Per-object entries plus one summary with a shared `run_id`** for admin bulk deletes, admin imports, rule reconciles, and report fan-outs. Depend on or absorb `bulk-run-audit-summary` (`record_run_summary` is built but called only from a QA command; the framework hook is missing). Decide the dependency order in the spec; the roadmap lists both as ready or in progress.
6. **System actor plus the cause.** Rule activity should record the rule's id and snapshot name in `details`, the same `run_id` for one reconcile, and where possible the staff edit that triggered it.
7. **Site-level entries need an explicit label and an explicit viewer rule** in the organisation log; check exports and the History-starts marker for double counting.
8. **Complete the two `# TODO: AuditLog entry` comments** in `role_based_permissions/utils.py` by writing the entries, then remove them. Add the completeness test the spec 11 research recommended: every code in the registry has a test that an action writes it, and a test that every registered site-aware admin is covered by the hook.
9. **Volume.** Moodle and GitLab (spec 11 research, sections 3.2 and 3.3) show audit tables become the large table; a generic hook that writes per-row for imports and inline edits raises volume. Keep per-row entries but use summaries for runs, and keep the prune command and indexes as built.
10. **Vocabulary first.** Add `report` and `record` (and `created`/`exported` on them) to the domain glossary "Changes" section before the codes; `tests/invariants/test_vocabulary.py` fails otherwise. Check the "record" noun against the glossary: it is a generic word and the glossary may reserve it.
11. **Migration safety for the marker.** Write it without importing the live writer; test on a database with and without existing entries; do not write it on a fresh install where the first real entry predates it.
12. **Docs.** `freedom_ls/audit_log/README.md` code table, the glossary, the four product docs, and the user manual's `about-audit-log-entries.md` and `read-the-audit-log.md`; the user manual is written by driving flows in the browser (`user-docs` plugin), so plan that pass.

## 4. Gaps in this research

- `git log` was not run: confirm with `git log --oneline -- freedom_ls/audit_log` and `git log --all -S "log_addition"` that no abandoned branch hooked the admin.
- Not checked: Django 6.x source for `log_deletions` / `delete_queryset` exact signatures, and whether `delete_selected` calls `log_deletions` before `delete_queryset`.
- Not checked: what `SiteAwareModelAdmin` and `GuardedSiteAwareModelAdmin` currently override (that is for the codebase research).
- Web sources are search summaries only, not fetched pages.

status: ok
