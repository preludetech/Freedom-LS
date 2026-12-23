---
flow: question-bank-access
audience: educator
part: 1 of 2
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
  - freedom_ls/educator_interface/panels/course/data_tables.py
  - freedom_ls/educator_interface/panels/course/content_preview.py
  - freedom_ls/educator_interface/templates/educator_interface/partials/course_outline_actions.html
  - freedom_ls/learner_management/role_assignment.py
  - freedom_ls/learner_management/capabilities.py
  - freedom_ls/learner_management/queries.py
  - freedom_ls/role_based_permissions/roles.py
  - docs/product/security-and-data-handling.md
captured: 28c5997f9
---

# How to give access to quiz questions

Give a staff member the **Question bank viewer** role, so they can read quiz questions, options
and correct answers in the educator interface. This example signs in as Nadia Hassan, an
organisation admin at Your Brand, and gives the role to Hannah Weber.

Part 1 of 2. Next: [How to view quiz questions](view-quiz-questions.md).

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

A **Cohort admin** cannot open the **Staff** page, where roles are given.

Holding **Organisation admin** does not show you the questions. You see them only if someone
gives you **Question bank viewer** too.

## What the Question bank viewer role allows

Quiz questions, options and correct answers decide whether an assessment is fair. Staff without
**Question bank viewer** still see scores and results, but not the questions behind them:

- In a course's content, each quiz row shows a greyed-out **Needs permission** button in place
  of **Preview**. Selecting it does nothing. See
  [How to view course content](view-course-content.md).
- On a cohort's **Report** tab, the quiz confusions read "Question detail is hidden: you do not
  have permission to view questions."
- On a learner's quiz attempt, the **Paper** reads the same sentence.

The dialog where you give the role lists every other role too. This page covers **Question
bank viewer**. **Mark moderator** shows question detail too, alongside changing marks. So does
**Content maintainer**, which covers the whole site and is not given here. To give any other
role, see [How to give a staff role](give-a-staff-role.md).

| What the role does | Detail |
| --- | --- |
| Shows question detail | In course content previews (including the comments on a quiz), the quiz confusions on a cohort's **Report** tab, and a learner's quiz attempts. |
| Covers the whole organisation | The role is in the dialog's **Organisation roles** list. There is no cohort to pick. |
| Adds to other roles | It opens no cohorts, learners or courses on its own. The person sees questions only on pages their other roles already let them open. |
| Logs every view | Each time the person opens question detail, the **Audit log** records who, which quizzes and where. |

Whatever you choose, cohort report PDFs never include questions or answers. A superuser sees
question detail without the role, and their views are logged the same way.

## Steps

1. Open the educator **Dashboard** (see [How to navigate to the educator interface](navigate-to-the-educator-interface.md)).

2. In the sidebar, select **Staff**. The **Staff** page lists each staff member with an **Edit roles** button. Their roles sit under **Organisation roles** and **Cohort roles**. The box at the top of the sidebar shows your organisation's logo and name.

   ![The educator Dashboard. Staff in the sidebar under Administration is outlined.](../images/educator-give-access-to-quiz-questions-02.png)

   *As Nadia Hassan: Staff and Audit log sit under Administration.*

   On a phone: select the **Open navigation panel** button, three lines beside the page title. The navigation panel opens from the bottom of the screen; select **Staff** in it.

   ![The navigation panel open on a phone, with Staff outlined.](../images/educator-give-access-to-quiz-questions-02-phone.png)

   *As Nadia Hassan, on a phone: the panel holds the same sections as the sidebar.*

3. On the **Staff** page, find the staff member's row and select **Edit roles**. A long list runs over several pages: type a name in the search box, or use the page numbers under the table. The eye icon beside their name opens a quick view instead. The **Edit roles** dialog opens, showing the roles the person holds now.

   ![The Staff list with a row per staff member. Edit roles on Hannah Weber's row is outlined.](../images/educator-give-access-to-quiz-questions-03.png)

   *As Nadia Hassan: each row lists the person's roles beside the buttons to change them.*

   On a phone: each staff member is a card. **Edit roles** sits under the roles on their card.

   ![A staff member's card on a phone. Edit roles, under Hannah Weber's Organisation admin role, is outlined.](../images/educator-give-access-to-quiz-questions-03-phone.png)

   *As Nadia Hassan, on a phone: Deactivate staff member sits under Edit roles.*

4. In the dialog, under **Organisation roles**, tick **Question bank viewer**. Then select **Review changes**.

   ![The Edit roles for Hannah Weber dialog. Organisation admin is ticked. Question bank viewer is ticked and outlined.](../images/educator-give-access-to-quiz-questions-04.png)

   *As Nadia Hassan: Organisation admin is ticked because Hannah Weber already holds it.*

   On a phone: the dialog opens from the bottom of the screen. Scroll the list of roles inside it; **Review changes** stays at its foot.

   ![The Edit roles dialog on a phone, with Question bank viewer ticked and outlined.](../images/educator-give-access-to-quiz-questions-04-phone.png)

   *As Nadia Hassan, on a phone: each role's description wraps under its name.*

5. Check that **Will be added** lists **Question bank viewer**, then select **Save changes**. Select **Back** to change your choices.

   ![The Review changes for Hannah Weber dialog. Will be added lists Question bank viewer. Save changes is outlined.](../images/educator-give-access-to-quiz-questions-05.png)

   *As Nadia Hassan: the review lists only what changes, so Organisation admin is not on it.*

   On a phone: the review opens from the bottom of the screen, with **Save changes** at its foot.

   ![The Review changes dialog on a phone. Save changes is outlined.](../images/educator-give-access-to-quiz-questions-05-phone.png)

   *As Nadia Hassan, on a phone: Will be added lists the new role.*

6. On the **Staff** page, find the staff member's row again. It now lists **Question bank viewer** under **Organisation roles**.

   ![Hannah Weber's row, outlined, lists Organisation admin and Question bank viewer.](../images/educator-give-access-to-quiz-questions-06.png)

   *As Nadia Hassan: Hannah Weber holds both roles.*

   On a phone: the staff member's card lists both roles.

   ![Hannah Weber's card on a phone, outlined, listing Organisation admin and Question bank viewer.](../images/educator-give-access-to-quiz-questions-06-phone.png)

   *As Nadia Hassan, on a phone: the new role sits under the one Hannah already held.*

## Result

The staff member can now read quiz questions, options and correct answers in your
organisation. The **Audit log** shows a **Role assigned** entry with your name.

To take the access away, select **Edit roles** on their row again and untick **Question bank
viewer**, then review and save. The **Audit log** records that as **Role deactivated**.

What happens next: the staff member reads the questions. See
[How to view quiz questions](view-quiz-questions.md).

## Related pages

- [How to give a staff role](give-a-staff-role.md)
- [How to view course content](view-course-content.md)
- [How to view quiz questions](view-quiz-questions.md)
- [About educator roles](../reference/about-educator-roles.md)
- [Educator pages](index.md)
