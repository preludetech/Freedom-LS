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
  - freedom_ls/educator_interface/panels/learner/form_answers.py
  - freedom_ls/educator_interface/panels/common/report.py
  - freedom_ls/educator_interface/templates/educator_interface/panels/learner_courses.html
  - freedom_ls/educator_interface/templates/educator_interface/panels/learner_course_figures.html
  - freedom_ls/educator_interface/templates/educator_interface/panels/learner_course_registration.html
  - freedom_ls/educator_interface/templates/educator_interface/partials/learner_badges.html
  - freedom_ls/reports/at_risk.py
  - freedom_ls/reports/gather.py
  - freedom_ls/reports/statuses.py
  - freedom_ls/role_based_permissions/roles.py
  - freedom_ls/learner_management/capabilities.py
  - freedom_ls/learner_management/queries.py
captured: 45d2fd8e1
ends_on: learner's course page
---

# How to follow a learner's progress

See how far a learner is through each course, which topics and quizzes they have completed and
when, and any at-risk flags they carry. This example signs in as Amara Okafor and follows Rowan
Wainwright, a Your Brand learner in Intake October 2027 who failed their latest quiz.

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

## What the screens show

Each course a learner is registered on carries:

| Shown as | What it means |
| --- | --- |
| **Progress** | The share of the course's topics and quizzes the learner has completed, as a whole percentage. |
| **Items** or **Items completed** | How many of the course's topics and quizzes the learner has completed, out of the total. |
| **In progress**, **Not started** or **Complete** | The learner's status on the course. **Not started** means nothing is recorded for them. Once they open a topic or sit a quiz they read **In progress**, even at 0%. |
| **Last completed** | The most recent item the learner finished, and the date. A quiz attempt counts here even when it failed. |
| A red or amber badge, such as **Failed most recent quiz** | An at-risk flag: a sign the learner may need your help. |

A quiz counts as completed once the learner's latest attempt passes. Completion dates show the day,
not the time. The screens show when each item was completed, not when the learner opened it.
[About learner progress and at-risk flags](../reference/about-learner-progress-and-at-risk-flags.md)
explains how each figure and each flag is worked out.

## Steps

1. Open the educator **Dashboard** (see [How to navigate to the educator interface](navigate-to-the-educator-interface.md)).

2. In the sidebar, under **Organisation**, check that your learner's organisation is shown. If it
   isn't, select the organisation name and choose your learner's organisation from the list. The
   educator interface remembers the last organisation you opened while you stay signed in.

   ![The educator Dashboard with the Organisation list open. Your Brand, ticked in the list of organisations, is outlined.](../images/educator-follow-a-learners-progress-02.png)

   *As Amara Okafor: the list shows every organisation she can open.*

   On a phone: the organisation list is in the navigation panel. Select the **Open navigation panel** button, three lines
   beside the page title, then select the organisation name.

   ![The navigation panel open on a phone, with the Organisation list open and Your Brand outlined.](../images/educator-follow-a-learners-progress-02-phone.png)

   *As Amara Okafor, on a phone: the organisation list opens inside the navigation panel.*

3. In the sidebar, select **Learners**. The Dashboard's **Needs attention** list already shows
   each learner who carries an at-risk flag, with the flag beside their course.

   ![The educator Dashboard. Learners in the sidebar is outlined. Needs attention shows badges such as Failed most recent quiz.](../images/educator-follow-a-learners-progress-03.png)

   *As Amara Okafor: Needs attention lists learners with at-risk flags.*

   On a phone: open the navigation panel with the **Open navigation panel** button first, then select
   **Learners**.

   ![The navigation panel open on a phone, with Learners outlined.](../images/educator-follow-a-learners-progress-03-phone.png)

   *As Amara Okafor, on a phone: the navigation panel holds the same sections as the sidebar.*

4. On the **Learners** page, select the learner's name. To find them in a long list, type their
   name in **Search** first, or use the page numbers under the list. The eye icon beside the name opens the learner's quick view instead.
   The **Learners** page shows each learner's courses, a progress bar for each course and any
   at-risk flag above the bar.

   ![The Learners page. Each learner's Courses column shows progress bars and flags such as Failed most recent quiz. Rowan Wainwright's name is outlined.](../images/educator-follow-a-learners-progress-04.png)

   *As Amara Okafor: each course shows its progress bar, with any at-risk flag above it.*

   On a phone: each learner is a card instead of a table row. Select the learner's name at the top of
   their card.

   ![The Learners list on a phone, shown as cards. The name Rowan Wainwright on their card is outlined.](../images/educator-follow-a-learners-progress-04-phone.png)

   *As Amara Okafor, on a phone: each card shows the learner's status, cohorts and courses.*

5. On the learner's page, select the **Courses** tab. The learner's page opens on its **Overview**
   tab, with the tabs under their name.

   ![Rowan Wainwright's page on the Overview tab. The Courses tab is outlined.](../images/educator-follow-a-learners-progress-05.png)

   *As Amara Okafor: the tabs sit under the learner's name.*

6. On the **Courses** tab, select the course name. The eye icon beside it opens a quick view
   instead. The **Courses** tab lists each course with its status, at-risk flags, next deadline,
   progress, items completed and the last item completed.

   ![The Courses tab for Warehouse Induction: In progress, Failed most recent quiz, 57%, next deadline 13 Jan 2027, 4 of 7 items. The course name is outlined.](../images/educator-follow-a-learners-progress-06.png)

   *As Amara Okafor: the course shows its status, flags, progress and items.*

7. Read the **Progress** card at the top of the learner's course page. It shows the status and
   flags, the progress percentage, items completed, quizzes passed and the last item completed.
   Below it, a **Registration** card shows how the learner is registered, if your role can change
   that. The page then shows whether the course is paused, and the learner's deadlines and
   extensions. **Quiz results**, further down, lists each quiz with its attempts, scores and result.

   ![The learner's course page. The Progress card, outlined, shows In progress, Failed most recent quiz, 57%, 4 of 7 items, 0 of 1 quizzes passed and Knowledge Check on 21 Dec 2026.](../images/educator-follow-a-learners-progress-07.png)

   *As Amara Okafor: Rowan scored 67% on Knowledge Check against a pass mark of 80%.*

   On a phone: the **Progress** card keeps one figure to a line, and each quiz in **Quiz
   results** is a card listing its attempts, best and latest score, pass mark and result.

   ![The Progress card on a phone, outlined, with one figure to a line beside its label.](../images/educator-follow-a-learners-progress-07-phone.png)

   *As Amara Okafor, on a phone: the card holds the same figures as on a larger screen.*

8. Scroll down to **Completed items**. It lists each topic and quiz the learner has completed,
   newest first, with the date they completed it.

   ![The Completed items table, outlined, listing Going Deeper, Key Ideas, What to Expect and Welcome, each completed on 21 Dec 2026.](../images/educator-follow-a-learners-progress-08.png)

   *As Amara Okafor: one row for each completed topic or quiz, with its date.*

   On a phone: each completed item is a card, with its completion date under its name.

   ![The Completed items list on a phone, outlined, with a card for each item.](../images/educator-follow-a-learners-progress-08-phone.png)

   *As Amara Okafor, on a phone: the newest item comes first.*

To see when a quiz attempt started and ended, open the attempt (see
[How to open a learner's quiz attempt](open-a-quiz-attempt.md)).

The learner's course page shows two more panels once there is something to list. **Automatic
exits** lists each time an inactivity rule took the learner off a page (see
[How to review automatic exits](review-automatic-exits.md)). **Form answers** lists each
form they have started that isn't a quiz (see
[How to read a learner's form answers](read-a-learners-form-answers.md)).

## Result

You can see the learner's progress on the course, the date they completed each topic and quiz, and
any at-risk flags they carry.

## Related pages

- [How to open a learner's quiz attempt](open-a-quiz-attempt.md)
- [How to open a cohort report](open-a-cohort-report.md)
- [How to change a learner's deadlines](change-a-learners-deadlines.md)
- [How to message a learner](message-a-learner.md)
- [About learner progress and at-risk flags](../reference/about-learner-progress-and-at-risk-flags.md)
