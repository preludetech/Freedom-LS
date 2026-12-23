---
flow: read-a-learners-history
audience: educator
url_paths:
  - /educator/organisations/<id>/dashboard
  - /educator/organisations/<id>/learners
  - /educator/organisations/<id>/learners/<id>
  - /educator/organisations/<id>/learners/<id>/__tabs/history
source_files:
  - freedom_ls/audit_log/actions.py
  - freedom_ls/audit_log/models.py
  - freedom_ls/educator_interface/panels/audit_log/data_tables.py
  - freedom_ls/educator_interface/panels/audit_log/filters.py
  - freedom_ls/educator_interface/panels/learner/data_table_panels.py
  - freedom_ls/educator_interface/panels/learner/instance_view.py
  - freedom_ls/educator_interface/templates/educator_interface/partials/audit_row_detail.html
  - freedom_ls/role_based_permissions/roles.py
  - freedom_ls/learner_management/capabilities.py
  - freedom_ls/learner_management/queries.py
  - freedom_ls/educator_interface/panels/audit_log/data_table_panels.py
  - freedom_ls/educator_interface/templates/educator_interface/panels/history.html
captured: ac3f554a6
---

# How to read a learner's history

See who changed what about one learner, when, and why. This example signs in as Amara Okafor,
an administrator at Your Brand, and reads the history of the learner Zinhle Dlamini.

## Who this is for

Educator.

## Who can do this

| Role | Can do this |
| --- | --- |
| Site admin | Yes |
| Organisation admin | Yes |
| Cohort admin | Yes, for learners in cohorts they hold, and only the entries about those cohorts |
| Cohort viewer | No |
| Organisation staff viewer | No |
| Organisation staff and roles viewer | No |
| Question bank viewer | No |
| Mark moderator | No |
| Content maintainer | No |

The table shows the standard roles. [About educator roles](../reference/about-educator-roles.md)
says what each role covers. Without one of these roles, the learner's page has no **History**
tab.

A cohort admin sees the entries that involve a cohort they hold, such as the learner joining,
leaving or moving between cohorts, with the reason given. The line **Showing entries about the
cohorts you administer.** shows above the table. Entries about the learner alone, such as a
deactivation or extra quiz attempts, and entries about other cohorts show to site and
organisation admins only.

## Steps

1. Open the educator **Dashboard** (see [How to navigate to the educator interface](navigate-to-the-educator-interface.md)).

2. In the sidebar, select **Learners**.

   ![The Your Brand Dashboard. Learners in the sidebar is outlined.](../images/educator-read-a-learners-history-02.png)

   *As Amara Okafor: Learners sits under Teaching.*

   On a phone: the sidebar is hidden. Select the **Open navigation panel** button, three lines
   beside the page title, then **Learners**.

   ![The navigation panel open on a phone. Learners under Teaching is outlined.](../images/educator-read-a-learners-history-02-phone.png)

   *As Amara Okafor, on a phone: the panel lists the same sections as the sidebar.*

3. Type the learner's name or email address in **Search**, then select their name. The eye
   icon beside the name opens a quick view of the learner, not their page.

   ![The Learners page searched for Zinhle, with one row. Zinhle Dlamini's name and email are outlined.](../images/educator-read-a-learners-history-03.png)

   *As Amara Okafor: search by full name, first name, last name or email address.*

   On a phone: each learner is a card. Select the name at the top of the card.

   ![The Learners list on a phone, searched for Zinhle. The name at the top of Zinhle Dlamini's card is outlined.](../images/educator-read-a-learners-history-03-phone.png)

   *As Amara Okafor, on a phone: the card shows the learner's status, cohorts and courses.*

4. On the learner's page, select the **History** tab.

   ![Zinhle Dlamini's page with the tabs Overview, Courses, Messages, Settings and History. History is outlined.](../images/educator-read-a-learners-history-04.png)

   *As Amara Okafor: History is the last tab.*

   On a phone: the tabs don't all fit across the screen. Swipe the row of tabs to the left to
   reach **History**.

   ![Zinhle Dlamini's page on a phone, with the row of tabs swiped to the left. History is outlined.](../images/educator-read-a-learners-history-04-phone.png)

   *As Amara Okafor, on a phone: Overview is cut off at the left once the row is swiped.*

5. Read the table. The **History** tab lists every entry about this learner, newest first, with
   the columns **When**, **Who** and **What**. It has no **Target** column, because every row is
   about this learner. Under the last row, **History starts on** gives the date of the oldest
   entry the log holds. The log has nothing from before that date.

   ![Zinhle Dlamini's History tab with five rows, from Learner reactivated down to Learner added to cohort, then History starts on 23 Dec 2026. The table is outlined.](../images/educator-read-a-learners-history-05.png)

   *As Amara Okafor: read from the bottom up for the learner's story.*

   The tab leaves out site-wide entries, such as an edit to the person's account in the Django
   admin. Site admins find those in the organisation's **Audit log**.

   On a phone: each entry is a card.

   ![Zinhle Dlamini's History on a phone, shown as five cards. The cards are outlined.](../images/educator-read-a-learners-history-05-phone.png)

   *As Amara Okafor, on a phone: each card gives When and Who under the kind of change.*

6. Select the arrow at the start of a row. A row with no arrow has nothing more to show.

   ![The History table. The arrow at the start of the Learner deactivated row is outlined.](../images/educator-read-a-learners-history-06.png)

   *As Amara Okafor: the Learner reactivated row has no arrow, because no reason was given.*

   On a phone: the arrow sits beside the kind of change on the card.

   ![Zinhle Dlamini's History on a phone. The arrow beside Learner deactivated is outlined.](../images/educator-read-a-learners-history-06-phone.png)

   *As Amara Okafor, on a phone: the arrow opens the card.*

7. Read the row's details: the whole **Description**, when the entry has one, and the
   **Reason** the staff member gave.

   ![The History table with the Learner deactivated row opened. Its Reason, Left the programme after the March intake, is outlined.](../images/educator-read-a-learners-history-07.png)

   *As Amara Okafor: Priya Naidoo deactivated Zinhle Dlamini, who left the programme after the March intake.*

   On a phone: the details open at the bottom of the card.

   ![The Learner deactivated card opened on a phone, with Reason Left the programme after the March intake. The card is outlined.](../images/educator-read-a-learners-history-07-phone.png)

   *As Amara Okafor, on a phone: the card grows to show the Reason.*

The **History** tab has the same **Add filter** menu and **Export CSV** button as the
organisation's **Audit log** (see [How to read the audit log](read-the-audit-log.md)).

## Result

You know every change made to the learner that your role shows you, who made it, when, and the
reason they gave.

## Related pages

- [How to read the audit log](read-the-audit-log.md)
- [About audit log entries](../reference/about-audit-log-entries.md)
- [How to deactivate a learner](deactivate-a-learner.md)
