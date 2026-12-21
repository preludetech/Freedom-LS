---
flow: retire-content
audience: educator
part: 2 of 2
url_paths:
  - /educator/organisations/<id>/dashboard
  - /educator/organisations/<id>/cohorts
  - /educator/organisations/<id>/cohorts/<id>
  - /educator/organisations/<id>/cohorts/<id>/__tabs/report
  - /educator/organisations/<id>/learners
  - /educator/organisations/<id>/learners/<id>
  - /educator/organisations/<id>/learners/<id>/__tabs/courses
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
  - freedom_ls/educator_interface/templates/educator_interface/panels/learner_courses.html
  - freedom_ls/educator_interface/panels/common/registration_actions.py
  - freedom_ls/educator_interface/templates/educator_interface/data-table-cells/course_title.html
  - freedom_ls/educator_interface/panels/course/data_tables.py
  - freedom_ls/educator_interface/panels/course/instance_view.py
  - freedom_ls/educator_interface/panels/course/content_preview.py
  - freedom_ls/reports/indexes.py
  - freedom_ls/reports/gather.py
  - freedom_ls/reports/report_data.py
  - freedom_ls/reports/templates/reports/partials/course_summary_table.html
  - freedom_ls/reports/templates/reports/partials/learner_detail.html
  - freedom_ls/role_based_permissions/roles.py
  - freedom_ls/learner_management/capabilities.py
  - freedom_ls/learner_management/queries.py
  - freedom_ls/learner_management/role_assignment.py
captured: 5790fa55c
---

# How to spot retired content

Find the course content a course author has retired, in your cohort's report and on a learner's
page, and read what your learners did with it. This example signs in as Amara Okafor, an
administrator at Your Brand, and checks the cohort Warehouse Induction Retire Review and its learner Yusuf Karim.

Part 2 of 2. Previous: [How to retire course content](../author/retire-course-content.md).

## Who this is for

Educator.

## Who can do this

| Role | Can do this |
| --- | --- |
| Site admin | Yes |
| Organisation admin | Yes |
| Cohort admin | Yes, on cohorts they hold |
| Cohort viewer | Yes, on cohorts they hold |
| Organisation staff viewer | No |
| Organisation staff and roles viewer | No |
| Question bank viewer | Yes, with another role that opens the cohort report |
| Mark moderator | Yes |

The table shows the standard roles. [About educator roles](../reference/about-educator-roles.md)
says what each role covers. You see retired content in every cohort and for every learner you can
see in the educator interface.

## What Retired means

A course author retires content by removing it from the course's files. Learners no longer see
it. Every record your learners made on it stays, and you can still read it. A grey **Retired**
badge marks it wherever it appears.

Where the badge appears:

| Where | What it marks |
| --- | --- |
| The cohort **Report** tab | A course's heading, a topic or quiz in **Last item completed**, a quiz column, a question in **Quiz confusions**, and its options |
| The **Cohorts** page | A course in a cohort's list of courses |
| A cohort's **Overview** tab | A course under **Course completion** |
| The **Learners** page | A course in a learner's list of courses |
| A learner's **Registrations** panel | A registered course. Its row offers no **Extend deadline** or **Pause course** |
| A learner's **Courses** tab | A course. Its row offers no **Restart course** |
| A cohort's **Courses** tab | A registered course |
| A quiz attempt's **Paper** | A question, in its version line: **Version 1 · Retired**. The paper still shows the wording the learner answered |
| The **Courses** page and a course's page | The course, and its retired parts, topics, quizzes, questions and options in the content preview |

What retiring changes in the numbers:

- **Completion** counts only live content. A retired topic or quiz drops out of the item count,
  so a learner's percentage can rise when the author retires something they had not done.
- **A retired course** keeps the figures it had on the day it was retired. Its items count as the
  course held them then, and it raises no at-risk flags. See
  [About learner progress and at-risk flags](../reference/about-learner-progress-and-at-risk-flags.md).
- **Quiz scores** stay as recorded. A retired question still shows in **Quiz confusions**, with
  the answers learners chose.
- **Registrations** stay active. A learner registered on a retired course keeps the
  registration, but can't open the course.

## Check the cohort report

1. Open the cohort's **Report** tab (see [How to open a cohort report](open-a-cohort-report.md)).

2. Under **Summary of learner progress**, find each course's table. Read **Last item completed**
   for a **Retired** badge. Each table lists the cohort's learners with how far they got.

   ![The Forklift Operator Induction summary table. The last item completed for Ingrid Olsen, Charging the Battery, is outlined with a Retired badge.](../images/educator-spot-retired-content-02.png)

   *As Amara Okafor: the retired topic Charging the Battery is out of the item count, so Ingrid Olsen shows 2 of 4 items.*

   On a phone: the table is wider than the screen. Swipe it to the left to reach **Last item
   completed**.

   ![The Forklift Operator Induction table on a phone, swiped to the left. Charging the Battery with its Retired badge is outlined.](../images/educator-spot-retired-content-02-phone.png)

   *As Amara Okafor, on a phone: the learner's name scrolls out of view as you swipe.*

3. Find the table of a retired course. Its heading has a **Retired** badge, and the line under it
   reads **Progress as of**, then the day the course was retired. Every figure in the table is
   as it stood that day.

   ![The Cold Store Procedures summary table. Its heading, with a Retired badge, is outlined above the line Progress as of 19 Dec 2026.](../images/educator-spot-retired-content-03.png)

   *As Amara Okafor: Yusuf Karim had finished 2 of the course's 7 items when it was retired.*

   The item count is the items the course held when it was retired, so a learner who had started
   keeps their figure. Every item in a retired course is retired too, so each **Last item
   completed** carries a **Retired** badge.

4. Scroll to **Quiz confusions across the cohort**, which lists the questions learners got wrong.
   A retired question has a **Retired** badge after its wording. A retired option has one inside its chip, under the question or under
   **Incorrect answers chosen**.

   ![The Stock Handling Quiz confusions table. The row for Where do damaged goods go?, with Retired badges on the question and two options, is outlined.](../images/educator-spot-retired-content-04.png)

   *As Amara Okafor: Back on the shelf ×2 means two learners chose it on the retired question.*

   On a phone: each question shows as a card, with **Incorrect answers chosen** and **Got it
   wrong** under the question.

   ![The quiz confusions on a phone, one card per question. The chip Back on the shelf, Retired, ×2 is outlined.](../images/educator-spot-retired-content-04-phone.png)

   *As Amara Okafor, on a phone: the wrong answer sits under the question.*

## Check a learner's courses

5. In the sidebar, select **Learners**. The **Learners** page lists every learner you can see.

   ![The Warehouse Induction Retire Review Report tab. Learners in the sidebar under Teaching is outlined.](../images/educator-spot-retired-content-05.png)

   *As Amara Okafor: Learners sits between Cohorts and Courses. Your organisation's name and logo show at the top of the sidebar.*

   On a phone: the sidebar is hidden. Select the **Open navigation panel** button, three lines
   beside the page title, then **Learners**.

   ![The navigation panel open on a phone. Learners under Teaching is outlined.](../images/educator-spot-retired-content-05-phone.png)

   *As Amara Okafor, on a phone: the panel lists the same sections as the sidebar.*

6. On the **Learners** page, find the **Retired** badge beside a course in the courses column.
   Then select the learner's name. This example searches for **Yusuf Karim**.
   The eye icon beside the name opens the learner's quick view instead, and the cohort's
   name opens the cohort's page.

   ![The Learners page searched for Yusuf Karim. The courses column lists Cold Store Procedures with a Retired badge. The name Yusuf Karim is outlined.](../images/educator-spot-retired-content-06.png)

   *As Amara Okafor: the retired course keeps its progress bar, at 29%.*

   On a phone: each learner is a card, with the courses and their badges under **Courses**.
   Select the name at the top of the card.

   ![The Learners list on a phone, searched for Yusuf Karim. The name at the top of the card is outlined, and the first course carries a Retired badge.](../images/educator-spot-retired-content-06-phone.png)

   *As Amara Okafor, on a phone: long course names are cut short on the card.*

7. On the learner's **Overview** tab, read the **Registrations** panel. A retired course has a
   **Retired** badge beside its **Active** status. It has no **Extend deadline** or **Pause
   course** button.

   ![The Registrations panel, three courses via Warehouse Induction Retire Review. The Cold Store Procedures row, with Retired and Active badges and no buttons, is outlined.](../images/educator-spot-retired-content-07.png)

   *As Amara Okafor: the registration stays active, but Yusuf Karim can't open the course.*

8. Select the **Courses** tab. It shows the learner's progress on each course they are
   registered on.

   ![Yusuf Karim's Overview tab. The Courses tab beside Overview is outlined.](../images/educator-spot-retired-content-08.png)

   *As Amara Okafor: the tabs sit under the learner's name and email.*

9. On the **Courses** tab, find the course with a **Retired** badge beside its name. Its
   **Items** and **Progress** are as they stood when the course was retired. It has no
   **Restart course** button, because the learner can't go back into a retired course.

   ![The Courses panel. The row for Cold Store Procedures, with a Retired badge, 2 of 7 items and no Restart course button, is outlined.](../images/educator-spot-retired-content-09.png)

   *As Amara Okafor: the live courses below it each offer Restart course.*

## Result

You know which of your cohort's content is retired, and how far each learner got with it before
it went. The records stay as they were, so you can still answer questions about what a learner
did.

To bring retired content back, ask the course author. They restore its files and load them, and
the badge goes. See [How to retire course content](../author/retire-course-content.md).

## Related pages

- [How to open a cohort report](open-a-cohort-report.md)
- [How to retire course content](../author/retire-course-content.md)
- [How to review a quiz attempt](review-a-quiz-attempt.md)
- [About learner progress and at-risk flags](../reference/about-learner-progress-and-at-risk-flags.md)
- [About quiz attempt records](../reference/about-quiz-attempt-records.md)
