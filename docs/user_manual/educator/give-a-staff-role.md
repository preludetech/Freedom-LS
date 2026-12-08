---
flow: give-a-staff-role
audience: educator
url_paths:
  - /educator/organisations/<id>/dashboard
  - /educator/organisations/<id>/staff
source_files:
  - freedom_ls/educator_interface/panels/staff/config.py
  - freedom_ls/educator_interface/panels/staff/data_tables.py
  - freedom_ls/educator_interface/panels/staff/actions.py
  - freedom_ls/educator_interface/templates/educator_interface/modal/add_staff_member.html
  - freedom_ls/learner_management/role_assignment.py
  - freedom_ls/role_based_permissions/roles.py
  - freedom_ls/learner_management/capabilities.py
  - freedom_ls/learner_management/queries.py
captured: a1a8c7116
---

# How to give a staff role

Give a staff member another role, so they can see or do more in the educator interface.

## Who this is for

Educator.

## Who can do this

| Role | Can do this |
| --- | --- |
| Site admin | Yes |
| Organisation admin | Yes |
| Cohort admin | No, they cannot open the **Staff** page |
| Cohort viewer | No |
| Organisation staff viewer | No |
| Organisation staff and roles viewer | No |
| Question bank viewer | No |
| Mark moderator | No |

The table shows the standard roles. [About educator roles](../reference/about-educator-roles.md)
says what each role covers.

A **Cohort admin** can give the two cohort roles on a cohort they hold, from that cohort's
**Settings** tab. The **Staff** page is closed to them.

## What the roles mean

The **Add a role** dialog lists each role you can give. A role you cannot give does not appear
in it. A role the person already holds appears greyed out, marked **Already held**.

| Role | Covers | Who can give it | What it allows |
| --- | --- | --- | --- |
| **Organisation admin** | The whole organisation | Site admin, Organisation admin | Manage the organisation's learners, cohorts and staff. |
| **Organisation staff viewer** | The whole organisation | Site admin, Organisation admin | See who is on the organisation's staff, and change nothing. |
| **Organisation staff and roles viewer** | The whole organisation | Site admin, Organisation admin | See who is on the staff and the roles they hold, and change nothing. |
| **Question bank viewer** | The whole organisation | Site admin, Organisation admin | See quiz questions and correct answers, on pages the person's other roles already open. |
| **Mark moderator** | The whole organisation | Site admin, Organisation admin | Award or remove the mark for one question in a quiz attempt, and see every learner and cohort. |
| **Cohort admin** | The cohorts you choose | Site admin, Organisation admin, Cohort admin on their own cohorts | Manage the learners and course registrations in those cohorts. |
| **Cohort viewer** | The cohorts you choose | Site admin, Organisation admin, Cohort admin on their own cohorts | See the learners and progress in those cohorts, and change nothing. |

[About educator roles](../reference/about-educator-roles.md) says more about each role.

- **Covers.** A role on the whole organisation also covers cohorts created later. For **Cohort
  admin** and **Cohort viewer** the dialog asks which cohorts, and the role covers only those.
- **Site admin** is not offered on the **Staff** page. It covers the whole site, not one
  organisation.
- **Someone must already be on the staff list.** To add a person who is not there, select
  **Add staff member** at the top of the **Staff** page.
- **Custom roles.** Your site can change what a standard role allows or add roles of its own.
  The dialog then lists those too. See [About custom roles](../reference/about-custom-roles.md).

## Steps

1. Open the educator **Dashboard** (see [How to navigate to the educator interface](navigate-to-the-educator-interface.md)).

2. In the sidebar, select **Staff**. The **Staff** page lists each staff member with their roles, where each role applies and the buttons to change them.

   ![The educator Dashboard. Staff in the sidebar under Administration is outlined.](../images/educator-give-a-staff-role-02.png)

   *As Nolan Nonholder (Educator): Staff and Audit log sit under Administration.*

3. On the **Staff** page, find the staff member's row and select **Add role**. The eye icon beside their name opens a quick view instead. The **Add a role** dialog opens.

   ![The Staff list with a row per staff member. Add role on Thandi Third's row is outlined.](../images/educator-give-a-staff-role-03.png)

   *As Nolan Nonholder (Educator): each row lists the person's roles and the buttons to change them.*

4. In the dialog, under **Role**, choose a role. Then select **Next**. This example chooses **Organisation staff viewer**, which lets Thandi Third see who is on the staff and changes nothing.

   ![The Add a role for Thandi Third dialog. The Organisation staff viewer option, with its description, is chosen and outlined.](../images/educator-give-a-staff-role-04.png)

   *As Nolan Nonholder (Educator): Thandi Third already holds Organisation admin, so that option shows Already held.*

5. Check the **Now** and **After** lists, then select **Confirm**.

   ![The confirmation dialog. After lists Organisation admin and Organisation staff viewer, both on the whole organisation. Confirm is outlined.](../images/educator-give-a-staff-role-05.png)

   *As Nolan Nonholder (Educator): the dialog repeats the role's description and its scope.*

6. On the **Staff** page, find the staff member's row again. It now lists the role you gave.

   ![Thandi Third's row lists Organisation admin and Organisation staff viewer, each on the whole organisation, with a Deactivate role button beside each.](../images/educator-give-a-staff-role-06.png)

   *As Nolan Nonholder (Educator): each role has its own Deactivate role button.*

## Result

The staff member holds the role. The **Audit log** shows a **Role assigned** entry with your name.

To take the role away, select **Deactivate role** beside it on their row. The **Audit log**
records that as **Role deactivated**.

## Related pages

- [How to navigate to the educator interface](navigate-to-the-educator-interface.md)
- [How to give access to quiz questions](give-access-to-quiz-questions.md)
- [How to view course content](view-course-content.md)
- [About educator roles](../reference/about-educator-roles.md)
- [About custom roles](../reference/about-custom-roles.md)
