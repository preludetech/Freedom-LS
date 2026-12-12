# Research: prior art for organisation configuration in the educator interface

Scope: what this repo and other products have already done. Paths are relative to the repo root. Searches covered `spec_dd/3. done/`, `spec_dd/1. next/`, `docs/` and the current code in `freedom_ls/organisations/admin.py`. I did not run `git log` (no shell in this run).

## 1. Here: what the repo already decided

### 1.1 Nothing has tried this move yet

No earlier spec moved organisation configuration, messaging config or logos out of the admin. The nearest work is below. This spec is the first to build an inherited-default / override / reset UI.

### 1.2 Messaging policy (done: `3. done/2026-10-10_08:57_user-communication-3-messaging-policy`)

What exists:
- Six models in `freedom_ls/messaging_policy`: `SiteMessagingConfig`, `OrganisationMessagingConfig`, `CohortMessagingConfig`, `LearnerMessagingConfig`, `LearnerCourseRegistrationMessagingConfig`, `CohortCourseRegistrationMessagingConfig`.
- Each flag is a three-state `MessagingFlag` (`inherit`, `open`, `closed`) in the abstract `MessagingFlags` (`learner_to_educator`, `learner_to_cohort_peer`, `learner_to_course_peer`). The two registration models carry only `learner_to_course_peer`.
- A missing row behaves exactly like an all-`inherit` row.
- Below the site, each model is OneToOne to its owner (`related_name="messaging_config"` on Organisation).
- Chain, most specific first: learner, registration or cohort, organisation, site, settings default (`MESSAGING_DEFAULT_FLAGS`).
- The resolver returns `ResolvedFlag(value, source)`, so the source layer of an inherited value is already computed. This is what a "show the inherited value, and where it comes from" UI needs.
- `SiteMessagingConfig.offered_educator_roles` is a JSONField: `None` means use `MESSAGING_OFFERED_EDUCATOR_ROLES`, `[]` offers nobody. It exists for the site only.
- Checks: `freedom_ls_messaging_policy.E001`, `E002`, `W001` (stored role key missing from role config).

Decisions and deferrals:
- The spec put "any screen beyond the Django admin, including a 'why' screen and an educator-interface editor" **out of scope**. Specs 4 and 5 built the inbox and composer, not an editor. So the editor was deferred, never built.
- Decision 1: an educator can always start a conversation with their own learners, with no flag. This means the learner-to-educator flag never restricts educators. The UI copy must not suggest it does.
- Decision 2: `is_superuser` grants no messaging rights, which matters because the answers say superusers will use the educator interface like everyone else.
- Decision 3: colleagues share an organisation.
- The doc `docs/user_manual/admin/choose-who-learners-can-message.md` (audience: admin) is the only manual page for this and describes the admin flow in eight steps (site, then cohort, then learner). It is written from `/admin/freedom_ls_messaging_policy/...` URLs, so it must be rewritten or replaced when the admin models go. It also documents these user-facing behaviours that the new UI must keep:
  - Inherit means "no decision at this level, use the next".
  - A cohort's learner-to-educator flag covers educators holding a role on that cohort, and organisation and site admins skip the cohort level.
  - Learner-to-course-peer can also be set per course registration.
  - "Offered educator roles" is site-only. "Use the settings default" and "tick roles" cannot be combined, and an empty selection is distinct from the default.
  - Delete the row or set Inherit to go back.

QA lessons (`qa_report.md` of that spec):
- B1: the offered-roles checkboxes rendered as unstyled native inputs with 17px rows on mobile and tablet. Fixed with Unfold's `UnfoldAdminCheckboxSelectMultipleWidget`. In the educator interface the equivalent is a styled checkbox group with 24px or taller tap targets. `test_touch_targets.py` already exists under `educator_interface/tests/playwright`.
- Duplicate rows are refused by the OneToOne constraint ("... with this Learner already exists"). A form that creates a row on first override must use get-or-create, or a form that is bound to the existing row.
- A leftover row can block deletes because of a protected `CourseProgress`. Deleting a registration cascades its messaging config.
- Field order was inconsistent between owner-first and flag-first forms. Settle one order.
- Unresolved at that time: none. The messaging admin QA passed.

### 1.3 Organisations (done: `3. done/2026-08-21_09:09_organisations`)

- `1. spec.md` section 8.1: "Organisation CRUD is admin-only: create, rename, upload a logo, assign staff. No delete and no merge." `has_delete_permission` returns False. This is where `GuardedSiteAwareModelAdmin` came from (unfold plus guardian).
- The outstanding `@claude` comment in `OrganisationAdmin` (guardian and unfold pairing check) is still open in `freedom_ls/organisations/admin.py`. It must not be deleted. The spec `remove-unnecessary-admin-panel-functionality` already moved a similar comment from `CohortAdmin` to `OrganisationAdmin`. If the spec leaves `OrganisationAdmin` with only `name` and `slug` and no object-permission page use, the comment stays until someone does the manual check.
- The organisation logo must stay "visually subordinate" to the site logo (spec section on learner display; QA 7.1 in `3. frontend_qa.md` flagged one place where the organisation logo got more prominence than wanted). The same rule applies to any logo preview in the new UI.
- Roadmap (`docs/product/roadmap.md`, Organisation Deferrals): no per-organisation domain, colours or theme, and no organisation branding in emails or certificates. The report cover uses name and logo only, with no strapline field. So the new UI should not promise theming.

### 1.4 Logo storage (done: `3. done/2026-08-27_12:32_prod_bucket_setup`)

- Logos live on the `public` storage alias (`ORGANISATION_LOGO_STORAGE_ALIAS`, setting listed in `changed_settings`). Upload path is `organisations/{instance.pk}{ext}`, overwrite on the same key (`organisation_logo_upload_to`, `validators.py`). `research_public_vs_signed_logos.md` concludes the public bucket for logos is conventional, and a leaked URL discloses nothing sensitive.
- Section 12 of the spec records a decision: the admin shows a `Currently:` link via `ClearableFileInput` against `.url`, and this is intentional. A new educator-interface form needs the same preview (an `<img>` against `.url`) and must use the same alias without a second code path. The spec for `multi-step-course-applications-7-upload-requirements` calls the org logo "the counter-example in the `file-storage` skill", so read `Skill file-storage` before designing the upload field.
- "Overwrite on the same key" means a replaced logo may be cached at the CDN with a long `Cache-Control`. A user who replaces a logo and still sees the old one is a likely QA finding. Cache behaviour was reasoned about in the research file but I did not find a QA that tested replacement.
- The spec says `prod_bucket_setup` QA "Part C. Organisation logo" passed in the admin. There is no QA of a logo in the educator interface.

### 1.5 Removing things from the admin (done: `3. done/2026-11-25_14:36_remove-unnecessary-admin-panel-functionality`)

This is the nearest precedent for the "remove from admin" half of the idea. Pattern and lessons:
- It deleted registrations rather than `admin.site.unregister` (unregister is for third-party models). It said "no setting to turn the removed admins back on".
- "No replacement screen for anything that was admin-only" was an explicit choice there, and it left gaps (HR attribute editing, deadline overrides, pause and extend). The roadmap now lists those gaps as open ("not available anywhere until educator-interface screens exist"). Lesson: removing before the replacement is live creates a capability hole that lasts for months. For this spec, ship the educator screen and remove the admin entries in the same change.
- It broke dependent code in several apps: `autocomplete_fields` pointing at removed admins failed `admin.E039` and `E040` at startup, and seams such as `ORGANISATION_SUMMARIES`, `OrganisationAdmin.inlines` and `LEARNER_SUMMARIES` needed repair. The spec explicitly kept `ORGANISATION_SUMMARIES` and `OrganisationAdmin.inlines` as extension points, and `hr_attributes` still adds `OrganisationHRSettingsInline`. The messaging admins' autocomplete on the owner fields (`cohort`, `learner`, `registration`) was repaired with email-based pickers in `learner_management/admin_forms.py`. Removing the messaging admins removes the need for those pickers, so check what else imports them (`deadlines`, `course_interest`, `registration_rules`).
- Needed an upgrade-notes entry listing removed admin URL names and "capabilities that leave the admin with no replacement". This spec will need the same, plus a note that stored data and migrations are unchanged.
- It included a parametrised test asserting `admin.site.is_registered(Model)` is False for each removed model, and a test that `run_checks()` returns no `admin.*` error. Reuse both.
- Docs it required updating: `docs/product/admin-interface.md`, `claude_plugins/fls-dev/resources/admin_interface.md`, the `admin-interface` skill, product docs and screenshots. Here, also `docs/user_manual/admin/choose-who-learners-can-message.md` and any manual page showing the organisation admin form.

### 1.6 Educator-interface edit forms and settings tabs (done: `3. done/2026-10-11_06:57_educator-interface-6-cohort-administration`)

Precedent for the new screens:
- Create and edit run in a dialog (HTMX, 422 on validation errors with "1 field to fix" and a per-field message). Footer: Cancel, Save and add another, Save. Rename updates heading and title without reload.
- A Settings tab exists on the cohort page, visible only to organisation admins and site admins. A cohort admin cannot see it, `__tabs/settings` returns 404 and `__actions/deactivate` returns 403. Permission names: `change_cohort`, `delete_cohort`, and so on, checked with `can()`.
- Stale-page handling: an action against an inactive cohort answers with an "inactive" fragment and changes nothing. The same stale-tab problem applies to a settings form open while someone else changes a default. The fragment wording ("to edit it" shown even for register) was flagged as slightly wrong.
- QA findings to avoid repeating:
  - B1 (unresolved at close): nameless learners render a bare "-" with no link. Anything that lists owners (cohorts, learners) in an override list must give blank-named rows a usable label (email) or the same bug appears.
  - Touch targets under 44px on mobile (Filter, Sort 35px, Unregister 38px).
  - Destructive-ish confirm buttons (`btn-secondary`) have the same weight as Cancel. A "Reset to default" control is non-destructive in data terms but changes behaviour, so decide its weight deliberately.
  - Header action clicked on a non-default tab lands on Overview.
  - The Educators card uppercases emails because of label styling.
- Cohort admin's Settings tab exists on the cohort page already, so cohort messaging config can sit as a section there rather than a separate screen. This is a suggestion from the existing structure, not a prior decision.
- `educator_interface/tests/invariants/test_config_authorisation.py`, `test_permission_matrix.py` and `test_organisation_isolation.py` exist. A new screen's permissions and cross-organisation isolation must be added to them. The messaging-policy spec already required messaging config permissions to be in the permission matrix.

### 1.7 Related items in `1. next/` and docs

- `user-manual-bugs-open-a-cohort-report-2026-12-09-upstream/idea.md`: the organisation switcher in the educator interface shows initials rather than the organisation logo. The framework's `ScopeOption` carries no logo, and First Class LMS shadows `scope_switcher.html` with a `scope_logo` tag as a workaround. If this spec makes logos editable in the educator interface, this bug becomes visible to the people who just uploaded the logo, and the logo now has a place to show. It spans the extracted `django-panel-framework` package, so it follows `Skill(xpkg:extracted-packages)`. Whether it is in scope is a question for the spec.
- `corporate-job-course-recommendations-4-educator-interface-screens/idea.md`: "the organisation switch (a per-organisation setting) stays in the Django admin unless the spec finds it belongs on an organisation settings screen." This is another candidate for an organisation settings screen, and shows an organisation settings screen has been wanted but never built. Coordinate so one screen is shared.
- `docs/product/roadmap.md`: "Educator-interface screens for the attribute lists and the rules; both are Django admin only" (registration rules and HR attributes). `OrganisationHRSettingsInline` is another organisation-level setting that is admin-only and not named in the answers. Not in this spec's scope per the answers, but the new screen should leave room for it.
- `docs/product/roadmap.md` also states the audit log does not record "records edited directly in the Django admin". Moving settings into the educator interface means they can be audited (there is an audit log panel, `panels/audit_log`). The idea does not say whether setting changes should be logged. Worth asking.
- `deadlines-6-educator-management/idea.md` lists an open question about how an override is recorded and "whether it follows later edits" (to the parent). That is the same override-versus-inherit question. The answers here chose per-setting inherit with later parent changes still flowing through, which is what the messaging resolver already does, so no data migration or copy-on-override is needed.
- `docs/product/educator-interface.md` and `docs/product/admin-interface.md` (line 9: organisations "are created, renamed, and given a logo ... entirely through the admin") and line 119 (messaging settings in admin) will go stale.

### 1.8 Known issues that touch this work

- B1 nameless learner link bug (educator-interface-6 QA, unresolved).
- Organisation switcher shows initials rather than logos (open idea above).
- The offered-roles checkbox styling bug was fixed in the admin only.
- The `@claude` guardian and unfold pairing check on `OrganisationAdmin` is still open.
- `Cohort.is_active` (educator-interface-6) decides whether an inactive cohort still links peers. The messaging-policy spec noted an agreement test for this. A cohort-level override form for an inactive cohort should follow the stale-page pattern.

## 2. Elsewhere: moving admin configuration to tenant self-service

I searched narrowly. Findings are thin and some are negative. I could not confirm a documented "reset to default" UI in any of these products.

- **Canvas (Instructure)**: branding is set at the account level and sub-accounts and courses inherit it by default. An admin must switch on sub-account theme editing ("Let sub-accounts use the Theme Editor to customize their own branding"), after which a sub-account's Themes link appears. Anything a sub-account does not set keeps following the parent. What happened: users report confusion about which layer is in effect and about leftover parent branding after deleting a sub-account's CSS. A community idea asks for a "lock/unlock or use default" control across settings to cut configuration time, which implies the product lacks a per-setting reset. Lesson for FLS: show the effective value and its source layer next to each setting, and give an explicit per-setting reset. FLS's `ResolvedFlag(value, source)` already supplies the source.
  - https://community.canvaslms.com/t5/Canvas-Question-Forum/Canvas-Theme-Inheritance/m-p/483551
  - https://community.canvaslms.com/t5/Canvas-Question-Forum/Do-sub-account-themes-override-account-themes/td-p/596599
  - https://community.canvaslms.com/t5/Canvas-Themes/Bring-account-settings-inheritance-into-parity-with-feature/idi-p/552893
- **Moodle**: its permissions use Inherit, Allow, Prevent and Prohibit, with lower contexts overriding higher ones except Prohibit, which cannot be overridden lower down. Admin-set activity defaults can be "locked", and the docs warn that locking does not rewrite existing settings, only new ones. Lesson: a three-state value with an explicit Inherit is the established pattern (FLS's messaging flags already match it). If FLS later wants a site-level "locked" value, say what happens to existing overrides. The answers here do not include locking, so this is out of scope.
  - https://docs.moodle.org/en/Override_permissions
  - https://docs.moodle.org/30/en/Development:Admin_settings
- **Microsoft Intune (education settings inheritance)**: inheritance flows from parent groups to subgroups, and to override you go directly to the subgroup. The settings catalog uses "Not configured" (the minus control) as the way to stop setting a value. A forum thread notes that some settings do not revert to the original value when removed from a profile. Lesson: "reset" must mean "stop overriding and return to inheriting", never "write the current default value into the row", otherwise later parent changes stop reaching it, which the answers explicitly forbid.
  - https://learn.microsoft.com/en-us/intune-education/settings-inheritance
  - https://learn.microsoft.com/en-us/intune/device-configuration/settings-catalog/

Search gaps: web search did not surface postmortems of products that moved Django-admin-style configuration to tenant UIs, or data on support load before and after. I did not find evidence either way, so treat the above as pattern references, not outcomes.

## 3. Lessons to carry into the spec

1. Ship the educator screens and the admin removals together. The earlier admin removal left gaps still listed on the roadmap.
2. Reuse the resolver's `ResolvedFlag.source` to render "inherited from: Site" next to each value. Reset means delete the override (set `inherit`), not copy the default.
3. A missing row equals all-`inherit`. Decide whether Reset on the last non-inherit flag deletes the row or leaves an all-`inherit` row, and make the form use get-or-create to avoid the OneToOne duplicate error.
4. `offered_educator_roles` is site-only and has a three-way state (default, list, empty). The answers say messaging moves to the educator interface at all levels. Whether the site-level row moves too, and whether the roles list is editable by an organisation admin, is not settled. A site row affects every organisation, so edit rights need a decision (it must not be editable by an organisation admin).
5. Removing the messaging admins and the organisation fields must be paired with: the `is_registered` False test, a `run_checks` test, docs and manual page updates (the `choose-who-learners-can-message` page and any screenshots), and upgrade notes.
6. Reuse the cohort dialog pattern: HTMX form, 422 on error, stale-page fragment, `can()` permission checks, hidden tab or 404 for people without rights, and entries in the permission matrix and isolation invariant tests.
7. Logo upload: use the `public` alias and the existing `organisation_logo_upload_to`. Show a preview. Expect cache lag on replace because of same-key overwrite. Cover "clear logo" and the dark-background variant. Keep the logo visually subordinate where it is shown.
8. Give blank-named learners and owners a usable label in override lists, to avoid the B1 repeat.
9. Check the touch-target rule for any checkbox group or toggle.
10. Open questions to put to the user: audit-log entries for setting changes; whether the organisation switcher logo bug is in scope; whether `OrganisationHRSettings` and the corporate-recommendations organisation switch should share the new screen; who may edit organisation-level, cohort-level and learner-level messaging (the permission names and roles); and what a superuser sees in the admin for `OrganisationAdmin` once only `name` is left.

status: ok
