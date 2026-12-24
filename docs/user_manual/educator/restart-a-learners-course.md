---
flow: restart-a-learners-course
audience: educator
url_paths:
  - /educator/organisations/<id>/dashboard
  - /educator/organisations/<id>/learners
  - /educator/organisations/<id>/learners/<id>
  - /educator/organisations/<id>/learners/<id>/__tabs/courses
  - /educator/organisations/<id>/learner-courses/<id>
  - /educator/organisations/<id>/learners/<id>/__tabs/history
source_files:
  - freedom_ls/educator_interface/panels/learner/config.py
  - freedom_ls/educator_interface/panels/learner/data_tables.py
  - freedom_ls/educator_interface/panels/learner/panels.py
  - freedom_ls/educator_interface/panels/learner/actions.py
  - freedom_ls/educator_interface/panels/learner/data_table_panels.py
  - freedom_ls/educator_interface/panels/learner/learner_course.py
  - freedom_ls/educator_interface/panels/learner/course_registration_actions.py
  - freedom_ls/educator_interface/templates/educator_interface/panels/learner_course_registration.html
  - freedom_ls/educator_interface/panels/learner/quiz_attempt.py
  - freedom_ls/educator_interface/panels/learner/extra_attempts_actions.py
  - freedom_ls/educator_interface/panels/common/registration_actions.py
  - freedom_ls/educator_interface/panels/common/actions.py
  - freedom_ls/educator_interface/panels/common/request.py
  - freedom_ls/educator_interface/templates/educator_interface/panels/learner_courses.html
  - freedom_ls/educator_interface/templates/educator_interface/panels/learner_course_figures.html
  - freedom_ls/educator_interface/templates/educator_interface/modal/restart_course_confirmation.html
  - freedom_ls/educator_interface/templates/educator_interface/quick_views/learner_course.html
  - freedom_ls/learner_management/learner_actions.py
  - freedom_ls/learner_progress/extra_attempts.py
  - freedom_ls/learner_progress/mark_moderation.py
  - freedom_ls/deadlines/signals.py
  - freedom_ls/role_based_permissions/roles.py
  - freedom_ls/learner_management/capabilities.py
  - freedom_ls/learner_management/queries.py
captured: 049c2a7bd
---

# How to restart a learner's course

Start a learner on a course again from the beginning, and keep their earlier run on record. This
example signs in as Amara Okafor, an administrator at Your Brand, and restarts Claire Dubois's
course.

## Who this is for

Educator.

## Who can do this

| Role | Can do this |
| --- | --- |
| Site admin | Yes |
| Organisation admin | Yes |
| Cohort admin | No |
| Cohort viewer | No |
| Organisation staff viewer | No |
| Organisation staff and roles viewer | No |
| Question bank viewer | No |
| Mark moderator | No |
| Content maintainer | No |

The table shows the standard roles. [About educator roles](../reference/about-educator-roles.md)
says what each role covers. Restarting a course needs permission to change course registrations
across the learner's organisation. Without it, you see no **Restart course** button. Ask someone
who can [give a staff role](give-a-staff-role.md) for one.

## Before you start

- [How to navigate to the educator interface](navigate-to-the-educator-interface.md)

## What a restart does

A restart closes the learner's current run of the course and opens a new one. A run is one pass
through a course, from registration or restart until it is closed. The learner's page numbers
the runs, such as **Run 1** and **Run 2**.

| | The earlier run | The new run |
| --- | --- | --- |
| Progress | Kept as it was, such as 50% with 2 of 4 items done. | Starts at 0%. The learner must complete every item and pass every quiz again. Nothing from the earlier run counts. |
| Quiz attempts | Every attempt, with its answers and score, stays readable. | Attempt counts start again. |
| Extra quiz attempts | The ones you gave stay on record. You can't give or revoke more there. | Starts with none. Give them again if the learner still needs them. |
| Learning time | Kept. | Starts again. |
| Deadlines | Pauses, extensions and the learner's own deadline changes stay with it. | Deadlines that count days from the start count from the restart. A fixed date stays the same. |

**The earlier run is kept for the record.** Its topic completion, quiz attempts, answers, scores
and progress percentage stay readable and can't be changed. This supports record-retention
requirements. A mark moderator can still
[moderate a mark](moderate-a-quiz-mark.md) on one of its attempts. The moderated mark sits beside
the original score, which stays visible.

**A quiz the learner has open is closed.** It is marked with the answers saved so far, and stays
with the earlier run. Its review shows **Course restarted** as the reason it ended
([About quiz attempt records](../reference/about-quiz-attempt-records.md)).

**The reason is required.** Only staff can see it. It shows on the learner's **Courses** tab and
in their history and the audit log.

**A restart can't be undone.** The learner can't return to the earlier run. Their progress there
stays as it was.

The learner is told their course was restarted. When the course comes through a cohort, only
that learner restarts. The cohort and its other learners don't change, and the learner's new run
is their own registration. You can't restart a course for a deactivated learner, or on a
registration that is deactivated.

## Restart a course

1. Open the educator **Dashboard** (see [How to navigate to the educator interface](navigate-to-the-educator-interface.md)).

2. In the sidebar, under **Organisation**, check that your learner's organisation is shown. If it
   isn't, select the organisation name and choose your learner's organisation from the list.

3. In the sidebar, select **Learners**.

   ![The Your Brand Dashboard. Learners in the sidebar is outlined.](../images/educator-restart-a-learners-course-03.png)

   *As Amara Okafor: the sidebar lists the organisation's sections.*

   On a phone: the sidebar is hidden. Select the **Open navigation panel** button, three lines beside
   the page title, then select **Learners**.

   ![The navigation panel open on a phone, with Learners under Teaching outlined.](../images/educator-restart-a-learners-course-03-phone.png)

   *As Amara Okafor, on a phone: the panel lists the same sections as the sidebar.*

4. On the **Learners** page, select the learner's name. To find them in a long list, type their
   name in **Search** first. The eye icon beside the name opens the learner's quick view instead.
   The **Learners** page lists each learner with their status, cohorts and courses.

   ![The Learners page, searched for Claire. Claire Dubois's name and email are outlined. The row shows a course at 25%.](../images/educator-restart-a-learners-course-04.png)

   *As Amara Okafor: each row shows how far the learner is through each course.*

   On a phone: each learner is a card. Select the name at the top of the card.

   ![The Learners list on a phone, shown as cards. Claire Dubois's name is outlined.](../images/educator-restart-a-learners-course-04-phone.png)

   *As Amara Okafor, on a phone: each card shows the learner's courses and progress.*

5. On the learner's page, select the **Courses** tab. The learner's page opens on its
   **Overview** tab, with the tabs under their name.

   ![Claire Dubois's page on the Overview tab. The Courses tab is outlined.](../images/educator-restart-a-learners-course-05.png)

   *As Amara Okafor: the tabs sit under the learner's name.*

6. On the **Courses** tab, select the course's name. The **Courses** tab lists each course the
   learner is registered for, with their status and progress. The eye icon beside the name opens a
   quick view, which has the same **Restart course** button.

   ![The Courses tab. Reading Delivery Schedules is In progress at 25%, 1 of 4 items. Its name is outlined.](../images/educator-restart-a-learners-course-06.png)

   *As Amara Okafor: Claire Dubois has one run of the course so far.*

7. On the learner's course page, find the **Registration** card and select **Restart course**. The
   page shows the learner's progress, registration, deadlines and quiz results for this course.

   ![The learner's course page. On the Registration card, Restart course is outlined, beside Messaging settings and Deactivate.](../images/educator-restart-a-learners-course-07.png)

   *As Amara Okafor: the Registration card shows how and when Claire was registered.*

8. In the dialog, type a **Reason**, then select **Restart course**. The dialog says how far
   through the course the learner is, and what the restart changes. This example types **Asked to
   start again after a long break**. With no reason, the dialog shows **This field is required.**
   and nothing changes.

   ![The restart dialog. Claire Dubois is 25% through. The text says the run stays readable and this cannot be undone. Restart course is outlined.](../images/educator-restart-a-learners-course-08.png)

   *As Amara Okafor: the dialog says the earlier run stays readable and the restart can't be undone.*

   On a phone: the dialog opens as a sheet that covers most of the screen. **Reason** and the
   buttons sit at the bottom of the sheet.

   ![The restart sheet on a phone, with the reason typed. Restart course is outlined.](../images/educator-restart-a-learners-course-08-phone.png)

   *As Amara Okafor, on a phone: the sheet holds the same text as the dialog.*

The page you are on now shows the **Earlier run** badge, and its **Registration** card is gone.
On the learner's **Courses** tab, the new run comes first, at 0%, marked **Run 2** and **Staff
restart**, with your reason. The earlier run follows it, with an **Earlier run** badge. See
[How to read a learner's earlier course run](read-an-earlier-course-run.md).

## Find the reason for a restart

The reason shows under the new run on the **Courses** tab. The learner's history also records who
restarted the course, and when.

9. On the learner's page, select the **History** tab. Select the arrow on the **Learner course
   registration restarted** row to read its **Description** and **Reason**.

   ![The History tab. The Learner course registration restarted row is open, its arrow outlined, with the reason Asked to start again after a long break.](../images/educator-restart-a-learners-course-09.png)

   *As Amara Okafor: the history records who restarted the course, when and why.*

   On a phone: each entry is a card. Select the arrow beside the entry's name to read its
   **Description** and **Reason**.

   ![The History tab on a phone, with each entry as a card. The arrow on the open Learner course registration restarted card is outlined.](../images/educator-restart-a-learners-course-09-phone.png)

   *As Amara Okafor, on a phone: each card shows when and who; the arrow opens the description and reason.*

The same entry is in the organisation's audit log. See
[How to read the audit log](read-the-audit-log.md).

## Result

The learner starts the course again from 0%, with no attempts used and no extra attempts. Their
earlier run stays on their **Courses** tab, read only, with its progress, quiz attempts, answers
and scores. The reason is kept in the learner's history and the audit log.

## What happens next

[How to read a learner's earlier course run](read-an-earlier-course-run.md) shows what the earlier
run still holds, and how to open its quiz attempts.

## Related pages

- [How to read a learner's earlier course run](read-an-earlier-course-run.md)
- [How to follow a learner's progress](follow-a-learners-progress.md)
- [How to give extra quiz attempts](give-extra-quiz-attempts.md)
- [How to read a learner's history](read-a-learners-history.md)
- [About quiz attempt records](../reference/about-quiz-attempt-records.md)
- [About educator roles](../reference/about-educator-roles.md)
