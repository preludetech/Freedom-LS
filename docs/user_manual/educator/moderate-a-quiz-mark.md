---
flow: moderate-a-quiz-mark
audience: educator
url_paths:
  - /
  - /educator/organisations/<id>/dashboard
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
  - freedom_ls/learner_management/capabilities.py
  - freedom_ls/role_based_permissions/roles.py
  - freedom_ls/base/templates/partials/header_bar_user_menu.html
captured: 2fded642a
---

# How to moderate a quiz mark

Award or remove the mark for one question in a learner's completed quiz attempt, give your
reason, and see the moderated result beside the system's.

## Who this is for

Educator with the **Mark moderator** role on the learner's organisation. The role lets you see
every learner and cohort in the organisation, and each question's correct answer. No other role
can change a mark, **Organisation admin** included. See
[About educator roles](../reference/about-educator-roles.md).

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

1. On any page, select your initials at the top right. The user menu opens.

   ![The Dashboard page. The circle with the initials MM at the top right of the header is outlined.](../images/educator-moderate-a-quiz-mark-01.png)

   *As Educator with the Mark moderator role: your initials sit beside the speech bubble and bell icons.*

2. In the user menu, select **Educator Interface**. The educator **Dashboard** opens.

   ![The user menu with Account, Educator Interface and Sign Out. Educator Interface is outlined.](../images/educator-moderate-a-quiz-mark-02.png)

   *As Educator with the Mark moderator role: the menu shows Educator Interface to staff with an educator role.*

3. In the sidebar, select **Learners**.

   ![The educator Dashboard. Learners in the sidebar under Teaching is outlined.](../images/educator-moderate-a-quiz-mark-03.png)

   *As Educator with the Mark moderator role: the Dashboard lists learners needing attention, such as a failed most recent quiz.*

4. On the **Learners** page, type the learner's name in **Search**, then select their name. The
   eye icon beside the name opens the learner's quick view instead.

   ![The Learners table filtered by the search Fiona. The name Fiona Fresh is outlined.](../images/educator-moderate-a-quiz-mark-04.png)

   *As Educator with the Mark moderator role: the learner's course shows a Failed most recent quiz badge.*

5. On the learner's page, select the **Courses** tab.

   ![Fiona Fresh's page with the tabs Overview, Courses and Messages. The Courses tab is outlined.](../images/educator-moderate-a-quiz-mark-05.png)

   *As Educator with the Mark moderator role: the tabs sit under the learner's name.*

6. On the **Courses** tab, select the course name. The eye icon beside it opens a quick view
   instead.

   ![The Courses tab with one course, QA Mark Moderation Course. The course name is outlined.](../images/educator-moderate-a-quiz-mark-06.png)

   *As Educator with the Mark moderator role: the course shows its status, progress and the last item completed.*

7. Under **Quiz results**, select the arrow beside the quiz's name. Its attempts open beneath it.

   ![The Quiz results table with QA Mark Moderation Quiz M, 1 attempt, 60%, pass mark 80%, Failed. The arrow is outlined.](../images/educator-moderate-a-quiz-mark-07.png)

   *As Educator with the Mark moderator role: the latest attempt scored 60% against a pass mark of 80%.*

8. Select the attempt you want, such as **Attempt 1**. A quick view opens beside the table.

   ![The quiz opened to show Attempt 1 at 60% (3/5), Failed. Attempt 1 is outlined.](../images/educator-moderate-a-quiz-mark-08.png)

   *As Educator with the Mark moderator role: each attempt row shows its percentage, score, date and result.*

9. In the quick view, select the **Open full page** icon at the top.

   ![The quick view for QA Mark Moderation Quiz M, attempt 1: Failed, 3/5, 60%. The Open full page icon is outlined.](../images/educator-moderate-a-quiz-mark-09.png)

   *As Educator with the Mark moderator role: the quick view shows the result and times, but not the paper.*

10. On the attempt's page, read the **Score**, **Percentage** and **Result** at the top.

    ![The attempt page for Fiona Fresh: Score 3/5, Percentage 60%, Result Failed, and a Summary with Pass mark (current setting) 80%.](../images/educator-moderate-a-quiz-mark-10.png)

    *As Educator with the Mark moderator role: this attempt is one question short of the pass mark.*

## Award a mark

11. Scroll to **Paper** and find the question to change. Select the eye icon after its mark.
    The line above each question names the version the learner answered; see
    [Check which version of a question the learner answered](review-a-quiz-attempt.md#check-which-version-of-a-question-the-learner-answered).

    ![Question 4 under a Version not recorded label. The learner chose Mayday; Roger is correct. Marked incorrect, eye icon outlined.](../images/educator-moderate-a-quiz-mark-11.png)

    *As Educator with the Mark moderator role: the eye icon opens the question's mark details.*

12. In the question's quick view, select **Award mark**.

    ![The Question 4 quick view: the question, Mark Marked incorrect, and the Award mark button outlined.](../images/educator-moderate-a-quiz-mark-12.png)

    *As Educator with the Mark moderator role: a question nobody has changed shows one mark.*

13. In the **Award the mark for question 4?** dialog, check the next quiz score and status. Type
    your reason in **Reason**, then select **Award mark**. This example gives the reason "The
    course notes accept Mayday here; the answer was marked in error."

    ![The Award the mark dialog: score 3/5 to 4/5, status Failed to Passed, Fiona Fresh will be notified, and the Reason field outlined.](../images/educator-moderate-a-quiz-mark-13.png)

    *As Educator with the Mark moderator role: the dialog says the learner will be notified, because the result changes.*

    Selecting **Award mark** with an empty **Reason** shows "This field is required." and changes
    nothing.

14. The attempt's page reloads. Read the new **Score** and **Result**, with the **System score**
    beside them. In the **Summary**, read **System result**.

    ![The attempt with a Moderated label: Score 4/5, 80%, Result Passed, System score 3/5. The Summary shows System result Failed.](../images/educator-moderate-a-quiz-mark-14.png)

    *As Educator with the Mark moderator role: the moderated result counts; the system's stays beside it.*

## Remove a mark or reverse a change

Removing a mark works the same way. Here it reverses the change made above.

15. Under **Paper**, find the question. Its mark now has **Moderated** beside it. Select the eye
    icon after the mark.

    ![Question 4, now Marked correct with a Moderated label. The eye icon after the mark is outlined.](../images/educator-moderate-a-quiz-mark-15.png)

    *As Educator with the Mark moderator role: the Moderated label shows the mark was changed.*

16. In the quick view, select **Remove mark**.

    ![The Question 4 quick view: System mark Marked incorrect, Moderated mark Marked correct, a Remove mark button outlined, and a History entry.](../images/educator-moderate-a-quiz-mark-16.png)

    *As Educator with the Mark moderator role: a changed question shows both marks and its history.*

17. In the **Remove the mark for question 4?** dialog, type your reason in **Reason**, then
    select **Remove mark**. This example gives the reason "Awarded on the wrong attempt; setting
    it back to the system mark."

    ![The Remove the mark dialog: score 4/5 to 3/5, Passed to Failed, Last moderated by Mo Moderator, and the Reason field outlined.](../images/educator-moderate-a-quiz-mark-17.png)

    *As Educator with the Mark moderator role: the dialog names who changed the mark last, and when.*

## Read a question's mark history

18. Open the question's mark details as in step 15. Read the **History**, newest first.

    ![The Question 4 history: Current, Set back to the system mark, and Superseded, Marked correct, each with a name, time and reason.](../images/educator-moderate-a-quiz-mark-18.png)

    *As Educator with the Mark moderator role: the latest change is Current; each earlier one is Superseded.*

    Each entry lists the mark, who changed it, when, and their reason. An entry that matches the
    system mark reads **Set back to the system mark**.

If another mark moderator changes the same question while your dialog is open, your change is
refused with "This mark was changed since you opened it. Reload and try again." Reload the page
and check the history before you try again.

## Result

The attempt's score and result follow the moderated marks, with the system score and system
result beside them. Each question you changed shows **Moderated** and keeps its full history.
Each change is recorded in the **Audit log** as **Quiz mark moderated**, with your reason. The
learner is notified when their result changes between passed and failed.

## Related pages

- [How to review a quiz attempt](review-a-quiz-attempt.md)
- [About quiz attempt records](../reference/about-quiz-attempt-records.md)
- [About educator roles](../reference/about-educator-roles.md)
- [How to view quiz questions](view-quiz-questions.md)
- [Educator pages](index.md)
