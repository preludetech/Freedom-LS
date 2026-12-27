---
flow: question-bank-access
audience: educator
part: 2 of 2
url_paths:
  - /educator/organisations/<id>/courses/<id>/__tabs/content
  - /educator/organisations/<id>/cohorts/<id>/__tabs/report
  - /educator/organisations/<id>/audit-log
source_files:
  - freedom_ls/educator_interface/panels/course/data_tables.py
  - freedom_ls/educator_interface/panels/course/instance_view.py
  - freedom_ls/educator_interface/panels/course/content_preview.py
  - freedom_ls/educator_interface/templates/educator_interface/partials/course_outline_actions.html
  - freedom_ls/educator_interface/templates/educator_interface/partials/course_outline_comment_badge.html
  - freedom_ls/educator_interface/templates/educator_interface/partials/course_outline_comments.html
  - freedom_ls/educator_interface/templates/educator_interface/partials/course_outline_comment_total.html
  - freedom_ls/educator_interface/templates/educator_interface/partials/course_outline_card.html
  - freedom_ls/educator_interface/templates/educator_interface/partials/content_with_comments.html
  - freedom_ls/educator_interface/templates/educator_interface/partials/content_comments_column.html
  - freedom_ls/educator_interface/templates/educator_interface/modal/content_preview.html
  - freedom_ls/educator_interface/panels/cohort/data_tables.py
  - freedom_ls/educator_interface/panels/cohort/instance_view.py
  - freedom_ls/educator_interface/panels/cohort/report_panels.py
  - freedom_ls/educator_interface/templates/educator_interface/panels/cohort_report_body_region.html
  - freedom_ls/educator_interface/panels/common/question_detail.py
  - freedom_ls/educator_interface/panels/audit_log/data_tables.py
  - freedom_ls/educator_interface/panels/audit_log/filters.py
  - freedom_ls/audit_log/actions.py
  - freedom_ls/learner_management/capabilities.py
  - freedom_ls/learner_management/queries.py
  - freedom_ls/base_roles/roles.py
  - docs/product/security-and-data-handling.md
captured: d4da4f9ac
---

# How to view quiz questions

Read a course's quiz questions and correct answers in the course's content. This example signs in
as Hannah Weber, a Your Brand organisation admin who now holds **Question bank viewer**, and
previews the Module quiz in Professional Communication.

Part 2 of 2. Previous: [How to give access to quiz questions](give-access-to-quiz-questions.md).

## Who this is for

Educator.

## Who can do this

| Role | Can do this |
| --- | --- |
| Site admin | No |
| Organisation admin | No |
| Cohort admin | No |
| Cohort viewer | No |
| Organisation staff viewer | No |
| Organisation staff and roles viewer | No |
| Question bank viewer | Yes, with another role that opens the course content or the cohort's report |
| Mark moderator | Yes |
| Content maintainer | Yes, and a cohort's report only with another role that opens it |

The table shows the standard roles. [About educator roles](../reference/about-educator-roles.md)
says what each role covers. A superuser sees question detail without a role.

The **Question bank viewer** role shows questions only on pages your other roles already open.
To read a cohort's report you also need a role that covers the cohort, such as **Cohort
viewer**. Without either role, ask an organisation admin to follow
[How to give access to quiz questions](give-access-to-quiz-questions.md).

Each time you open question detail, the **Audit log** records it, with your name. Opening the
page around it, such as a course's **Content** tab, is not logged.

## Preview a quiz

1. Open the course's **Content** tab (see [How to view course content](view-course-content.md)).

2. Under **Course content**, select the arrow beside a part to open it, if the quiz sits inside one. The quiz rows show **Preview**, not **Quiz questions hidden**. A speech bubble on a closed part counts the open comments inside it, and selecting it opens the part too.

   ![The Course content table. Tools and tone quiz has a Preview button. The arrow beside Giving feedback is outlined.](../images/educator-view-quiz-questions-02.png)

   *As Hannah Weber, with Question bank viewer: quiz rows show Preview, not Quiz questions hidden.*

   On a phone: each item is a card. The arrow sits to the left of the part's number.

   ![The course content cards on a phone. The arrow beside Giving feedback is outlined.](../images/educator-view-quiz-questions-02-phone.png)

   *As Hannah Weber, on a phone: Preview sits under the type on each card that has one.*

3. On the quiz's row, select **Preview**. A preview dialog opens.

   ![Giving feedback opened to show Preparing what to say and Module quiz. The Preview button on Module quiz is outlined.](../images/educator-view-quiz-questions-03.png)

   *As Hannah Weber: the rows inside a part are numbered 3.1, 3.2 and so on.*

   On a phone: **Preview** sits under the type on the quiz's card.

   ![The Module quiz card on a phone. Its Preview button is outlined.](../images/educator-view-quiz-questions-03-phone.png)

   *As Hannah Weber, on a phone: the cards inside a part are numbered 3.1, 3.2 and so on.*

4. In the dialog, scroll past the quiz's settings to **Quiz questions**. Each correct option is marked **Correct answer**. The **Comments** column beside the quiz shows what other educators have said about it.

   ![The Module quiz preview with Quiz questions outlined and correct options marked Correct answer. A comment sits beside question 2.](../images/educator-view-quiz-questions-04.png)

   *As Hannah Weber: Previous and Next step through the course's other items.*

   On a phone: the preview fills the screen. Scroll inside it to reach **Quiz questions**. The comments come after the last question.

   ![The Module quiz preview filling a phone screen, with Quiz questions outlined.](../images/educator-view-quiz-questions-04-phone.png)

   *As Hannah Weber, on a phone: Previous and Next stay at the foot of the screen.*

A quiz with more than one page opens on its settings first. Its questions are on its page rows,
or one **Next** away in the dialog. Each quiz page you open is logged once.

## Read a learner's quiz attempt

With **Question bank viewer**, a learner's quiz attempt shows its whole **Paper**: each
question, the learner's answer and the correct answer. See
[How to review a quiz attempt](review-a-quiz-attempt.md).

## Result

You have read a quiz's questions and correct answers. Each quiz page you open is recorded in the
**Audit log** as **Question detail viewed**, with your name, the time and the place. The cohort
report shows which questions a cohort got wrong, under **Quiz confusions across the cohort** (see
[How to open a cohort report](open-a-cohort-report.md)).

## Related pages

- [How to give access to quiz questions](give-access-to-quiz-questions.md)
- [How to view course content](view-course-content.md)
- [How to open a cohort report](open-a-cohort-report.md)
- [How to review a quiz attempt](review-a-quiz-attempt.md)
- [About educator roles](../reference/about-educator-roles.md)
