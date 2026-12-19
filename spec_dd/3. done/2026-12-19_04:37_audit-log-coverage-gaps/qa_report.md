# QA report: audit-log-coverage-gaps (second run, after the pull request review fixes)

## Methodology

This is the second QA run. It re-checks the branch after the pull request review fixes. The test plan is `3. frontend_qa.md` in this spec directory.

Sessions used:
- The superuser (Amara Okafor).
- An organisation admin of Your Brand (Farah Ali).

Viewports: desktop 1920x1080, mobile 375x812 and tablet 768x1024.

Screenshots were collected into `screenshots/` beside this report. Every image linked below exists there. Screenshot compression ran and found nothing over the size limit. The branch already contained origin/main, so no rebase was made.

## Diff scoping

Class: **FULL**. Nothing was skipped, so the desktop, mobile and tablet passes all ran.

The changed files that triggered it include:
- `freedom_ls/audit_log/` (actions, admin hooks, writer, README and tests)
- `freedom_ls/educator_interface/panels/audit_log/` (config, data table panels, data tables, filters, scope)
- `freedom_ls/educator_interface/panels/cohort/report_download.py`
- the `audit_target.html` data table cell template and the `audit_log_intro.html` panel template
- `admin.py` files across accounts, api_admin, course_applications, course_interest, course_recommendations, deadlines, hr_attributes, messaging_policy, organisations, referral_tracking, registration_rules, reports, site_aware_models and webhooks
- `freedom_ls/reports/` (services, views)
- `freedom_ls/role_based_permissions/utils.py`
- `freedom_ls/learner_management/learner_actions.py`
- `freedom_ls/messaging_policy/` (editing, inherited)
- `freedom_ls/registration_rules/evaluation.py`
- `qa_create_audit_log_coverage_seed.py`
- the related tests

## Smoke gate

Outcome: **pass**. Pages loaded:
- `/`
- `/educator/organisations/your-brand/audit-log`

## Design check

No design states tested.

## Test results

All test records passed. There were no failures.

| Test | Viewport | Result | Notes |
|---|---|---|---|
| 1.1 | desktop | pass | Admin is_staff tick on Thandi Nkosi writes a Record changed row naming the user |
| 1.2 | desktop | pass | Expanded row: Is staff changed from False to True in the Django admin. The form labels the field Is staff; the plan's "Staff status" is Django's default label |
| 1.3 | desktop | pass | User-edit rows carry Site-wide |
| 1.4 | desktop | pass | Job title rename writes Record changed with old and new name and no Site-wide label |
| 1.5 | desktop | pass | First-name-only change reads First name in the Django admin, no values |
| 1.6 | desktop | pass | Saving with no change writes no row (count stayed 89) |
| 2.1 | desktop | pass | Deactivating two job titles writes one Bulk action completed row; expanding lists both as Record changed |
| 2.2 | desktop | pass | Repeating the action writes no rows (count stayed 91) |
| 2.3 | desktop | pass | Delete confirmation page writes nothing; confirming writes one summary row naming the deleted job title |
| 3.1 | desktop | pass | Note and a Site-wide endpoint row show in both Your Brand and Northwind Logistics. The endpoint has no name field, so its description was edited |
| 3.2 | desktop | pass | Who filter lists the superuser |
| 3.3 | desktop | pass | CSV export holds the site-wide endpoint entry and no History starts on line |
| 3.4 | desktop | pass | Added check, review fix: Audit log exported entries count only the organisation's own rows (Your Brand file 155 rows, entry 144; Northwind file 14 rows, 11 site-wide, entry 3) |
| 3.5 | desktop | pass | Added check, review fix: in DemoDev a Who filter matching only site-level entries exported 1 row, and the entry reads 0 entries with no Who named |
| 4.1 | desktop | pass | Organisation admin sees no Site-wide note |
| 4.2 | desktop | pass | No endpoint row and no Site-wide label across all 4 pages; the CSV holds no site-level entry |
| 4.3 | desktop | pass | Who filter lists the superuser, who made Your Brand changes |
| 4.4 | desktop | pass | Footer 87 entries matches the 87 rows counted across all pages |
| 4.5 | desktop | pass | Northwind Logistics Audit log returns 404 for the organisation admin |
| 5.1 | desktop | pass | No Site-wide row on the learner History tab, whose user was edited in 1.1, or on either page of the cohort History tab |
| 6.1 | desktop | pass | Cohort report created with the superuser as actor |
| 6.2 | desktop | pass | Two Cohort report exported rows: From the educator interface and From the Django admin |
| 6.3 | desktop | pass | Generate report submitted from two tabs, the second answered while the first was still rendering: one new Cohort report created entry. Skipped in the previous run |
| 7.1 | desktop | pass | Records exported 1 row, filtered by Is staff: Yes, with a search in the Django admin; marked Site-wide; search text not shown |
| 7.2 | desktop | pass | Added check: exporting two selected users reads Records exported 2 rows, with no filters |
| 7.3 | desktop | pass | Added check: an admin password change reads Password in the Django admin, with no value |
| 8.1 | desktop | pass | Page 4 of 4 ends with History starts on 4 Aug 2025; pages 1 to 3 have no line |
| 8.2 | desktop | pass | See the limit below |
| 8.3 | desktop | pass | One-page learner History tab ends with the same line and date; so does the cohort tab's last page |
| 9.1 | desktop | pass | Sorting by When, Who and What, the three filters, row detail, footer count and pager all work as the organisation admin |
| 3.1 | mobile | pass | Note wraps inside the card; no horizontal overflow |
| 8.1 | mobile | pass | History starts on line sits under the pager on the last page |
| 9.1 | mobile | pass | Cards, row detail, Filter, Sort and Export CSV in one row; no overflow |
| 9.2 | mobile | pass | Filter sheet fits the screen with Who, What, When and its buttons |
| 9.3 | mobile | pass | Navigation opens as a bottom sheet with Audit log current |
| 3.1 | tablet | pass | Note and toolbar in order; cards; no overflow |
| 9.1 | tablet | pass | Filtered list with row detail, count and end line; no overflow |
| 9.3 | tablet | pass | Navigation opens as a bottom sheet with Audit log current |

Limit on test 8.2: the empty state shows with no History starts on line for Last 12 months, Last 30 days and no period. That is right, because the oldest entry on this site is over 12 months old. The positive case, where the line does show in the empty state, was not driven in the browser, because this site's oldest entry is too old for any When choice. It is covered by `freedom_ls/educator_interface/tests/panels/audit_log/test_data_tables.py` (`test_the_empty_audit_log_shows_the_end_note_when_the_period_reaches_before_it`, and the opposite case in `test_the_empty_audit_log_has_no_end_note_when_the_period_starts_after_it`). I confirmed this by reading the file.

## Layout probe

| Test | Viewport | URL | Screenshot | Result |
|---|---|---|---|---|
| smoke | desktop | /educator/organisations/your-brand/audit-log | ![](screenshots/page-2026-12-19T01-39-27-925Z.png) | clean |
| 1.1 | desktop | /educator/organisations/your-brand/audit-log | ![](screenshots/page-2026-12-19T01-40-11-211Z.png) | clean |
| 2.1 | desktop | /educator/organisations/your-brand/audit-log | ![](screenshots/page-2026-12-19T01-40-43-506Z.png) | clean |
| 6.2 | desktop | /educator/organisations/your-brand/cohorts/3df6c951-bba5-41f9-8bc8-39bc503e61fd/__tabs/history | ![](screenshots/page-2026-12-19T01-42-45-470Z.png) | clean |
| 5.1 | desktop | /educator/organisations/your-brand/learners/30aa3c3d-6bca-4a1b-87bf-e7ad47d4b79d/__tabs/history | ![](screenshots/page-2026-12-19T01-43-08-634Z.png) | clean |
| 8.1 | desktop | /educator/organisations/your-brand/audit-log?audit_log-page=4 | ![](screenshots/page-2026-12-19T01-43-32-989Z.png) | clean |
| 4.1 | desktop | /educator/organisations/your-brand/audit-log | ![](screenshots/page-2026-12-19T01-44-18-845Z.png) | clean |
| 3.1 | mobile | /educator/organisations/your-brand/audit-log | ![](screenshots/page-2026-12-19T01-43-46-254Z.png) | clean |
| 8.1 | mobile | /educator/organisations/your-brand/audit-log?audit_log-page=4 | ![](screenshots/page-2026-12-19T01-43-48-182Z.png) | clean |
| 9.1 | mobile | /educator/organisations/your-brand/audit-log | ![](screenshots/page-2026-12-19T01-45-01-151Z.png) | clean |
| 9.2 | mobile | /educator/organisations/your-brand/audit-log | ![](screenshots/page-2026-12-19T01-45-02-529Z.png) | clean |
| 3.1 | tablet | /educator/organisations/your-brand/audit-log | ![](screenshots/page-2026-12-19T01-43-49-971Z.png) | clean |
| 9.1 | tablet | /educator/organisations/your-brand/audit-log?audit_log-what=record.changed | ![](screenshots/page-2026-12-19T01-45-04-408Z.png) | clean |
| 9.3 | mobile | /educator/organisations/your-brand/audit-log | ![](screenshots/page-2026-12-19T01-44-33-662Z.png) | clean (see note) |
| 9.3 | tablet | /educator/organisations/your-brand/audit-log | ![](screenshots/page-2026-12-19T01-44-46-063Z.png) | clean (see note) |

Note for both 9.3 rows: the probe reported header and sidebar ink intersecting because the navigation sheet was open over the page, which is how the sheet works.

## Data changes

none

## Bug status

There are no bug records, so there are no rows.

## General notes

- No data helper ran: the previous run's seed data was still present. The run edited dev data through the admin.
- Console: the only educator-page error was the expected 404 on Northwind's log. Admin form pages log "Permissions policy violation: unload" from Django's own RelatedObjectLookups.js.
- The job title action's success message reads "2 entries deactivated." even when both were already inactive; no audit entry is written.
- The plan's test 6.3 (Generate report submitted from two tabs) was skipped in the previous run and ran in this one.

status: ok · reason: report rendered, 0 bugs documented
