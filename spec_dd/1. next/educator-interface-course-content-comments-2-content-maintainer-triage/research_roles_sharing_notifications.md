# Research: roles, course sharing, triage owner, notifications, audit log

Codebase research for the content comments idea. Paths are under the repo root.

## 1. Educator roles and permissions today

- **Role definitions** are in `freedom_ls/role_based_permissions/roles.py` (`BASE_ROLES`). Educator-side roles:
  - `site_admin` (SCOPE_SITE, l.16): every permission below, plus the `assign_*` permissions for each role.
  - `organisation_admin` (l.110), `cohort_admin` (l.64), `cohort_viewer` (l.93): the staff roles (all SCOPE_OBJECT).
  - `organisation_staff_viewer` (l.154), `organisation_staff_roles_viewer` (l.163): see staff only.
  - `question_bank_viewer` (l.175): `view_course_questions` only.
  - `mark_moderator` (l.182): `moderate_quiz_marks`, `view_course_questions`, `view_cohort`, `view_learner`.
  - `system_admin` (SCOPE_SYSTEM, l.199), `learner` and `observer` have empty permission sets.
- **No course-scoped role exists.** There is no "course staff", and `ObjectRoleAssignment` targets are Organisation and Cohort (`can()` raises `TypeError` for any other scope: `learner_management/capabilities.py:92-106`).
- **Grant models** are in `role_based_permissions/models.py`:
  - `SystemRoleAssignment` (l.9).
  - `SiteRoleAssignment` (l.47; unique per user, site and role).
  - `ObjectRoleAssignment` (l.83; generic FK `content_type` + `object_id`, `assigned_by`, `is_active`). It carries the `assign_*` permissions (l.120-140).
- **Checks:**
  - `can(user, capability, scope)` and `can_on_any` (`learner_management/capabilities.py`, `queries.py`).
  - Single-purpose wrappers such as `can_view_course_questions(user, organisation)` (`capabilities.py:300`), which asks the organisation itself so a cohort-level grant never passes.
  - `roles_granting(capability, site)` (l.61) maps a permission to role keys.
  - Panel framework `has_capability` (`educator_interface/panels/common/request.py:71`).
  - `is_site_level_admin` (`learner_management/role_assignment.py:78`) is a superuser or an active site_admin.
- **Who enters the educator interface:** `organisations_accessible_to` (`learner_management/queries.py:681`). That means an organisation-level role with `view_organisation`, `view_organisation_staff` or `view_cohort`, a cohort-level `view_cohort` grant, or a site-level role with `view_organisation` or `view_cohort`.
- **Who sees the Courses section:** `CourseConfig` (`panels/course/config.py:27`) declares no `view_capability`. `OrganisationSectionConfig.is_visible` (`request.py:89`) therefore shows it to anyone who holds `view_cohort` somewhere in the organisation. `authorise_instance` (config.py:37) requires the course to be in `courses_visible_to(user, organisation)` (`queries.py:836`).
  - So **any educator who works with cohorts** (cohort viewer or above) can read a course's outline and previews.
  - A quiz's questions need `question_bank_viewer` (`content_preview.py:352`; skill: "Needs permission" button).
- **In-progress spec** `spec_dd/2. in progress/bugs-noticed-while-onboarding-1-staff-roles/idea.md`:
  - It replaces four staff dialogs with one Edit roles dialog.
  - It states "New roles, and changes to what a role permits" are out of scope.
  - So it adds no content-maintainer role and does not conflict, but it touches the Staff screens where any new role would be granted.
  - A new role must appear in its checkbox list, with a matching `assign_*` permission.

## 2. Course ownership and course shares

- `Course.organisations` (`content_engine/models/courses.py:213`, M2M to `Organisation`, related_name `courses`) is the **owning organisation** set. The comment says "Empty means the course is not an organisation course and `audience` has no effect". A course may have several owners.
- `Course.shared_with` (l.219, related_name `shared_courses`) is the **course share**. It is a plain M2M, not a model. An owning organisation lists another in `shared_with:` in course.md. `content_save` writes it (`management/commands/content_save.py:873-925`), and the schema rejects it on a non-organisation course or for an owner (`schema.py:546-567`).
- **How a sharing organisation's educators see the course:**
  - `available_to_organisation_expression` (`learner_management/queries.py:453`) = no owner, or the organisation owns it, or it is shared with it. `is_course_available_to_organisation` (l.485) is the single-course form.
  - `courses_visible_to` (l.836) adds that to the educator course list, restricted to published courses unless held through a registration.
  - They "list, preview and register for it as the owners' do" (models l.216-218).
- **Display:** `Course` has one label helper that writes "<title> (<owner>)" or "Shared by <owner>" (educator-interface skill, "Course names").
- **Consequence for comments:** a course is **not** single-organisation. Several organisations' educators can read one `Course` row, and an educator in a sharing organisation has no ownership. A comment keyed to the course and child (not an organisation) is naturally visible to all of them. Narrowing it to the commenter's organisation would be an added rule.
- **A course with no owning organisation** is available to every organisation, so every educator on the site can read it. No organisation then "owns" it for triage.

## 3. Candidates for who triages

| Candidate | What exists | What would need adding | Scope |
| --- | --- | --- | --- |
| (a) New "content maintainer" permission or role | The role machinery: a `Role` in `BASE_ROLES`, a custom permission, an `assign_*` permission (as `question_bank_viewer` and `mark_moderator` did), a data migration, and a spot on the Edit roles dialog. The mark_moderator role is the nearest precedent: an organisation-scoped role with its own capability, checked through `_can_on_organisation`. | The role, its `assign_*` permission, the capability wrapper, and a decision on how an organisation-scoped grant reaches a course that several organisations share. | Per organisation (`ObjectRoleAssignment` on an Organisation) or per site (`SiteRoleAssignment`). **Not per course**: nothing in `can()` scopes to a course. |
| (b) Course staff of the owning organisation | **Nothing.** There is no course staff role or course-level assignment. The nearest is `organisation_admin` of an owner (`Course.organisations`). | Either reuse `organisation_admin` of any owning organisation (a query over `Course.organisations`, no new role), or add a course-scoped role (new `can()` scope kind). Does not work for a course with no owning organisation. | Per owning organisation. A shared course gets triaged by the owners, not the sharers. |
| (c) Site staff / site_admin only | `site_admin` (site-wide), `is_site_level_admin`, and the "site-level entries" precedent in the Audit log (`panels/audit_log/scope.py`, `sees_site_level_entries`). | Only a capability, or a reuse of `is_site_level_admin`. Smallest change. | Per site. The one fit for a course with no owning organisation. |

- **Authors are not FLS users.** They write markdown in a git repo, so triage in FLS is for whoever reads the list, and the fix happens outside FLS.
- **Is there a site-wide educator page?** No. The educator interface is entirely organisation-scoped: URLs are `organisations/<slug>/<path>` (`educator_interface/urls.py:59`), the `EDUCATOR_SCOPE` is `Organisation` (`scoping.py:76`), and every section extends `OrganisationSectionConfig` (`request.py:61`). `interface_root` only redirects to an organisation.
  - The only site-spanning logic is data-level: a site-level admin's Audit log lists site-wide entries inside each organisation's log.
  - A cross-course triage list would sit in the organisation interface, as a new section or a Courses tab. For an organisation it would show comments on courses `courses_visible_to` that organisation. A site-wide view across organisations would be a new kind of page.

## 4. Notifications (skill `claude_plugins/fls-dev/skills/notifications/SKILL.md`)

- **Default:** "Adding a notification should be harder than adding a feature. Default to **no**." (l.11)
- **Test** (l.16-35): raise one only if someone else caused it, or it is a reminder the user would thank us for. All of these must also hold: the user is not the actor, the user cannot already see it, it needs the user or matters to them, and they would thank us.
- **Comment added by educator A, recipients are the maintainers:**
  - The actor is another person, which passes test 1.
  - The test "can't already see it" is met only if there is no triage list with its own unread indicator. A new list can hold the indicator, and the skill says "If the thing has its own unread indicator..., the indicator is the notification" (l.73-75).
  - Educators see each other's comments and have no duty to act. The recipient set (maintainers) is undefined while the triager role is open.
  - **Verdict: no notification by default.** The triage list is the signal. If one is later wanted, it would be a rollup (`rollup=True`, one unread row per target, as `deadline.learners_missed`, l.76-82), not a row per comment.
- **Comment resolved or reopened, recipient is the commenter:**
  - The commenter did not cause it and may not be looking, so test 1 passes in principle.
  - But the skill's own bar is "They'd thank us for it" and "needs the user or matters to them". An educator flagging a typo in a reading gets no action to take, and the fix may land weeks later. The resolve note shows beside the comment, which the educator can already see (l.30-32).
  - **Verdict: no by default; the commenter-only case is arguable but low value.** If built, it would not apply when the resolver is the commenter ("The user is not the actor", l.26).
- **If the spec still wants one, the API:**
  - `raise_notification(user=, category=, target=, site_id=, data={...})` in `freedom_ls/comms/notify.py:27`. It validates the category and placeholders synchronously and writes on commit.
  - `mark_notifications_read(user=, target=, site_id=)` (l.107).
  - Categories are `NotificationCategory(key, label, icon, message, url_builder, colour=None, rollup=False)` in `freedom_ls/base/notification_categories.py:28`, listed in `FLS_NOTIFICATION_CATEGORIES` (l.40).
  - Educator-facing examples: `deadline.learners_missed` (rollup, url_builder `educator_interface.notification_urls.missed_deadlines_url`) and `bulk_action.finished`.
  - A comment category would need a `url_builder` in `educator_interface/notification_urls.py`. Per the educator-interface skill ("Notification links") a link appears only in an organisation whose learners it counts, so one about another organisation's course carries no link.
  - The spec would answer the five checklist questions (skill l.84-92): actor, what the recipient sees without it, what they do with it, frequency, email urgency.

## 5. Audit log

- The audit log records changes to the system by educators and admins. `record_entry(action=, actor=, target=, target_label=, organisation=, reason=, details=)` (`freedom_ls/audit_log/README.md:9-30`), called inside the `transaction.atomic()` of the change, only when state changed.
- Actions are `noun.verb` codes, one string shared with webhook event types (domain-glossary, "Changes"). They are registered in `freedom_ls/audit_log/actions.py` and listed in `audit_log/README.md`. `test_vocabulary.py` fails a code outside the vocabulary.
- **Reads** are logged only where "worth auditing": `question.viewed`, `conversation.viewed` (glossary l.255).
- **Applying the convention:**
  - Adding, resolving and reopening a comment are educator changes to FLS state. The comparable educator-initiated writes (role assigned, registration added, deadline extended, mark moderated, organisation changed) all write entries.
  - But a content comment is a note on read-only content, not a change to a learner, cohort, registration or access. Nothing in the convention requires logging annotations, and it records no entry for a conversation message.
  - **Judgement for the spec:** resolve and reopen carry a reason (the "short note"), and `record_entry` takes a `reason`, so they fit. A new comment fits less well.
  - If logged, the verbs would be `created` (standalone object), `resolved`/`reopened` (new verbs, which must be added to the glossary verb table) and a noun such as `content_comment` (also new). The entry's `organisation` needs picking: the commenter's own organisation, since a course can have several or none.
- Whichever is chosen, an entry must name an organisation or be site-level, and the log is organisation-scoped (see the educator-interface skill, "Audit log and History tables").

## Summary for the idea

- No role exists for triage and no course-scoped role exists. Smallest paths are (c), reusing site_admin, or (a), a new organisation-scoped permission like `view_course_questions`.
- Option (b) has no existing role, and only half-works because a course may have no owners or several.
- The educator interface is organisation-scoped only. A triage list lives in an organisation section, not on a site-wide page.
- Notifications: the skill says no by default, and the triage list serves as the signal.
- Audit log: there is a case for logging resolve and reopen, and a weaker one for adding. It needs new glossary verbs and nouns.

status: ok
