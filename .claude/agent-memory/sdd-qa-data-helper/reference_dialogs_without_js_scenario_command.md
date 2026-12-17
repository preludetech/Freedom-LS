---
name: dialogs without JS scenario command
description: qa_create_dialogs_without_js_scenario: panel-framework-dialogs-without-javascript QA seed (24 direct regs on show-end-with-quiz, cohort admin/viewer on Cohort 2025.03.04, Quill candidates, demodev picture); 403 vs 404 personas; educator URL shapes
type: reference
---
Dec 2026, branch panel-framework-dialogs-without-javascript, dev server on :8600.
Empty DB recipe: `create_demo_data --yes` -> `content_save demo_content DemoDev` ->
`qa_create_dialogs_without_js_scenario`. Idempotent (password == email, qa.dlg.<first>.<last>@example.com).
"Site matching query does not exist" on any port = DemoDev Site missing; settings_dev FORCE_SITE_NAME pins it, so creating it via create_demo_data fixes any port (no settings change).
Facts found:
- CourseLearnerRegistrationDataTable has NO filters and NO search; only sort (learner__user__first_name). Page size 10 (PANEL_TABLE_PAGE_SIZE default). Params: `learner_registrations-page`, `learner_registrations-sort`. Lives on course `__tabs/overview`. The staff table HAS a filter (`staff-role=`).
- Cohort staff (Change role / Remove from cohort) is on cohort `__tabs/settings`; Change cohorts / Add role on `/educator/organisations/<org>/staff`.
- A plain learner gets 404 (not 403) everywhere in /educator/. A real 403 = cohort_viewer (Tomas) loading a cohort learners-tab action URL e.g. `.../cohorts/<pk>/__tabs/learners/__actions/move?learner=<pk>`.
- Outline = course `__tabs/content`, preview links `__actions/preview_content?item=<ContentCollectionItem pk>`.
- Demo learners demodev_sN have blank names (display = email).
- Re-runs restore QA residue: picture re-uploaded when the field is empty, `_register` reactivates is_active=False regs, and (since Dec 17) `_clear_staff_access` deactivates the Quill candidates' org/cohort grants and deletes their StaffMember rows (a QA pass "Add staff member" leaves Barnaby as organisation_staff_viewer). Test: tests/test_qa_create_dialogs_without_js_scenario.py (dev_tooling; run with `-m dev_tooling`, wrap assign_object_role in `_site_context`).
- Cohort 2025.03.04 learner for Move: demodev_s10 learner 273c64bc-9172-4ba8-94f8-767e074cc458 (49 members).
- Oversight ("Other educator conversations" on learner `__tabs/messages`): the seed puts Aisha Mokoena (learner c8efe9cd-...) in the staffed cohort and sends one Priya->Aisha message with fixed client key (idempotent via `_send` from the profile-picture seed). The other educator must be in `educators_of(learner)`, so a cohort-scoped educator needs the learner IN their cohort; the demo learners start in no cohort. Trigger = hx-get `.../__panels/others/__actions/view_conversation?conversation=<pk>`. Re-run re-grants Priya cohort_admin but leaves any cohort_viewer rows a QA pass added active.
