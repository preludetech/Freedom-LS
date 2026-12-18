# Frontend QA report: audit log coverage gaps

## Methodology

Tests followed `3. frontend_qa.md`. Screenshots were collected into `screenshots/` beside this report, and every image linked below is named in the scratch records. Desktop (1920x1080) ran for sections 1 to 8. Section 9 ran at desktop, mobile (375x812) and tablet (768x1024). Superuser and org admin (`farah.ali@yourbrand.test`) sessions were both used.

## Diff scoping

Class: FULL. Changed files that triggered it include:
- `freedom_ls/educator_interface/templates/educator_interface/data-table-cells/audit_target.html`
- `freedom_ls/educator_interface/templates/educator_interface/panels/audit_log_intro.html`
- `freedom_ls/educator_interface/templates/educator_interface/partials/audit_target_person.html`
- and 70 python/test/config files.

Nothing was skipped.

## Smoke gate

Pass. Pages loaded: `/` and `/educator/organisations/your-brand/audit-log`.

## Design check

no design states tested

## Bug B1: A False field value renders as (empty) in record entry descriptions

Manifestations:
- test 1.2, desktop

![](screenshots/page-2026-12-17T19-25-14-258Z.png)

Expected: "Is staff changed from False to True in the Django admin".

Actual: "Is staff changed from (empty) to True in the Django admin". The entry stores old=False correctly. `_field_clauses` in `freedom_ls/audit_log/actions.py` uses `item["old"] or "(empty)"`, so any falsy value (False, 0) reads as "(empty)". The label "Is staff" is correct: FLS's User.is_staff has no verbose_name and the admin form labels it "Is staff" too. The plan's "Staff status" assumed Django's default user.

## Layout probe

| Test id | Viewport | URL | Screenshot | Result |
|---|---|---|---|---|
| 1.1 | desktop | /educator/organisations/your-brand/audit-log | ![](screenshots/page-2026-12-17T19-25-14-258Z.png) | clean |
| 2.1 | desktop | /educator/organisations/your-brand/audit-log | ![](screenshots/page-2026-12-17T19-26-19-690Z.png) | clean |
| 3.1 | desktop | /educator/organisations/northwind-logistics/audit-log | ![](screenshots/page-2026-12-17T19-26-44-947Z.png) | clean |
| 4.1 | desktop | /educator/organisations/your-brand/audit-log | ![](screenshots/page-2026-12-17T19-27-39-591Z.png) | clean |
| 9.1 | mobile | /educator/organisations/your-brand/audit-log | ![](screenshots/page-2026-12-17T19-27-51-625Z.png) | clean |
| 9.1 | tablet | /educator/organisations/your-brand/audit-log | ![](screenshots/page-2026-12-17T19-28-00-627Z.png) | clean |
| 6.1 | desktop | /educator/organisations/your-brand/cohorts/3df6c951-bba5-41f9-8bc8-39bc503e61fd/__tabs/history | ![](screenshots/page-2026-12-17T19-29-41-139Z.png) | clean |
| 8.1 | desktop | /educator/organisations/your-brand/audit-log?audit_log-page=2 | ![](screenshots/page-2026-12-17T19-34-04-197Z.png) | clean |
| 3.1 | mobile | /educator/organisations/your-brand/audit-log | ![](screenshots/page-2026-12-17T19-34-14-397Z.png) | clean |
| 3.1 | tablet | /educator/organisations/your-brand/audit-log | ![](screenshots/page-2026-12-17T19-34-25-190Z.png) | clean |

## Test results

| Test | Viewport | Status | Notes |
|---|---|---|---|
| 1.1 | desktop | pass | Admin is_staff tick writes a "Record changed" row naming the user. |
| 1.2 | desktop | fail | See B1. |
| 1.3 | desktop | pass | User-edit row carries "Site-wide". |
| 1.4 | desktop | pass | Job title rename writes "Record changed" with "Name changed from ... to ...", no Site-wide label. |
| 1.5 | desktop | pass | First-name-only change reads "First name in the Django admin", no values. |
| 1.6 | desktop | pass | Unchanged save writes no row. |
| 2.1 | desktop | pass | One "Bulk action completed" row (2 changed); expanding lists both titles. |
| 2.2 | desktop | pass | Repeat action writes no rows. |
| 2.3 | desktop | pass | Confirmation page writes nothing; confirming writes one summary row naming the deleted title. |
| 3.1 | desktop | pass | Site-wide note and "Site-wide" endpoint row in both Your Brand and Northwind logs. The endpoint has no name field, so its description was edited. |
| 3.2 | desktop | pass | Who filter lists the superuser and System. |
| 3.3 | desktop | pass | CSV export includes the site-wide endpoint entry. |
| 4.1 | desktop | pass | No Site-wide note for org admin. |
| 4.2 | desktop | pass | No endpoint row, user-edit rows or Site-wide label; CSV has no site-level entry. |
| 4.3 | desktop | pass | Who filter lists System and the superuser, who made Your Brand changes. |
| 4.4 | desktop | pass | Footer "7 entries" matches 7 visible rows. |
| 4.5 | desktop | pass | Northwind's Audit log returns 404 for the org admin. |
| 5.1 | desktop | pass | No "Site-wide" row on Thandi's learner History or the cohort History. |
| 6.1 | desktop | pass | "Cohort report created" with the superuser as actor. |
| 6.2 | desktop | pass | Two "Cohort report exported" rows (educator interface and Django admin). |
| 6.3 | desktop | skip | The dev task backend renders a report immediately, so no report is ever in flight. The reports service tests cover this case. |
| 7.1 | desktop | pass | "Records exported" row marked Site-wide, naming the filter and a search without the search text. |
| 8.1 | desktop | pass | Page 2 of 46 entries ends with "History starts on 4 Aug 2025."; page 1 has no line. |
| 8.2 | desktop | pass | Empty state shown; the line appears only when the oldest entry is within the When period. |
| 8.3 | desktop | pass | Thandi's History tab ends with the same line. |
| 9.1 | desktop | pass | Sorting, filters, row detail, footer count and pager behave as before. |
| 9.1 | mobile | pass | Card layout, no horizontal overflow (scrollWidth 375). |
| 9.1 | tablet | pass | Card layout, controls in one row, no overflow. |
| 3.1 | mobile | pass | Note wraps, no overflow. |
| 3.1 | tablet | pass | Note, filter row and Site-wide label fine. |

Screenshots: ![](screenshots/page-2026-12-17T19-26-19-690Z.png) ![](screenshots/page-2026-12-17T19-26-44-947Z.png) ![](screenshots/page-2026-12-17T19-27-39-591Z.png) ![](screenshots/page-2026-12-17T19-27-51-625Z.png) ![](screenshots/page-2026-12-17T19-28-00-627Z.png) ![](screenshots/page-2026-12-17T19-29-41-139Z.png) ![](screenshots/page-2026-12-17T19-30-01-122Z.png) ![](screenshots/page-2026-12-17T19-30-25-415Z.png) ![](screenshots/page-2026-12-17T19-34-00-503Z.png) ![](screenshots/page-2026-12-17T19-34-04-197Z.png) ![](screenshots/page-2026-12-17T19-34-14-397Z.png) ![](screenshots/page-2026-12-17T19-34-25-190Z.png)

## Data changes

| What changed | Made by | Files written |
|---|---|---|
| `qa_create_audit_log_coverage_seed`: Your Brand (Org A) and Northwind Logistics (Org B) cohorts with 3 learners each, a ready cohort report each, 4 job titles, a webhook endpoint, org admin farah.ali@yourbrand.test | sdd:qa-data-helper | `freedom_ls/qa_helpers/management/commands/qa_create_audit_log_coverage_seed.py`, `.claude/agent-memory/sdd-qa-data-helper/reference_audit_log_coverage_seed_command.md`, `.claude/agent-memory/sdd-qa-data-helper/MEMORY.md` |
| `qa_create_audit_log_coverage_seed --history`: 32 back-dated Your Brand audit entries (oldest 4 Aug 2025), 4 on Thandi Nkosi | sdd:qa-data-helper | same three files |

## Bug status

| Bug | Title | Status |
|---|---|---|
| B1 | A False field value renders as (empty) in record entry descriptions | **FIXED** (commit: 844272b4f). Re-verified: the entry now reads "Is staff changed from False to True in the Django admin". |
| — | Test run after the fixes | **FIXED** (commit: 844272b4f) — test run after the fixes: 23441 passed, 0 failed |
| F1 | `record.created` descriptions never showed allowed values | **FIXED** (commit: c29d2720d) — `record.created` descriptions never showed allowed values — after the fix: ![](screenshots/fixed/page-2026-12-18T15-50-58-492Z.png) ![](screenshots/fixed/page-2026-12-18T15-52-00-674Z.png) |
| F2 | A Django-admin `record.*` entry on a user named the user by email | **FIXED** (commit: 70daa6827) — A Django-admin `record.*` entry on a user named the user by email — after the fix: ![](screenshots/fixed/page-2026-12-18T15-50-58-492Z.png) ![](screenshots/fixed/page-2026-12-18T15-51-41-101Z.png) ![](screenshots/fixed/page-2026-12-18T15-52-00-674Z.png) |
| F3 | The `record.exported` description showed raw filter lookups | **FIXED** (commits: 92c5656d2, 379cbb63f) — The `record.exported` description showed raw filter lookups — after the fix: ![](screenshots/fixed/page-2026-12-18T15-50-58-492Z.png) ![](screenshots/fixed/page-2026-12-18T15-51-49-823Z.png) |
| — | Test run after the follow-up fixes | **FIXED** (commit: 379cbb63f) — full run: 23852 passed, 0 failed, 110 skipped |

## General notes

- Test 6.3 (second "Generate report" while one is in flight) was not run, as explained above.
- Observation: the GeneratedReport admin change page shows the file as a direct `/media/` link. That link bypasses the audited download view and writes no entry.
- Before the history seed, Thandi's History tab was empty and showed no "History starts on" line with no When filter. This matches the spec: the empty state shows the line only for a When period starting before the oldest entry.
- The plan's label "Staff status" does not apply to FLS's User model, which labels the field "Is staff". The plan wording is stale.

status: ok · reason: 4 bugs — 4 fixed, 0 unresolved; report rendered, screenshots verified
