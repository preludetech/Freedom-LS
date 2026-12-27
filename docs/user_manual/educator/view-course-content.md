---
flow: view-course-content
audience: educator
url_paths:
  - /educator/organisations/<id>/dashboard
  - /educator/organisations/<id>/courses
  - /educator/organisations/<id>/courses/<id>
  - /educator/organisations/<id>/courses/<id>/__tabs/content
source_files:
  - freedom_ls/educator_interface/panels/course/config.py
  - freedom_ls/educator_interface/panels/course/data_tables.py
  - freedom_ls/educator_interface/panels/course/filters.py
  - freedom_ls/educator_interface/panels/course/instance_view.py
  - freedom_ls/educator_interface/panels/course/content_preview.py
  - freedom_ls/educator_interface/templates/educator_interface/partials/course_outline_actions.html
  - freedom_ls/educator_interface/templates/educator_interface/partials/course_outline_comment_badge.html
  - freedom_ls/educator_interface/templates/educator_interface/partials/course_outline_comments.html
  - freedom_ls/educator_interface/templates/educator_interface/partials/course_outline_comment_total.html
  - freedom_ls/educator_interface/templates/educator_interface/partials/course_outline_card.html
  - freedom_ls/educator_interface/panels/common/question_detail.py
  - freedom_ls/educator_interface/panels/common/request.py
  - freedom_ls/base_roles/roles.py
  - freedom_ls/learner_management/capabilities.py
  - freedom_ls/learner_management/queries.py
captured: d4da4f9ac
ends_on: Content
---

# How to view course content

Open a course's **Content** tab, where you see every part, topic and quiz in the course, in the
order learners meet them. This example signs in as Nadia Hassan, an educator at Your Brand, and
opens the course Professional Communication.

## Who this is for

Educator.

## Who can do this

| Role | Can do this |
| --- | --- |
| Site admin | Yes |
| Organisation admin | Yes |
| Cohort admin | Yes, and hidden courses only through cohorts they hold |
| Cohort viewer | Yes, and hidden courses only through cohorts they hold |
| Organisation staff viewer | No |
| Organisation staff and roles viewer | No |
| Question bank viewer | Yes, with another role that opens the course content |
| Mark moderator | Yes |
| Content maintainer | Yes, and courses outside the **Courses** list only through a comment on them |

The table shows the standard roles. [About educator roles](../reference/about-educator-roles.md)
says what each role covers.

## Steps

1. Open the educator **Dashboard** (see [How to navigate to the educator interface](navigate-to-the-educator-interface.md)).

2. In the sidebar, select **Courses**. The **Courses** page lists the courses you can open, with each course's visibility, learners and cohorts.

   ![The educator Dashboard. Courses in the sidebar under Teaching is outlined.](../images/educator-view-course-content-02.png)

   *As Nadia Hassan: Courses sits under Learners in the sidebar.*

   On a phone: the sidebar is hidden. Select the **Open navigation panel** button, three lines
   beside the page title, then select **Courses**.

   ![The navigation panel open on a phone, with Courses outlined.](../images/educator-view-course-content-02-phone.png)

   *As Nadia Hassan, on a phone: the navigation panel holds the same sections as the sidebar.*

3. On the **Courses** page, select the course's name. To find it in a long list, type part of its title in **Search** first. The list leaves out retired courses until you choose **Retired** in the **Status** filter. The cohort names in the row open each cohort instead. The course's page opens with tabs under its name.

   ![The Courses list searched for Professional, showing two courses. The course name Professional Communication is outlined.](../images/educator-view-course-content-03.png)

   *As Nadia Hassan: each row shows the course's visibility, learners and cohorts.*

   On a phone: each course is a card instead of a table row. Select the course's name at the top
   of its card.

   ![The Courses list on a phone, shown as cards. The name Professional Communication on its card is outlined.](../images/educator-view-course-content-03-phone.png)

   *As Nadia Hassan, on a phone: the card lists the course's visibility, active learners and cohorts.*

4. On the course's page, select the **Content** tab. The **Content** tab lists the course's parts, topics and quizzes in order, each with a **Preview** button.

   ![The Professional Communication page on its Overview tab. The Content tab, beside Overview, is outlined.](../images/educator-view-course-content-04.png)

   *As Nadia Hassan: the tabs sit under the course name.*

5. Under **Course content**, read the quiz rows, marked **Quiz** in the **Type** column. Each one reads **Quiz questions hidden** where other rows show **Preview**. Select the arrow beside a part to see the rows inside it.

   A speech bubble with a number beside **Preview** counts the open comments educators have left on that item. Select it to open the preview and read them. To add your own or reply, see [How to comment on course content](comment-on-course-content.md).

   While a part is closed, its speech bubble counts the open comments on everything inside it. Here **Giving feedback** shows 1. Select the speech bubble to open the part, and the number moves to the row the comment is on. A form with an arrow, such as **Feedback survey**, works the same way: closed, its number adds the form's own comments to those on its pages.

   The line under the table says which role you need: "To see quiz questions, you need the Question bank viewer role." A holder sees **Preview** on the quiz rows instead. To get the role, ask an organisation admin to follow [How to give a staff role](give-a-staff-role.md).

   ![The Course content table. A closed part shows a speech bubble with 1. The words Quiz questions hidden on Tools and tone quiz are outlined.](../images/educator-view-course-content-05.png)

   *As Nadia Hassan: topics and surveys still preview, quizzes do not.*

   On a phone: each item is a card, with **Preview** or **Quiz questions hidden** under its type.

   ![The Course content cards on a phone. The words Quiz questions hidden on Tools and tone quiz are outlined.](../images/educator-view-course-content-05-phone.png)

   *As Nadia Hassan, on a phone: the line about the role sits under the last card.*

## Result

You are on the course's **Content** tab and can see every item in the course.

## Related pages

- [How to comment on course content](comment-on-course-content.md)
- [How to navigate to the educator interface](navigate-to-the-educator-interface.md)
- [How to give a staff role](give-a-staff-role.md)
- [How to view quiz questions](view-quiz-questions.md)
- [About educator roles](../reference/about-educator-roles.md)
