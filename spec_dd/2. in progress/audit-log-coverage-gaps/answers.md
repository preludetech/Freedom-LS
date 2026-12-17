# Answers: audit-log-coverage-gaps

Asked by `/sdd:start` before the spec was written.

- Q: How should edits made in the Django admin be coded in the audit log? → A: Use the existing code where the change matches one (cohort renamed, registration deactivated, role assigned), and a generic `record.created` / `record.changed` / `record.deleted` for everything else (asked up front)
- Q: Which old and new field values may be stored in an entry's `details`? → A: Always store the names of changed fields, but store values only for fields on a per-model allowlist (asked up front)
- Q: Are Django admin edits to models that are not site-aware (sites, content types, auth fields) in scope? → A: No. Only admins built on `SiteAwareModelAdmin` / `SiteAwareExportModelAdmin` write entries; the spec decides `GuardedSiteAwareModelAdmin` and `SiteAwareEmailAddressAdmin` separately (asked up front)
- Q: Should successful logins be recorded? → A: No. Leave logins out and say so in the docs: the log records administrative changes, not access (asked up front)
- Q: Where should entries with no organisation (site role changes, API keys, system roles) be shown? → A: In each organisation's Audit log, shown to site admins only, so no new screen is needed (asked up front)
- Q: Should generating a report get its own entry, or only downloading it? → A: Both: `report.created` when someone asks for a report, and `report.exported` on each download (asked up front)
