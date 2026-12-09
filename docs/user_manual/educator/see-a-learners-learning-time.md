---
flow: minimum-learning-time
audience: educator
part: 3 of 3
url_paths:
  - /educator/organisations/<id>/dashboard
  - /educator/organisations/<id>/learners
  - /educator/organisations/<id>/learners/<id>/__tabs/courses
  - /educator/organisations/<id>/learner-courses/<id>
source_files:
  - freedom_ls/educator_interface/panels/learner/config.py
  - freedom_ls/educator_interface/panels/learner/panels.py
  - freedom_ls/educator_interface/panels/learner/learner_course.py
  - freedom_ls/educator_interface/templates/educator_interface/panels/learner_courses.html
  - freedom_ls/educator_interface/templates/educator_interface/panels/learner_course_figures.html
  - freedom_ls/learner_progress/learning_time.py
  - freedom_ls/learner_progress/presence.py
  - freedom_ls/role_based_permissions/roles.py
  - freedom_ls/learner_management/capabilities.py
  - freedom_ls/learner_management/queries.py
captured: 746d89187
---

# How to see a learner's learning time

Check how much learning time a learner has spent on a course, topic by topic, against the
minimums the course sets.

Part 3 of 3. Previous: [How to meet a minimum learning time](../learner/meet-a-minimum-learning-time.md).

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

## What the figures mean

**Learning time** is the time the learner has spent active on the course's topics. It leaves out
idle time, time while the course was paused and time on quizzes.
[How to set a minimum learning time](../author/set-a-minimum-learning-time.md) explains how it is
counted.

| Shown as | What it means |
| --- | --- |
| **Learning time**, such as 3 minutes 45 seconds of 4 minutes | The learner's learning time across the course, and a quiz's course minimum, shown as **Quiz minimum** on the course page. Of the course's quizzes, it is the lowest minimum the learner has not reached yet. Once every one is reached, it is the highest. |
| **Learning time** in the topic table | The time spent on that topic. **Not recorded** means none was counted, such as a topic completed for the learner rather than by them. |
| **Minimum** | The minimum the topic itself asks for, or **None**. A minimum on a course part is not listed here. |

Learning time is only recorded on a course that sets a minimum somewhere. A course without one
shows no learning time.

## Steps

1. Open the educator **Dashboard** (see [How to navigate to the educator interface](navigate-to-the-educator-interface.md)).

2. In the sidebar, select **Learners**.

   ![The educator Dashboard for DemoDev. Learners in the sidebar is outlined.](../images/educator-see-a-learners-learning-time-02.png)

   *As DemoDev Admin (Educator): the sidebar lists the organisation's sections.*

3. On the **Learners** page, select the learner's name. To find them in a long list, type their
   name in **Search** first. The **Learners** page lists each learner with their status, cohorts
   and courses.

   ![The Learners page filtered to one learner, QA qa-learning-time, whose name is outlined.](../images/educator-see-a-learners-learning-time-03.png)

   *As DemoDev Admin (Educator): searching narrows the list to matching learners.*

4. On the learner's page, select the **Courses** tab, then select the course's name. Each course
   on the **Courses** tab shows **Learning time** beside the learner's progress.

   ![The Courses tab. The course shows 83%, 5 of 6 items and Learning time 3 minutes 45 seconds of 4 minutes. The course name is outlined.](../images/educator-see-a-learners-learning-time-04.png)

   *As DemoDev Admin (Educator): the Courses tab gives the learning time for each course.*

5. On the course page, read the **Learning time** figure in the **Progress** panel. The course
   page shows the learner's progress, learning time, quiz results and completed items.

   ![The learner's course page. The Learning time figure, 3 minutes 45 seconds with Quiz minimum 4 minutes, is outlined.](../images/educator-see-a-learners-learning-time-05.png)

   *As DemoDev Admin (Educator): the figure sits with the learner's progress.*

6. Read the **Learning time** panel below it. It lists each topic with the time the learner spent
   there and the topic's minimum.

   ![The Learning time panel. Explicit minimum 1 minute 18 seconds against 1 minute, Estimated minimum 2 minutes 27 seconds against 1 minute 28 seconds, three topics Not recorded.](../images/educator-see-a-learners-learning-time-06.png)

   *As DemoDev Admin (Educator): each topic's time sits beside its minimum.*

## Result

You know how much learning time the learner has spent on the course and on each topic, and how
that compares with the minimums the course sets.

## Related pages

- [How to follow a learner's progress](follow-a-learners-progress.md)
- [How to set a minimum learning time](../author/set-a-minimum-learning-time.md)
- [How to meet a minimum learning time](../learner/meet-a-minimum-learning-time.md)
- [About learner progress and at-risk flags](../reference/about-learner-progress-and-at-risk-flags.md)
