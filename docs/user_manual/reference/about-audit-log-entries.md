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
  - freedom_ls/educator_interface/panels/audit_log/data_tables.py
  - freedom_ls/educator_interface/panels/audit_log/data_table_panels.py
  - freedom_ls/educator_interface/panels/audit_log/targets.py
  - freedom_ls/course_applications/transitions.py
  - freedom_ls/educator_interface/templates/educator_interface/partials/audit_person.html
  - freedom_ls/educator_interface/templates/educator_interface/partials/audit_row_detail.html
  - freedom_ls/educator_interface/panels/organisation_settings/actions.py
  - freedom_ls/messaging_policy/editing.py
  - freedom_ls/educator_interface/panels/learner/data_table_panels.py
captured: 5b1e0063a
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
| Who | The staff member who made the change, or **System** when the learning system made it with no person behind it. The name is saved with the entry, so it stays when the account is deleted; it then shows beside a plain person icon. |
| What | The kind of change, from the table below. |
| Target | The learner, cohort, staff member, quiz attempt, organisation or messaging settings the change was made to, under the name it had then. When that is something a person owns, such as a quiz attempt, the Target goes on with **for** and the person, under their current name. A person who has since been deleted reads **a deleted learner** or **a deleted person**. **Target** sorts by the thing, not the person. |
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
- **Audit log exported** and **Organisation settings changed** target the organisation, so they
  show on the **Audit log** and on no **History** tab.
- **Messaging settings changed** shows on the **History** tab of the cohort or learner whose
  settings changed. A change to a course registration's setting shows on the cohort's or
  learner's tab, whichever holds the registration. A change to the organisation's own messaging
  settings shows only on the **Audit log**.
- **User force deleted** belongs to no organisation, so it shows on no educator screen. The
  matching **Learner force deleted** entry shows in each organisation the person was a learner in.

## Every kind of entry

The **What** filter groups the kinds under these headings. The Description column shows what the
row's grey summary says, with example values.

### Learners

| What | Target | Description |
| --- | --- | --- |
| **Learner added** | The learner | **Account created and setup email sent** or **Joined the organisation**, and the cohort when one was chosen. |
| **Learner renamed** | The learner | **From** the old name **to** the new one. |
| **Learner deactivated** | The learner | None. A reason may be given. |
| **Learner force deleted** | The learner | None. The reason is always given. |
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
| **Learner registered for course** | The learner | The course. |
| **Learner course registration reactivated** | The learner | The course, with **(self-registered)** when the learner's own registration did it. |
| **Learner course registration deactivated** | The learner | The course. |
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
| **Role assigned** | The person | The role **on** the organisation or cohort it covers. |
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
| **Organisation settings changed** | The organisation | What changed: a logo **set** or **cleared**, or **Bio changed from** the old text **to** the new one. |

### Messaging settings

| What | Target | Description |
| --- | --- | --- |
| **Messaging settings changed** | **Messaging settings of** the organisation, cohort, learner or course registration | Each setting that changed, **from** the old value **to** the new one, such as **from Use default to Open**. For the organisation's **Educators learners can message**, the role names. |

### Other

| What | Target | Description |
| --- | --- | --- |
| **Bulk action completed** | The organisation | How many learners were **changed**, **skipped** and **failed**. Its details list the entries, up to 50, then **and N more**. |
| **Import committed** | The organisation | How many rows were **changed**, **skipped** and **failed**. |
| **Conversation viewed** | The conversation, **for** the learner in it | None. |
| **Question detail viewed** | The course, the cohort, or the quiz attempt **for** the learner who sat it | Where the questions were shown (**Course preview**, **Cohort report** or **Attempt review**), then the quizzes. |
| **Quiz mark moderated** | The quiz attempt, **for** the learner who sat it | **Question** N **of** the quiz, **attempt** N: **marked correct** or **marked incorrect**, with the system's mark in brackets. The moderator's reason. |
| **API key issued** | The API key | None. |
| **API key revoked** | The API key | None. |
| **Audit log exported** | The organisation | The learner or cohort when one **History** tab was exported, the number of entries, and the filters applied. |
| **User force deleted** | The person's account | None. Not shown on any educator screen. |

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
