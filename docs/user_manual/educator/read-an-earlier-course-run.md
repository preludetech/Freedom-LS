---
flow: restart-a-learners-course
audience: educator
url_paths:
  - /educator/organisations/<id>/learners/<id>/__tabs/courses
  - /educator/organisations/<id>/learner-courses/<id>
  - /educator/organisations/<id>/quiz-attempts/<id>
source_files:
  - freedom_ls/educator_interface/panels/learner/panels.py
  - freedom_ls/educator_interface/panels/learner/quick_view.py
  - freedom_ls/educator_interface/panels/learner/learner_course.py
  - freedom_ls/educator_interface/panels/learner/quiz_attempt.py
  - freedom_ls/educator_interface/panels/learner/extra_attempts_actions.py
  - freedom_ls/educator_interface/templates/educator_interface/panels/learner_courses.html
  - freedom_ls/educator_interface/templates/educator_interface/panels/learner_course_figures.html
  - freedom_ls/learner_interface/views.py
  - freedom_ls/learner_progress/signals.py
  - freedom_ls/form_engine/enums.py
  - freedom_ls/base_roles/roles.py
  - freedom_ls/learner_management/capabilities.py
  - freedom_ls/learner_management/queries.py
captured: d4da4f9ac
---

# How to read a learner's earlier course run

Open the run a learner had before their course was restarted, and read its progress, quiz
attempts, answers and scores. This example signs in as Amara Okafor, an administrator at Your
Brand, and reads Claire Dubois's earlier run.

## Who this is for

Educator.

## Who can do this

| Role | Can do this |
| --- | --- |
| Site admin | Yes |
| Organisation admin | Yes |
| Cohort admin | Yes, on learners in cohorts they hold |
| Cohort viewer | Yes, on learners in cohorts they hold |
| Organisation staff viewer | No |
| Organisation staff and roles viewer | No |
| Question bank viewer | No |
| Mark moderator | Yes |
| Content maintainer | No |

The table shows the standard roles. [About educator roles](../reference/about-educator-roles.md)
says what each role covers.

## Before you start

- [How to restart a learner's course](restart-a-learners-course.md)

## What an earlier run keeps

When a course is restarted, the run the learner had becomes an **earlier run**. It keeps:

| Kept | What you can read |
| --- | --- |
| Progress | The percentage, items completed, quizzes passed and the last item completed, as they stood at the restart. |
| Topic completion | Each completed item and the day it was completed. |
| Quiz attempts | Every attempt, with the learner's answers, the score and the result. |
| How a quiz ended | An attempt that was open at the restart shows **Course restarted** as its completion reason. |

An earlier run can't be changed. It offers no extra attempts, no restart and no deadline
changes, and the learner can't add to it. The one exception is a mark moderator, who can still
[moderate a mark](moderate-a-quiz-mark.md) on one of its attempts. The moderated mark sits beside
the original score, which stays visible. A deactivated learner's earlier runs stay on record in
the same way.

Learners can't see their earlier runs. Only staff read them.

## Steps

1. On the learner's **Courses** tab, find the row marked **Earlier run** and select its course
   name. The eye icon beside the name opens the run in a quick view instead. The **Courses** tab
   lists each run of a course as its own row, the current run first.

   ![Two rows for one course. Run 2, Staff restart, at 0%. Run 1, Earlier run, at 25%, with its course name outlined.](../images/educator-read-an-earlier-course-run-01.png)

   *As Amara Okafor: the earlier run carries the dates it started and closed.*

   On a phone: each run is a card. The earlier run's card follows the current run's.

   ![The Courses tab on a phone. The earlier run's card, with its course name outlined, sits under the current run.](../images/educator-read-an-earlier-course-run-01-phone.png)

   *As Amara Okafor, on a phone: the earlier run's card shows Earlier run and the dates.*

2. Read the **Progress** panel. It shows the **Earlier run** badge, the run number and how the run
   started, then the run's progress, items completed, quizzes passed and last completed item. The
   run's page shows its progress, deadlines, quiz results and completed items.

   ![The earlier run's page. The Progress panel, outlined, shows Earlier run, Run 1, 25%, 1 of 4 items and 0 of 2 quizzes passed.](../images/educator-read-an-earlier-course-run-02.png)

   *As Amara Okafor: the run's figures stay as they were at the restart.*

3. Under **Quiz results**, select the arrow beside a quiz's name to list its attempts.

   ![The Quiz results table. Schedule Check has 2 attempts, best 67%, latest 17%, Failed. The arrow beside its name is outlined.](../images/educator-read-an-earlier-course-run-03.png)

   *As Amara Okafor: each quiz row shows its attempts, best and latest scores.*

   On a phone: each quiz is a card. Select the arrow beside the quiz's name.

   ![Quiz results on a phone, with each quiz as a card. The arrow beside Schedule Check is outlined.](../images/educator-read-an-earlier-course-run-03-phone.png)

   *As Amara Okafor, on a phone: the card lists attempts, best and latest scores, pass mark and result.*

4. Select the attempt you want to read.

   ![Schedule Check expanded to show two attempts. Attempt 2, 17% (1/6), Failed, has its name outlined below attempt 1.](../images/educator-read-an-earlier-course-run-04.png)

   *As Amara Okafor: every attempt from the run is listed.*

5. In the quick view, select **Open full page**. The quick view gives the attempt's result, score,
   pass mark and start and finish times.

   ![The attempt's quick view: Failed, 1/6, 17%, pass mark 80%. Open full page is outlined.](../images/educator-read-an-earlier-course-run-05.png)

   *As Amara Okafor: the quick view sums up the attempt.*

   On a phone: the quick view opens as a sheet from the bottom of the screen.

   ![The quick view as a sheet at the bottom of a phone screen. The Open full page icon is outlined.](../images/educator-read-an-earlier-course-run-05-phone.png)

   *As Amara Okafor, on a phone: the icon sits at the top right of the sheet, beside the close button.*

6. Read the attempt. The **Summary** gives the start and finish times and the **Completion
   reason**. Below it, each question shows the learner's answer and the correct answer. See
   [How to review a quiz attempt](review-a-quiz-attempt.md) for what each part shows.

   ![Schedule Check, attempt 2: 1/6, Failed. The Summary, outlined, shows Completion reason Course restarted.](../images/educator-read-an-earlier-course-run-06.png)

   *As Amara Okafor: this attempt was open at the restart, so it ended with Course restarted.*

## Result

You have read the learner's earlier run as it stood at the restart. Its figures, attempts and
answers stay readable and can't be changed.

## Related pages

- [How to restart a learner's course](restart-a-learners-course.md)
- [How to follow a learner's progress](follow-a-learners-progress.md)
- [How to review a quiz attempt](review-a-quiz-attempt.md)
- [About quiz attempt records](../reference/about-quiz-attempt-records.md)
- [About learner progress and at-risk flags](../reference/about-learner-progress-and-at-risk-flags.md)
