# Research: what the Django admin holds, and what belongs in the educator interface

Brief: `spec_dd/1. next/bugs-gneral-stupidity-and-wastefulness/idea.md`, section "Too much in the admin". Rule under test: if something has a sensible home in the educator interface, that is its only home.

Checked means read in code or docs. Inferred means read around but not confirmed; each such line says so.

## Scope of the survey

- Admin site: `config/urls.py` mounts `admin.site.urls` at `DJANGO_ADMIN_URL` (default `admin/`). The site class is `unfold.sites.UnfoldAdminSite` (`freedom_ls/base/admin_config.py`).
- Sidebar: `UNFOLD` in `config/settings_base.py` holds only `LOGIN` and `STYLES`. There is no `SIDEBAR` or `TABS` setting, so the sidebar is Unfold's default list of every registered model (inferred from the settings block; Unfold's default not re-read).
- Entry point: the "Admin Panel" link in `freedom_ls/base/templates/partials/header_bar_user_menu.html` shows for `user.is_staff`. The educator interface link beside it shows for `can_access_educator_interface`. The educator interface has no link into the admin (no `admin:` reverse in `freedom_ls/educator_interface/`, non-test code and templates; checked by grep).
- Reach, for every page unless stated: `is_staff` plus Django model permissions (inferred: stock `admin_view` and `has_*_permission`). Exceptions: `OutboundEmail` and force delete are superuser-only in code; `GeneratedReport` is narrowed to cohorts the viewer may see.
- Educator interface sections (checked): `freedom_ls/educator_interface/panels/` holds `dashboard`, `audit_log`, `course`, `staff`, `cohort`, `learner`, `organisation_settings`. `freedom_ls/educator_interface/admin.py` and `freedom_ls/xapi_learning_record_store/admin.py` register nothing.
- Unregistrations (checked): `Group` and `Site` (`accounts/admin.py`, `site_aware_models/admin.py`), allauth `EmailAddress` (replaced by `SiteAwareEmailAddressAdmin`), and `User` (replaced by `learner_progress.admin.UserAdmin`, a subclass of `accounts.admin.UserAdmin` that adds force delete). So `User` has one effective registration.
- Never registered, confirmed absent from every `admin.py`: `Cohort`, `LearnerCourseRegistration`, `CohortCourseRegistration`, `CohortMembership`, `StaffMember`, `SystemRoleAssignment`, `SiteRoleAssignment`, `ObjectRoleAssignment`, `LearnerHRAttributes`, every content_engine model, the five form-definition models, the five below-site `*MessagingConfig` models, `LastInteraction`. `freedom_ls/base/tests/invariants/test_admin_registry.py` asserts the content, form-definition, `Cohort` and both registration models have no admin. Answer to the brief's question: cohorts, course registrations, staff roles and course content have no admin page today. The earlier cleanup is `spec_dd/3. done/2026-11-25_14:36_remove-unnecessary-admin-panel-functionality/1. spec.md`.
- Third-party registrations that reach the admin: axes `AccessAttempt`, `AccessLog`, `AccessFailureLog` (registered because `AXES_ENABLE_ADMIN` is not set in `config/`, so axes' default applies; inferred default), `django_tasks_db.DBTaskResult`. allauth `EmailConfirmation` is registered only when `ACCOUNT_EMAIL_CONFIRMATION_HMAC` is off; not set in `config/`, so the default (on) means it is not registered (inferred default). allauth `socialaccount` is not in `INSTALLED_APPS`.

## Table of verdicts

52 registered models. KEEP 26, REMOVE 3, MOVE 18, UNCLEAR 5.

"Staff can" lists what the admin page offers today. "Educator interface" names the page covering the same thing, or "none".

| # | Model (admin file) | Staff can | Educator interface page, and what the admin has that it lacks | Verdict |
|---|---|---|---|---|
| 1 | `accounts.User` (`accounts/admin.py`, `learner_progress/admin.py`) | view, add, edit; no ordinary delete; CSV export (list, ticked rows); password change view; superuser force delete (action and detail button) | Learner lists, learner settings, Add learner, Import learners exist, but are per organisation and for learners. Lacks: staff/superuser/active flags, groups, permissions, password set, site-wide list with `last_active`, CSV export of all site users | KEEP: site-wide accounts and superuser flags, not organisation scoped |
| 2 | `accounts.SiteSignupPolicy` | view, add, edit, delete | none | KEEP: one row per site |
| 3 | `accounts.LegalConsent` (and `LegalConsentInline` on User) | view only | none | KEEP: append-only compliance record per user, no organisation |
| 4 | allauth `EmailAddress` (`SiteAwareEmailAddressAdmin`) | view, edit, "mark verified" action | Learner settings shows a read-only Email row and Resend setup email; no verify or edit | KEEP: account-level support tool, site-wide |
| 5 | `api.ApiKey` (`api_admin/admin.py`) | view, add (key shown once), edit name while active, revoke (bulk action, detail action, confirm view); no delete | none | KEEP: site-wide integration credential |
| 6 | `audit_log.AuditLogEntry` | view and search/filter by action and organisation; no add, change, delete | Organisation Audit log page plus History tabs (sort, Who/What/When filters, export; site-level entries for site admins). Not checked: whether the admin's raw `details` / `target_content_type` fields appear anywhere in the educator log | REMOVE |
| 7 | `course_applications.CourseApplication` | view, filter, search, CSV export (list and ticked rows), read answers page by page, download attached files; no add, change, delete | none. Model has an `organisation` field (`course_applications/models.py:159`). `multi-step-course-applications-2-reviewers-and-inbox` builds the review inbox but keeps the admin | MOVE |
| 8 | `course_applications.AnonymousApplicant` | view, search, delete an unclaimed applicant (erases application, answers, files) | none | KEEP: erasure request for a person with no account, so no organisation to scope it |
| 9 | `course_interest.CourseInterest` | view, search, add, edit, delete (form has `autocomplete_fields = ["user"]`) | Course list shows an Interest count per course only (`panels/course/data_tables.py`). Lacks: who and when | KEEP: `docs/product/admin-interface.md` "Course Interest" states interest is site-wide, with no organisation, which is why it sits in the admin. Existing decision settles it |
| 10 | `course_recommendations.RecommendedCourse` | view, add, edit, delete; shows "Made by" rule or Staff; warns on rule-made rows | none | UNCLEAR |
| 11 | `deadlines.CoursePause` | view only; Resume course (confirm view, needs a reason) on an open pause | none yet; `deadlines-6-educator-management` (in progress, idea only) adds pause and resume on the learner page | MOVE |
| 12 | `deadlines.DeadlineExtension` | view, filter only | none yet; `deadlines-6` adds extend | MOVE |
| 13 | `deadlines.SiteDeadlineConfig` | view, add, edit, delete | none | KEEP: one row per site |
| 14 | `deadlines.OrganisationDeadlineConfig` | view, add, edit, delete (`autocomplete_fields = ["organisation"]`) | none | MOVE |
| 15 | `deadlines.CourseDeadlineConfig` | view, add, edit, delete | none | UNCLEAR |
| 16 | `deadlines.CohortDeadlineConfig` | view, add, edit, delete | none | MOVE |
| 17 | `deadlines.CohortCourseRegistrationDeadlineConfig` | view, add, edit, delete | none | MOVE |
| 18 | `deadlines.LearnerCourseRegistrationDeadlineConfig` | view, add, edit, delete (picks learner by email, organisation, course) | none | MOVE |
| 19 | `form_engine.FormProgress` | view; change page shows non-quiz answers and links to the application; no add, change, delete | Educator attempt review pages cover quiz sittings only (`panels/learner/quiz_attempt.py` filters `form__strategy=FormStrategy.QUIZ`). Non-quiz answers (CATEGORY_VALUE_SUM, UNSCORED forms) have no educator page | MOVE |
| 20 | `form_engine.QuestionAnswer` | view; quiz answers excluded | same as 19 | MOVE |
| 21 | `form_engine.QuestionAnswerFile` | view; permission-checked download route; quiz answers excluded | same as 19 | MOVE |
| 22-24 | `hr_attributes.JobTitle`, `Department`, `Location` (`ListEntryAdmin`) | view, add, rename, delete (refused if in use), bulk activate and deactivate | none. Planned: `corporate-job-course-recommendations-4-educator-interface-screens` | MOVE (3 models) |
| 25 | `learner_management.Learner` (`LearnerAdmin`, registered in `learner_progress/admin.py`) | view only; superuser force delete (action and detail button) | Learner pages cover everything else; the admin docstring says "Learners are managed in the educator interface. This admin exists to carry learner force delete" | KEEP: carries force delete, which is superuser-only; no educator role may erase |
| 26 | `learner_progress.TopicProgress` | view only, with filters by topic, course, organisation, cohort, completion date | Learner course page: Completed items, Learning time panel, Figures. Cohort and learner lists show progress | REMOVE |
| 27 | `learner_progress.CourseProgress` | view only; filters (status, run state, course, organisation, cohort, percentage, dates); inlines for topics, form attempts, pauses, extensions; "Deadlines" fieldset: effective deadlines and effective deadline policy | Learner course page covers progress, items, quiz results. Lacks: effective deadlines per item, the resolved policy and its source layer, pause and extension history. `deadlines-6` adds effective deadlines on the courses tab, not the resolved policy (idea names "policy in force" panels, not yet specified) | MOVE |
| 28 | `learner_progress.CourseFormAttempt` | view only, filters | Learner course page: Quiz results and attempts (quizzes only). Non-quiz form attempts inside a course are not listed (inferred from `learner_course.py:499` and the quiz filter in 19; the Completed items table was not read for form rows) | MOVE |
| 29 | `learner_progress.ExtraAttemptEntry` | view only | Learner course page "Extra attempts" panel: give and revoke rows with count, who, when, reason | REMOVE |
| 30 | `learner_progress.AutoExit` | view, filter by exit, trigger, date | none (no `AutoExit` in `educator_interface/`) | MOVE |
| 31 | `mail.OutboundEmail` | superuser view; superuser resend (bulk and detail); no add, change, delete | none | KEEP: superuser-only platform operation, recipients are not organisation scoped |
| 32 | `messaging_policy.SiteMessagingConfig` | view, add, edit, delete | Organisation settings holds the below-site levels and shows the site value as the inherited default | KEEP: site level; `spec_dd/3. done/2026-12-12_17:21_organisation-configuration-through-educator-interface/1. spec.md` Out of scope |
| 33 | `organisations.Organisation` (`GuardedSiteAwareModelAdmin`) | view, add, rename; no delete; guardian object-permissions page; "Registration rules enabled" inline (from `hr_attributes`); summaries seam | Creating an organisation already exists in the educator interface: `EDUCATOR_SCOPE` in `scoping.py` has `may_create_organisation` (superuser only) and `scope_create`. Organisation settings edits logos, bio, messaging; name is not editable there | MOVE |
| 34 | `referral_tracking.SignupAttribution` | view, filter, CSV export | none | KEEP: site-wide marketing data |
| 35 | `referral_tracking.AttributionTouch` | same | none | KEEP |
| 36 | `referral_tracking.Conversion` | same, plus code-in-play filter | none | KEEP |
| 37 | `referral_tracking.FirstTouchCount` | same | none | KEEP |
| 38 | `referral_tracking.ReferralCode` | view, add, edit, deactivate action, CSV export; no delete | none | KEEP: operator tool for site-wide short links |
| 39 | `referral_tracking.ReferralCodeHit` | view, filter, CSV export | none | KEEP |
| 40 | `registration_rules.RegistrationRule` | view, add, edit, delete when disabled; preview confirmation before a change that affects who is registered | none. Planned: `corporate-job-course-recommendations-4-educator-interface-screens` | MOVE |
| 41 | `reports.GeneratedReport` | view, generate (cohort picker), download, delete; scoped to cohorts the viewer can see | Cohort Report tab "Downloads" panel (`panels/cohort/report_panels.py`): Generate report and download, lists the newest 5 ready reports plus in-flight or failed. Lacks: delete (the admin's only cleanup path; also deletes the stored PDF), history past 5, a list across cohorts | UNCLEAR |
| 42 | `revision.RevisionSchedule` | view only | none. `educator-revision-analytics` (idea) plans aggregate views, not per-row browse | UNCLEAR |
| 43 | `revision.RevisionReview` | view only | none | UNCLEAR |
| 44 | `site_aware_models.SiteTimeZoneConfig` | view, add, edit, delete | none | KEEP: one row per site |
| 45 | `webhooks.WebhookEndpoint` | view, add, edit, enable and disable actions, Send Test (form and result views) | none | KEEP: `docs/product/webhooks.md` "There is no webhook UI outside the admin"; site-wide integration |
| 46 | `webhooks.WebhookEvent` | view only | none | KEEP |
| 47 | `webhooks.WebhookDelivery` | view only; retry action | none | KEEP |
| 48 | `webhooks.WebhookSecret` | view, add, edit, delete (value masked) | none | KEEP |
| 49 | axes `AccessAttempt` | stock axes admin (view and delete; add denied) | none | KEEP: login lockout operations, not FLS code |
| 50 | axes `AccessLog` | same | none | KEEP |
| 51 | axes `AccessFailureLog` | same | none | KEEP |
| 52 | `django_tasks_db.DBTaskResult` | view only | none | KEEP: background task inspection (`docs/product/deployment.md` says enqueued tasks are inspectable in the admin) |

Counting the three `ListEntryAdmin` models separately, KEEP 26: rows 1-5, 8, 9, 13, 25, 31, 32, 34-39 (six), 44-52 (nine, of which rows 45-48 are four webhook models and 49-51 axes). REMOVE 3: rows 6, 26, 29. MOVE 18: rows 7, 11, 12, 14, 16-24 (rows 22-24 are three models), 27, 28, 30, 33, 40. UNCLEAR 5: rows 10, 15, 41, 42, 43.

## Custom admin views, URLs, inlines and actions (checked)

Custom URLs and views:
- `accounts`: `<id>/password/` password change on UserAdmin.
- `api_admin`: `revoke/` confirm view (`freedom_ls_api_apikey_revoke`); `admin/api_admin/key_issued.html` one-time key page.
- `deadlines`: `<id>/resume/` on CoursePauseAdmin (`deadlines/admin_views.py`).
- `form_engine`: `<id>/download/` on QuestionAnswerFileAdmin.
- `learner_progress`: `force-delete/` on UserAdmin and LearnerAdmin (`force_delete_admin.py`); template `admin/learner_progress/force_delete_confirm.html`.
- `mail`: `<id>/resend/` confirm view.
- `registration_rules`: preview page rendered from `changeform_view` on POST (`admin/registration_rules/preview.html`).
- `reports`: `generate/` and `<id>/download/`.
- `webhooks`: `<id>/send-test/` and `<id>/send-test/result/`.
- Import/export: `SiteAwareExportModelAdmin` adds an "Export" button and action to User, CourseApplication and the referral models.

Inlines: `LegalConsentInline` on User; `OrganisationHRSettingsInline` on Organisation (added from `hr_attributes/admin.py`); on CourseProgress: `CourseProgressTopicInline`, `CourseProgressFormAttemptInline`, then `CoursePauseInline` and `DeadlineExtensionInline` (added from `deadlines/admin.py` by assigning to `CourseProgressAdmin.inlines`); `FormDeclarationInline` on FormProgress; `AttributeRuleConditionsInline` on RegistrationRule.

Admin classes patched from another app's admin module: `CourseProgressAdmin` (inlines, readonly_fields, fieldsets, from `deadlines/admin.py`), `OrganisationAdmin.inlines` (from `hr_attributes/admin.py`), `ListEntryAdmin.get_deleted_objects`, `RecommendedCourseAdmin.list_filter`, `get_list_display`, `get_readonly_fields`, `get_queryset`, `get_deleted_objects` (all from `registration_rules/admin.py`).

Actions: `make_verified` (EmailAddress), `revoke_selected` and `revoke_key` (ApiKey), `generate_report_action` (list-level, GeneratedReport), `resume_course_action` (CoursePause), `deactivate_selected` and `activate_selected` (hr_attributes), `deactivate_referral_codes` (ReferralCode), `enable_endpoints`, `disable_endpoints`, `send_test_action` (WebhookEndpoint), `retry_deliveries` (WebhookDelivery), `resend_selected` and `resend_email` (OutboundEmail), `force_delete_selected` and `force_delete_one` (User, Learner), export actions (above), `delete_selected` where delete is allowed (AnonymousApplicant, CourseInterest, RecommendedCourse, the deadline config admins, ListEntryAdmin, RegistrationRule when disabled, GeneratedReport, WebhookSecret, SiteSignupPolicy, SiteTimeZoneConfig, SiteMessagingConfig).

## MOVE details

Each item names what must exist in the educator interface before the admin page goes. "Planned" names a spec in `spec_dd/1. next/` or `spec_dd/2. in progress/` that already builds part of it.

1. `CourseApplication` (row 7). Missing in the educator interface: an application list for an organisation's reviewers with filters (state, verified email, course, created date); a page showing the answers (non-quiz form answers, "Not answered" and "Not asked" markers, question wording as seen); the permission-checked file download; CSV export of applications with one column per question (with the question version). Planned: `multi-step-course-applications-2-reviewers-and-inbox` builds the inbox and review actions, and says "The Django admin stays read-only", so that spec keeps the admin page. The brief says remove it. The same spec's reviewer role is new; whether site staff without an organisation role (the admin's current audience) get an educator route is unspecified in that idea (not read in full).
2. `FormProgress`, `QuestionAnswer`, `QuestionAnswerFile` (rows 19-21). Missing: a non-quiz form answers view on the learner course page (and a way to reach a sitting made outside any course, which the admin names "sat on its own"), with file download. Quiz answers already live in attempt review. Sittings by applicants with no learner record are covered only if the application page in item 1 shows them. The admin's `applicant_label` ("Unverified: email") and `course_application` links go with item 1.
3. `CourseFormAttempt` (row 28). Missing: a list of a learner's non-quiz form attempts per course run, with started and completed times (inferred gap).
4. `CourseProgress` (row 27). Missing: per item effective deadline with source (content default, cohort override, learner override), the resolved deadline policy per setting with the layer that set it, "Access ends", and the pause and extension history. Planned: `deadlines-6-educator-management` (in progress, no spec yet) adds panels showing effective deadlines and the policy in force, and extend, pause, resume actions.
5. `CoursePause`, `DeadlineExtension` (rows 11-12). Missing: Resume course (reason required, writes audit entry and webhook through `deadlines.actions.resume_course`); the site-wide lists with filters (course, state, who, date). Planned: `deadlines-6` adds resume and extend per learner and cohort; not stated whether a cross-learner list is built.
6. `OrganisationDeadlineConfig`, `CohortDeadlineConfig`, `CohortCourseRegistrationDeadlineConfig`, `LearnerCourseRegistrationDeadlineConfig` (rows 14, 16-18). Missing: editing the deadline policy at organisation, cohort, cohort-registration and learner-registration level, each showing the inherited value and its source (the `educator-interface` skill's "Settings pages" pattern: Default, Current setting, Use default). Conflict: `deadlines-6-educator-management/idea.md` says "Policy configuration stays in the Django admin" and lists policy editing as out of scope; `docs/product/roadmap.md` says the same. The org-configuration spec listed these configs as "tracked as missing educator-interface screens".
7. `AutoExit` (row 30). Missing: a list of automatic exits (learner, course, page, exited at, exit, trigger, last interaction, timeout, warning, observed at). Natural home: the learner course page, beside Quiz results. No spec plans it. The user manual page `docs/user_manual/admin/review-automatic-exits.md` documents the admin route today.
8. `JobTitle`, `Department`, `Location` (rows 22-24). Missing: per organisation lists with add, rename, activate and deactivate, delete refused when a learner or rule holds the entry, and a count of users of an entry. Planned: `corporate-job-course-recommendations-4-educator-interface-screens` (idea). Learner HR attributes (`LearnerHRAttributes`) have no admin and no educator screen today either; the same idea adds them.
9. `RegistrationRule` (row 40). Missing: list, create, edit, enable, disable, delete once disabled, the preview of learners who would be registered, recommended to or retracted before a change, and the per-rule warnings the admin shows (inactive list entries, unpublished course, change not yet applied). Planned: the same idea as item 8. It leaves "where the organisation switch is changed" open, "stays in the Django admin unless the spec finds it belongs on an organisation settings screen".
10. `Organisation` (row 33). Missing: rename (`Organisation.name`; slug is not changed by an admin rename: `OrganisationAdmin.save_model` sets the slug only when blank, `organisations/admin.py:96`); the "Registration rules enabled" switch (`OrganisationHRSettings`). Not needed: create (already in the educator interface for superusers); the guardian object-permissions page (governs admin access only, per `docs/product/admin-interface.md` "Organisation Permissions"); `ORGANISATION_SUMMARIES` (no code appends to it; checked by grep). The done org-configuration spec keeps the name in the admin because "renaming changes the slug and URLs"; the current code does not change the slug on rename, so that reason looks out of date (checked in `organisations/admin.py`; the form and model were not exercised).

## Answers

### 1. What breaks when a page is removed

Admin system checks. `autocomplete_fields` entries, all checked:
- `course_interest/admin.py:24` points at `User` (needs UserAdmin `search_fields`; UserAdmin is KEEP).
- `deadlines/admin.py:511` (`OrganisationDeadlineConfigAdmin`), `hr_attributes/admin.py:38` (`ListEntryAdmin`), `registration_rules/admin.py:150` (`RegistrationRuleAdmin`) point at `Organisation`. Removing or hiding `OrganisationAdmin` before those three go raises `admin.E039` and `admin.E040` at startup (the mechanism the done removal spec records). Order: move those three, then the Organisation page can lose `search_fields`.
- `freedom_ls/base/tests/invariants/test_admin_registry.py::test_the_system_checks_raise_no_admin_error` runs `run_checks()` and fails on any `admin.*` message.

Python imports between admin modules (checked):
- `deadlines/admin.py` imports `learner_progress.admin.CourseProgressAdmin` and mutates it at import; removing `CourseProgressAdmin` breaks that import. It also imports `learner_management/admin_forms.py` (`CohortRegistrationPickerAdmin`, `LearnerRegistrationPickerForm`); those pickers exist only for the deadline config admins and go with them.
- `registration_rules/admin.py` imports `RecommendedCourseAdmin` and `ListEntryAdmin` and patches both.
- `hr_attributes/admin.py` imports `OrganisationAdmin` and appends an inline.
- `course_applications/admin.py` imports `form_engine.admin.answers_context`. `form_engine/admin.py` and `course_applications/admin.py` use `admin_change_link` (`site_aware_models/admin.py`), which returns plain text when the target has no admin (it catches `NotRegistered`), so a removed target degrades to unlinked text and does not raise.
- `learner_progress/force_delete.py` imports the module `freedom_ls.accounts.admin` for `USER_ERASURE_CASCADE_MODELS` and `USER_ERASURE_UNLINKED_RECORDS`. Each app's `admin.py` adds its models to that set at import. See answer 2.

`reverse("admin:...")` and `{% url 'admin:...' %}` (non-test, checked):
- `api_admin`: `freedom_ls_api_apikey_revoke`, `_changelist`, `_change`.
- `deadlines/admin.py:317` and `admin_views.py:30`: `freedom_ls_deadlines_coursepause_resume`, `_change`.
- `form_engine/admin.py:343` and `templates/admin/form_engine/_answers.html:14`: `freedom_ls_form_engine_questionanswerfile_download`.
- `learner_progress/force_delete_admin.py`: `user`/`learner` `_changelist`, `_change`, `_force_delete`.
- `mail/admin.py`: `freedom_ls_mail_outboundemail_resend`, `_change`.
- `registration_rules/admin.py:638`: `registrationrule_change` (from the RecommendedCourse admin).
- `reports/admin.py`, `reports/views.py:63`: `generatedreport_download`, `_generate`, `_changelist`.
- `webhooks/admin.py`, `webhooks/views.py`: `send_test_form`, `send_test_result`, `webhookendpoint_change`.
- `site_aware_models/admin.py:292` `admin_change_link`: any `admin:<app>_<model>_change`.
- `base/templates/partials/header_bar_user_menu.html:19`: `admin:index`.
- QA commands that print or use admin URLs: `qa_create_admin_render_seed`, `qa_create_question_versions_scenario` (`admin:freedom_ls_form_engine_formprogress_change`), `qa_create_standalone_form_sitting` (`/admin/freedom_ls_form_engine/formprogress/`), `qa_create_application_review_accounts` ("Admin : /admin/ (reviewer only)").

Inlines on User or Organisation: User has only `LegalConsentInline` (KEEP, unaffected). Organisation has `OrganisationHRSettingsInline`; it goes with the switch (MOVE item 10). `OrganisationAdmin.get_inlines` returns `[]` on the add page, so removing the inline leaves create unchanged.

`educator_interface` links: none to the admin. The reverse direction exists: `force_delete_admin._learner_page_url` links the force-delete page to the educator learner page.

Tests (checked by path; counts are lines mentioning `admin:`/`admin_client`/`admin.site`): admin tests per app: `accounts/tests/test_admin.py`, `api_admin/tests/test_admin.py`, `test_views.py`, `test_filters.py`, `audit_log/tests/test_admin.py` and `test_admin_hooks.py`, `course_applications/tests/test_admin.py`, `course_interest/tests/test_admin.py`, `course_recommendations/tests/test_admin.py`, `deadlines/tests/test_admin.py`, `test_admin_views.py`, `form_engine/tests/test_admin.py` (plus Playwright `test_admin_answers_layout.py`), `hr_attributes/tests/test_admin.py`, `learner_progress/tests/test_admin.py` (plus Playwright `test_admin_changelist_mobile.py`, `test_course_progress_filters_no_data.py`), `mail/tests/test_admin.py`, `messaging_policy/tests/test_admin.py`, `organisations/tests/test_admin.py`, `referral_tracking/tests/test_admin.py` (plus Playwright `test_referral_admin_flow.py`), `registration_rules/tests/test_admin.py` (plus Playwright `test_rule_preview_flow.py`), `reports/tests/test_admin.py`, `revision/tests/test_admin.py`, `webhooks/tests/test_admin.py`. Cross-cutting: `audit_log/tests/invariants/test_admin_hooks_coverage.py` (every registered admin must be audited), `base/tests/invariants/test_admin_registry.py`, `contrib/conformance/test_admin_site.py`, `site_aware_models/tests/test_admin.py`, `deadlines/tests/test_force_delete.py`, `learner_progress/tests/invariants/test_force_delete_cascade.py`. `freedom_ls/educator_interface/tests/` hits on "admin" are mostly role names (inferred; not read).

Docs and manual:
- `docs/product/admin-interface.md` (whole file: it describes every page above), `docs/product/hr-attributes.md`, `registration-rules.md`, `referral-codes.md`, `webhooks.md`, `roadmap.md`, `educator-interface.md` (course interest line 132), `learner-tracking.md`, `security-and-data-handling.md` mention admin routes (grep hits, not read in full).
- Screenshots: `docs/product/screenshots/admin_generated_reports.png`, `admin_referral_code_change_form.png`, `admin_registration_rule_preview.png`, `admin_api_keys.png`, `admin_outgoing_email.png`; `docs/user_manual/images/admin-*.png` and `docs/user_manual/full_page/admin-*.png`.  # pragma: allowlist secret
- `docs/user_manual/admin/`: `index.md`, `open-the-admin-panel.md`, `choose-who-learners-can-message.md` (SiteMessagingConfig, KEEP), `review-automatic-exits.md` (AutoExit, MOVE: page must be rewritten against an educator route), `set-a-deadline-policy.md` (paths `/admin/freedom_ls_deadlines/coursedeadlineconfig/` UNCLEAR, and `/admin/freedom_ls_learner_progress/courseprogress/` MOVE), `force-delete-a-user.md` (KEEP).
- `.claude/user-docs/flows.md` flows that start in the admin: `open-the-admin-panel` (line 40), `configure-messaging` (192, start `/admin/freedom_ls_messaging_policy/sitemessagingconfig/`), `inactivity-auto-exit` (453, step 3 is `admin/review-automatic-exits.md`), `force-delete-a-user` (508, start `/admin/freedom_ls_accounts/user/`), `set-a-deadline-policy` (585, start `/admin/`). Reference pages that mention admin audit or records (`reference/about-audit-log-entries.md`, `about-quiz-attempt-records.md`, `about-record-retention.md`, `about-messaging-settings.md`) were not read (inferred to need edits for removed pages).
- Upgrade notes: the done removal spec required `/fls-dev:update_upgrade_notes` for removed admin URL names; the same applies here (downstream projects register their own admins on these classes, see answer 5).

### 2. Force delete and what depends on the User and Learner pages

Entry points (checked): `learner_progress/force_delete_admin.py` (`ForceDeleteAdminMixin`: list action `force_delete_selected`, Unfold detail action `force_delete_one`, view `force-delete/`, permission `has_force_delete_permission` = `is_superuser`), used by `UserAdmin` (target `USER_TARGET`) and `LearnerAdmin` (target `LEARNER_TARGET`). The plan and the delete live in `learner_progress/force_delete.py` and take an `admin_site` argument.

What depends on the two pages:
- The Users list is the only place to pick users for force delete (up to `FORCE_DELETE_MAX_SELECTION` = 500) and the Learners list the only place to pick learners; the confirmation page names, per row, a change link (`admin:accounts_user_change`, `..._learner_change`), a back link and for a user a "deactivate" link to the User change page. For a learner the deactivate link already goes to the educator learner page (`_learner_page_url`), per its comment "Learners are deactivated in the educator interface".
- `docs/user_manual/admin/force-delete-a-user.md`, flow `force-delete-a-user` (starts `/admin/freedom_ls_accounts/user/`), `docs/product/admin-interface.md` "Deleting Users", `domain-glossary` entry "force delete" ("The superuser-only Django admin erasure").
- `USER_ERASURE_CASCADE_MODELS` and `USER_ERASURE_UNLINKED_RECORDS` in `accounts/admin.py`. `build_plan` blocks a force delete when a model outside the cascade set is registered with an admin that refuses delete (`_admin_refuses_delete` returns False when the model has no admin). So removing a model's admin page removes that model from blocking; its entry in the set becomes dead. Models added to the set from admin modules: `LegalConsent`; `CourseProgress`, `TopicProgress`, `CourseFormAttempt`, `ExtraAttemptEntry`, `LastInteraction`, `AutoExit`, `Learner`; `FormProgress`, `QuestionAnswer`, `QuestionAnswerFile`; `CoursePause`, `DeadlineExtension`; `CourseApplication`, `AnonymousApplicant`; `SignupAttribution`, `AttributionTouch`, `Conversion`; `RevisionSchedule`, `RevisionReview`.
- One thing breaks if its admin module goes: `course_applications/admin.py` appends `_unclaimed_applicants` to `USER_ERASURE_UNLINKED_RECORDS`. Without that line the confirmation page stops listing unclaimed applicants matched by address (the receiver that erases them is separate, per the comment in that file; not re-read). Move the append out of any admin module that is removed.
- Force delete still needs `UserAdmin` and `LearnerAdmin` to stay registered, so User and Learner are KEEP rows 1 and 25. The decisions that created `LearnerAdmin` as "minimal" are in `spec_dd/3. done/2026-11-26_10:19_sacaa-complianc-deletion-and-declaration-1-force-delete/1. spec.md`.
- Choice not settled by code: whether force delete of a learner should be offered on the educator learner page for a superuser. No educator action is superuser-only today (not exhaustively checked). Not needed to settle the verdicts: KEEP stands while force delete lives on admin pages.

### 3. Existing decisions that conflict with or support the brief

Support:
- `spec_dd/3. done/2026-11-25_14:36_remove-unnecessary-admin-panel-functionality/1. spec.md`, Purpose: "Learners, cohorts and course registrations are managed in the educator interface ... This work removes those admins". Same file: "Delete the registrations, never `admin.site.unregister`. Unregister is for third-party models; FLS owns these." That is the removal method to reuse.
- `spec_dd/3. done/2026-12-12_17:21_organisation-configuration-through-educator-interface/1. spec.md`: "Whatever moves leaves the admin." and "Ship together. The educator-interface screens and the admin removals land in the same change, so no setting is ever editable nowhere."
- `docs/product/admin-interface.md` Summary: "The admin holds no learners, cohorts, course registrations, content or form definitions." and "Educator roles are not assigned in the admin."
- `claude_plugins/fls-dev/skills/domain-glossary/SKILL.md` ("organisation settings"): "`Organisation.name` is not editable there; it stays in the admin." and ("messaging settings"): "`SiteMessagingConfig.offered_educator_roles` is not included; it stays in the admin."
- `claude_plugins/fls-dev/skills/educator-interface/SKILL.md` ("Placement"): "A control sits beside the thing it changes". Nothing in that skill mentions the admin.
- `freedom_ls/learner_progress/admin.py` (`LearnerAdmin` docstring): "Learners are managed in the educator interface. This admin exists to carry learner force delete, so it changes nothing else."

Conflict or kept-in-admin decisions the brief would override:
- `spec_dd/1. next/roadmap.md` line 132 (Deadlines): "Decided: pause stops the clock and nothing opens while paused. Learners self-pause with no approval. Once a time limit ends access, only staff can restore it. Policy lives in the Django admin."
- `spec_dd/2. in progress/deadlines-6-educator-management/idea.md`: "Policy configuration stays in the Django admin. The panels show the policy in force and its limits but do not edit it." and Out of scope: "Editing the deadline policy, or any policy screen (Django admin)."
- `docs/product/admin-interface.md`: "Policy is admin-only: the educator interface has no screen for it." and Course Interest: "which is why it sits in the admin rather than in the organisation-scoped educator interface". Also "Organisations are created and renamed in the admin" (creation also exists in the educator interface, see row 33).
- `docs/product/hr-attributes.md` and `docs/product/README.md` (HR Attributes row): "Admin only: no educator-interface screens".
- `docs/product/roadmap.md` (Educator Interface Gaps): "The deadline policy is still set by an administrator in the Django admin". Registration rules section: "Educator-interface screens for the attribute lists and the rules; both are Django admin only."
- `spec_dd/1. next/roadmap.md` line 204 (multi-step applications): "Decided: reviewers hold a new organisation role checked with `can()`; each inbox is per organisation; the Django admin stays read-only." Line 320 (user communication): "Assumed: configuration is edited in the Django admin."
- `spec_dd/1. next/corporate-job-course-recommendations/idea.md` ("Where admins manage it"): "Both the Django admin and the educator interface. The Django admin comes first." The brief says one home.
- `spec_dd/1. next/corporate-job-course-recommendations-4-educator-interface-screens/idea.md`: the organisation switch "stays in the Django admin unless the spec finds it belongs on an organisation settings screen".
- `spec_dd/3. done/2026-11-25_14:36_remove-unnecessary-admin-panel-functionality/1. spec.md` Out: "`UserAdmin`, `OrganisationAdmin`, the deadline config admins, the already view-only `CoursePauseAdmin` and `DeadlineExtensionAdmin`, and every other admin not named here keep their current behaviour".
- `docs/product/webhooks.md`: "Endpoints are configured in the Django admin. There is no webhook UI outside the admin." Supports KEEP for webhooks and API keys (site-wide).
- `spec_dd/1. next/roadmap.md` line 571 (content repos): "Decided: the UI is the Django admin, for staff on the site." Supports KEEP for site-level things.

### 4. Planned specs that add, use or depend on admin pages

| Spec | What it does with the admin | Moves something this audit would move? |
|---|---|---|
| `admin-dashboard-signal-cards` (next, ready) | Admin index cards for signups, course registrations, course applications, course interest. Cards link to admin changelists, except registrations, which link to the educator course list "because the `LearnerCourseRegistration` admin is gone" | No move. Depends on `CourseApplicationAdmin` changelist (row 7, MOVE), `CourseInterestAdmin` (KEEP) and `UserAdmin` (KEEP). The applications card needs a different link target if row 7 moves. It already follows the brief for registrations |
| `admin-leads-list-and-export` (next, blocked by `lead-capture-forms`) | A leads list and CSV export as admin pages on `UserAdmin` (`freedom_ls_accounts_user_lead_list`, `_download` in First-Class-LMS) | No. Leads are keyed by email, site-wide, marketing; same class as referral tracking, KEEP-type |
| `staff-person-profile-by-email` (next) | Read-only profile page gathering user, attribution, applications, interest, recommendations, registrations with progress, by email, including emails with no account. "Which app it joins (`educator_interface`, `reports` or the admin)" is open | No move, but it would add an admin page unless placed elsewhere. It spans organisations and works without an account, so the organisation-scoped educator interface does not fit without a site-level section; the idea leaves this open |
| `corporate-job-course-recommendations-4-educator-interface-screens` (next) | Builds educator screens for attribute lists, learner attributes, registration rules and preview | Yes: rows 22-24 and 40. It does not say the admin pages are removed. The parent idea says "Both the Django admin and the educator interface" |
| `multi-step-course-applications-2-reviewers-and-inbox` (next) | Reviewer role and per-organisation inbox in the educator interface; "The Django admin stays read-only" | Partly: builds the educator list for row 7. States the admin stays |
| `multi-step-course-applications-3-approval-outcome` (next) | Mentions a staff member "reads the application in the Django admin" as today's behaviour (not read further) | No |
| `deadlines-6-educator-management` (in progress, idea only) | Educator panels for overrides, extend, pause, resume; policy stays in the admin | Partly: rows 11, 12, 27 (resume, extend, effective deadlines). Not rows 14, 16-18 (policy), which it keeps in the admin |
| `update_content_from_repos-1-repo-ownership` (in progress) | New site-aware content repo model, "managed in the Django admin through `SiteAwareModelAdmin`" | No. Adds an admin page; a site-wide setting, KEEP-type |
| `update_content_from_repos-2-save-from-admin` (next) | Unfold detail action on that admin, confirmation view in the `ApiKeyAdmin` revoke pattern | No. Adds admin custom view; KEEP-type |
| `update_content_from_repos-3-save-api` (next) | API instead of admin | No |
| `user-communication-6-moderation` (next) | Report queue: "the Django admin, or a section of the educator interface for `site_admin`" open | Open; a site_admin queue is not organisation scoped |
| `user-communication-2-notification-email` (next) | A site-aware row per site, "edited in the Django admin", same pattern as `SiteSignupPolicy` | No. Site-wide, KEEP-type |
| `referral-tracking-labelled-referer-hosts` (next) | Staff label unknown referer hosts "in the admin" | No. Site-wide, KEEP-type |
| `learner-public-profile-2-profile-and-page` (next) | Per-site rows "editable in Django admin" | No. Site-wide, KEEP-type |
| `bugs-noticed-while-onboarding-1-staff-roles`, `educator-interface-staff-invitations-and-cohort-staff` | Staff roles in the educator interface; no admin | No |

Not read beyond the grep hit: `user-communication-6-moderation`'s full text, `learner-interface-features-2-test-out` (one mention of "the admin" as a reader of raw rows), `learner-public-profile-4/6/7`, `deadlines-7-educator-at-risk`, `lead-capture-forms`.

### 5. First-Class-LMS

Checked in `/home/sheena/workspace/first_class/First-Class-LMS.git/main/apps/` (the vendored `submodules/Freedom-LS` copy excluded). Yes, it imports, subclasses, unregisters and links.

- `apps/admin_dashboard/admin.py`: imports `freedom_ls.learner_progress.admin` and subclasses `learner_progress_admin.UserAdmin`; calls `admin.site.unregister(User)` and re-registers; adds `get_urls` routes `freedom_ls_accounts_user_lead_list`, `_lead_list_download`, `_lead_profile` onto it; reads `UserAdmin.list_display`, `readonly_fields`, `fieldsets`. Test `apps/admin_dashboard/tests/test_admin.py:100` asserts `type(admin.site._registry[User]) is UserAdmin`.
- `apps/lead_forms/admin.py`: imports `freedom_ls.accounts.admin.USER_ERASURE_UNLINKED_RECORDS` and `freedom_ls.site_aware_models.admin.SiteAwareModelAdmin`.
- `apps/admin_dashboard/dashboard.py`: `reverse("admin:freedom_ls_accounts_user_changelist")`, `admin:freedom_ls_course_applications_courseapplication_changelist` (line 169), `admin:freedom_ls_course_interest_courseinterest_changelist` (197).
- `apps/admin_dashboard/templates/admin_dashboard/lead_profile.html:232,239`: `admin:freedom_ls_accounts_user_change` and `admin:freedom_ls_learner_management_learner_change`.
- Tests reverse `admin:freedom_ls_accounts_user_add`, `_change`, `_changelist`, `admin:index`, the learner change page (`apps/admin_dashboard/tests/test_views.py:225,237`), `docs/user_manual/admin/choose-who-learners-can-message.md` (SiteMessagingConfig path).
- Consequence for this audit: `UserAdmin` and `LearnerAdmin` and their URL names must stay (rows 1, 25, KEEP). `CourseApplicationAdmin` changelist URL and the CourseInterest changelist are used by its dashboard, so moving row 7 breaks `dashboard.py:169` and its dashboard tests. That repo's `lead_profile.html` links the Learner admin change page.
- The First-Class-LMS copy of FLS under `submodules/Freedom-LS` is a pinned version; whether it matches this branch was not compared.

### 6. Where the convention should live

What each says now (checked):
- `claude_plugins/fls-dev/resources/admin_interface.md`: how to write an admin: `SiteAwareModelAdmin` base, `SiteAwareExportModelAdmin`, `ReadOnlyAdminMixin`, `GuardedSiteAwareModelAdmin`, "FLS key rules" (site-aware base; never expose `site`). Nothing on which things belong in the admin. The done removal spec asked for it to name `ReadOnlyAdminMixin` as the view-only pattern; it does now.
- `claude_plugins/fls-dev/skills/admin-interface/SKILL.md`: description "`SiteAwareModelAdmin` is mandatory for every FLS admin class ... Use alongside ds:admin-interface when creating or modifying admin classes"; it "adds **only** the site-aware requirement". Specs list it under Skills (for example `learner-public-profile-2-profile-and-page`, `user-communication-6-moderation`), so authors of admin work load it.
- `CLAUDE.md`: no mention of the admin (grep returns nothing). Its Conventions list holds code rules ("Don't build functionality that is not explicitly requested").
- `claude_plugins/fls-dev/skills/educator-interface/SKILL.md` Placement table: educator page placement only; no pointer back to the admin.

Recommendation (judgement, not checked against a decision): put the rule itself in `skills/admin-interface/SKILL.md` as the first key rule, because that skill is what runs when someone is about to add an admin class and what idea authors name under Skills; put the sorting test (organisation, cohort, learner or registration scoped means the educator interface; site-wide, platform operation, developer or superuser only means the admin) and the list of current admin-only exceptions in `resources/admin_interface.md`; add one line to `CLAUDE.md` Conventions pointing at the skill, since every session reads that file and it names no admin rule today. Enforcement can extend `freedom_ls/base/tests/invariants/test_admin_registry.py`, which already lists the models that must have no admin (`REMOVED_ADMIN_MODELS`).

## UNCLEAR, each with its deciding fact

- Row 10, `RecommendedCourse`: it is keyed to `User`, not `Learner` or an organisation (`course_recommendations/models.py`). Rule-made rows belong to an organisation through the rule; staff-made rows do not. Deciding choice: treat a recommendation like course interest (site-wide, KEEP) or like a registration (organisation scoped through the rule that made it, MOVE with the corporate-4 screens)?
- Row 15, `CourseDeadlineConfig`: a course can be shared by several organisations (educator skill, "Course names"). Deciding choice: may an organisation admin edit the deadline policy of a course other organisations also use, or only a site admin (which would make it site-level, KEEP)?
- Row 41, `GeneratedReport`: educator Downloads covers generate and download. Deciding choice: does anyone still need to delete a generated report (and its stored PDF) or see more than the newest 5, given `reports/signals.py` has a TODO that no retention policy exists? If not, REMOVE; if yes, MOVE with a delete action.
- Rows 42-43, `RevisionSchedule`, `RevisionReview`: browse-only logs written by the revision page, keyed to `User`. Deciding choice: are they for educators (then `educator-revision-analytics` should absorb them, MOVE) or only for an operator debugging scheduling (KEEP)?

status: ok
