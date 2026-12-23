---
flow: pause-a-learners-course
audience: educator
url_paths:
  - /educator/organisations/<id>/learner-courses/<id>
source_files:
  - freedom_ls/educator_interface/panels/learner/learner_course.py
  - freedom_ls/educator_interface/panels/learner/deadlines.py
  - freedom_ls/educator_interface/panels/learner/deadline_actions.py
  - freedom_ls/educator_interface/forms.py
  - freedom_ls/educator_interface/templates/educator_interface/modal/deadline_pause.html
  - freedom_ls/educator_interface/templates/educator_interface/modal/deadline_resume.html
  - freedom_ls/educator_interface/templates/educator_interface/quick_views/learner_course.html
  - freedom_ls/deadlines/actions.py
  - freedom_ls/deadlines/models.py
  - freedom_ls/deadlines/shifts.py
  - freedom_ls/deadlines/policy.py
  - freedom_ls/role_based_permissions/roles.py
  - freedom_ls/learner_management/capabilities.py
  - freedom_ls/learner_management/queries.py
captured: b1c901ac5
---

# How to pause a learner's course

Stop the clock on a learner's course while they are away, then start it again when they are back.
Their deadlines move later by the time they were paused. This example signs in as Amara Okafor, an
administrator at Your Brand, and pauses Route Driver Certificate for Lindiwe Mabaso.

## Who this is for

Educator.

## Who can do this

| Role | Can do this |
| --- | --- |
| Site admin | Yes |
| Organisation admin | Yes |
| Cohort admin | Yes, on learners in cohorts they hold |
| Cohort viewer | No |
| Organisation staff viewer | No |
| Organisation staff and roles viewer | No |
| Question bank viewer | No |
| Mark moderator | No |
| Content maintainer | No |

The table shows the standard roles. [About educator roles](../reference/about-educator-roles.md)
says what each role covers.
Nobody can pause or resume their own course here. Without the permission you see no **Pause
course** button. Ask someone who can [give a staff role](give-a-staff-role.md) for one.

## What a pause does

- **The course is closed to the learner.** They see that it is paused, and until when if you give
  a date. They can't open any lesson or quiz, but can still read their results on forms they have
  completed. Their progress is kept.
- **No deadline passes.** When the course resumes, the time limit and every deadline the learner
  hasn't met move later by the days the pause lasted. Part of a day counts as a whole day.
- **The learner is told** when you pause the course and when it resumes.
- **Other courses and other learners don't change.** A pause covers one learner on one course. You
  can't pause a course for a whole cohort.
- **A retired course can't be paused.** If it was paused before it was retired, you can still
  select **Resume course**.

Pause a course when the learner can't study at all. When they can still study but need more time,
[extend their deadlines](change-a-learners-deadlines.md) instead.

### When the course resumes

| **Resume on** | What happens |
| --- | --- |
| A date after today | The course resumes by itself at the start of that day. You can still resume it sooner. |
| Left empty | The course stays paused until you select **Resume course**. |

### The pause limits

The **Pause and policy** card also shows whether learners may pause this course themselves, how
many pauses they get and how long one may last. An administrator sets these limits in the
[deadline policy](../admin/set-a-deadline-policy.md). They limit learners, not staff, but a pause
you make counts in **Pauses used**.

## Pause the course

1. Open the learner's course page (see [How to follow a learner's progress](follow-a-learners-progress.md)).

2. On the **Pause and policy** card, select **Pause course**.

   ![The Pause and policy card, which says This course is not paused. Pause course is outlined.](../images/educator-pause-a-learners-course-02.png)

   *As Amara Okafor: the card says whether the course is paused now.*

   On a phone: scroll down past the **Progress** and **Registration** cards to reach **Pause and
   policy**.

   ![The learner's course page on a phone. Pause course on the Pause and policy card is outlined.](../images/educator-pause-a-learners-course-02-phone.png)

   *As Amara Okafor, on a phone: the card sits under the Registration card.*

3. In the dialog, pick a **Resume on** date or leave it empty. Add a **Reason** if you want one,
   then select **Pause course**. The learner never sees the reason. This example chooses
   11 January 2027, the day Lindiwe Mabaso is due back.

   ![The Pause course dialog, with Resume on 11 January 2027 and the reason On family leave until January. Pause course is outlined.](../images/educator-pause-a-learners-course-03.png)

   *As Amara Okafor: the dialog says what the pause means for the learner.*

   On a phone: the dialog opens as a sheet from the bottom of the screen.

   ![The Pause course sheet on a phone, with the date and reason filled in. Pause course is outlined.](../images/educator-pause-a-learners-course-03-phone.png)

   *As Amara Okafor, on a phone: the sheet holds the same fields as the dialog.*

4. Check the **Pause and policy** card. It shows when the pause began, when the course resumes,
   who paused it and why. The **Progress** card shows a **Paused** badge.

   ![The Pause and policy card. The lines Paused since 18 Dec 2026, Resumes 11 Jan 2027, Paused by Amara Okafor and the reason are outlined.](../images/educator-pause-a-learners-course-04.png)

   *As Amara Okafor: the pause began on 18 December 2026.*

You can also pause and resume from the learner's **Courses** tab. Select the eye icon beside the
course, then **Pause course** or **Resume course** in the quick view.

## Resume the course

Do this when you left **Resume on** empty, or when the learner is back early. In this example,
Lindiwe Mabaso is back after five days.

5. On the **Pause and policy** card, select **Resume course**.

   ![The Pause and policy card of a paused course. Resume course is outlined.](../images/educator-pause-a-learners-course-05.png)

   *As Amara Okafor: Resume course takes the place of Pause course.*

6. In the dialog, check how many days the deadlines move, then select **Resume course**.

   ![The Resume course dialog, which says unmet deadlines move forward by 5 days. Resume course is outlined.](../images/educator-pause-a-learners-course-06.png)

   *As Amara Okafor: the deadlines move by the length of the pause, not by the time planned.*

   On a phone: the dialog opens as a sheet from the bottom of the screen.

   ![The Resume course sheet on a phone. Resume course is outlined.](../images/educator-pause-a-learners-course-06-phone.png)

   *As Amara Okafor, on a phone: the sheet holds the same text as the dialog.*

7. Check the **Deadlines** card. **Moved** shows the days each deadline moved. An item the learner
   completed before the pause keeps its date.

   ![The Deadlines card. Every deadline except Vehicle Checks shows moved by 5 days.](../images/educator-pause-a-learners-course-07.png)

   *As Amara Okafor: Vehicle Checks was already complete, so its date stays the same.*

## Result

The learner can open the course again and carry on where they stopped, with the time they lost
added to their deadlines. The pause and the resume are both in their history.

## Related pages

- [How to change a learner's deadlines](change-a-learners-deadlines.md)
- [How to set deadlines for a cohort](set-deadlines-for-a-cohort.md)
- [How to read a learner's history](read-a-learners-history.md)
- [How to set a deadline policy](../admin/set-a-deadline-policy.md)
- [About educator roles](../reference/about-educator-roles.md)
