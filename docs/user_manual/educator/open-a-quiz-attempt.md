---
flow: open-a-quiz-attempt
audience: educator
url_paths:
  - /educator/organisations/<id>/dashboard
  - /educator/organisations/<id>/learners
  - /educator/organisations/<id>/learners/<id>
  - /educator/organisations/<id>/learners/<id>/__tabs/courses
  - /educator/organisations/<id>/learner-courses/<id>
source_files:
  - freedom_ls/educator_interface/scoping.py
  - freedom_ls/educator_interface/panels/learner/config.py
  - freedom_ls/educator_interface/panels/learner/data_tables.py
  - freedom_ls/educator_interface/panels/learner/instance_view.py
  - freedom_ls/educator_interface/panels/learner/panels.py
  - freedom_ls/educator_interface/panels/learner/learner_course.py
  - freedom_ls/educator_interface/panels/learner/quiz_attempt.py
  - freedom_ls/educator_interface/templates/educator_interface/panels/learner_courses.html
  - freedom_ls/educator_interface/templates/educator_interface/partials/learner_course_quiz_title.html
  - freedom_ls/educator_interface/templates/educator_interface/partials/learner_course_quiz_attempts.html
  - freedom_ls/educator_interface/templates/educator_interface/partials/learner_course_quiz_actions.html
  - freedom_ls/educator_interface/templates/educator_interface/quick_views/quiz_attempt.html
  - freedom_ls/role_based_permissions/roles.py
  - freedom_ls/learner_management/capabilities.py
  - freedom_ls/learner_management/queries.py
captured: 03ce0df93
ends_on: attempt's quick view
---

# How to open a learner's quiz attempt

Open one of a learner's completed quiz attempts in a quick view, beside the learner's course.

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
| Question bank viewer | Yes, with another role that opens a learner's attempt |
| Mark moderator | Yes |

The table shows the standard roles. [About educator roles](../reference/about-educator-roles.md)
says what each role covers.

## Steps

1. Open the educator **Dashboard** (see [How to navigate to the educator interface](navigate-to-the-educator-interface.md)).

2. In the sidebar, under **Organisation**, check that your learner's organisation is shown. If it isn't, select the organisation name and choose your learner's organisation from the list. The educator interface remembers the last organisation you opened while you stay signed in.

   ![The educator Dashboard with the Organisation list open under DemoDev. DemoDev, ticked as the organisation shown, is outlined.](../images/educator-open-a-quiz-attempt-02.png)

   *As DemoDev Admin (Educator): the list shows every organisation you can open.*

3. In the sidebar, select **Learners**. The **Learners** page lists every learner you can see, with their courses, progress and any at-risk badges.

   ![The educator Dashboard. Learners in the sidebar under Teaching is outlined.](../images/educator-open-a-quiz-attempt-03.png)

   *As DemoDev Admin (Educator): Learners sits between Cohorts and Courses.*

4. On the **Learners** page, select the learner's name. To find them in a long list, type their name in **Search** first. The eye icon beside the name opens the learner's quick view instead. The learner's page opens with tabs under their name.

   ![The Learners page searched for Lerato. Lerato Mokoena's name is outlined.](../images/educator-open-a-quiz-attempt-04.png)

   *As DemoDev Admin (Educator): each row shows the learner's courses, their progress and any at-risk badges.*

5. On the learner's page, select the **Courses** tab. The **Courses** tab lists the courses the learner is registered for, with each course's status, progress and the last item completed.

   ![Lerato Mokoena's page on the Courses tab, with the tabs under the learner's name. The Courses tab is outlined.](../images/educator-open-a-quiz-attempt-05.png)

   *As DemoDev Admin (Educator): the tabs sit under the learner's name.*

6. On the **Courses** tab, select the course name. The eye icon beside it opens a quick view instead. The learner's course page shows their progress and, under **Quiz results**, one row for each quiz.

   ![The Courses tab with one course, QA Attempt Review Course. The course name is outlined.](../images/educator-open-a-quiz-attempt-06.png)

   *As DemoDev Admin (Educator): the course shows its status, progress and the last item completed.*

7. Under **Quiz results**, select the arrow beside the quiz's name. Its attempts open beneath it.

   ![The Quiz results table listing four quizzes, with an Actions column. The arrow beside QA Attempt Review Quiz A is outlined.](../images/educator-open-a-quiz-attempt-07.png)

   *As DemoDev Admin (Educator): each quiz shows its number of attempts, best and latest scores, pass mark, result and any actions.*

8. Select the attempt you want, such as **Attempt 2**. The attempt's quick view opens beside the table. It shows the attempt's result, score, percentage, pass mark and when it started and ended.

   ![The quick view for QA Attempt Review Quiz A, attempt 2, showing Passed, 3/4 and 75%, beside the Quiz results, now shown as cards.](../images/educator-open-a-quiz-attempt-08.png)

   *As DemoDev Admin (Educator): the quick view shows the result and times, but not the paper.*

## Result

The attempt's quick view is open beside the learner's course.

## Related pages

- [How to navigate to the educator interface](navigate-to-the-educator-interface.md)
- [How to review a quiz attempt](review-a-quiz-attempt.md)
- [How to moderate a quiz mark](moderate-a-quiz-mark.md)
- [How to review a disturbed quiz attempt](review-a-disturbed-quiz-attempt.md)
- [About quiz attempt records](../reference/about-quiz-attempt-records.md)
