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
  - freedom_ls/role_based_permissions/roles.py
  - docs/product/security-and-data-handling.md
captured: 0e3d24e5b
---

# How to view quiz questions

Read a course's quiz questions and correct answers, see which questions a cohort got wrong, and
find the record of each time you looked.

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

2. Under **Course content**, select the arrow beside a part to open it, if the quiz sits inside one. The quiz rows show **Preview**, not **Needs permission**.

   ![The Course content table. Every row, quizzes included, has a Preview button. The arrow beside Module one is outlined.](../images/educator-view-quiz-questions-02.png)

   *As Hana Holder (Educator) with Question bank viewer: quiz rows show Preview, not Needs permission.*

3. On the quiz's row, select **Preview**. A preview dialog opens.

   ![Module one opened to show Inside the part and Module quiz. The Preview button on Module quiz is outlined.](../images/educator-view-quiz-questions-03.png)

   *As Hana Holder (Educator): the rows inside a part are numbered 3.1, 3.2 and so on.*

4. In the dialog, scroll past the quiz's settings to **Quiz questions**. Each correct option is marked **Correct answer**.

   ![The Module quiz preview. Under Quiz questions, Mercury, Two and Seven are each marked Correct answer.](../images/educator-view-quiz-questions-04.png)

   *As Hana Holder (Educator): Previous and Next step through the course's other items.*

A quiz with more than one page opens on its settings first. Its questions are on its page rows,
or one **Next** away in the dialog. Each quiz page you open is logged once.

## See which questions a cohort got wrong

5. Open the cohort's **Report** tab (see [How to open a cohort report](open-a-cohort-report.md)).

6. Scroll to **Quiz confusions across the cohort**. Each quiz lists the questions learners got wrong, the correct answer in green and the wrong answers chosen in red.

   ![Quiz confusions for Module quiz and QA Multi-page quiz. Each row shows a question, its correct answers, the incorrect answers chosen and how many learners got it wrong.](../images/educator-view-quiz-questions-06.png)

   *As Hana Holder (Educator) with Question bank viewer: ×1 after an answer is how many learners chose it.*

Each time the report loads or you refresh it, the **Audit log** records one view for the
cohort. The PDF you download from the **Report** tab never includes questions.

## Read a learner's quiz attempt

With **Question bank viewer**, a learner's quiz attempt shows its whole **Paper**: each
question, the learner's answer and the correct answer. See
[How to review a quiz attempt](review-a-quiz-attempt.md).

## Find the record of your views

7. In the sidebar, select **Audit log**. The **Audit log** page lists what happened in the organisation, newest first.

   ![The cohort page. Audit log in the sidebar under Administration is outlined.](../images/educator-view-quiz-questions-07.png)

   *As Hana Holder (Educator): Audit log shows only to staff who may read it, such as an organisation admin.*

8. On the **Audit log** page, find the entries labelled **Question detail viewed**. To list only those, select **Add filter**, then filter **What** by **Question detail viewed**.

   ![The Audit log. The newest entries are Question detail viewed by Hana Holder, for a cohort report and a course preview. The first is outlined.](../images/educator-view-quiz-questions-08.png)

   *As Hana Holder (Educator): the text after the label says where the view happened and which quizzes it showed.*

## Result

You have read a quiz's questions and correct answers, and seen which ones a cohort got wrong.
Each view is in the **Audit log** under **Question detail viewed**, with your name, the time and
the place:

| Where you looked | What the entry says | Target |
| --- | --- | --- |
| A course's **Content** tab | **Course preview:** and the quiz | The course |
| A cohort's **Report** tab | **Cohort report:** and the quizzes | The cohort |
| A learner's quiz attempt | **Attempt review:** and the quiz | The attempt |

Anyone who can read your organisation's **Audit log** sees these entries.

## Related pages

- [How to give access to quiz questions](give-access-to-quiz-questions.md)
- [How to view course content](view-course-content.md)
- [How to open a cohort report](open-a-cohort-report.md)
- [How to review a quiz attempt](review-a-quiz-attempt.md)
- [About educator roles](../reference/about-educator-roles.md)
