# Educator interface help inventory

Sources: `claude_plugins/fls-dev/skills/educator-interface/SKILL.md`, and the code under
`freedom_ls/educator_interface/` read on 2026-12-07. Paths are relative to that directory unless
they start with `freedom_ls/`.

Framework note: no `Column` help or header-help option turned up in the repo (a grep for
`help_text`, `header_help` and `info_text` in `freedom_ls/panel_framework` finds nothing). I did
not read the installed `panel_framework/tables.py`: a grep of the `.venv` path I guessed returned
nothing, so whether the installed `Column` takes a help argument is unchecked. The panel-framework
skill says "help lives in a dialog the page opens, or in the docs" for list pages. The spec needs
a header-help feature on `Column`, which is the `django-panel-framework` package. That work
follows `Skill(xpkg:extracted-packages)`.

## 1. Owner's list

### 1a. Staff table (Staff section, org-wide list)

Code: `panels/staff/data_tables.py::StaffDataTable.get_columns`. It has four columns: "Staff
member", "Roles", "Role actions", "Staff member actions". The table is cards-when-narrow, so
card help must also be reachable (`partials/staff_card.html`).

| # | Element | Concept | Code | Data-table column | Educator could misread | Consequence already shown? |
|---|---|---|---|---|---|---|
| S1 | Action button "Add role" | Gives an existing staff member one more role, org-wide or on chosen cohorts. Opens a dialog at the role step. | `panels/staff/actions.py::AddRoleAction`, cell `data-table-cells/staff_member_actions.html` | "Staff member actions" (shares with S2) | Looks like it edits the role on that line, but it sits in the person-level column, not the Role actions column. "Role" vs "scope" (organisation or cohort) is unexplained. | Partly. The dialog's role cards show each role's description, plus the note "You can only give roles at or below your own." (`_role_note`). A confirm step lists scope, and before/after entries. |
| S2 | Action button "Deactivate staff member" (and "Reactivate staff member") | Turns off the person's `StaffMember` row in this organisation. Roles are kept but dormant. Not offered on your own row or a site-level admin's. | `StaffMemberStateAction`, `DeactivateStaffMemberAction`, `ReactivateStaffMemberAction`; cell `staff_member_actions.html`; dialog `modal/deactivate_staff_member_confirmation.html` | "Staff member actions" (shares with S1) | Reads like "remove roles", or like deactivating their whole account. In fact it only affects this organisation and keeps roles. A missing button on your own row looks like a bug. | Yes, in the confirm dialog: "They keep their roles but can do nothing in {org} until reactivated." plus a last-organisation-admin warning (site-level grantors only). Hint text and a reason field come from `EducatorReasonMixin`. The missing-button rule is not explained anywhere. |
| S3 | Action button "Deactivate role" | Takes one role entry off the person, on the organisation or on every cohort in your reach. Cohorts outside your reach keep the role. | `DeactivateRoleAction` (`StaffRoleAction`), cell `staff_role_actions.html` and `partials/staff_role_buttons.html`, dialog `modal/deactivate_role_confirmation.html` | "Role actions" (shares with S4: one line per role) | Confused with S2: "Deactivate role" removes one role, and the person stays active. Per-line alignment with the "Roles" column is easy to miss. A role on cohorts partly outside your reach only partly goes. | Yes, in the dialog: it names the role description and scope, the cohorts that stay, and what they keep. Per the skill, the dialog states the description and scope "and nothing more". |
| S4 | Action button "Change cohorts" | Adds and removes cohorts for one cohort-role entry in one step. | `ChangeCohortsAction`, same cell and partial | "Role actions" (shares with S3) | Not in the owner's list, but it is the second button in the same column, so one header help for "Role actions" covers S3 and S4. | Yes: a confirm step lists the cohorts added and removed. |
| S5 | Column headers "Role actions" and "Staff member actions" | The pair splits per-role buttons from per-person buttons. | `StaffDataTable.get_columns` | n/a (these are the headers) | The split is not obvious. Both headers read as generic "actions". | No. Nothing on the page says which column acts on what. |

Two header helps would cover S1 to S4: "Staff member actions" for S1 and S2, "Role actions" for S3 and
S4. The "Roles" column could carry the scope and role-vs-staff-member explanation (organisation
role or cohort role: see item O1).

### 1b. "Other educator conversations" panel (learner instance page, Messages tab)

| # | Element | Concept | Code | Data-table column | Educator could misread | Consequence already shown? |
|---|---|---|---|---|---|---|
| C1 | Panel heading "Other educator conversations" | Oversight: the learner's conversations with other educators, which the viewer may read but not reply to. Each row opens read-only. | `panels/learner/messages.py::LearnerOtherConversationsPanel`, `title = "Other educator conversations"`, template `templates/educator_interface/panels/learner_other_conversations.html`, row action `ViewConversationAction` | No. It is a `Panel` with a `<ul>`, not a data table. Help goes in the panel title area, so it needs a title-area slot rather than a column header. | An educator may think they can reply, or that the learner can see that the other educators' messages were read (view recording is not stated). They may not know why the panel appears for some viewers only (it needs oversight permission and `MESSAGING_ENABLED`). | No hint text. The only copy is the empty state "No other educator conversations." Opening a row uses `modal/conversation_oversight.html` (not read). The panel sits beside the educator's own "Messages" panel (`LearnerMessagesPanel`) in `LearnerMessagesStack`. |

### 1c. Learner management buttons

There is no actions column on the Learners list (`panels/learner/data_tables.py::LearnerDataTable`
has Learner, Status, Cohorts, Courses and Last active). Learner buttons live on the learner's
instance page and in bulk actions.

| # | Element | Concept | Code | Data-table column | Educator could misread | Consequence already shown? |
|---|---|---|---|---|---|---|
| L1 | "Deactivate" / "Reactivate" (Settings tab, Account panel card footer) | Stops or restores access to this organisation's courses. Cohorts, registrations and progress are kept. | `panels/learner/actions.py::DeactivateLearnerAction` / `ReactivateLearnerAction`; panel `templates/educator_interface/panels/learner_account.html`; dialog `modal/deactivate_learner_confirmation.html` | No (card footer button). | The bare label "Deactivate" does not say who, or which organisation. Org-only deactivation can be read as deleting the account. | Yes. The panel body says "Deactivating {name} stops their access ... Their progress is kept." The dialog adds "return when you reactivate them" and, on the default organisation, "If they self-register for an open course, they are reactivated." |
| L2 | "Restart course" (Courses tab, per current run) | Starts a new run from the beginning. The old run becomes a read-only "Earlier run". It cannot be undone. | `panels/common/registration_actions.py` (`label = "Restart course"`, line ~292); template `templates/educator_interface/panels/learner_courses.html` (partial `restart-trigger`, line ~47) | The Courses panel table has a header-less (sr-only "Actions") last column, hand-written in the template (line ~58), not a `Column`. It holds only Restart course. | Probably read as "reset progress" or "retry a quiz". Nothing says that the learner is notified and attempt counts and deadlines restart, or that only that learner restarts, not the cohort. | Yes, in the confirm dialog `modal/restart_course_confirmation.html`: progress, new run, earlier run readable, attempt counts and deadline restart, cohort not changed, learner notified, cannot be undone. |
| L3 | "Deactivate" / "Reactivate" on a course registration (Overview tab, Course registrations list) | Switches off one registration. Access may remain through a cohort. | `panels/learner/actions.py::DeactivateRegistrationAction` / `ReactivateRegistrationAction`; cell `data-table-cells/deactivate_registration.html`; dialog `modal/deactivate_registration_confirmation.html` | `LearnerRegistrationsPanel` (custom `Panel`, not a `DataTable`). | "Deactivate" next to a course could be read as ending the learner's account, or as deactivating the course. Whether access survives (cohort grant) is only visible in the dialog. | Yes: the dialog says whether they keep access (cohort), and says progress is kept and the registration can be reactivated. |
| L4 | "Remove" and "Move" on a learner's cohort rows (Overview tab, Cohorts panel); also on the Learners tab rows of a cohort | Remove takes the learner off a cohort. Move swaps it for another cohort. Neither deletes the learner. | `RemoveFromCohortAction`, `MoveToCohortAction`; cell `data-table-cells/membership_actions.html`; columns `panels/cohort/data_tables.py::LearnerCohortDataTable` (header `""`, line ~152) and `panels/learner/data_tables.py::CohortLearnerDataTable` (header `""`, line ~368) | Header-less actions column in both tables. Remove and Move share it, so one header help covers both. | "Remove" could be read as removing the learner from the organisation. Whether course access is lost depends on other registrations. | Yes: the Remove dialog lists courses lost (or "keep access through another registration"), says progress is kept and the learner can be added back. The Move dialog names courses lost and gained and the progress outcome. |
| L5 | Bulk actions on the Learners list: "Add to cohort", "Remove from cohort", "Deactivate", "Reactivate", "Register for a course", "Deactivate a course registration", "Resend setup email" | Same as the single versions, applied to the ticked rows. Learners it cannot apply to are skipped and counted. | `panels/learner/bulk_actions.py` (`LearnerBulkAction`; `confirmation_skip_line` at line ~446) | n/a. These are toolbar actions on selected rows, not a column. | Which actions skip which learners. "Deactivate a course registration" is ambiguous (the registration, not the course). | Partly: the bulk confirmation lists skipped counts and shows the confirm variant. Not checked line by line. |

L1 to L3 are single buttons, each in its own panel, so each is covered by a panel-level or
button-level help rather than a shared column header. L2 and L4 do sit in a column.

## 2. Other candidates

| # | Page / panel | Element | Concept | Code | Column? | Misread risk | Already explained? |
|---|---|---|---|---|---|---|---|
| O1 | Staff table | "Roles" column | A role is either organisation-wide (e.g. "Organisation admin") or on named cohorts. Roles can be dormant while the staff member is deactivated. | `StaffDataTable`, cell `staff_roles.html`, `staff.py::staff_role_entries` | "Roles" | Scope is shown only as text on the role's line. | Not explained. The skill says the cohort Staff list must not annotate it. |
| O2 | Cohort Settings tab, Staff panel | "Add staff member", "Change role", "Remove from cohort" | Cohort-level roles (cohort admin, cohort viewer). "Remove from cohort" removes one cohort role on this cohort alone. | `AddStaffMemberToCohortAction`, `ChangeRoleAction`, `RemoveStaffFromCohortAction`; template `panels/cohort_staff.html`; dialogs `modal/change_role.html`, `modal/remove_staff_from_cohort_confirmation.html` | No (custom panel template, not a `DataTable`). Change role and Remove sit on each person's row, so one shared help is possible if the panel gains a header. | "Remove from cohort" here removes a role, not a learner. It is the same label as the learner button L4. | Change role confirm says "will become X on {cohort} only". Remove dialog not read. |
| O3 | Staff Add dialog | "No roles yet" option, role cards, scope checklist | Adds someone to the staff with no role. New email creates an account and sends a setup email. | `AddStaffMemberAction._submit_without_role`, `modal/add_staff_member.html` | No | Staff with no role can still show as "inactive"; refusal copy in `REFUSAL_MESSAGES`. | Refusal messages exist. The confirmation step names whether an account is created. |
| O4 | Cohort Settings tab, Status panel | "Deactivate" / "Reactivate" cohort, "Delete" | Deactivated cohort stops grants and blocks edits (`RequiresActiveCohortMixin`). Delete only for empty cohorts. | `panels/cohort/actions.py::DeactivateCohortAction`, `DeleteEmptyCohortAction`; template `panels/cohort_status.html` | No | Deactivate vs Delete. A deactivated cohort's courses and role grants stop applying. | Panel body text (not read in full). |
| O5 | Course page, Cohort registrations panel | "Register" (header), "Deactivate" (row) | Registers a whole cohort for a course. Deactivate stops the cohort's grant, not the learners' individual registrations. | `panels/cohort/actions.py::RegisterCohortForCourseAction`, `DeactivateCohortRegistrationAction`; table `panels/course/data_tables.py::CourseCohortRegistrationDataTable` (action header `""`, line ~193); cell `course_cohort_registration_actions.html`; dialog `modal/deactivate_cohort_registration_confirmation.html` | Header-less actions column | Cohort registration vs a learner's own registration (see O6). | Dialog not read. |
| O6 | Course page, Direct registrations panel | "Register", "Deactivate", "Reactivate" | A direct (individual) registration is separate from cohort access. | `panels/course/data_tables.py::CourseLearnerRegistrationDataTable` (action header `""`, line ~224); cell `course_learner_registration_actions.html` | Header-less actions column (Deactivate and Reactivate share it) | Same name "Deactivate" as O5 and L3, with different effects. | Covered by the L3 dialog. |
| O7 | Learner Overview, "Course registrations" | Registration source ("via cohort" vs "Individual") | Why a registration cannot be deactivated here when it comes through a cohort. | `LearnerRegistrationsPanel`, `partials/registration_shared_by.html` | n/a | Reading access as a single switch. | Only the dialogs. |
| O8 | Learner Courses tab table | Status, Progress, Items, "Earlier run" label, at-risk badge | "Earlier run" = a run replaced by Restart course. "At risk" meaning. | `templates/educator_interface/panels/learner_courses.html`, `partials/run_status.html`, `partials/learner_badges.html`, `panels/common/badges.py` | "Status" | What makes a learner "at risk"; why a failed quiz still reads "Not started" (the skill records this as intended). | No. |
| O9 | Learner list / dashboard | "Status" badge (active, inactive, pending), Learner `learner_status` | "Pending" = account set up email not yet followed. | `panels/learner/data_tables.py` (`BadgeColumn` "Status"), `learner_management.queries.learner_status`, `panels/common/badges.py::learner_status_badge` | "Status" | Pending vs inactive. | No. |
| O10 | Audit log (org) and History tabs | "When", "Who", "What", "Target" columns and the Who/What/When filters | What gets logged and who acted, including system actions. | `panels/audit_log/data_tables.py::AuditLogEntryTable`, `TargetedAuditLogEntryTable`; filters `panels/audit_log/filters.py` | All four columns | "Target" vs "Who" (actor vs subject), a "run" id on bulk actions (`_export_run_id`). | The History empty message (cohort and learner): "Actions such as ... are recorded here." |
| O11 | Quiz attempts list / learner course page | Quiz results table: Attempts, Best, Latest, Pass mark, Result; attempt review | Best vs Latest, which attempt decides the Result, and the flag on a quiz whose latest attempt failed (sorts first). | `panels/learner/learner_course.py`, `partials/learner_course_quiz_*.html`, `panels/learner/quiz_attempt.py` (`QuizAttemptSummaryPanel`, `QuizAttemptConfig` "Quiz attempts") | "Best", "Latest", "Result" | Which score counts. | No. Moderation was not found in this code. |
| O12 | Course content outline | "Preview" button, disabled "Needs permission" | Preview shows the learner's view. Quiz previews are withheld without the question bank viewer role. | `partials/course_outline_actions.html`, `panels/course/content_preview.py` (action header "Actions", line ~400) | "Actions" | Why the button is disabled. | The disabled label says "Needs permission" and nothing more. |
| O13 | Learner Settings > Account | "Resend setup email" | Sends the account setup email again. | `ResendSetupEmailAction` (`panels/learner/actions.py`); dialog `modal/resend_setup_email_confirmation.html` | No (card footer) | May be read as password reset. | Panel body "setup email can be sent again" when pending. |
| O14 | Cohort Learners tab | "Add learners", "Import learners" | Add picks existing learners. Import creates accounts from a file and sends setup emails. | `AddExistingLearnersAction`, `ImportLearnersAction`; `panels/learner/import_views.py`; `partials/import_stepper.html` | No (header buttons) | Add vs Import, and what Import does to people who already exist. | The import stepper shows a preview before the final step. |
| O15 | Dashboard | "Needs attention", "Cohort progress", "Figures as of" | What counts as needing attention. Cohorts left out when over the learner limit. | `templates/educator_interface/panels/dashboard.html`, `cohort_needs_attention_region.html` | No | The attention criteria, and the learner limit callout. | "Figures as of <time>" and a warning callout for left-out cohorts. |

## 3. Columns that can share one header help

- Staff "Staff member actions": Add role (S1) and Deactivate / Reactivate staff member (S2).
- Staff "Role actions": Deactivate role (S3) and Change cohorts (S4).
- Learner cohort rows (`LearnerCohortDataTable`, header `""`) and cohort Learners rows
  (`CohortLearnerDataTable`, header `""`): Remove and Move (L4). The two tables are separate
  definitions, so each needs its own header help.
- Course Cohort registrations and Direct registrations tables (header `""`): Deactivate and
  Reactivate (O5 and O6).
- Courses panel on the learner page: only Restart course (L2). It is hand-written in
  `learner_courses.html`, outside the `Column` machinery.
- Not in a column: the other-conversations title (C1), L1, L3 (a custom list, not a DataTable),
  L5 (toolbar).

## 4. Gaps and open points

- Several action columns have `header=""` (cohort learners, learner cohorts, both course
  registration tables). A help icon needs a visible header label there, or a screen-reader-only
  label that stays visible with the icon.
- The Learner table has no action buttons, so L1 to L5 cannot use column-header help. Panel title
  area help is needed for L1 and C1.
- The staff `cards_when_narrow` layout hides column headers. Header help must also show on cards.
- Not read: `modal/conversation_oversight.html`, `panels/cohort_staff.html`,
  `panels/cohort_status.html`, `modal/deactivate_cohort_registration_confirmation.html`, bulk
  confirmation templates.

status: ok
