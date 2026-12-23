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
  - freedom_ls/educator_interface/role_changes.py
  - freedom_ls/educator_interface/templates/educator_interface/data-table-cells/staff_cohort_roles.html
  - freedom_ls/educator_interface/templates/educator_interface/data-table-cells/staff_member_actions.html
  - freedom_ls/educator_interface/templates/educator_interface/data-table-cells/staff_organisation_roles.html
  - freedom_ls/educator_interface/templates/educator_interface/modal/edit_roles.html
  - freedom_ls/educator_interface/templates/educator_interface/partials/role_screen.html
  - freedom_ls/educator_interface/templates/educator_interface/partials/role_review.html
  - freedom_ls/educator_interface/templates/educator_interface/partials/staff_card.html
  - freedom_ls/educator_interface/templates/educator_interface/partials/staff_roles_list.html
  - freedom_ls/learner_management/role_assignment.py
  - freedom_ls/role_based_permissions/roles.py
  - freedom_ls/learner_management/capabilities.py
  - freedom_ls/learner_management/queries.py
captured: 28c5997f9
---

# How to give a staff role

Give a staff member another role, so they can see or do more in the educator interface. This
example signs in as Nadia Hassan, an organisation admin at Your Brand. Colin Barnes is already
**Cohort admin** on one cohort, and she makes him **Cohort viewer** on a second one.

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
says what each role covers.

A **Cohort admin** can give the two cohort roles on a cohort they hold, from that cohort's
**Settings** tab. The **Staff** page is closed to them.

## What the roles mean

The **Edit roles** dialog holds every role a person can have. **Organisation roles** are
checkboxes, and a tick means the person holds the role. **Cohort roles** has one line per cohort,
with the person's role on it.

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

- **Covers.** A role on the whole organisation also covers cohorts created later. **Cohort
  admin** and **Cohort viewer** cover only the cohorts you add in the dialog.
- **One role per cohort.** **Cohort admin** allows everything **Cohort viewer** does, so you choose
  one of them for each cohort. **No role** takes the person's role on that cohort away.
- **Included roles.** A role marked **Included in Organisation admin** adds nothing for someone who
  is an organisation admin, so you can leave it unticked. In the same way, **Organisation admin
  already reaches every cohort** means the person needs no cohort roles.
- **Roles you can't change.** An organisation role you may see but not give is greyed out and
  marked **You can't change this role**. Such cohort roles are listed under **Cohort roles you
  can't change**.
- **Site admin** and **Content maintainer** are not offered on the **Staff** page. They cover the
  whole site, not one organisation.
- **Someone must already be on the staff list.** To add a person who is not there, select
  **Add staff member** at the top of the **Staff** page.
- **Custom roles.** Your site can change what a standard role allows or add roles of its own.
  The dialog lists only the standard roles. See [About custom roles](../reference/about-custom-roles.md).

## Steps

1. Open the educator **Dashboard** (see [How to navigate to the educator interface](navigate-to-the-educator-interface.md)).

2. In the sidebar, select **Staff**. The **Staff** page lists each staff member with an **Edit roles** button. Their roles sit under **Organisation roles** and **Cohort roles**. The box at the top of the sidebar shows your organisation's logo and name.

   ![The educator Dashboard. Staff in the sidebar under Administration is outlined.](../images/educator-give-a-staff-role-02.png)

   *As Nadia Hassan: Staff and Audit log sit under Administration.*

   On a phone: the sidebar is hidden. Select the **Open navigation panel** button, three lines
   beside the page title, then select **Staff**.

   ![The navigation panel open on a phone, with Staff under Administration outlined.](../images/educator-give-a-staff-role-02-phone.png)

   *As Nadia Hassan, on a phone: the panel opens over the page.*

3. On the **Staff** page, find the staff member's row and select **Edit roles**. To shorten a long list, type a name, an email address or a cohort in the search box. The eye icon beside their name opens a quick view instead. The **Edit roles** dialog opens, showing the roles the person holds now.

   ![The Staff list with a row per staff member. Edit roles on Colin Barnes's row is outlined.](../images/educator-give-a-staff-role-03.png)

   *As Nadia Hassan: under Cohort roles, each cohort's name has the person's role beneath it.*

   On a phone: each staff member is a card. **Edit roles** sits under the roles on the card.

   ![Colin Barnes's card on a phone, with Edit roles outlined under his role.](../images/educator-give-a-staff-role-03-phone.png)

   *As Nadia Hassan, on a phone: a card heads each kind of role the person holds.*

4. In the dialog, choose the kind of role to give. For a role on the whole organisation, tick it under **Organisation roles**, then select **Review changes** and go to step 7. For a role on a cohort, select **Add cohort** under **Cohort roles**. This example selects **Add cohort**.

   ![The Edit roles for Colin Barnes dialog. No organisation role is ticked. Add cohort, under Foundations Cohort, is outlined.](../images/educator-give-a-staff-role-04.png)

   *As Nadia Hassan: Colin Barnes's role on Foundations Cohort shows Cohort admin.*

   On a phone: the dialog opens as a sheet from the bottom of the screen. Scroll it to reach
   **Cohort roles**. **Review changes** stays at the bottom.

   ![The Edit roles sheet on a phone, scrolled to Cohort roles. Add cohort is outlined.](../images/educator-give-a-staff-role-04-phone.png)

   *As Nadia Hassan, on a phone: each cohort's role sits under the cohort's name.*

5. Type part of the cohort's name in the search box, then select the cohort in the list below it. The list holds only active cohorts that are not in the dialog yet.

   ![The search box in the Edit roles dialog holds March. The one match, Communication Skills March Intake, is outlined.](../images/educator-give-a-staff-role-05.png)

   *As Nadia Hassan: typing March leaves one cohort in the list.*

6. The cohort joins the **Cohort roles** list, set to **Cohort viewer**. Choose the person's role on it, then select **Review changes**. This example keeps **Cohort viewer**, which lets Colin Barnes see the learners and progress in that cohort and change nothing.

   ![The Edit roles dialog with two cohorts listed. The role for Communication Skills March Intake, set to Cohort viewer, is outlined.](../images/educator-give-a-staff-role-06.png)

   *As Nadia Hassan: Foundations Cohort keeps Cohort admin, and nothing is saved yet.*

7. Check the roles under **Will be added**, then select **Save changes**. A role listed under **Will be deactivated** is one the person loses. Select **Back** to change your choices.

   ![The Review changes for Colin Barnes dialog. Will be added lists Communication Skills March Intake, Cohort viewer. Save changes is outlined.](../images/educator-give-a-staff-role-07.png)

   *As Nadia Hassan: the review lists only what changes, so Foundations Cohort is not on it.*

   On a phone: the review opens from the bottom of the screen, with **Save changes** at its foot.

   ![The Review changes sheet on a phone. Save changes is outlined.](../images/educator-give-a-staff-role-07-phone.png)

   *As Nadia Hassan, on a phone: Will be added names the cohort, then the role.*

8. On the **Staff** page, find the staff member's row again. It now lists the role you gave.

   ![Colin Barnes's row, outlined. Under Cohort roles: Foundations Cohort, Cohort admin, and Communication Skills March Intake, Cohort viewer.](../images/educator-give-a-staff-role-08.png)

   *As Nadia Hassan: Colin Barnes now has a role on two cohorts.*

   On a phone: the staff member's card lists the new role under the ones they already held.

   ![Colin Barnes's card on a phone, outlined, listing his roles on two cohorts.](../images/educator-give-a-staff-role-08-phone.png)

   *As Nadia Hassan, on a phone: each role sits under its cohort's name.*

## Result

The staff member holds the role. The **Audit log** shows a **Role assigned** entry with your name.

To take a role away, select **Edit roles** on their row again. Untick the organisation role, or
choose **No role** for the cohort, then review and save. The review lists the role under **Will be
deactivated** and has a field for your reason. The **Audit log** records the change as **Role
deactivated**.

## Related pages

- [How to navigate to the educator interface](navigate-to-the-educator-interface.md)
- [How to give access to quiz questions](give-access-to-quiz-questions.md)
- [How to view course content](view-course-content.md)
- [About educator roles](../reference/about-educator-roles.md)
- [About custom roles](../reference/about-custom-roles.md)
