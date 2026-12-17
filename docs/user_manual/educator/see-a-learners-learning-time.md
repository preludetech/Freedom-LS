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
  - freedom_ls/educator_interface/templates/educator_interface/panels/learner_course_learning_time.html
  - freedom_ls/educator_interface/templates/educator_interface/data-table-cells/learning_time_item.html
  - freedom_ls/learner_progress/learning_time.py
  - freedom_ls/learner_progress/presence.py
  - freedom_ls/role_based_permissions/roles.py
  - freedom_ls/learner_management/capabilities.py
  - freedom_ls/learner_management/queries.py
captured: 6be80386d
---

# How to see a learner's learning time

Check how much learning time a learner has spent on a course, topic by topic and part by part,
against the minimums the course sets. This example signs in as Amara Okafor and looks at Mina
Park, a Your Brand learner part-way through Functionality Demo - minimum learning time.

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
| **Learning time** in the **Learning time** panel | On a topic row, the time spent on that topic. **Not recorded** means none was counted, such as a topic completed for the learner rather than by them. |
| A row marked **Part** | A course part that sets a minimum. Its learning time is the time spent across all its topics. It sits just before the part's topics. A part with no minimum gets no row. |
| **Minimum** | The minimum the topic or part itself asks for, or **None**. A quiz's course minimum is not listed here. |

Learning time is only recorded on a course that sets a minimum somewhere. A course without one
shows no learning time.

## Steps

1. Open the educator **Dashboard** (see [How to navigate to the educator interface](navigate-to-the-educator-interface.md)).

2. In the sidebar, select **Learners**.

   ![The educator Dashboard for Your Brand. Learners in the sidebar is outlined.](../images/educator-see-a-learners-learning-time-02.png)

   *As Amara Okafor: the sidebar lists the organisation's sections.*

   On a phone: the sidebar is hidden. Select the **Open navigation panel** button, three lines
   beside the page title, then select **Learners**.

   ![The navigation panel open on a phone, with Learners outlined.](../images/educator-see-a-learners-learning-time-02-phone.png)

   *As Amara Okafor, on a phone: the navigation panel holds the same sections as the sidebar.*

3. On the **Learners** page, select the learner's name. To find them in a long list, type their
   name in **Search** first. The **Learners** page lists each learner with their status, cohorts
   and courses.

   ![The Learners page searched for Mina, showing one learner, Mina Park, whose name is outlined.](../images/educator-see-a-learners-learning-time-03.png)

   *As Amara Okafor: searching narrows the list to matching learners.*

   On a phone: each learner is a card instead of a table row. Select the learner's name at the top
   of their card.

   ![The Learners list on a phone, shown as cards. The name Mina Park on her card is outlined.](../images/educator-see-a-learners-learning-time-03-phone.png)

   *As Amara Okafor, on a phone: the card shows the learner's status, cohorts and courses.*

4. On the learner's page, select the **Courses** tab, then select the course's name. Each course
   on the **Courses** tab shows **Learning time** beside the learner's progress.

   ![The Courses tab. The course shows 83%, 5 of 6 items and Learning time 4 minutes 39 seconds of 4 minutes. The course name is outlined.](../images/educator-see-a-learners-learning-time-04.png)

   *As Amara Okafor: the Courses tab gives the learning time for each course.*

5. On the course page, read the **Learning time** figure in the **Progress** panel. The course
   page shows the learner's progress, learning time, quiz results and completed items.

   ![The learner's course page. The Learning time figure, 4 minutes 39 seconds with Quiz minimum 4 minutes, is outlined.](../images/educator-see-a-learners-learning-time-05.png)

   *As Amara Okafor: the figure sits with the learner's progress.*

6. Read the **Learning time** panel below it. Each row is an item: a topic, or a course part
   marked **Part**. Each row shows the time the learner spent there and its minimum. The count under
   the table is the number of rows.

   ![The Learning time panel. Topic rows, and Part rows for Part with a total, 2 minutes 3 seconds against 2 minutes, and Part ending in a quiz, 1 second against 20 seconds.](../images/educator-see-a-learners-learning-time-06.png)

   *As Amara Okafor: each part's row sits above its topics, and the 20-second part minimum is not met yet.*

   On a phone: each row is a card, with the learning time and minimum under the item's name.

   ![The Learning time panel on a phone, outlined, with a card for each item.](../images/educator-see-a-learners-learning-time-06-phone.png)

   *As Amara Okafor, on a phone: Part cards sit above their topics' cards, as on a larger screen.*

## Result

You know how much learning time the learner has spent on the course, on each topic and on each
part with a minimum, and how that compares with the minimums the course sets.

## Related pages

- [How to follow a learner's progress](follow-a-learners-progress.md)
- [How to set a minimum learning time](../author/set-a-minimum-learning-time.md)
- [How to meet a minimum learning time](../learner/meet-a-minimum-learning-time.md)
- [About learner progress and at-risk flags](../reference/about-learner-progress-and-at-risk-flags.md)
