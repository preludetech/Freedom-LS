---
flow: set-deadlines-for-a-cohort
audience: educator
url_paths:
  - /educator/organisations/<id>/dashboard
  - /educator/organisations/<id>/cohorts
  - /educator/organisations/<id>/cohorts/<id>/__tabs/courses
  - /educator/organisations/<id>/learners
source_files:
  - freedom_ls/educator_interface/panels/cohort/data_table_panels.py
  - freedom_ls/educator_interface/panels/cohort/data_tables.py
  - freedom_ls/educator_interface/panels/cohort/deadline_actions.py
  - freedom_ls/educator_interface/panels/learner/bulk_actions.py
  - freedom_ls/educator_interface/panels/learner/config.py
  - freedom_ls/educator_interface/forms.py
  - freedom_ls/educator_interface/templates/educator_interface/data-table-cells/cohort_deadlines.html
  - freedom_ls/educator_interface/templates/educator_interface/modal/cohort_edit_deadlines.html
  - freedom_ls/educator_interface/templates/educator_interface/modal/cohort_extend_deadlines.html
  - freedom_ls/educator_interface/templates/educator_interface/modal/cohort_extend_running.html
  - freedom_ls/educator_interface/templates/educator_interface/partials/deadline_value_inputs.html
  - freedom_ls/deadlines/actions.py
  - freedom_ls/deadlines/overrides.py
  - freedom_ls/deadlines/forms.py
  - freedom_ls/deadlines/shifts.py
  - freedom_ls/base_roles/roles.py
  - freedom_ls/learner_management/capabilities.py
  - freedom_ls/learner_management/queries.py
  - freedom_ls/educator_interface/templates/educator_interface/data-table-cells/deactivate_registration.html
captured: 09a1da319
---

# How to set deadlines for a cohort

Give a whole cohort its own due dates on a course, or give all or some of its learners more time.
This example signs in as Amara Okafor, an administrator at Your Brand, and works with the cohort
Route Drivers Intake on Route Driver Certificate.

## Who this is for

Educator.

## Who can do this

| Role | Can do this |
| --- | --- |
| Site admin | Yes |
| Organisation admin | Yes |
| Cohort admin | Yes, on cohorts they hold |
| Cohort viewer | No |
| Organisation staff viewer | No |
| Organisation staff and roles viewer | No |
| Question bank viewer | No |
| Mark moderator | No |
| Content maintainer | No |

The table shows the standard roles. [About educator roles](../reference/about-educator-roles.md)
says what each role covers.
Without the permission you see no **Edit deadlines** or **Extend for cohort** button. Ask someone
who can [give a staff role](give-a-staff-role.md) for one.

## Which to choose

| | **Edit deadlines** | **Extend for cohort** | **Extend deadlines** |
| --- | --- | --- | --- |
| Where | The cohort's **Courses** tab | The cohort's **Courses** tab | The **Learners** page, or the cohort's **Learners** tab |
| What it does | Sets the cohort's due dates and time limit. | Adds days to each learner's deadlines. | Adds days to each selected learner's deadlines. |
| Who it reaches | Current learners, and learners who join later. | Current learners only. | The learners you select. |
| Are learners told? | No | Yes | Yes |
| Choose it when | The cohort follows its own timetable. | Everyone lost the same time, such as a site closure. | Some learners lost time. |

For one learner, see [How to change a learner's deadlines](change-a-learners-deadlines.md).

### What you can set for the cohort

**Edit deadlines** lists each item with a deadline, then the **Time limit**. The **Inherited
value** beside each one is the course's own deadline.

| Choice | What the cohort gets |
| --- | --- |
| **Inherit** | The course's own deadline. |
| **Fixed date** | The date you pick, the same for every learner. Leave the time empty for the end of the day, 23:59. |
| **Days after registration** | That number of days, counted from the day each learner registered. You can set a time here too. |
| **No deadline** | No due date for an item, or no time limit for the course. |

A learner with a deadline of their own keeps it. The dialog counts these learners at the bottom.

### What you can extend

**Whole course** moves the time limit and the deadline of every item a learner hasn't completed.
**Time limit** moves only the last day to finish the course. An extension adds to any the learner
already has.

### Who is skipped

An extension leaves out a learner who has completed the course, is inactive, isn't registered for
the course or has no deadline to extend. It also leaves out you, if you are a learner there. The
dialog counts who will be skipped, and why, before you confirm.

## Set the cohort's deadlines

1. Open the educator **Dashboard** (see [How to navigate to the educator interface](navigate-to-the-educator-interface.md)).

2. In the sidebar, select **Cohorts**. The **Cohorts** page lists every cohort you can open.

   ![The Your Brand Dashboard. Cohorts in the sidebar under Teaching is outlined.](../images/educator-set-deadlines-for-a-cohort-02.png)

   *As Amara Okafor: your organisation's name and logo show at the top of the sidebar.*

   On a phone: the sidebar is hidden. Select the **Open navigation panel** button, three lines
   beside the page title, then select **Cohorts**.

   ![The navigation panel open on a phone, with Cohorts under Teaching outlined.](../images/educator-set-deadlines-for-a-cohort-02-phone.png)

   *As Amara Okafor, on a phone: the panel lists the same sections as the sidebar.*

3. Select the cohort's name. To find it in a long list, type its name in **Search** first, or use
   the page numbers under the list. The eye icon beside the name opens a quick view instead.

   ![The Cohorts page searched for Route Drivers, with one row. The name Route Drivers Intake is outlined.](../images/educator-set-deadlines-for-a-cohort-03.png)

   *As Amara Okafor: Route Drivers Intake has 6 learners.*

   On a phone: each cohort is a card. Select the name at the top of the card.

   ![The Cohorts list on a phone, searched for Route Drivers. The name at the top of the Route Drivers Intake card is outlined.](../images/educator-set-deadlines-for-a-cohort-03-phone.png)

   *As Amara Okafor, on a phone: the card shows the cohort's status, learners and courses.*

4. On the cohort's page, select the **Courses** tab, then select **Edit deadlines** beside the
   course. The **Courses** tab lists each course the cohort is registered for. **Course default**
   means the cohort has no deadlines of its own.

   ![The Courses tab of Route Drivers Intake. Edit deadlines beside Route Driver Certificate is outlined.](../images/educator-set-deadlines-for-a-cohort-04.png)

   *As Amara Okafor: the Deadlines column shows Course default.*

   On a phone: each course is a card, with **Edit deadlines** beside **Deadlines**.

   ![The Courses tab on a phone, with the course as a card. Edit deadlines is outlined.](../images/educator-set-deadlines-for-a-cohort-04-phone.png)

   *As Amara Okafor, on a phone: the card holds the same buttons as the row.*

   If no learner is registered through the cohort yet, a **Nothing to change** message shows
   instead of the dialog.

5. For each item you want to change, choose a **Current setting**. The dialog then shows only
   the fields that choice needs, so fill them in. Then select **Save deadlines** at the bottom. This
   example gives Handing Over a Delivery the fixed date 15 January 2027.

   ![The Edit deadlines dialog. The Handing Over a Delivery row, outlined, has Fixed date chosen with 15 January 2027.](../images/educator-set-deadlines-for-a-cohort-05.png)

   *As Amara Okafor: the other items stay on Inherit.*

   On a phone: the dialog opens as a sheet, with each item's settings under its name.

   ![The Edit deadlines sheet on a phone. The settings under Handing Over a Delivery are outlined.](../images/educator-set-deadlines-for-a-cohort-05-phone.png)

   *As Amara Okafor, on a phone: scroll inside the sheet to reach the next item.*

6. Check the **Deadlines** column. It now counts the deadlines set for this cohort.

   ![The Courses card. The text 1 set for this cohort is outlined.](../images/educator-set-deadlines-for-a-cohort-06.png)

   *As Amara Okafor: one deadline is the cohort's own, and the rest are the course's.*

Learners aren't told about the new dates, so message them if they need to know.

## Give the whole cohort more time

7. On the cohort's **Courses** tab, select **Extend for cohort** beside the course.

   ![The Courses card. Extend for cohort beside Route Driver Certificate is outlined.](../images/educator-set-deadlines-for-a-cohort-07.png)

   *As Amara Okafor: Extend for cohort sits with Edit deadlines.*

8. Choose what to **Extend** and type the **Days to add**. You can leave **Reason** empty. Then
   select **Continue**. This example chooses **Whole course** and 7 days.

   ![The Extend Route Driver Certificate deadlines dialog: Whole course, 7 days, with a reason. Continue is outlined.](../images/educator-set-deadlines-for-a-cohort-08.png)

   *As Amara Okafor: nothing changes until the next step.*

   On a phone: the dialog opens as a sheet that covers most of the screen.

   ![The extend sheet on a phone, with Whole course and 7 days. Continue is outlined.](../images/educator-set-deadlines-for-a-cohort-08-phone.png)

   *As Amara Okafor, on a phone: Continue stays at the bottom of the sheet.*

9. Check how many learners change and how many are skipped, then select **Extend deadlines**.

   ![The confirmation: extend by 7 days for 5 learners, with 1 skipped because the course is complete. Extend deadlines is outlined.](../images/educator-set-deadlines-for-a-cohort-09.png)

   *As Amara Okafor: Naomi Becker has completed the course, so one learner is skipped.*

   On a phone: the confirmation opens as a sheet from the bottom of the screen.

   ![The confirmation sheet on a phone. Extend deadlines is outlined.](../images/educator-set-deadlines-for-a-cohort-09-phone.png)

   *As Amara Okafor, on a phone: the sheet gives the same counts as the dialog.*

10. Read the result, then select **Close**. For a very large cohort the work carries on in the
    background, and you get a notification when it finishes.

    ![The result: 5 learners changed, and 1 was skipped because the course is complete. Close is outlined.](../images/educator-set-deadlines-for-a-cohort-10.png)

    *As Amara Okafor: five learners have seven more days on every deadline they haven't met.*

## Give selected learners more time

11. On the **Learners** page or the cohort's **Learners** tab, tick each learner. In the bar above
    the list, select **More**, then **Extend deadlines**.

    ![The Learners page with Hassan Idris and Sofia Lindberg ticked. The More menu is open, with Extend deadlines outlined.](../images/educator-set-deadlines-for-a-cohort-11.png)

    *As Amara Okafor: the bar shows 2 selected.*

    On a phone: there is no **More** button. Every action is listed under the count, so select
    **Extend deadlines** there.

    ![The Learners list on a phone with 2 selected. Extend deadlines in the list of actions is outlined.](../images/educator-set-deadlines-for-a-cohort-11-phone.png)

    *As Amara Okafor, on a phone: the actions stay in view while the list scrolls.*

12. Choose the **Course** and what to **Extend**, type the **Days to add**, then select **Extend
    deadlines**. The title and the text at the bottom update to say how many learners change. This
    example gives two learners 5 more days.

    ![The dialog: extend Route Driver Certificate deadlines by 5 days for 2 learners. Extend deadlines is outlined.](../images/educator-set-deadlines-for-a-cohort-12.png)

    *As Amara Okafor: check the number of learners in the title before you confirm.*

    On a phone: the dialog opens as a sheet that covers most of the screen. Scroll inside it to
    read who is skipped.

    ![The extend sheet on a phone for 2 learners. Extend deadlines is outlined.](../images/educator-set-deadlines-for-a-cohort-12-phone.png)

    *As Amara Okafor, on a phone: the button stays at the bottom of the sheet.*

## Result

The cohort's learners work to the dates you set, with any extra days added on top. Each learner's
course page shows their own dates and how far each has moved. To take back an extension, revoke it
for each learner (see [How to change a learner's deadlines](change-a-learners-deadlines.md)).

## Related pages

- [How to change a learner's deadlines](change-a-learners-deadlines.md)
- [How to pause a learner's course](pause-a-learners-course.md)
- [How to open a cohort report](open-a-cohort-report.md)
- [How to set a deadline policy](../admin/set-a-deadline-policy.md)
- [About educator roles](../reference/about-educator-roles.md)
