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
captured: fedef02ba
ends_on: attempt's quick view
---

# How to open a learner's quiz attempt

Open one of a learner's completed quiz attempts in a quick view, beside the learner's course. This
example signs in as Amara Okafor, an organisation admin at Your Brand, and opens Lerato Mokoena's
second attempt at Instruments and Pre-flight Checks.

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
| Content maintainer | Yes, with another role that opens a learner's attempt |

The table shows the standard roles. [About educator roles](../reference/about-educator-roles.md)
says what each role covers.

## Steps

1. Open the educator **Dashboard** (see [How to navigate to the educator interface](navigate-to-the-educator-interface.md)).

2. In the sidebar, under **Organisation**, check that your learner's organisation is shown. If it
   isn't, select the organisation name and choose your learner's organisation from the list. The
   educator interface remembers the last organisation you opened while you stay signed in.

   ![The educator Dashboard with the Organisation list open. Your Brand, ticked as the organisation shown, is outlined.](../images/educator-open-a-quiz-attempt-02.png)

   *As Amara Okafor: the list shows every organisation she can open.*

   On a phone: select the **Open navigation panel** button, three lines beside the page
   title. The navigation panel opens from the bottom of the screen and holds the same sections as
   the sidebar. Select the organisation name at its top to open the list.

   ![The navigation panel open on a phone, with the Organisation list open and Your Brand outlined.](../images/educator-open-a-quiz-attempt-02-phone.png)

   *As Amara Okafor, on a phone: the organisation list opens inside the navigation panel.*

3. In the sidebar, select **Learners**. The **Learners** page lists every learner you can see,
   with their courses, progress and any at-risk badges.

   ![The educator Dashboard. Learners in the sidebar under Teaching is outlined.](../images/educator-open-a-quiz-attempt-03.png)

   *As Amara Okafor: Learners sits between Cohorts and Courses.*

   On a phone: select the **Open navigation panel** button, three lines beside the page
   title. The navigation panel opens from the bottom of the screen and holds the same sections as
   the sidebar.

   ![The navigation panel open on a phone, with Learners outlined.](../images/educator-open-a-quiz-attempt-03-phone.png)

   *As Amara Okafor, on a phone: Learners sits under Teaching.*

4. On the **Learners** page, select the learner's name. To find them in a long list, type their
   name in **Search** first. The eye icon beside the name opens the learner's quick view instead.
   The learner's page opens with tabs under their name.

   ![The Learners page searched for Lerato Mokoena, listing one learner. Lerato Mokoena's name is outlined.](../images/educator-open-a-quiz-attempt-04.png)

   *As Amara Okafor: the row shows Lerato's course, her progress and a Failed most recent quiz badge.*

   On a phone: each learner is a card instead of a table row. Select the learner's name at the top
   of their card.

   ![The Learners list on a phone, searched for Lerato Mokoena. The name Lerato Mokoena on her card is outlined.](../images/educator-open-a-quiz-attempt-04-phone.png)

   *As Amara Okafor, on a phone: the card shows the learner's status, cohorts and courses.*

5. On the learner's page, select the **Courses** tab. The **Courses** tab lists the courses the
   learner is registered for, with each course's status, progress and the last item completed.

   ![Lerato Mokoena's page on the Overview tab, with the tabs under her name. The Courses tab is outlined.](../images/educator-open-a-quiz-attempt-05.png)

   *As Amara Okafor: the tabs sit under the learner's name.*

6. On the **Courses** tab, select the course name. The eye icon beside it opens a quick view
   instead. The learner's course page shows their progress and, under **Quiz results**, one row
   for each quiz.

   ![The Courses tab with one course, Aviation Safety Fundamentals. The course name is outlined.](../images/educator-open-a-quiz-attempt-06.png)

   *As Amara Okafor: each course shows its status, progress and the last item completed.*

7. Under **Quiz results**, select the arrow beside the quiz's name. Its attempts open beneath it.

   ![The Quiz results table listing four quizzes. The arrow beside Instruments and Pre-flight Checks is outlined.](../images/educator-open-a-quiz-attempt-07.png)

   *As Amara Okafor: each quiz shows its number of attempts, best and latest scores, pass mark and result.*

   On a phone: each quiz is a card, with its figures listed under its name. The arrow sits to the
   left of the quiz's name.

   ![Quiz results on a phone, shown as cards. The arrow beside Instruments and Pre-flight Checks is outlined.](../images/educator-open-a-quiz-attempt-07-phone.png)

   *As Amara Okafor, on a phone: Lerato has had 3 attempts, with a best score of 75%.*

8. Select the attempt you want, such as **Attempt 2**. The attempt's quick view opens beside the
   table. It shows the attempt's result, score, percentage, pass mark and when it started and
   ended.

   ![The quick view for Instruments and Pre-flight Checks, attempt 2, outlined, showing Passed, 3/4 and 75%.](../images/educator-open-a-quiz-attempt-08.png)

   *As Amara Okafor: the quick view shows the result and times, but not the paper.*

   On a phone: the quick view opens from the bottom of the screen, over the course page.

   ![The quick view for attempt 2 on a phone, outlined, covering the lower part of the screen.](../images/educator-open-a-quiz-attempt-08-phone.png)

   *As Amara Okafor, on a phone: close it with the cross at its top right.*

## Result

The attempt's quick view is open beside the learner's course.

## Related pages

- [How to navigate to the educator interface](navigate-to-the-educator-interface.md)
- [How to review a quiz attempt](review-a-quiz-attempt.md)
- [How to moderate a quiz mark](moderate-a-quiz-mark.md)
- [How to review a disturbed quiz attempt](review-a-disturbed-quiz-attempt.md)
- [About quiz attempt records](../reference/about-quiz-attempt-records.md)
