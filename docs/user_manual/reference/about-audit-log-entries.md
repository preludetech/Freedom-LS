---
kind: concept
audience:
  - educator
  - admin
source_files:
  - freedom_ls/audit_log/README.md
  - freedom_ls/audit_log/actions.py
  - freedom_ls/audit_log/models.py
  - freedom_ls/audit_log/writer.py
  - freedom_ls/content_comments/audit.py
  - freedom_ls/educator_interface/panels/course/course_lists.py
  - freedom_ls/educator_interface/panels/content_comments/actions.py
  - freedom_ls/educator_interface/panels/audit_log/data_tables.py
  - freedom_ls/educator_interface/panels/audit_log/data_table_panels.py
  - freedom_ls/educator_interface/panels/audit_log/targets.py
  - freedom_ls/course_applications/transitions.py
  - freedom_ls/educator_interface/templates/educator_interface/partials/audit_person.html
  - freedom_ls/educator_interface/templates/educator_interface/partials/audit_row_detail.html
  - freedom_ls/educator_interface/panels/organisation_settings/actions.py
  - freedom_ls/hr_attributes/educator_panels.py
  - freedom_ls/educator_interface/panels/learner/form_answers.py
  - freedom_ls/educator_interface/panels/learner/form_answer_download.py
  - freedom_ls/messaging_policy/editing.py
  - freedom_ls/educator_interface/panels/learner/data_table_panels.py
  - freedom_ls/audit_log/admin_hooks.py
  - freedom_ls/site_aware_models/audited_admin.py
  - freedom_ls/content_engine_integration/receivers.py
  - freedom_ls/educator_interface/panels/audit_log/scope.py
  - freedom_ls/educator_interface/templates/educator_interface/data-table-cells/audit_target.html
  - freedom_ls/registration_rules/evaluation.py
  - freedom_ls/reports/services.py
  - freedom_ls/role_based_permissions/utils.py
captured: 66b3c1e3c
---

# About audit log entries

Understand what each kind of audit log entry records, what its row shows, and which screens list
it.

## Who this is for

- **Educator**, to read an entry on the **Audit log** or a **History** tab and know what it means.
- **Administrator**, to answer an auditor's question about who changed what, and to know what the
  log keeps after an account is deleted.

## What every entry keeps

| Part | What it holds |
| --- | --- |
| When | The moment of the change. |
| Who | The staff member who made the change, or **System** when the learning system made it with no person behind it. It shows under their current name while their account exists. The name is also saved with the entry, so it stays when the account is deleted; it then shows beside a plain person icon. |
| What | The kind of change, from the table below. |
| Target | The learner, cohort, staff member, quiz attempt, course, organisation, messaging settings or Django admin record the change was made to, under the name it had then. When that is something a person owns, such as a quiz attempt, the Target goes on with **for** and the person, under their current name. A person who has since been deleted reads **a deleted learner** or **a deleted person**. **Target** sorts by the thing, not the person. An entry that belongs to no organisation shows **Site-wide** under its target. |
| Description | A one-line summary of the details, for the kinds that have one. |
| Reason | The reason the staff member typed, when the action asked for one. Up to 500 characters. Only staff see it. |

Nobody can edit or delete an entry from the learning system. An operator can delete entries older
than a set age, from the server.

The audit log records staff actions and the system's own changes. A learner's own actions, such
as registering for a course or withdrawing an application, write no entry. When a learner's own
registration reactivates a deactivated course registration, the system writes the entry, marked
**self-registered**. Self-registering never reactivates a deactivated learner.

## Which screens list an entry

An entry belongs to its target and to any other learner or cohort the change touched. It shows on
the **History** tab of each of them, and on the organisation's **Audit log**.

A cohort admin reading a learner's **History** sees only the entries that also belong to a
cohort they hold. Entries about the learner alone show to site and organisation admins.

- A move between cohorts shows on the learner's **History** and on both cohorts' **History** tabs.
- A bulk action, such as adding many learners to a cohort at once, writes one entry per learner
  and one **Bulk action completed** summary. The **Audit log** shows only the summary, with the
  learners listed in its details. The **History** tabs show the per-learner entries.
- **Audit log exported**, **Organisation settings changed** and **Organisation renamed** target the
  organisation, so they show on the **Audit log** and on no **History** tab.
- **Messaging settings changed** shows on the **History** tab of the cohort or learner whose
  settings changed. A change to a course registration's setting shows on the cohort's or
  learner's tab, whichever holds the registration. A change to the organisation's own messaging
  settings shows only on the **Audit log**.
- **Content comment created** and **Content comment replied to** target the course, so they show on
  the **Audit log** of the commenter's organisation and on no **History** tab. Some of them are
  site-wide instead, as the next section says.
- **Cohort report created** and **Cohort report exported** target the cohort, so they show on
  the cohort's **History** tab and on the **Audit log**.
- The matching **Learner force deleted** entry for a **User force deleted** shows in each
  organisation the person was a learner in.

### Site-wide entries

Some entries belong to no organisation:

- **User force deleted**
- a role assigned or deactivated on the site or on the system
- **API key issued** and **API key revoked**
- **Content repo save completed**
- **Messaging settings changed** for the whole site
- **Content comment resolved**, **Content comment reopened** and **Content comments exported**
- **Content comment replied to**, when the reply was written on the **Content comments** page
- **Content comment created**, **Content comment replied to** and **Question detail viewed**, when a
  site admin or content maintainer opened a course that the organisation they were in can't use
- a Django admin change to something no organisation owns, such as a person's account

Only site admins see them. They show in every organisation's **Audit log**, marked
**Site-wide**, with the note **Site-wide entries show in every organisation's log.** above the
table. Organisation admins and cohort admins never see them, and no **History** tab shows them.

## Where the history starts

The **Audit log** and each **History** tab end, under the last row of the last page, with
**History starts on** and a date. The date is that of the oldest entry the learning system holds,
in your time zone. The log has no changes from before it. When a **When** filter reaches
back past that date and nothing matches, the empty table shows the same line.

## Changes made in the Django admin

Adding, changing, deleting and exporting in the Django admin writes an entry, and its
Description ends **in the Django admin**. A bulk admin action, such as deleting several rows at
once, writes one entry per row and a **Bulk action completed** summary for each organisation.

Each entry names the fields that changed. It keeps the old and new values only for fields that
admin allows, such as whether an account is active, or a registration rule's name, course and
whether it is enabled. Any other field shows by its name alone, with no
value. For example, a corrected name reads **First name; Last name in the Django admin**. A
password change names the password field and never stores the password.

Where a more exact kind exists, the admin writes that instead: issuing an API key writes **API
key issued**, and changing the site's messaging settings writes **Messaging settings changed**.

## Changes a registration rule makes

When a registration rule registers a learner for a course, or deactivates or reactivates their
registration, **Who** reads **System** and the Description names the rule, such as **Customer
Service Basics by rule New starters**. A rule run that changed anything ends with a **Bulk action
completed** summary, with the rule's name as its reason.

## Every kind of entry

The **What** filter groups the kinds under these headings. The Description column shows what the
row's grey summary says, with example values.

### Learners

| What | Target | Description |
| --- | --- | --- |
| **Learner added** | The learner | **Account created and setup email sent** or **Joined the organisation**, and the cohort when one was chosen. |
| **Learner renamed** | The learner | **From** the old name **to** the new one. |
| **Learner email changed** | The learner | **From** the old address **to** the new one. |
| **Learner deactivated** | The learner | None. A reason may be given. |
| **Learner force deleted** | The learner | **Erased:** and how many of each kind of record went. The reason is always given. |
| **Learner reactivated** | The learner | **Added to** a cohort when that is what reactivated them. Entries written before self-registration stopped reactivating learners can show **Self-registered for** a course instead. |
| **Setup email resent** | The learner | None. |

### Cohort membership

| What | Target | Description |
| --- | --- | --- |
| **Learner added to cohort** | The learner | The cohort. |
| **Learner removed from cohort** | The learner | The cohort. A reason may be given. |
| **Learner moved between cohorts** | The learner | **From** one cohort **to** the other. |

### Course registrations

| What | Target | Description |
| --- | --- | --- |
| **Learner registered for course** | The learner | The course, then **by rule** and the rule's name when a registration rule did it. |
| **Learner course registration reactivated** | The learner | The course, with **(self-registered)** when the learner's own registration did it, or **by rule** and the rule's name. |
| **Learner course registration deactivated** | The learner | The course, then **by rule** and the rule's name when a registration rule did it. |
| **Learner course registration restarted** | The learner | The course, and **(earlier run through** a cohort**)** when the earlier run came through one. |

### Course progress

| What | Target | Description |
| --- | --- | --- |
| **Course paused** | The learner | **Until** the planned resume date, or **No planned resume**. A reason may be given. |
| **Course resumed** | The learner | **Deadlines moved by** a number of days. A reason may be given. |
| **Deadline extended** | The learner | The item, **Whole course** or **Course time limit**, then the days added, such as **+7 days**. A reason may be given. |
| **Deadline extension revoked** | The learner | The same, with the days taken back, such as **-7 days**. A reason may be given. |
| **Deadline override created** | The learner or the cohort | The item or **Time limit**, then the old and new setting, such as **Default → 5 Jan 2027**. A reason may be given. |
| **Deadline override changed** | The learner or the cohort | The item or **Time limit**, then the old and new setting. A reason may be given. |
| **Deadline override deleted** | The learner or the cohort | The item or **Time limit**, then the old setting and **Default**. A reason may be given. |
| **Extra quiz attempts given** | The quiz on the learner's course run, **for** the learner | How many, at which quiz, and **ending the wait before the next attempt** when it did. The giver's reason. |
| **Extra quiz attempts revoked** | The quiz on the learner's course run, **for** the learner | How many were taken back, at which quiz. The reason. |

### Cohorts

| What | Target | Description |
| --- | --- | --- |
| **Cohort created** | The cohort | None. |
| **Cohort renamed** | The cohort | **From** the old name **to** the new one. |
| **Cohort deactivated** | The cohort | None. A reason may be given. |
| **Cohort reactivated** | The cohort | None. |
| **Cohort deleted** | The cohort | None. |
| **Cohort registered for course** | The cohort | The course. |
| **Cohort course registration reactivated** | The cohort | The course. |
| **Cohort course registration deactivated** | The cohort | The course. A reason may be given. |

### Staff and roles

| What | Target | Description |
| --- | --- | --- |
| **Role assigned** | The person | The role **on** the organisation, cohort or site it covers, or **on the system**. |
| **Role deactivated** | The person | The role **on** what it covered. |
| **Role removed** | The person | The role **on** the cohort it covered. Written when that cohort is deleted. |
| **Staff member added** | The staff member | None. |
| **Staff member deactivated** | The staff member | None. |
| **Staff member reactivated** | The staff member | None. |

### Applications

| What | Target | Description |
| --- | --- | --- |
| **Application approved** | The application, **for** the applicant when they applied with an account | **From** the old status **to** the new one. |
| **Application rejected** | The application, **for** the applicant when they applied with an account | **From** the old status **to** the new one. |

### Organisation settings

| What | Target | Description |
| --- | --- | --- |
| **Organisation settings changed** | The organisation | What changed: a logo **set** or **cleared**, **Bio changed from** the old text **to** the new one, or **Registration rules changed from Off to On**. |
| **Organisation renamed** | The organisation | **From** the old name **to** the new one. |

### Messaging settings

| What | Target | Description |
| --- | --- | --- |
| **Messaging settings changed** | **Messaging settings of** the site, organisation, cohort, learner or course registration | Each setting that changed, **from** the old value **to** the new one, such as **from Use default to Open**. For the organisation's **Educators learners can message**, the role names. |

### Content comments

| What | Target | Description |
| --- | --- | --- |
| **Content comment created** | The course | **On** the topic, form, form page or course the comment is about. The comment's text is not in the entry. |
| **Content comment replied to** | The course | **On** what the comment is about. The reply's text is not in the entry. |
| **Content comment resolved** | The course | **On** what the comment is about. The note is the entry's reason, except for a comment on a quiz, where the reason is empty because a note can quote the questions. |
| **Content comment reopened** | The course | The same. A note is optional, so the reason can be empty. |
| **Content comments exported** | The site | How many comments, then **filtered by** and the filters applied. |

### Other

| What | Target | Description |
| --- | --- | --- |
| **Bulk action completed** | The organisation, or the site for a Django admin action on site-wide rows | How many were **changed**, **skipped** and **failed**. Its details list the entries, up to 50, then **and N more**. |
| **Import committed** | The organisation | How many rows were **changed**, **skipped** and **failed**. |
| **Conversation viewed** | The conversation, **for** the learner in it | None. |
| **Question detail viewed** | The course, the cohort, or the quiz attempt or form **for** the learner who filled it in | Where the questions were shown (**Course preview**, **Cohort report**, **Attempt review** or **Form answers**), then the quizzes or form. Downloading a file from a learner's form answers writes one too, ending **downloaded** and the file's name. |
| **Quiz mark moderated** | The quiz attempt, **for** the learner who sat it | **Question** N **of** the quiz, **attempt** N: **marked correct** or **marked incorrect**, with the system's mark in brackets. The moderator's reason. |
| **API key issued** | The API key | None. |
| **API key revoked** | The API key | None. |
| **Content repo save completed** | The content repo | **Succeeded** or **Failed**, then the branch **at** the commit. A save that succeeded adds how many items it **created**, **updated**, **retired** and **un-retired**. The reason a save failed is on the repo's page in the Admin Panel, not in the entry. See [How to save a content repo](../admin/save-a-content-repo.md). |
| **Audit log exported** | The organisation | The learner or cohort when one **History** tab was exported, the number of entries, and the filters applied. |
| **User force deleted** | The person's account | **Erased:** and how many of each kind of record went, then **Found by email address:** and the records matched that way, when there are any. A site-wide entry. |
| **Record created** | The added row, under its name | Each field set, by name, then **in the Django admin**. |
| **Record changed** | The changed row | Each field that changed: **changed from** the old value **to** the new one where the admin keeps values, the field's name alone otherwise. Rows added, changed or deleted in a form's inline tables are listed too. |
| **Record deleted** | The deleted row, under the name it had | The kind of row, then **deleted in the Django admin**. |
| **Records exported** | The site | How many rows, the filters applied, and **with a search** when a search narrowed it. The entry leaves out the search text. |
| **Cohort report created** | The cohort | None. Written when someone asks for the report. |
| **Cohort report exported** | The cohort | **From the educator interface**. An older entry can read **From the Django admin**. Each download writes one. |

Your site can add kinds of its own. They show under **Other**, with no description.

## Histories kept outside the audit log

Two panels keep their own history beside the audit log:

- The **Extra attempts** panel on a learner's course page lists each **Given** and **Revoked**
  change for each quiz: how many, who, when and the reason. Each change is also an **Extra quiz
  attempts given** or **revoked** entry.
- A question's mark **History**, in its quick view on the quiz attempt, lists each change to its
  mark. The latest is **Current**, each earlier one **Superseded**. **Set back to the system mark**
  means the moderator undid their change. Each change is also a **Quiz mark moderated** entry.

## Related pages

- [How to read the audit log](../educator/read-the-audit-log.md)
- [How to read a learner's history](../educator/read-a-learners-history.md)
- [About quiz attempt records](about-quiz-attempt-records.md)
- [How to force delete a user](../admin/force-delete-a-user.md)
