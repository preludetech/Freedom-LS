---
flow: moderate-a-quiz-mark
audience: educator
url_paths:
  - /educator/organisations/<id>/learners
  - /educator/organisations/<id>/learners/<id>
  - /educator/organisations/<id>/learners/<id>/__tabs/courses
  - /educator/organisations/<id>/learner-courses/<id>
  - /educator/organisations/<id>/quiz-attempts/<id>
source_files:
  - freedom_ls/educator_interface/panels/learner/instance_view.py
  - freedom_ls/educator_interface/panels/learner/panels.py
  - freedom_ls/educator_interface/panels/learner/data_tables.py
  - freedom_ls/educator_interface/panels/learner/learner_course.py
  - freedom_ls/educator_interface/panels/learner/quiz_attempt.py
  - freedom_ls/educator_interface/panels/learner/mark_moderation_action.py
  - freedom_ls/educator_interface/panels/common/actions.py
  - freedom_ls/educator_interface/panels/learner/extra_attempts_actions.py
  - freedom_ls/educator_interface/templates/educator_interface/partials/learner_course_quiz_actions.html
  - freedom_ls/educator_interface/templates/educator_interface/quick_views/quiz_attempt.html
  - freedom_ls/educator_interface/templates/educator_interface/quick_views/quiz_attempt_question.html
  - freedom_ls/educator_interface/templates/educator_interface/modal/moderate_mark_confirmation.html
  - freedom_ls/educator_interface/templates/educator_interface/panels/quiz_attempt_paper_region.html
  - freedom_ls/educator_interface/templates/educator_interface/partials/quiz_attempt_verdict.html
  - freedom_ls/educator_interface/templates/educator_interface/partials/quiz_attempt_version.html
  - freedom_ls/learner_progress/mark_moderation.py
  - freedom_ls/form_engine/scoring.py
  - freedom_ls/form_engine/models.py
  - freedom_ls/audit_log/models.py
  - freedom_ls/role_based_permissions/roles.py
  - freedom_ls/learner_management/capabilities.py
  - freedom_ls/learner_management/queries.py
  - freedom_ls/learner_management/role_assignment.py
captured: 28c5997f9
---

# How to moderate a quiz mark

Award or remove the mark for one question in a learner's completed quiz attempt, give your
reason, and see the moderated result beside the system's. This example signs in as Moses Banda, a
mark moderator at Your Brand, and moderates Fiona Ferreira's attempt at Airmanship
Knowledge Check.

## Who this is for

Educator.

## Who can do this

| Role | Can do this |
| --- | --- |
| Site admin | No |
| Organisation admin | No |
| Cohort admin | No |
| Cohort viewer | No |
| Organisation staff viewer | No |
| Organisation staff and roles viewer | No |
| Question bank viewer | No |
| Mark moderator | Yes |
| Content maintainer | No |

The table shows the standard roles. [About educator roles](../reference/about-educator-roles.md)
says what each role covers. Only **Mark moderator** changes a mark, on every learner and cohort in
its organisation, and it includes the **Question bank viewer** role so you can read the questions.
**Organisation admin** can open the attempt but not change a mark.

## Before you start

- [How to review a quiz attempt](review-a-quiz-attempt.md), for what each part of an attempt
  means.

## What you can change

You change one question's mark at a time. The system mark (the mark the learning system gave
when the attempt was marked) is never overwritten. Your change becomes the moderated mark, and
it counts wherever the attempt's score or result shows, for the learner and for staff.

| Button | When it shows | What it does |
| --- | --- | --- |
| **Award mark** | The question's mark is now **Marked incorrect**, including a question the learner left blank | Counts the question as correct. The score goes up by one. |
| **Remove mark** | The question's mark is now **Marked correct** | Counts the question as incorrect. The score goes down by one. |

Before you confirm, the dialog shows the learner, the current mark, the current and next quiz
score, and the current and next quiz status (**Passed** or **Failed** against the pass mark). On
a question changed before, it also shows who changed it last and when.

What stays the same, whichever button you choose:

- **Reason.** Every change needs a reason, up to 500 characters. Only staff see it. It shows in
  the question's history and in the **Audit log**.
- **The learner.** The learner is notified only when your change turns a pass into a fail or a
  fail into a pass. They see the new score and a **Moderated** label, but not who changed the
  mark or why. A pass unlocks the course content after the quiz; a fail locks it again.
- **What can't be changed.** A question with no correct answer, such as a written answer, reads
  **Not marked** and has no button. You can't change a mark on your own attempt, or on an
  attempt that is not finished.
- **Undoing a change.** Nothing is deleted. To reverse a change, make the opposite change with a
  reason. The history keeps both, and the attempt keeps its **Moderated** label.

## Open the attempt

1. Open the attempt's quick view (see [How to open a learner's quiz attempt](open-a-quiz-attempt.md)).

2. In the quick view, select the **Open full page** icon at the top.

   ![The quick view for Airmanship Knowledge Check, attempt 1: Failed, 3/5, 60%. The Open full page icon is outlined.](../images/educator-moderate-a-quiz-mark-02.png)

   *As Moses Banda, mark moderator: the quick view shows the result and times, but not the paper.*

   On a phone: the quick view opens from the bottom of the screen, with the **Open full page**
   icon at its top right.

   ![The attempt's quick view on a phone, covering the lower part of the screen. The Open full page icon is outlined.](../images/educator-moderate-a-quiz-mark-02-phone.png)

   *As Moses Banda, on a phone: the cross beside the icon closes the quick view.*

3. On the attempt's page, read the **Score**, **Percentage** and **Result** at the top.

   ![The attempt page for Fiona Ferreira: Score 3/5, Percentage 60% and Result Failed are outlined, above a Summary with Pass mark (current setting) 80%.](../images/educator-moderate-a-quiz-mark-03.png)

   *As Moses Banda, mark moderator: Fiona's attempt is one question short of the pass mark.*

## Award a mark

4. Scroll to **Paper** and find the question to change. Select the clipboard icon after its mark.
   The line above each question names the version the learner answered; see
   [Check which version of a question the learner answered](review-a-quiz-attempt.md#check-which-version-of-a-question-the-learner-answered).

   ![Question 4 of the paper, with Mayday as the learner's answer and Marked incorrect. The clipboard icon after the mark is outlined.](../images/educator-moderate-a-quiz-mark-04.png)

   *As Moses Banda, mark moderator: the clipboard icon opens the question's mark details.*

5. In the question's quick view, select **Award mark**. Without the **Mark moderator** role, the
   quick view shows the mark and no **Award mark** button. Ask an organisation admin to give you
   the role (see [How to give a staff role](give-a-staff-role.md)).

   ![The Question 4 quick view: the question, Mark Marked incorrect, and the Award mark button outlined.](../images/educator-moderate-a-quiz-mark-05.png)

   *As Moses Banda, mark moderator: a question nobody has changed shows one mark.*

   On a phone: the question's quick view opens from the bottom of the screen, with **Award mark**
   under the mark.

   ![The Question 4 quick view on a phone, covering the lower part of the screen. The Award mark button is outlined.](../images/educator-moderate-a-quiz-mark-05-phone.png)

   *As Moses Banda, on a phone: the question stays visible above the quick view.*

6. In the **Award the mark for question 4?** dialog, check the next quiz score and status. Type
   your reason in **Reason**, then select **Award mark**. This example gives the reason "The
   course notes accept Mayday here; the answer was marked in error."

   ![The Award the mark dialog with the Reason field outlined and filled in, under the score change 3/5 to 4/5 and the status change Failed to Passed.](../images/educator-moderate-a-quiz-mark-06.png)

   *As Moses Banda, mark moderator: the dialog says Fiona will be notified, because the result changes.*

   On a phone: the dialog opens from the bottom of the screen, with **Cancel** and **Award mark**
   at its foot.

   ![The Award the mark dialog on a phone, with the Reason field outlined and filled in.](../images/educator-moderate-a-quiz-mark-06-phone.png)

   *As Moses Banda, on a phone: the dialog shows the same score and status changes.*

   Selecting **Award mark** with an empty **Reason** shows "This field is required." and changes
   nothing.

7. The attempt's page reloads. Read the new **Score** and **Result**, with the **System score**
   beside them. In the **Summary**, read **System result**.

   ![The attempt with a Moderated label: Score 4/5, Percentage 80%, Result Passed and System score 3/5 outlined. The Summary shows System result Failed.](../images/educator-moderate-a-quiz-mark-07.png)

   *As Moses Banda, mark moderator: the moderated result counts; the system's stays beside it.*

## Remove a mark or reverse a change

Removing a mark works the same way. Here it reverses the change made above.

8. Under **Paper**, find the question. Its mark now has **Moderated** beside it. Select the
   clipboard icon after the mark.

   ![Question 4, now Marked correct with a Moderated label. The clipboard icon after the mark is outlined.](../images/educator-moderate-a-quiz-mark-08.png)

   *As Moses Banda, mark moderator: the Moderated label shows the mark was changed.*

9. In the quick view, select **Remove mark**.

   ![The Question 4 quick view: System mark Marked incorrect, Moderated mark Marked correct, a Remove mark button outlined, and a History entry.](../images/educator-moderate-a-quiz-mark-09.png)

   *As Moses Banda, mark moderator: a changed question shows both marks and its history.*

   On a phone: the quick view opens from the bottom of the screen. **Remove mark** sits under the
   moderated mark.

   ![The Question 4 quick view on a phone, showing System mark and Moderated mark. The Remove mark button is outlined.](../images/educator-moderate-a-quiz-mark-09-phone.png)

   *As Moses Banda, on a phone: the History follows below the button.*

10. In the **Remove the mark for question 4?** dialog, type your reason in **Reason**, then
    select **Remove mark**. This example gives the reason "Awarded on the wrong attempt; setting
    it back to the system mark."

    ![The Remove the mark dialog with the Reason field outlined and filled in, under the score change 4/5 to 3/5 and Last moderated by Moses Banda.](../images/educator-moderate-a-quiz-mark-10.png)

    *As Moses Banda, mark moderator: the dialog names who changed the mark last, and when.*

   On a phone: the dialog opens from the bottom of the screen, with **Cancel** and **Remove mark**
   at its foot.

   ![The Remove the mark dialog on a phone, with the Reason field outlined and filled in.](../images/educator-moderate-a-quiz-mark-10-phone.png)

   *As Moses Banda, on a phone: Last moderated by and Last moderated at sit above the reason.*

## Read a question's mark history

11. Open the question's mark details as in step 8. Read the **History**, newest first.

    ![The Question 4 quick view with its History outlined: Current, Set back to the system mark, and Superseded, Marked correct, each with a name, time and reason.](../images/educator-moderate-a-quiz-mark-11.png)

    *As Moses Banda, mark moderator: the latest change is Current; each earlier one is Superseded.*

   On a phone: scroll down inside the quick view to reach the **History**.

   ![The Question 4 quick view on a phone, scrolled down to its History, which is outlined.](../images/educator-moderate-a-quiz-mark-11-phone.png)

   *As Moses Banda, on a phone: each entry shows the mark, the name, the time and the reason.*

    Each entry lists the mark, who changed it, when, and their reason. An entry that matches the
    system mark reads **Set back to the system mark**.

If another mark moderator changes the same question while your dialog is open, your change is
refused with "This mark was changed since you opened it. Reload and try again." Reload the page and
check the history before you try again.

## Result

The attempt's score and result follow the moderated marks, with the system score and system
result beside them. Each question you changed shows **Moderated** and keeps its full history.
Each change is recorded in the **Audit log** as **Quiz mark moderated**, with your reason. The
learner is notified when their result changes between passed and failed.

## Related pages

- [How to review a quiz attempt](review-a-quiz-attempt.md)
- [About quiz attempt records](../reference/about-quiz-attempt-records.md)
- [About educator roles](../reference/about-educator-roles.md)
- [How to open a learner's quiz attempt](open-a-quiz-attempt.md)
- [How to view quiz questions](view-quiz-questions.md)
