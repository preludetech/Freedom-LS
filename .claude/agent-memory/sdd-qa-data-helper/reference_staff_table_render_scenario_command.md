---
name: staff table render scenario command
description: qa_create_staff_table_render_scenario: QA Staff Org (qa-staff-org) + demodev org_admin + multi/four/whole/bartholomew/inactive @qa.test staff personas for staff-table render QA
type: reference
---
Branch user-manual-bugs-render-2026-12-09-upstream (Dec 2026). Empty DB -> `create_demo_data --yes`
(DemoDev pk 3, demodev@ user 6) -> `uv run python manage.py qa_create_staff_table_render_scenario`.
Idempotent; reuses staff-admin seed's _ensure_user (pw == email) and _set_staff_member_state.
Grants via raw assign_object_role (signal creates StaffMember rows; inactive row set afterwards).
Caller's role picks: multi = 3 RPL Intake cohort_admin + organisation_staff_viewer; four = 4 Long Named
Evening cohort_admin; whole/inactive = organisation_staff_viewer; bartholomew = organisation_staff_roles_viewer.
Staff page: /educator/organisations/qa-staff-org/staff
