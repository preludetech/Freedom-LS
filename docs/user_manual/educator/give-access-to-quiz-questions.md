---
flow: question-bank-access
audience: educator
part: 1 of 2
url_paths:
  - /
  - /educator/organisations/<id>/dashboard
  - /educator/organisations/<id>/courses
  - /educator/organisations/<id>/courses/<id>
  - /educator/organisations/<id>/courses/<id>/__tabs/content
  - /educator/organisations/<id>/staff
source_files:
  - freedom_ls/base/templates/partials/header_bar_user_menu.html
  - freedom_ls/educator_interface/panels/course/data_tables.py
  - freedom_ls/educator_interface/panels/course/instance_view.py
  - freedom_ls/educator_interface/panels/course/content_preview.py
  - freedom_ls/educator_interface/templates/educator_interface/partials/course_outline_actions.html
  - freedom_ls/educator_interface/panels/staff/data_tables.py
  - freedom_ls/educator_interface/panels/staff/actions.py
  - freedom_ls/educator_interface/templates/educator_interface/modal/add_staff_member.html
  - freedom_ls/learner_management/role_assignment.py
  - freedom_ls/learner_management/capabilities.py
  - freedom_ls/role_based_permissions/roles.py
  - docs/product/security-and-data-handling.md
captured: 2946e9cb7
---

# How to give access to quiz questions

Give a staff member the **Question bank viewer** role, so they can read quiz questions, options
and correct answers in the educator interface.

Part 1 of 2. Next: [How to view quiz questions](view-quiz-questions.md).

## Who this is for

Educator with the **Organisation admin** role on the organisation, or **Site admin**. A cohort
admin cannot give this role.

Holding **Organisation admin** does not show you the questions. You see them only if someone
gives you **Question bank viewer** too.

## What the Question bank viewer role allows

Quiz questions, options and correct answers decide whether an assessment is fair. Staff without
**Question bank viewer** still see scores and results, but not the questions behind them:

- In a course's content, each quiz row shows a greyed-out **Needs permission** button in place
  of **Preview**. Selecting it does nothing.
- On a cohort's **Report** tab, the quiz confusions read "Question detail is hidden: you do not
  have permission to view questions."
- On a learner's quiz attempt, the **Paper** reads the same sentence.

When you add the role, the dialog lists every role you can give. This page covers **Question
bank viewer**. **Mark moderator** shows question detail too, alongside changing marks. For the
other roles, see [About educator roles](../reference/about-educator-roles.md).

| What the role does | Detail |
| --- | --- |
| Shows question detail | In course content previews, the quiz confusions on a cohort's **Report** tab, and a learner's quiz attempts. |
| Covers the whole organisation | The dialog shows **Scope: Whole organisation.** There is no cohort to pick. |
| Adds to other roles | It opens no cohorts, learners or courses on its own. The person sees questions only on pages their other roles already let them open. |
| Logs every view | Each time the person opens question detail, the **Audit log** records who, which quizzes and where. |

Whatever you choose, cohort report PDFs never include questions or answers. A superuser sees
question detail without the role, and their views are logged the same way.

## Check what you can see now

1. On any page, select your initials at the top right. The user menu opens.

   ![The learner dashboard. The circle with the initials NN at the top right of the header is outlined.](../images/educator-give-access-to-quiz-questions-01.png)

   *As Educator: your initials sit beside the speech bubble and bell icons.*

2. In the user menu, select **Educator Interface**. The educator **Dashboard** opens.

   ![The user menu with Account, Educator Interface and Sign Out. Educator Interface is outlined.](../images/educator-give-access-to-quiz-questions-02.png)

   *As Educator: the menu shows Educator Interface only to staff with an educator role.*

3. In the sidebar, select **Courses**.

   ![The educator Dashboard. Courses in the sidebar under Teaching is outlined.](../images/educator-give-access-to-quiz-questions-03.png)

   *As Educator: Courses sits under Learners, above Staff and Audit log.*

4. On the **Courses** page, select the course's name. Use the page numbers below the list if the
   course is not on the first page. The cohort names in the row open each cohort instead.

   ![The Courses list. The course name QA Preview Course is outlined.](../images/educator-give-access-to-quiz-questions-04.png)

   *As Educator: each row shows the course's visibility, learners and cohorts.*

5. On the course's page, select the **Content** tab.

   ![The QA Preview Course page with the tabs Overview and Content. The Content tab is outlined.](../images/educator-give-access-to-quiz-questions-05.png)

   *As Educator: the tabs sit under the course name.*

6. Under **Course content**, look at the quiz rows. Each one shows **Needs permission** where
   other rows show **Preview**.

   ![The Course content table. Topics and a survey have Preview buttons. The greyed-out Needs permission button on QA Multi-page quiz is outlined.](../images/educator-give-access-to-quiz-questions-06.png)

   *As Educator without Question bank viewer: topics and surveys still preview, quizzes do not.*

## Give the role

7. In the sidebar, select **Staff**.

   ![The course page. Staff in the sidebar under Administration is outlined.](../images/educator-give-access-to-quiz-questions-07.png)

   *As Educator: Staff and Audit log sit under Administration.*

8. On the **Staff** page, find the staff member's row and select **Add role**. The eye icon beside
   their name opens a quick view instead.

   ![The Staff list with a row per staff member. Add role on Hana Holder's row is outlined.](../images/educator-give-access-to-quiz-questions-08.png)

   *As Educator: each row lists the person's roles and the buttons to change them.*

9. In the **Add a role** dialog, under **Role**, choose **Question bank viewer**. Then select
   **Next**.

   ![The Add a role for Hana Holder dialog. The Question bank viewer option, with its description, is chosen and outlined.](../images/educator-give-access-to-quiz-questions-09.png)

   *As Educator: a role the person already holds shows Already held and cannot be chosen.*

10. Check the **Now** and **After** lists, then select **Confirm**.

    ![The confirmation dialog. After lists Organisation admin and Question bank viewer, both on the whole organisation. Confirm is outlined.](../images/educator-give-access-to-quiz-questions-10.png)

    *As Educator: the dialog repeats the role's description and its scope.*

11. On the **Staff** page, find the staff member's row again. It now lists **Question bank
    viewer**.

    ![Hana Holder's row lists Organisation admin and Question bank viewer, each on the whole organisation, with a Deactivate role button.](../images/educator-give-access-to-quiz-questions-11.png)

    *As Educator: each role has its own Deactivate role button.*

## Result

The staff member can now read quiz questions, options and correct answers in your
organisation. The **Audit log** shows a **Role assigned** entry with your name.

To take the access away, select **Deactivate role** beside **Question bank viewer** on their
row. The **Audit log** records that as **Role deactivated**.

What happens next: the staff member reads the questions. See
[How to view quiz questions](view-quiz-questions.md).

## Related pages

- [How to view quiz questions](view-quiz-questions.md)
- [About educator roles](../reference/about-educator-roles.md)
- [How to review a quiz attempt](review-a-quiz-attempt.md)
- [About quiz attempt records](../reference/about-quiz-attempt-records.md)
- [Educator pages](index.md)
