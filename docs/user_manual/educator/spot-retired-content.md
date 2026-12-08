---
flow: retire-content
audience: educator
part: 2 of 2
url_paths:
  - /
  - /educator/organisations/<id>/dashboard
  - /educator/organisations/<id>/cohorts
  - /educator/organisations/<id>/cohorts/<id>
  - /educator/organisations/<id>/cohorts/<id>/__tabs/report
  - /educator/organisations/<id>/learners
  - /educator/organisations/<id>/learners/<id>
source_files:
  - freedom_ls/educator_interface/panels/common/badges.py
  - freedom_ls/educator_interface/panels/learner/quiz_attempt.py
  - freedom_ls/educator_interface/templates/educator_interface/partials/quiz_attempt_version.html
  - freedom_ls/educator_interface/templatetags/educator_tags.py
  - freedom_ls/educator_interface/panels/cohort/instance_view.py
  - freedom_ls/educator_interface/panels/cohort/report_panels.py
  - freedom_ls/educator_interface/templates/educator_interface/panels/cohort_report_body_region.html
  - freedom_ls/educator_interface/panels/learner/data_tables.py
  - freedom_ls/educator_interface/panels/learner/data_table_panels.py
  - freedom_ls/educator_interface/panels/learner/panels.py
  - freedom_ls/educator_interface/templates/educator_interface/panels/learner_registrations.html
  - freedom_ls/educator_interface/templates/educator_interface/data-table-cells/learner_courses.html
  - freedom_ls/educator_interface/templates/educator_interface/data-table-cells/course_title.html
  - freedom_ls/educator_interface/panels/course/data_tables.py
  - freedom_ls/educator_interface/panels/course/instance_view.py
  - freedom_ls/educator_interface/panels/course/content_preview.py
  - freedom_ls/reports/indexes.py
  - freedom_ls/reports/gather.py
  - freedom_ls/reports/templates/reports/partials/course_summary_table.html
  - freedom_ls/reports/templates/reports/partials/learner_detail.html
  - freedom_ls/base/templates/partials/header_bar_user_menu.html
captured: 2fded642a
---

# How to spot retired content

Find the course content a course author has retired, in your cohort's report and on a learner's
page, and read what your learners did with it.

Part 2 of 2. Previous: [How to retire course content](../author/retire-course-content.md).

## Who this is for

Educator. You see retired content in every cohort and for every learner you can see in the
educator interface.

## What Retired means

A course author retires content by removing it from the course's files. Learners no longer see
it. Every record your learners made on it stays, and you can still read it. A grey **Retired**
badge marks it wherever it appears.

Where the badge appears:

| Where | What it marks |
| --- | --- |
| The cohort **Report** tab | A topic or quiz in **Last item completed**, a quiz column, a question in **Quiz confusions**, and its options |
| The **Learners** page | A course in a learner's list of courses |
| A learner's **Registrations** panel | A registered course |
| A cohort's **Courses** tab | A registered course |
| A quiz attempt's **Paper** | A question, in its version line: **Version 1 · Retired**. The paper still shows the wording the learner answered |
| The **Courses** page and a course's page | The course, and its retired parts, topics, quizzes, questions and options in the content preview |

What retiring changes in the numbers:

- **Completion** counts only live content. A retired topic or quiz drops out of the item count,
  so a learner's percentage can rise when the author retires something they had not done.
- **Quiz scores** stay as recorded. A retired question still shows in **Quiz confusions**, with
  the answers learners chose.
- **Registrations** stay active. A learner registered on a retired course keeps the
  registration, but can't open the course.

The badge doesn't show everywhere yet. The cohort list, the cohort's **Overview** tab and the
course headings in the report show a retired course without it.

## Check the cohort report

1. On any page, select your initials at the top right. The user menu opens.

   ![The learner dashboard. The circle with the initials DE at the top right of the header is outlined.](../images/educator-spot-retired-content-01.png)

   *As Educator: your initials sit beside the speech bubble and bell icons.*

2. In the user menu, select **Educator Interface**. The educator **Dashboard** opens.

   ![The user menu with Account, Educator Interface, Admin Panel and Sign Out. Educator Interface is outlined.](../images/educator-spot-retired-content-02.png)

   *As Educator: the menu shows Educator Interface only to staff with an educator role.*

3. In the sidebar, select **Cohorts**.

   ![The educator Dashboard. Cohorts in the sidebar under Teaching is outlined.](../images/educator-spot-retired-content-03.png)

   *As Educator: Cohorts sits between Dashboard and Learners.*

4. On the **Cohorts** page, select the cohort's name. This example selects **QA Retire Cohort**.
   The eye icon beside the name opens a quick view instead.

   ![The Cohorts page listing ten cohorts. The name QA Retire Cohort is outlined.](../images/educator-spot-retired-content-04.png)

   *As Educator: each row lists the cohort's courses. A retired course has a **Retired** badge.*

5. On the cohort's page, select the **Report** tab.

   ![The QA Retire Cohort page with the tabs Overview, Learners, Courses, Report, Settings and History. The Report tab is outlined.](../images/educator-spot-retired-content-05.png)

   *As Educator: the Overview tab opens first.*

6. Under **Summary of learner progress**, find each course's table. Read **Last item completed**
   for a **Retired** badge.

   ![The Course Parts summary table. The last item completed for Cohort 1, What to Expect, is outlined with a Retired badge.](../images/educator-spot-retired-content-06.png)

   *As Educator: the retired topic What to Expect is out of the item count, so Cohort 1 shows 1 of 6 items.*

7. Scroll to **Quiz confusions across the cohort**. A retired question has a **Retired** badge
   after its wording. A retired option has one inside its chip, under the question or under
   **Incorrect answers chosen**.

   ![The Shuffled quiz confusions table. The Retired badges on What colour is the sky at midday?, its answer Blue and the chosen option Green are outlined.](../images/educator-spot-retired-content-07.png)

   *As Educator: Green ×1 means one learner chose Green on the retired question.*

## Check a learner's courses

8. In the sidebar, select **Learners**.

   ![The QA Retire Cohort Report tab. Learners in the sidebar under Teaching is outlined.](../images/educator-spot-retired-content-08.png)

   *As Educator: Learners sits between Cohorts and Courses.*

9. On the **Learners** page, find the **Retired** badge beside a course in the courses column.
   Then select the learner's name. This example searches for **qa-cohort** and selects **Cohort
   1**. The eye icon beside the name opens the learner's quick view instead, and the cohort's
   name opens the cohort's page.

   ![The Learners page searched for qa-cohort. Cohort 1 and Cohort 2 each list Functionality Demo - show end with Topic with a Retired badge. The name Cohort 1 is outlined.](../images/educator-spot-retired-content-09.png)

   *As Educator: the retired course keeps its progress bar.*

10. On the learner's **Overview** tab, read the **Registrations** panel. A retired course has a
    **Retired** badge beside its **Active** status.

    ![The Registrations panel listing three courses via QA Retire Cohort. The Retired badge on Functionality Demo - show end with Topic is outlined.](../images/educator-spot-retired-content-10.png)

    *As Educator: the registration stays active, but the learner can't open the course.*

## Result

You know which of your cohort's content is retired, and how far each learner got with it before
it went. The records stay as they were, so you can still answer questions about what a learner
did.

To bring retired content back, ask the course author. They restore its files and load them, and
the badge goes. See [How to retire course content](../author/retire-course-content.md).

## Related pages

- [How to retire course content](../author/retire-course-content.md)
- [How to review a quiz attempt](review-a-quiz-attempt.md)
- [How to view quiz questions](view-quiz-questions.md)
- [About quiz attempt records](../reference/about-quiz-attempt-records.md)
- [Educator pages](index.md)
