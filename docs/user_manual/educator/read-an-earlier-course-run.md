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
  - freedom_ls/role_based_permissions/roles.py
  - freedom_ls/learner_management/capabilities.py
  - freedom_ls/learner_management/queries.py
captured: 71e2ae15b
---

# How to read a learner's earlier course run

Open the run a learner had before their course was restarted, and read its progress, quiz
attempts, answers and scores.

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

An earlier run can't be changed. It offers no extra attempts and no restart, and the learner can't
add to it. The one exception is a mark moderator, who can still
[moderate a mark](moderate-a-quiz-mark.md) on one of its attempts. The moderated mark sits beside
the original score, which stays visible. A deactivated learner's earlier runs stay on record in
the same way.

Learners can't see their earlier runs. Only staff read them.

## Steps

1. On the learner's **Courses** tab, find the row marked **Earlier run** and select its course
   name. The eye icon beside the name opens the run in a quick view instead. The **Courses** tab
   lists each run of a course as its own row, the current run first.

   ![Two rows for one course. Run 2, Staff restart, at 0%. Run 1, Earlier run, at 75%, with its course name outlined.](../images/educator-read-an-earlier-course-run-01.png)

   *As DemoDev Admin (Educator): the earlier run carries the dates it started and closed.*

2. Read the **Progress** panel. It shows the **Earlier run** badge, the run number and how the run
   started, then the run's progress, items completed, quizzes passed and last completed item. The
   run's page shows its progress, quiz results and completed items.

   ![The earlier run's page. Earlier run, Run 1, 75%, 3 of 4 items, 1 of 2 quizzes passed, with the Quiz results table below.](../images/educator-read-an-earlier-course-run-02.png)

   *As DemoDev Admin (Educator): the run's figures stay as they were at the restart.*

3. Under **Quiz results**, select the arrow beside a quiz's name to list its attempts.

   ![The Quiz results table. End course Quiz, 1 attempt, 17%, Failed, is outlined.](../images/educator-read-an-earlier-course-run-03.png)

   *As DemoDev Admin (Educator): each quiz row shows its attempts, best and latest scores.*

4. Select the attempt you want to read.

   ![End course Quiz expanded. Attempt 1, 17% (1/6), Failed, is outlined.](../images/educator-read-an-earlier-course-run-04.png)

   *As DemoDev Admin (Educator): every attempt from the run is listed.*

5. In the quick view, select **Open full page**. The quick view gives the attempt's result, score,
   pass mark and start and finish times.

   ![The attempt's quick view: Failed, 1/6, 17%, pass mark 50%. Open full page is outlined.](../images/educator-read-an-earlier-course-run-05.png)

   *As DemoDev Admin (Educator): the quick view sums up the attempt.*

6. Read the attempt. The **Summary** gives the start and finish times and the **Completion
   reason**. Below it, each question shows the learner's answer and the correct answer. See
   [How to review a quiz attempt](review-a-quiz-attempt.md) for what each part shows.

   ![End course Quiz, attempt 1: 1/6, Failed. The summary shows Completion reason Course restarted. The first question shows the learner's answer.](../images/educator-read-an-earlier-course-run-06.png)

   *As DemoDev Admin (Educator): this attempt was open at the restart, so it ended with Course restarted.*

## Result

You have read the learner's earlier run as it stood at the restart. Its figures, attempts and
answers stay readable and can't be changed.

## Related pages

- [How to restart a learner's course](restart-a-learners-course.md)
- [How to follow a learner's progress](follow-a-learners-progress.md)
- [How to review a quiz attempt](review-a-quiz-attempt.md)
- [About quiz attempt records](../reference/about-quiz-attempt-records.md)
- [About learner progress and at-risk flags](../reference/about-learner-progress-and-at-risk-flags.md)
