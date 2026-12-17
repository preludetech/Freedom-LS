---
name: audit log coverage seed command
description: qa_create_audit_log_coverage_seed: Org A = Your Brand / Org B = Northwind cohorts of 3, ready reports via request_cohort_report, Farah Ali org_admin-only, job titles, webhook endpoint; idempotent
type: reference
---
`uv run python manage.py qa_create_audit_log_coverage_seed [--site-name DemoDev]` (Dec 2026, audit-log-coverage-gaps).

- Caller suggested demodev as Org A; conventions file says seeds build in Your Brand, so Org A = `your-brand`, Org B = `northwind-logistics`.
- Cohorts "Customer Service Onboarding Cohort" (Thandi Nkosi, Pieter van Wyk, Grace Mwangi) and "Northwind Dispatch Cohort" (Jonas Berg, Priya Naidoo, Tomas Novak), all `@yourbrand.test`, testpass123, not staff.
- Farah Ali `farah.ali@yourbrand.test` reuses qa_create_single_org_educator's _ensure_user/_ensure_consents/_drop_other_grants -> organisation_admin on Your Brand only.
- Reports: `request_cohort_report(cohort, demodev@)` OUTSIDE any atomic block (on_commit enqueue; dev ImmediateBackend renders inline, ~0.5 MB PDF even with no course registered). Re-run skips a cohort with a ready report whose file exists in storage. Writes `report.created` audit entries via product code.
- Educator report download URL: `/educator/organisations/<slug>/cohorts/<pk>/reports/<report_pk>/download/` (org admin gets 200). Admin app labels are `freedom_ls_<app>`, e.g. /admin/freedom_ls_reports/generatedreport/.
- `--history` (paging + "History starts on" QA): 32 back-dated rename entries in your-brand by demodev@ via `AuditLogEntryFactory(created_at=...)` (record_entry takes no created_at; factory insert is the supported way, no raw SQL). 20 cohort.renamed on the CS Onboarding cohort, 4 learner.renamed each for Thandi/Pieter/Grace; 500d..1d ago, 12 within 30d; idempotent by action+target+details{old,new}. Site 3 tz is UTC.
- Audit log table params are prefixed: `?audit_log-page=2`; end note only on last page. Learner detail: /educator/organisations/your-brand/learners/<learner pk>/.
