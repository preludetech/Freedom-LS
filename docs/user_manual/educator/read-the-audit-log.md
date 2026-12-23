---
flow: read-the-audit-log
audience: educator
url_paths:
  - /educator/organisations/<id>/dashboard
  - /educator/organisations/<id>/audit-log
source_files:
  - freedom_ls/audit_log/actions.py
  - freedom_ls/audit_log/models.py
  - freedom_ls/audit_log/writer.py
  - freedom_ls/educator_interface/panels/audit_log/config.py
  - freedom_ls/educator_interface/panels/audit_log/data_tables.py
  - freedom_ls/educator_interface/panels/audit_log/data_table_panels.py
  - freedom_ls/educator_interface/panels/audit_log/filters.py
  - freedom_ls/educator_interface/panels/audit_log/targets.py
  - freedom_ls/educator_interface/panels/audit_log/scope.py
  - freedom_ls/educator_interface/templates/educator_interface/panels/audit_log_intro.html
  - freedom_ls/educator_interface/templates/educator_interface/partials/audit_row_detail.html
  - freedom_ls/educator_interface/templates/educator_interface/partials/audit_person.html
  - freedom_ls/educator_interface/templates/educator_interface/data-table-cells/audit_who.html
  - freedom_ls/educator_interface/templates/educator_interface/data-table-cells/audit_what.html
  - freedom_ls/educator_interface/templates/educator_interface/data-table-cells/audit_target.html
  - freedom_ls/role_based_permissions/roles.py
  - freedom_ls/learner_management/capabilities.py
captured: 28c5997f9
---

# How to read the audit log

Find who changed what in your organisation, when, and why. This example signs in as Amara
Okafor, an administrator at Your Brand, and finds out why the learner Zinhle Dlamini was
deactivated.

## Who this is for

Educator.

## Who can do this

| Role | Can do this |
| --- | --- |
| Site admin | Yes |
| Organisation admin | Yes |
| Cohort admin | No |
| Cohort viewer | No |
| Organisation staff viewer | No |
| Organisation staff and roles viewer | No |
| Question bank viewer | No |
| Mark moderator | No |
| Content maintainer | No |

The table shows the standard roles. [About educator roles](../reference/about-educator-roles.md)
says what each role covers. A cohort admin reads the same kind of entries on the **History** tab
of a cohort they hold, and on the **History** tab of a learner in it, where they see only the
entries about their cohorts (see [How to read a learner's history](read-a-learners-history.md)).

## What the audit log holds

The learning system writes one entry each time a staff member, or the system itself, changes
something about a learner, a cohort, a course registration or the staff. It also records changes
made in the Django admin. Nobody can edit or delete an entry. A bulk action shows as one
summary row.
[About audit log entries](../reference/about-audit-log-entries.md) lists every kind of entry and
what its row says.

| Column or part | What it means |
| --- | --- |
| **When** | The date and time of the change, in your time zone. Newest first. |
| **Who** | The person who made the change. **System** with a gear icon means the learning system did it, with no person behind it. |
| **What** | The kind of change, then a short grey summary when the entry has one. |
| **Target** | The learner, cohort, staff member or organisation the change was made to. For something a learner owns, such as a quiz attempt, it names that thing, then **for**, then the learner. |
| The arrow at the start of a row | Opens the row's details: the whole **Description** and the **Reason** the staff member typed. A row with no arrow has nothing more to show. |
| **Site-wide** under the target | The entry belongs to no organisation, such as an edit to a person's account in the Django admin. Only site admins see these entries, in every organisation's log. |
| **History starts on** | Under the last row of the last page: the date of the oldest entry. The log holds no changes from before that date. |

A site admin also sees the note **Site-wide entries show in every organisation's log.** above
the table. Organisation admins never see site-wide entries.

## Steps

1. Open the educator **Dashboard** (see [How to navigate to the educator interface](navigate-to-the-educator-interface.md)).

2. In the sidebar, under **Administration**, select **Audit log**.

   ![The Your Brand Dashboard. Audit log under Administration in the sidebar is outlined.](../images/educator-read-the-audit-log-02.png)

   *As Amara Okafor: Audit log sits under Administration, below Staff.*

   On a phone: the sidebar is hidden. Select the **Open navigation panel** button, three lines
   beside the page title, then **Audit log**.

   ![The navigation panel open on a phone. Audit log under Administration is outlined.](../images/educator-read-the-audit-log-02-phone.png)

   *As Amara Okafor, on a phone: the panel lists the same sections as the sidebar.*

3. Read the table. The **Audit log** page lists every entry in the organisation, newest first,
   25 to a page.

   ![The Audit log page: a table with When, Who, What and Target columns. The top row, Record changed in the Django admin, is marked Site-wide.](../images/educator-read-the-audit-log-03.png)

   *As Amara Okafor: each row names when, who, what and to whom. The top row is a site-wide change to a person's account.*

   On a phone: each entry is a card, with **When**, **Who** and **Target** under the kind of
   change.

   ![The Audit log on a phone, shown as cards. The first card, Record changed, marked Site-wide, is outlined.](../images/educator-read-the-audit-log-03-phone.png)

   *As Amara Okafor, on a phone: the arrow beside the kind of change opens the card's details.*

4. Select **Add filter**, then **What**. Tick the kinds of change to keep, then select **Apply**.
   The kinds are grouped under headings such as **Learners**, **Cohort membership** and **Staff
   and roles**. This example ticks **Learner deactivated**.

   ![The Add filter menu open on What, with checkboxes grouped under Learners and Cohort membership. Learner deactivated is ticked and outlined.](../images/educator-read-the-audit-log-04.png)

   *As Amara Okafor: type in Search... to find a kind of change by name.*

   On a phone: select **Filter**. A **Filter** sheet opens from the bottom. Under **What**,
   select a heading such as **Learners** to see its kinds, tick them, then select **Show
   results**.

   ![The Filter sheet on a phone with the Learners heading open. Learner deactivated is ticked and outlined.](../images/educator-read-the-audit-log-04-phone.png)

   *As Amara Okafor, on a phone: the sheet holds the Who, What and When filters together.*

5. Select the arrow at the start of the row you want to read.

   ![The Audit log filtered to Learner deactivated, with one row for Zinhle Dlamini. Its arrow is outlined. History starts on 4 Aug 2025 sits below.](../images/educator-read-the-audit-log-05.png)

   *As Amara Okafor: the chip above the table shows the filter. Select its cross to remove it.*

   On a phone: the arrow sits beside the kind of change on each card.

   ![The filtered Audit log on a phone. The arrow beside Learner deactivated on Zinhle Dlamini's card is outlined.](../images/educator-read-the-audit-log-05-phone.png)

   *As Amara Okafor, on a phone: the filter chip sits above the Filter button.*

6. Read the row's details. A **Learner deactivated** entry shows the **Reason** the staff member
   gave.

   ![Zinhle Dlamini's Learner deactivated row opened, with the Reason Left the programme after the March intake outlined.](../images/educator-read-the-audit-log-06.png)

   *As Amara Okafor: Priya Naidoo deactivated Zinhle Dlamini, who left the programme after the March intake.*

   On a phone: the details open at the bottom of the card.

   ![Zinhle Dlamini's card opened on a phone, with the Reason at the bottom. The card is outlined.](../images/educator-read-the-audit-log-06-phone.png)

   *As Amara Okafor, on a phone: the card grows to show the Reason.*

## Other filters

The **Who** and **When** filters under **Add filter** work the same way, and you can combine all
three.

| Filter | What it keeps |
| --- | --- |
| **Who** | Entries by one person, or by **System**. The list holds people who have made a change in this organisation. |
| **What** | Entries of the kinds you tick. |
| **When** | Entries from **Today**, the **Last 7 days**, **Last 30 days**, **Last 90 days** or **Last 12 months**. |

**Export CSV** downloads the entries the filters keep, with each person's email address and the
reason. Each time in the file carries its offset from UTC, such as `2026-11-03T07:37:00+02:00`.
Each export adds an **Audit log exported** entry to the log.

## Result

You know who made the change, when, and the reason they gave.

## Related pages

- [About audit log entries](../reference/about-audit-log-entries.md)
- [How to read a learner's history](read-a-learners-history.md)
- [How to deactivate a learner](deactivate-a-learner.md)
