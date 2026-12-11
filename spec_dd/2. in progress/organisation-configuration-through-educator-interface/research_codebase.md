# Research: codebase (organisation-configuration-through-educator-interface)

Question: what in the existing codebase does this work touch, reuse or conflict with?

Scope taken from `answers.md`: move Organisation `logo`, `logo_on_dark`, `profile_logo`, `bio` and
messaging configuration into the educator interface; messaging at every level (organisation, cohort,
learner, and the two course-registration configs), each setting showing the inherited value, able to be
overridden on its own, with a "use default" reset; remove all of these from the Django admin; `name`
stays in the admin. All paths below are relative to the worktree root.

## 1. Organisations app (`freedom_ls/organisations/`)

### Model: `models.py`, `Organisation(SiteAwareModel, TimestampedModel)`
- Fields: `name`, `slug` (derived, never typed), `logo`, `logo_on_dark`, `profile_logo`, `bio`
  (`CharField(max_length=500, blank=True)`), `is_default` (set only by the Site post_save receiver).
- The three logo fields are `ImageField`s with `storage=get_organisation_logo_storage` (callable;
  `storage_for_alias(config.ORGANISATION_LOGO_STORAGE_ALIAS, ...)`, alias `public`, in
  `organisations/config.py`), `upload_to` callables `organisation_logo_upload_to`,
  `organisation_logo_on_dark_upload_to`, `organisation_profile_logo_upload_to` (all key on the pk plus a
  variant suffix plus the lower-cased extension, never the uploaded filename), and
  `validators=[validate_organisation_logo_extension, validate_organisation_logo]`.
- `LOGO_FIELD_NAMES = ("logo", "logo_on_dark", "profile_logo")`.
- `Organisation.save()` reads the stored names through `_stored_logo_names()` (base manager, from the DB),
  saves, then `current.storage.delete(previous)` for every logo whose name changed. This already covers
  replace-with-different-extension and clearing (a cleared field has name `""`, so the old object is
  deleted). The educator-interface form must go through `save()` (a `ModelForm.save()` does), never
  `QuerySet.update()`.
- Constraints: unique `(site, slug)`, unique `(site, name)`, one default organisation per site.
- No model-level `bio` line-break handling; that lives in the admin form (below).

### Validators: `validators.py`
- `ALLOWED_EXTENSIONS = png/jpg/jpeg/webp`, `MAX_BYTES = 2 MiB`, `MAX_DIMENSION = 4000`,
  `MIN_WIDTH/MIN_HEIGHT = 64/32`; `validate_organisation_logo` (size, then `check_logo_safety` via Pillow
  `verify()`, bomb and truncation guards, format allowlist, then minimum dimensions);
  `check_logo_safety`/`SafeLogo`/`LOGO_MIME_TYPES` are also used by the report pipeline reading a stored
  logo back (`reports/render.py`, `reports/indexes.py`). These run as model field validators, so any
  `ModelForm` over the model gets them for free. Field validators run only under `full_clean()`.

### Forms: `forms.py`
- `OrganisationAdminForm(ConstraintValidationFormMixin)`: `Meta.fields = ["name", "logo", "logo_on_dark",
  "profile_logo", "bio"]`, `constraint_fields = ("site",)` (un-excludes `site` so the unique-name constraint is a
  field error), widget `LineBreakNormalisingTextarea(attrs={"rows": 4})` for `bio`, and `__init__` sets
  `error_messages["invalid_image"] = INVALID_IMAGE_MESSAGE` on each logo field.
- `LineBreakNormalisingTextarea` subclasses `UnfoldAdminTextareaWidget` and rewrites `\r\n` to `\n` so a 500
  character multi-line bio is not rejected for counting two characters per break. An Unfold widget does not
  belong in an educator panel, so the educator form needs its own non-Unfold normalising widget (the
  behaviour must be kept; it has tests).
- `OrganisationCreateForm` (`fields = ["name"]`, derives slug in `save()`) is already used by the educator
  interface (`EDUCATOR_SCOPE.create_form_class`, superuser-only create dialog). Stays.

### Admin: `admin.py`
- `OrganisationAdmin(GuardedSiteAwareModelAdmin)` (Unfold ModelAdmin + guardian `GuardedModelAdmin`),
  `form = OrganisationAdminForm`, `fields = ["name", "slug", "logo", "logo_on_dark", "profile_logo", "bio",
  "contributed_summaries"]`, `readonly_fields = ["slug", SUMMARIES_FIELD]`, `has_delete_permission` False,
  `save_model` derives the slug on add. `get_fields` hides the summaries row unless `ORGANISATION_SUMMARIES`
  is non-empty and an object exists; `get_inlines` returns inlines only on the change page.
- Seams: `ORGANISATION_SUMMARIES: list[Callable[[Organisation], str]]` (currently EMPTY: the
  `remove-unnecessary-admin-panel-functionality` spec removed the other contributors, and kept the seam on
  purpose, see `spec_dd/3. done/2026-11-25_14:36_remove-unnecessary-admin-panel-functionality/1. spec.md` line 61)
  and `OrganisationAdmin.inlines` (extended at import time by `hr_attributes/admin.py:95` with
  `OrganisationHRSettingsInline`, a single `registration_rules_enabled` switch; this stays in the admin
  unless the spec widens scope).
- An unresolved `@claude` comment in `admin.py` (lines 46-51) about manually checking the guardian
  object-permissions page under the Unfold theme. It must stay (CLAUDE.md: never delete `@claude`/TODO
  comments unless done). It is not touched by this work.
- After the change the admin form shrinks to `name` (+ readonly `slug`, + the HR inline on the change
  page). `OrganisationAdminForm` loses `logo*`, `bio`, the widget and the `invalid_image` loop, or is
  replaced. The admin `fields`/`readonly_fields` tuples change. The `_logo_upload_path` storage layout, the
  `Organisation.save()` sweep and the validators all stay on the model and are reused unchanged.
- Admin tests to rework: `organisations/tests/test_admin.py` has `TestOrganisationAdminLogoUpload`
  (lines ~190-255) and `TestOrganisationAdminBio` (~256-297) that post logos/bio through the admin; those
  scenarios move to educator-interface tests. `TestContributedExtras` (~298-374),
  `TestOrganisationAdminSave`, `TestOrganisationSlugsStayRoutable`, `TestDeletePermission`,
  `TestObjectPermissionsPage` stay. Also `organisations/tests/test_forms.py` (only covers
  `OrganisationCreateForm` now; the admin-form cases are in `test_admin.py`),
  `hr_attributes/tests/test_admin.py:259-290` (organisation change page carries the HR inline; add page
  carries none), `messaging_policy/tests/test_admin.py:369` (organisation admin carries no messaging inline).

### Other readers of the logo fields (must keep working; they read the model, not the admin)
`reports/render.py`, `reports/indexes.py`, `reports/templates/reports/{report,partials/title_page}.html`,
`content_engine/templates/cotton/organisation-mark.html`, `content_engine/images.py`, `base/images.py`,
`learner_interface/templates/.../course_organisation_chip.html`, `course_detail.html` (bio, profile logo),
`deployment/storage.py` (`_OVERWRITE_PURPOSES`, the `public` alias with `file_overwrite`),
`dev_tools/demo_organisations.py`, `qa_helpers/your_brand.py` and several `qa_create_*` commands
(they set logos directly on the model, so are unaffected by removing admin fields).
Nothing outside the admin form depends on `OrganisationAdminForm`.

## 2. Messaging policy (`freedom_ls/messaging_policy/`)

### Models (`models.py`)
- `MessagingFlag(TextChoices)`: `inherit`, `open`, `closed`. `FLAG_NAMES = (learner_to_educator,
  learner_to_cohort_peer, learner_to_course_peer)`.
- Abstract `MessagingFlags` carries the three `CharField(max_length=7, default=INHERIT)` flags plus a
  check constraint per flag. So "inherit" is a stored sentinel VALUE, not NULL, for flags. The only
  nullable "inherit" field is `SiteMessagingConfig.offered_educator_roles` (JSON; `None` = use
  `MESSAGING_OFFERED_EDUCATOR_ROLES`, `[]` = offer nobody).
- Models (all `SiteAwareModel, TimestampedModel`, each its own table, each reverse
  `OneToOneField(related_name="messaging_config")`): `SiteMessagingConfig` (unique per site, plus
  `offered_educator_roles`), `OrganisationMessagingConfig(organisation)`, `CohortMessagingConfig(cohort)`,
  `LearnerMessagingConfig(learner)`, `LearnerCourseRegistrationMessagingConfig(registration)` and
  `CohortCourseRegistrationMessagingConfig(registration)` (the two registration models carry only
  `learner_to_course_peer`; no role is scoped to a course).
- Rows are created on demand; a missing row behaves like an all-inherit row. Nothing auto-creates rows.
- `signals.py`: `carry_messaging_config_on_restart` copies the earlier registration's course-peer flag to a
  restart registration with `LearnerCourseRegistrationMessagingConfig._base_manager.update_or_create(...,
  defaults={"site": registration.site, ...})` (explicit site because the site-aware manager only fills site
  from an ambient request). Any new write path outside a request must do the same.

### How effective values resolve today
- `resolver.py`: `LAYER_ORDER = ("learner", "registration", "cohort", "organisation", "site", "settings")`,
  most specific first. `resolve_flag(layers) -> ResolvedFlag(value, source)` takes the first layer that is
  not None and not `inherit`; `resolved_flag_expression(layers)` is the SQL twin (`NullIf`/`Coalesce`).
  `ResolvedFlag.source` names the layer that decided, which is exactly what a "inherited from <level>"
  label needs.
- `policy.py` (`LayeredMessagingPolicy`, loaded through `comms` setting `MESSAGING_POLICY`): `_row_layers`
  reads `learner`, `organisation` (`row.organisation.messaging_config`), `site` (the `SiteMessagingConfig`
  row for the site) and `settings` (`config.MESSAGING_DEFAULT_FLAGS`) in Python; `_resolved_cohorts` adds
  the `cohort` layer via `F("messaging_config__<flag>")` join; `_resolved_registrations` adds `registration`
  (and `cohort` for a cohort course registration) for `learner_to_course_peer`. Settings layer is
  `messaging_policy/config.py`: `MESSAGING_DEFAULT_FLAGS` (educator open, both peer closed) and
  `MESSAGING_OFFERED_EDUCATOR_ROLES = ["cohort_admin"]`.
- Reads are live every call (no caching of config), so an edit takes effect immediately; no cache
  invalidation work is needed.
- There is NO public helper that answers "what would this owner inherit?" for a given owner and flag.
  `_row_layers` is private and sender-row-shaped. The UI needs a new function in `messaging_policy`
  (e.g. an inherited-value lookup per owner level) built on `resolve_flag`, so the display and the policy
  cannot disagree. Per-level chains, as the policy applies them:
  - organisation: site, then settings
  - cohort: organisation, site, settings
  - learner: learner's own layer beats everything; below it, per candidate: registration/cohort (varies per
    cohort and per course the learner holds), then organisation, site, settings
  - own course registration: learner, registration, organisation, site, settings (no cohort layer)
  - cohort course registration: learner, registration, cohort, organisation, site, settings
- A learner or registration level "inherited value" is not a single number: a learner in two cohorts, one
  open and one closed, inherits both. The Learner level shows, honestly, the organisation-level chain and
  possibly each cohort's override. See Conflicts and risks.
- `learner_to_educator`: a cohort's flag only covers educators who hold a role on that cohort; organisation
  and site role links skip the cohort layer (`through_organisation_and_site=resolve_flag(row layers)`;
  also documented in `docs/user_manual/admin/choose-who-learners-can-message.md`).
- The whole feature is behind `comms.config.MESSAGING_ENABLED` (False by default in `settings_base.py:545`,
  True in `settings_dev.py:71`). `LearnerMessagesPanel.has_permission` already gates on it
  (`educator_interface/panels/learner/messages.py:69`); the new configuration panels should gate the same
  way or at least say messaging is off.

### Forms (`forms.py`) and admin (`admin.py`)
- `SiteMessagingConfigForm` + `OfferedEducatorRolesField` (checkboxes with the `USE_SETTINGS_DEFAULT`
  option stored as None) + `offered_role_choices(site)`: site-level only, and the existing worked example of
  "use the default" reset. Uses `UnfoldAdminCheckboxSelectMultipleWidget`.
- Admin registrations: `SiteMessagingConfigAdmin`, `OrganisationMessagingConfigAdmin`,
  `CohortMessagingConfigAdmin`, `LearnerMessagingConfigAdmin` (uses `LearnerPickerForm` from
  `learner_management/admin_forms.py`, email lookup), `LearnerCourseRegistrationMessagingConfigAdmin`
  (`LearnerRegistrationPickerForm`), `CohortCourseRegistrationMessagingConfigAdmin`
  (`CohortRegistrationPickerAdmin`). The settled scope removes the last five. `SiteMessagingConfigAdmin`
  (the site level, including `offered_educator_roles`) is not named in the settled scope and presumably stays
  (see open questions).
- `learner_management/admin_forms.py` (`LearnerPickerForm`, `LearnerRegistrationPickerForm`,
  `CohortRegistrationPickerAdmin`) is also imported by `deadlines/admin.py`, so it stays; its messaging-only
  paths (if any) can go, `learner_management/tests/test_admin_forms.py` covers it.
- `checks.py`: E001/E002/W001 cover `MESSAGING_DEFAULT_FLAGS`, offered roles and stored site roles; unaffected.
- `factories.py` has a factory per config model (`OrganisationMessagingConfigFactory` etc.) for tests.
- Tests: `messaging_policy/tests/test_admin.py` (admin forms for all six levels; the owner-level and
  registration-level parametrised tests at ~229-650 are for the admins being removed; the site-level tests
  stay), `tests/playwright/test_admin_changelist_mobile.py` (admin changelists, check what remains),
  `test_resolver.py`, `test_policy.py`, `test_models.py`, `test_signals.py`, `test_checks.py`,
  `test_messages_button.py`, `messaging_world.py` (a shared world builder for owner levels, reuse it).

## 3. Who counts as an "Organisation admin"

- The permission model is `role_based_permissions` (README at `freedom_ls/role_based_permissions/README.md`),
  not raw guardian checks. Roles are `Role` dataclasses in `role_based_permissions/roles.py` (`BASE_ROLES`);
  every permission string must be declared in `role_based_permissions/registry.py` `PERMISSIONS`. Assignments
  are `SiteRoleAssignment`/`ObjectRoleAssignment` rows (soft delete); guardian object perms are synced from
  them (`sync_role_permissions`), but app code asks `learner_management.capabilities.can(user, capability,
  scope)`, which reads assignments and role config, not guardian rows.
- `can()` order: inactive user false; superuser true; site-level grant (`SiteRoleAssignment`); organisation
  grant gated on an active `StaffMember` row; cohort grant (for a Cohort scope itself, or a Learner through
  `CohortMembership`). `_site_of`/`_organisation_of` accept only `Site`, `Organisation`, `Cohort`, `Learner`
  scopes and raise `TypeError` for anything else, so a registration cannot be a `can()` scope; registration
  checks must go through the registration's cohort or learner.
- `roles_granting(capability, site)` (capabilities.py) returns role keys on a site's role config whose
  permissions include the capability (also used by the messaging policy and offered-role choices).
- `organisation_admin` (`roles.py:104`, assignment scope object, held on an Organisation) carries
  `view_organisation`, `view_auditlogentry`, `view_conversation`, view/add/change/delete cohort,
  view/add/change learner, cohort membership add/delete, cohort and learner registration add/change,
  staff member view/add/change, `bulk_manage_learners`, `download_cohort_report`, the assign_* role
  permissions, `view_organisation_staff(_roles)`. `site_admin` carries the same sort of set at site scope.
  `cohort_admin` has `view_cohort`, `view_learner`, cohort membership add/delete, registration add/change,
  `download_cohort_report`, assign cohort roles; it does NOT hold `change_cohort` or `change_learner`.
- There is NO organisation-level change/configure permission today: nothing grants `change_organisation`
  or similar (`registry.py` lists only `view_organisation` for the organisations app). A new permission is
  needed to gate the organisation's own configuration (logos, bio, organisation messaging). Two options for
  the spec: Django's built-in `freedom_ls_organisations.change_organisation`, or a custom permission on
  `Organisation.Meta.permissions` (precedent: `bulk_manage_learners`, `view_organisation_staff`,
  `download_cohort_report`, `assign_*`). The built-in name carries a risk: the Django admin
  (`GuardedModelAdmin`) uses `change_organisation` for object-level change rights, so adding it to a role
  would also give a staff user holding that role the right to edit the organisation in the admin (which
  docs/product/admin-interface.md says the admin permissions tab alone governs). A custom permission avoids
  that coupling.
- Adding a permission means: `registry.py` entry, add to `organisation_admin` and `site_admin` in
  `roles.py`, a data migration or at minimum an upgrade note to run
  `uv run manage.py sync_role_permissions` (every earlier permission addition did this, see
  `spec_dd/3. done/2026-08-21_09:09_organisations/upgrade_notes.md:156`), update the permission matrix
  invariants (`educator_interface/tests/invariants/test_permission_matrix.py`: `MATRIX`,
  `CAPABILITY_SCOPE_KINDS` ~line 617), `role_based_permissions/tests/test_roles.py`, and the role docs
  (`docs/user_manual/reference/about-educator-roles.md`, `about-custom-roles.md`,
  `claude_plugins/fls-dev/resources/user_manual_permission_sources.md`). The concrete project
  (`/home/sheena/workspace/first_class/First-Class-LMS.git/main`) and `config/role_based_permissions/demodev.py`
  extend `BASE_ROLES`, so they inherit the new permission; custom roles that replace
  `organisation_admin` entirely would need it added.
- Messaging at lower levels: gating cohort config on `CHANGE_COHORT` (organisation_admin, site_admin
  only) and learner config on `CHANGE_LEARNER` follows existing capability names
  (`learner_management/queries.py:111-112`). Registration configs could follow
  `CHANGE_COHORTCOURSEREGISTRATION`/`CHANGE_LEARNERCOURSEREGISTRATION`, which cohort admins DO hold; whether
  a cohort admin may flip messaging for their own cohort or registrations is a spec decision.
- Entering the interface: `organisations_accessible_to(user)` (`queries.py:648`) admits anyone holding
  `view_organisation`, `view_organisation_staff` or `view_cohort` (at site, organisation or cohort level). So
  cohort-only educators are inside the organisation-scoped interface and see the sections that are visible to
  them; a new organisation-config section must be hidden from them by `view_capability`.
- Superuser: `can` returns True for everyone with `is_superuser`, so removing the admin fields leaves
  superusers able to edit through the educator interface (matches the settled answer).

## 4. Educator interface structure

### Sections and panel framework
- `educator_interface/views.py`: `interface_config = [NavGroup("Teaching", [DashboardConfig, CohortConfig,
  LearnerConfig, QuizAttemptConfig, LearnerCourseConfig, CourseConfig]), NavGroup("Administration",
  [StaffConfig, AuditLogConfig])]`. One route (`urls.py`, `views.interface` over
  `organisations/<slug>/<path_string>`) serves everything through `panel_framework_view`. Extra pages
  outside the framework are explicit `re_path`s (report download, learner import, oversight thread).
- No organisation page exists: no section edits or even shows the organisation's logo, bio or messaging.
  The scope itself (`scoping.py`: `EDUCATOR_SCOPE = ScopeConfig(model=Organisation, accessible_to=...,
  create_form_class=OrganisationCreateForm, ...)`, `may_create_organisation` superuser only) is the only
  organisation-level surface, plus the audit log.
- Section config pattern: `OrganisationSectionConfig` (`panels/common/request.py`) with `required_request_attrs
  = ("organisation",)`, `get_scope` returns the request organisation, `has_capability` uses `can()`;
  `is_visible` uses `view_capability` or, if none, `can_on_any(VIEW_COHORT)`. A non-list section is a
  `BaseViewConfig` (the dashboard: `DashboardConfig(OrganisationSectionConfig, BaseViewConfig)` with
  `panel = DashboardPanel`, `url_name`, `menu_label`, `icon`). `StaffConfig` and `AuditLogConfig` are the
  Administration examples, with `view_capability` (`VIEW_ORGANISATION_STAFF`,
  `freedom_ls_audit_log.view_auditlogentry`). A new "Organisation" (settings) section would be a
  `BaseViewConfig` in the Administration group with a `view_capability` of the new permission, containing
  a `PanelStack`/`TabSet` (Details: logos and bio; Messaging).
  `invariants/test_config_authorisation.py` walks `interface_walk.SECTIONS` (every section enumerated from
  `interface_config`, 404 for an inaccessible organisation; sections that are `BaseViewConfig` are exempt
  from the per-instance `authorise_instance` rule), so a new section is covered automatically.
- Cohort page (`panels/cohort/instance_view.py`): `CohortTabSet` = overview, learners, courses, report,
  settings, history. `CohortSettingsStack` children `name` (`CohortNamePanel(FormPanel)` with
  `EditCohortAction`, capability `CHANGE_COHORT`), `staff`, `status`. A messaging panel belongs on this
  Settings tab (new child) following `Skill(fls-dev:educator-interface)` "Placement"; that skill states a
  Settings tab holds only actions with no home beside the thing they change.
- Learner page (`panels/learner/instance_view.py`): `LearnerTabSet` = overview, courses, messages, settings,
  history. `LearnerSettingsStack` children `name`, `account`. NOTE name collision: the existing "Messages"
  tab (`LearnerMessagesStack`) is the conversations feature, not the messaging policy. Naming the new
  panel needs care ("Messaging settings" or "Who can message" vs "Messages").
- Registrations live in `LearnerRegistrationsPanel`/`LearnerCoursesPanel` (learner), `CohortCoursesPanel`
  (cohort), and the course page's Cohort registrations / Direct registrations panels
  (`panels/course/`). A per-registration messaging control would be a row action there (framework rule: per-row
  buttons; `common/registration_actions.py` has the shared pieces).
- Existing edit forms / action patterns to copy:
  - `EditCohortAction(RequiresActiveCohortMixin, EditAction)` with `INLINE_FORM_TEMPLATE`, `inline_form_id`,
    `renders_in_footer = False`, `success_message`, audit write inside `transaction.atomic()` in `form_valid`
    (`panels/cohort/actions.py`), shown by `CohortNamePanel(FormPanel)`; `EditLearnerNameAction`
    (`panels/learner/actions.py`), `LearnerNamePanel`.
  - Inline form panel with FILE upload: `accounts/panels/personal_details/{panels,actions}.py`
    (`ProfilePicturePanel`, `UploadProfilePictureAction`, `RemoveProfilePictureAction`, `ProfilePictureForm`
    in `accounts/forms.py`, template `accounts/panels/profile_picture.html`, preview partial). This is the
    closest precedent for logo upload, remove and preview inside a panel (including `account_saved_response`
    out-of-band swaps and the note that a refresh event would drop a chosen file).
  - `CreateInstanceAction` for dialogs; `ConfirmAction`/`EducatorReasonMixin` for reasoned confirm dialogs
    (`panels/common/actions.py`).
  - Forms for the interface live in `educator_interface/forms.py` (`CohortForm(ConstraintValidationFormMixin)`
    with `use_required_attribute = False` so the 422 path sees an empty submit; the HTMX convention is 422
    on validation errors).
  - Events: `educator_interface/events.py` (`COHORT_CHANGED`, `LEARNER_CHANGED`, `STAFF_CHANGED`...);
    an `ORGANISATION_CHANGED` event does not exist yet.
  - Panel templates: `educator_interface/templates/educator_interface/panels/*.html`. Template invariants
    in `educator_interface/tests/invariants/test_panel_template_rules.py`,
    `base/tests/invariants/test_panel_form_buttons.py` (no submit button in `panel_body`),
    `test_panel_action_placement.py`, Playwright `test_touch_targets.py`,
    `assert_canvas_holds_only_boxes`.
- Dependency graph (docs/app_structure.md, authoritative; "any new cross-app edge should be called out and
  approved"): `educator_interface` imports accounts, audit_log, base, comms, content_engine, form_engine,
  learner_management, learner_progress, organisations, reports, role_based_permissions, site_aware_models.
  It does NOT import `messaging_policy`; `messaging_policy` does not import `educator_interface`.
  `comms` is forbidden by `comms/tests/invariants/test_boundaries.py` from importing `messaging_policy`
  (the policy is swappable via the `MESSAGING_POLICY` setting; `educator_interface/messaging.py` reaches it
  only through `comms.messaging_loader.get_messaging_policy()`). See Conflicts and risks.

### Audit log / History machinery an edit must feed
- Write through `audit_log.writer.record_entry(action=..., actor=..., target=..., target_label=...,
  organisation=..., subjects=(), reason="", details=None)` inside the caller's `transaction.atomic()`.
  Helpers: `learner_management.utils.record_cohort_entry(cohort, action, actor, reason=, details=)`.
  Organisation-targeted entries show on the organisation Audit log (`AuditLogConfig`, capability
  `view_auditlogentry`); an entry shows on a cohort's or learner's History tab when the cohort/learner is in
  its `subjects` (`subject_key`), via `HistoryPanel` + `TargetedAuditLogEntryTable`
  (`panels/audit_log/data_tables.py`). There is no organisation History tab, only the organisation Audit log.
- Actions are a closed registry: `audit_log/actions.py` `FLS_AUDIT_ACTIONS` (`AuditAction(code, label,
  describe, group)`), `validate_action` raises for an unregistered code. Today NO action covers an
  organisation edit, a logo/bio change or a messaging-config change, and the admin writes no audit entries for
  these; messaging config and organisation edits via the admin are currently unaudited.
- Vocabulary is enforced by `audit_log/tests/invariants/test_vocabulary.py`: `NOUNS` and `VERBS` sets,
  `NOUN_GROUPS` (an action's `group` must equal its noun's group, default "Other"), and webhook-event parity
  for any shared code. Nouns today: learner, cohort, cohort_membership, registration, cohort_registration,
  role, staff_member, user, course, deadline, question, mark, bulk_action, import, conversation, api_key,
  audit_log, application, extra_attempts. Verbs include `renamed`, `created`, `added`, `removed` but no
  generic "changed"/"updated"/"set". New codes (organisation, messaging_config nouns; a verb for "changed"
  or "reset") must be agreed in the glossary first (`claude_plugins/fls-dev/skills/domain-glossary/SKILL.md`,
  "Changes" section, lines ~226-270) and added to the sets in that test, `audit_log/README.md` (the code
  table), and a new group in `AUDIT_ACTION_GROUPS` if wanted. Webhook events are optional; if one is added it
  must also match label and appear in `base/webhook_event_types.py` with a sample.
- `details` convention for edits: `{"old": ..., "new": ...}` with `_describe_rename`; a describe function per
  new action renders the details line. Never log the logo bytes; log field names and old/new flag values.

## 5. Logo upload handling (summary of what is reusable)
- Storage alias `public` (bucket public, key prefix `organisations/`, overwrite semantics, `max-age=86400`);
  see `Skill(fls-dev:file-storage)` and `deployment/storage.py`. The fields already name the alias through
  a callable; moving the form changes none of this.
- The form must be multipart (`enctype`). The inline-form-in-panel upload precedent is the profile picture
  panel. `ClearableFileInput` clear checkbox maps to `""`, and `Organisation.save()` deletes the superseded
  object; a "Remove logo" control must end up calling `save()` too.
- Public bucket + overwrite at a stable key: replacing a logo of the same extension overwrites the object
  in place (cache max-age 86400 means a stale logo for up to a day, existing behaviour).
- Educator preview of the stored logo should use the same URL builders as the learner side
  (`organisation-mark.html` cotton component); check `content_engine/images.py` and `base/images.py`.
- Tests to mirror: `organisations/tests/test_validators.py`, `test_models.py` (the save sweep),
  `deployment/tests/test_storage.py`, `organisations/tests/test_admin.py::TestOrganisationAdminLogoUpload`
  (`png_bytes` fixture, `empty_inline_data`, upload with a text file, dark variant, profile logo, both
  variants together) and `TestOrganisationAdminBio`.

## 6. Other apps that touch these seams and what could break when fields leave the admin
- `hr_attributes/admin.py:95`: `OrganisationAdmin.inlines = [*OrganisationAdmin.inlines, OrganisationHRSettingsInline]`.
  Import-time wiring must keep working: `OrganisationAdmin` and its `inlines` attribute stay. The admin
  organisation page remains (name, slug, HR inline, guardian permissions tab).
- `ORGANISATION_SUMMARIES`: no contributors now. With `logo`/`bio` out and no summaries, the change page
  is name + slug (+ HR inline). `get_fields` drops the empty summaries row; tests in
  `organisations/tests/test_admin.py::TestContributedExtras` keep the seam covered.
- No `reports`/`deadlines` contribution to `OrganisationAdmin` exists (the grep of `ORGANISATION_SUMMARIES`
  / `.inlines` finds only `hr_attributes`, and `deadlines/admin.py:395` extends `CourseProgressAdmin.inlines`,
  unrelated). `reports/tests/test_admin.py` mentions organisation_admin only as a role.
- Sibling "configuration only in the admin" items that the idea's "possibly other things" might sweep up, but
  that the settled scope does not include: `deadlines` per-level deadline policy
  (`OrganisationDeadlineConfig`, `CohortDeadlineConfig`, `CohortCourseRegistrationDeadlineConfig`,
  `LearnerCourseRegistrationDeadlineConfig`, `SiteDeadlineConfig`, `CourseDeadlineConfig` in
  `deadlines/admin.py:447-520`, `docs/user_manual/admin/set-a-deadline-policy.md`), the HR registration
  rules switch (`OrganisationHRSettings.registration_rules_enabled`), `SiteMessagingConfig`
  (flags and offered roles), `registration_rules`. Flag as follow-ups, not in scope.
- The `qa_helpers` command `qa_create_admin_render_seed.py` seeds messaging config rows and admin render
  checks, and `qa_create_direct_messaging_scenario.py` seeds the messaging world; both need review.

## 7. Existing tests, fixtures and demo data to mirror or update
- Test-mirroring convention: `test_organisation/` has `mirroring_exemptions.txt`, `import_contracts.toml`
  (generated by `/ds:app_map`, per-app test import contracts; the generated contract for `messaging_policy`
  and `educator_interface` tests list allowed test-only imports, so new educator-interface tests that import
  `messaging_policy.factories` or `organisations.factories` need an allowance or a `/ds:app_map` regeneration)
  and `test_cost_ranking.md`. New source files need mirrored test files.
- Educator-interface test building blocks: `educator_interface/tests/helpers.py` and `conftest.py`
  (`organisation_admin_viewer`, `_organisation_admin_on`, `_cohort_admin_on`, role grant helpers,
  `logged_in_client`), `tests/panels/<section>/test_{config,panels,actions,instance_view}.py` for each
  section (cohort tests are the template: `tests/panels/cohort/test_actions.py` for `EditCohortAction`),
  `tests/invariants/` (`test_config_authorisation`, `test_permission_matrix`, `test_organisation_isolation`
  for cross-organisation and cohort-level isolation of any new edit action, `test_system_checks`,
  `test_panel_template_rules`, `test_reason_mixin`), `tests/interface_walk.py`, Playwright flows in
  `tests/playwright/` (`test_cohort_settings_staff_flow.py` for a settings tab, `test_section_smoke.py` which
  hits every section, `test_touch_targets.py`, `test_organisation_switcher_flow.py`).
- Messaging test building blocks: `messaging_policy/tests/messaging_world.py`, `conftest.py`, factories
  (`messaging_policy/factories.py`), resolver and policy tests, `educator_interface/tests/test_messaging.py`,
  `tests/panels/learner/test_messages.py`, `tests/playwright/test_quick_view_messaging_flow.py`.
- Demo data: `dev_tools/demo_organisations.py` and `qa_helpers/your_brand.py` set logos
  programmatically; `qa_create_direct_messaging_scenario`, `qa_create_organisation_scenarios`,
  `qa_create_educator_polish_scenario` and the `qa_create_*_scenario` commands that create educators with
  `organisation_admin` are the QA seeds. `.claude/user-docs/flows.md` flow `configure-messaging` starts at
  `/admin/freedom_ls_messaging_policy/sitemessagingconfig/` and seeds with `qa_create_direct_messaging_scenario`.
  There is `settings_dev.py` `MESSAGING_ENABLED = True` so dev shows the feature.

## 8. Documentation that mentions admin configuration of these
- `docs/product/admin-interface.md`: line 9 (organisations "given a logo ... entirely through the admin"),
  lines 39-45 ("Organisation Management": renamed, logo, profile logo, bio, "no way to manage organisations
  outside the admin"; HR settings panel; upload validation), 117-119 (messaging policy: "can be set for the
  site, an organisation, a cohort or an individual learner... course peers also for a single course
  registration"). All need rewriting to point to the educator interface.
- `docs/product/educator-interface.md`: add the new section/panels; line 201 ("Organisations are created
  in the Django admin, or by a superuser from the switcher"), access control table (lines ~141-150) and
  role descriptions.
- `docs/product/messaging.md`, `learner-experience.md` (line 282 "how its logo is uploaded" link to admin
  interface; lines 23, 53, 126, 276-278 mention logo/bio and "an administrator has given that organisation a
  logo"), `hr-attributes.md:16`, `multi-tenancy-and-isolation.md:67`, `reports.md`, `roadmap.md:175`,
  `configuration-and-extension.md:189` (`ORGANISATION_LOGO_STORAGE_ALIAS`; unchanged).
- User manual (generated by the user-docs plugin and driven in a browser):
  `docs/user_manual/admin/choose-who-learners-can-message.md` (flow `configure-messaging`, part 1 of 2, steps
  7-8 go through `/admin/.../cohortmessagingconfig/add/` and `.../learnermessagingconfig/add/`, mentions
  `Organisation messaging configs` and the "Inherit"/"delete the row" reset), `reference/about-educator-roles.md`,
  `about-custom-roles.md`, `educator/index.md`, `educator/navigate-to-the-educator-interface.md`,
  `learner/start-a-conversation.md`, `message-a-learner.md`. The wiring test
  `tests/test_user_docs_fls_wiring.py` (lines ~128-133, 464) enumerates flows and their source files, so a
  moved flow needs new `source_files`/`url_paths` front matter and the flows entry updated. A new manual page
  for configuring an organisation's logo/bio is likely (organisation-admin audience).
- Skills (the documentation is the source of truth): `claude_plugins/fls-dev/skills/educator-interface/SKILL.md`
  Placement table (add rows for the organisation section, cohort Settings messaging panel, learner Settings
  messaging panel, registration row action), `claude_plugins/fls-dev/skills/admin-interface/SKILL.md` and
  `resources/admin_interface.md` (what the admin still carries), `claude_plugins/fls-dev/skills/file-storage/SKILL.md`
  (names `Organisation.logo` as the `public` consumer; its wording on admin upload if any),
  `claude_plugins/fls-dev/skills/domain-glossary/SKILL.md` (new audit words, any rows for "organisation
  admin"/"messaging config"), `fls-dev:panel-framework` (no change expected).
- `upgrade_notes.md` for this spec (`/fls-dev:update_upgrade_notes`): the new permission and
  `sync_role_permissions`, the removal of five admin registrations and the organisation admin fields (admin
  URLs `/admin/freedom_ls_messaging_policy/{organisation,cohort,learner,learnercourseregistration,cohortcourseregistration}messagingconfig/`
  go away), and the concrete project's role overrides.

## 9. Conflicts and risks

1. Dependency direction (highest). The messaging config panels need `messaging_policy` models and the
   inherited-value helper, but `educator_interface` has no edge to `messaging_policy`, and
   `messaging_policy` has none to `educator_interface` (docs/app_structure.md; edges must be approved and the
   graph regenerated with `/ds:app_map`). The messaging policy is also swappable (`MESSAGING_POLICY`
   setting, default `LayeredMessagingPolicy`), so the educator interface should not assume the layered
   configs exist. Options: (a) accept a new `educator_interface -> messaging_policy` edge; (b) mirror the
   `ORGANISATION_SUMMARIES` pattern: a contribution seam in `educator_interface` that `messaging_policy`
   fills from its own app (in the way `hr_attributes` fills the admin), keeping `educator_interface`
   installable without it and keeping `comms` free of both; (c) `messaging_policy` ships its own panels and
   registers them. `organisations` must stay installable without `messaging_policy` and without
   `educator_interface` (it cannot import either; `organisations/forms.py` already is imported by
   `educator_interface/scoping.py`, which is the allowed direction).
2. Learner and registration "inherited value" is ambiguous. A learner may be in several cohorts and hold
   several registrations with different cohort/registration overrides; the learner's own flag, when set,
   beats all of them, but when "inherit" the effective value varies per cohort/course. The UI can show the
   organisation-level chain and list per-cohort overrides, or show the value per cohort/registration. Same for
   a cohort course registration (chain includes the learner of each member). Needs a spec decision on what
   "show the default" means at those levels. Also `learner_to_educator` at a cohort covers only cohort-role
   holders.
3. No existing permission gates organisation configuration (section 3). A new capability is a breaking
   change to role config for installs that replace `organisation_admin`, requires `sync_role_permissions`, and
   touches the permission-matrix invariant. Using the built-in `change_organisation` couples to admin object
   permissions.
4. Cohort admins hold registration change permissions but not `change_cohort`/`change_learner`. The gating of
   cohort, learner and registration messaging config needs an explicit rule for who may edit; the existing
   admin rules are "anyone with admin access", so tightening is new behaviour.
5. The audit vocabulary has no word for configuration changes (no `changed`/`updated` verb, no organisation
   or messaging-config noun); the glossary and `test_vocabulary.py` enforce a closed set. Edits via the admin
   are not audited today, so moving them into the interface adds an audit trail that did not exist; the log
   must not hold file bytes. A cohort or learner edit must put the cohort/learner in `subjects` so it shows on
   their History tab; an organisation edit shows only on the organisation Audit log (no organisation History).
6. Name collision: learner "Messages" tab (conversations) vs messaging configuration; also "messaging
   configuration" appears on the cohort Settings tab beside Name, Staff and Status (a Settings tab "holds only
   actions that have no home beside the thing they change", per the educator-interface skill, so a messaging
   panel there is acceptable but should be named distinctly).
7. Unfold widgets in forms: `LineBreakNormalisingTextarea` extends `UnfoldAdminTextareaWidget` and
   `OfferedEducatorRolesField` uses `UnfoldAdminCheckboxSelectMultipleWidget`; neither should be reused in a
   panel. The line-break normalisation behaviour must be preserved with a plain widget.
8. File upload through the panel framework: multipart forms and the HTMX swap that would drop a chosen file on
   a panel refresh (the profile picture panel works around this with out-of-band swaps; do not fire a
   refresh event that re-renders an upload form that holds a pending file). The 422 convention for
   validation errors applies, including the validators' messages (`INVALID_IMAGE_MESSAGE`).
9. Default organisation: `is_default` organisations exist per site and are "never named" on learner
   surfaces, but their logo/bio is configurable; an organisation switcher shows them. No special handling
   is needed, but the spec should say whether the default organisation's settings are editable (the admin
   allows it today).
10. Writes outside a request: creating a `...MessagingConfig` row from the panel inside a request is fine
    (site is filled from the request) but any helper shared with background code must pass `site`
    explicitly via `_base_manager` as `signals.py` does. "Use default" semantics: set the flag to `inherit`
    (keep the row) versus delete the row when all flags inherit; both resolve identically today (a missing row
    = all-inherit), but the registration-restart signal copies a row's value, and deleting a row loses
    `created_at`; pick one and test.
11. `Organisation.name` stays in the admin and the unique name/slug constraints remain there; the educator
    form for logo/bio must not accept `name`, and must leave `site` un-excluded only as the admin form did
    (`constraint_fields = ("site",)` is needed only if name is validated).
12. Tests that currently exercise removed admin behaviour must move, not vanish
    (`organisations/tests/test_admin.py` logo and bio classes; `messaging_policy/tests/test_admin.py` owner-
    and registration-level groups; `messaging_policy/tests/playwright/test_admin_changelist_mobile.py`),
    and the user-manual flow `configure-messaging` and its wiring test break until updated.
13. Resolve the existing unaddressed `@claude` comment in `organisations/admin.py` is NOT part of this work
    and must not be deleted.

## 10. Open questions for the spec (not decided by the settled scope)
- Does `SiteMessagingConfig` (site flags and `offered_educator_roles`) stay in the admin? Presumably yes
  (site-level, not an organisation admin concern), which also keeps the admin as the only place to set the
  level the educator pages inherit from. The idea says "inherited from the Site or above", so the educator UI
  only reads the site layer.
- Which capability gates each level (organisation, cohort, learner, registration), and whether cohort admins
  can edit their own cohort's messaging.
- Whether `offered_educator_roles` should be overridable per organisation (it exists only on the site today;
  the settled scope lists flags only, so no).
- Whether the messaging configuration panels are hidden when `MESSAGING_ENABLED` is False or the configured
  `MESSAGING_POLICY` is not `LayeredMessagingPolicy`.
- Whether `OrganisationHRSettings.registration_rules_enabled` and the deadline policy configs move in this
  spec ("possibly other things" in the idea); the settled scope excludes them.

status: ok
