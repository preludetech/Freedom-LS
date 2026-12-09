---
flow: follow-a-learners-progress
audience: educator
url_paths:
  - /educator/organisations/<id>/dashboard
  - /educator/organisations/<id>/learners
  - /educator/organisations/<id>/learners/<id>
  - /educator/organisations/<id>/learners/<id>/__tabs/courses
  - /educator/organisations/<id>/learner-courses/<id>
source_files:
  - freedom_ls/educator_interface/scoping.py
  - freedom_ls/educator_interface/panels/dashboard/panels.py
  - freedom_ls/educator_interface/panels/learner/config.py
  - freedom_ls/educator_interface/panels/learner/data_tables.py
  - freedom_ls/educator_interface/panels/learner/instance_view.py
  - freedom_ls/educator_interface/panels/learner/panels.py
  - freedom_ls/educator_interface/panels/learner/learner_course.py
  - freedom_ls/educator_interface/panels/common/report.py
  - freedom_ls/educator_interface/templates/educator_interface/panels/learner_courses.html
  - freedom_ls/educator_interface/templates/educator_interface/panels/learner_course_figures.html
  - freedom_ls/educator_interface/templates/educator_interface/partials/learner_badges.html
  - freedom_ls/reports/at_risk.py
  - freedom_ls/reports/gather.py
  - freedom_ls/reports/statuses.py
  - freedom_ls/role_based_permissions/roles.py
  - freedom_ls/learner_management/capabilities.py
  - freedom_ls/learner_management/queries.py
captured: b4c9bddbd
---

# How to follow a learner's progress

See how far a learner is through each course, which topics and quizzes they have completed and
when, and any at-risk flags they carry.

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

## What the screens show

Each course a learner is registered on carries:

| Shown as | What it means |
| --- | --- |
| **Progress** | The share of the course's topics and quizzes the learner has completed, as a whole percentage. |
| **Items** or **Items completed** | How many of the course's topics and quizzes the learner has completed, out of the total. |
| **In progress**, **Not started** or **Complete** | The learner's status on the course, read from their progress. |
| **Last completed** | The most recent item the learner finished, and the date. A quiz attempt counts here even when it failed. |
| A red or amber badge, such as **Failed most recent quiz** | An at-risk flag: a sign the learner may need your help. |

A quiz counts as completed once the learner's latest attempt passes. Completion dates show the day,
not the time. The screens show when each item was completed, not when the learner opened it.
[About learner progress and at-risk flags](../reference/about-learner-progress-and-at-risk-flags.md)
explains how each figure and each flag is worked out.

## Steps

1. Open the educator **Dashboard** (see [How to navigate to the educator interface](navigate-to-the-educator-interface.md)).

2. In the sidebar, under **Organisation**, check that your learner's organisation is shown. If it isn't, select the organisation name and choose your learner's organisation from the list. The educator interface remembers the last organisation you opened while you stay signed in.

   ![The educator Dashboard with the Organisation list open. DemoDev, in the list of organisations, is outlined.](../images/educator-follow-a-learners-progress-02.png)

   *As DemoDev Admin (Educator): the list shows every organisation you can open.*

3. In the sidebar, select **Learners**. The Dashboard's **Needs attention** list already shows each learner who carries an at-risk flag, with the flag beside their course.

   ![The educator Dashboard. Learners in the sidebar is outlined. The Needs attention list shows learners with Not started and Failed most recent quiz badges.](../images/educator-follow-a-learners-progress-03.png)

   *As DemoDev Admin (Educator): Needs attention lists learners with at-risk flags.*

4. On the **Learners** page, select the learner's name. To find them in a long list, type their name in **Search** first. The eye icon beside the name opens the learner's quick view instead. The **Learners** page shows each learner's courses, a progress bar for each course and any at-risk flag above the bar.

   ![The Learners page with nine learners. Their Courses column shows progress bars and flags such as Failed most recent quiz. Haruki Nakamura's name is outlined.](../images/educator-follow-a-learners-progress-04.png)

   *As DemoDev Admin (Educator): each course shows its progress bar, with any at-risk flag above it.*

5. On the learner's page, select the **Courses** tab. The learner's page opens on its **Overview** tab, with the tabs under their name.

   ![Haruki Nakamura's page on the Overview tab. The Courses tab is outlined.](../images/educator-follow-a-learners-progress-05.png)

   *As DemoDev Admin (Educator): the tabs sit under the learner's name.*

6. On the **Courses** tab, select the course name. The eye icon beside it opens a quick view instead. The **Courses** tab lists each course with its status, at-risk flags, progress, items completed and the last item completed.

   ![The Courses tab for QA Report Medium Course: In progress, Failed most recent quiz, 83%, 10 of 12 items, last completed Alloys Quiz 04. The course name is outlined.](../images/educator-follow-a-learners-progress-06.png)

   *As DemoDev Admin (Educator): the course shows its status, flags, progress and items.*

7. Read the **Progress** card at the top of the learner's course page. It shows the status and flags, the progress percentage, items completed, quizzes passed and the last item completed. Under it, **Quiz results** lists each quiz with its attempts, scores and result.

   ![The learner's course page. The Progress card shows In progress, Failed most recent quiz, 83%, 10 of 12 items, 3 of 4 quizzes passed and 7 Dec 2026.](../images/educator-follow-a-learners-progress-07.png)

   *As DemoDev Admin (Educator): the Progress card sums up the learner's standing on the course.*

8. Scroll down to **Completed items**. It lists each topic and quiz the learner has completed, newest first, with the date they completed it.

   ![The Completed items table listing ten lessons and quizzes, each completed on 7 Dec 2026, newest first.](../images/educator-follow-a-learners-progress-08.png)

   *As DemoDev Admin (Educator): one row for each completed topic or quiz, with its date.*

To see when a quiz attempt started and ended, open the attempt (see
[How to open a learner's quiz attempt](open-a-quiz-attempt.md)).

## Result

You can see the learner's progress on the course, the date they completed each topic and quiz, and
any at-risk flags they carry.

## Related pages

- [How to open a learner's quiz attempt](open-a-quiz-attempt.md)
- [How to open a cohort report](open-a-cohort-report.md)
- [How to message a learner](message-a-learner.md)
- [About learner progress and at-risk flags](../reference/about-learner-progress-and-at-risk-flags.md)
