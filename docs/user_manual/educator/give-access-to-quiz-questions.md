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
  - freedom_ls/educator_interface/templates/educator_interface/modal/add_staff_member.html
  - freedom_ls/educator_interface/panels/course/data_tables.py
  - freedom_ls/educator_interface/panels/course/content_preview.py
  - freedom_ls/educator_interface/templates/educator_interface/partials/course_outline_actions.html
  - freedom_ls/learner_management/role_assignment.py
  - freedom_ls/learner_management/capabilities.py
  - freedom_ls/learner_management/queries.py
  - freedom_ls/role_based_permissions/roles.py
  - docs/product/security-and-data-handling.md
captured: 0e3d24e5b
---

# How to give access to quiz questions

Give a staff member the **Question bank viewer** role, so they can read quiz questions, options
and correct answers in the educator interface.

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

When you add the role, the dialog lists every role you can give. This page covers **Question
bank viewer**. **Mark moderator** shows question detail too, alongside changing marks. To give
any other role, see [How to give a staff role](give-a-staff-role.md).

| What the role does | Detail |
| --- | --- |
| Shows question detail | In course content previews, the quiz confusions on a cohort's **Report** tab, and a learner's quiz attempts. |
| Covers the whole organisation | The dialog shows **Scope: Whole organisation.** There is no cohort to pick. |
| Adds to other roles | It opens no cohorts, learners or courses on its own. The person sees questions only on pages their other roles already let them open. |
| Logs every view | Each time the person opens question detail, the **Audit log** records who, which quizzes and where. |

Whatever you choose, cohort report PDFs never include questions or answers. A superuser sees
question detail without the role, and their views are logged the same way.

## Steps

1. Open the educator **Dashboard** (see [How to navigate to the educator interface](navigate-to-the-educator-interface.md)).

2. In the sidebar, select **Staff**. The **Staff** page lists each staff member with their roles, where each role applies and the buttons to change them.

   ![The educator Dashboard. Staff in the sidebar under Administration is outlined.](../images/educator-give-access-to-quiz-questions-02.png)

   *As Nolan Nonholder (Educator): Staff and Audit log sit under Administration.*

3. On the **Staff** page, find the staff member's row and select **Add role**. The eye icon beside their name opens a quick view instead. The **Add a role** dialog opens.

   ![The Staff list with a row per staff member. Add role on Hana Holder's row is outlined.](../images/educator-give-access-to-quiz-questions-03.png)

   *As Nolan Nonholder (Educator): each row lists the person's roles and the buttons to change them.*

4. In the dialog, under **Role**, choose **Question bank viewer**. Then select **Next**.

   ![The Add a role for Hana Holder dialog. The Question bank viewer option, with its description, is chosen and outlined.](../images/educator-give-access-to-quiz-questions-04.png)

   *As Nolan Nonholder (Educator): a role the person already holds shows Already held and cannot be chosen.*

5. Check the **Now** and **After** lists, then select **Confirm**.

   ![The confirmation dialog. After lists Organisation admin and Question bank viewer, both on the whole organisation. Confirm is outlined.](../images/educator-give-access-to-quiz-questions-05.png)

   *As Nolan Nonholder (Educator): the dialog repeats the role's description and its scope.*

6. On the **Staff** page, find the staff member's row again. It now lists **Question bank viewer**.

   ![Hana Holder's row lists Organisation admin and Question bank viewer, each on the whole organisation, with a Deactivate role button beside each.](../images/educator-give-access-to-quiz-questions-06.png)

   *As Nolan Nonholder (Educator): each role has its own Deactivate role button.*

## Result

The staff member can now read quiz questions, options and correct answers in your
organisation. The **Audit log** shows a **Role assigned** entry with your name.

To take the access away, select **Deactivate role** beside **Question bank viewer** on their
row. The **Audit log** records that as **Role deactivated**.

What happens next: the staff member reads the questions. See
[How to view quiz questions](view-quiz-questions.md).

## Related pages

- [How to give a staff role](give-a-staff-role.md)
- [How to view course content](view-course-content.md)
- [How to view quiz questions](view-quiz-questions.md)
- [About educator roles](../reference/about-educator-roles.md)
- [Educator pages](index.md)
