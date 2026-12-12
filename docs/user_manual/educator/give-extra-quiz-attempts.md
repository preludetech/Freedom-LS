---
flow: give-extra-attempts
audience: educator
url_paths:
  - /educator/organisations/<id>/learner-courses/<id>
  - /educator/organisations/<id>/quiz-attempts/<id>
source_files:
  - freedom_ls/educator_interface/panels/learner/learner_course.py
  - freedom_ls/educator_interface/panels/learner/quiz_attempt.py
  - freedom_ls/educator_interface/panels/learner/extra_attempts_actions.py
  - freedom_ls/educator_interface/panels/common/actions.py
  - freedom_ls/educator_interface/panels/common/registration_actions.py
  - freedom_ls/educator_interface/forms.py
  - freedom_ls/educator_interface/templates/educator_interface/modal/give_extra_attempts_confirmation.html
  - freedom_ls/educator_interface/templates/educator_interface/modal/revoke_extra_attempts_confirmation.html
  - freedom_ls/educator_interface/templates/educator_interface/partials/learner_course_quiz_actions.html
  - freedom_ls/educator_interface/templates/educator_interface/partials/learner_course_quiz_card.html
  - freedom_ls/educator_interface/templates/educator_interface/partials/learner_course_extra_attempts_actions.html
  - freedom_ls/educator_interface/templates/educator_interface/partials/learner_course_extra_attempts_card.html
  - freedom_ls/educator_interface/templates/educator_interface/partials/learner_course_extra_attempts_detail.html
  - freedom_ls/learner_progress/attempts.py
  - freedom_ls/learner_progress/extra_attempts.py
  - freedom_ls/learner_progress/models.py
  - freedom_ls/audit_log/actions.py
  - freedom_ls/audit_log/models.py
  - freedom_ls/role_based_permissions/roles.py
  - freedom_ls/learner_management/capabilities.py
  - freedom_ls/learner_management/queries.py
captured: e9bbfb347
---

# How to give a learner extra quiz attempts

Let one learner try a quiz again after they have used up its attempts, and take back extra
attempts they have not used.

## Who this is for

Educator.

## Who can do this

| Role | Can do this |
| --- | --- |
| Site admin | Yes |
| Organisation admin | Yes |
| Cohort admin | Yes, on cohorts they hold |
| Cohort viewer | No |
| Organisation staff viewer | No |
| Organisation staff and roles viewer | No |
| Question bank viewer | No |
| Mark moderator | No |

The table shows the standard roles. [About educator roles](../reference/about-educator-roles.md)
says what each role covers. Giving and revoking extra attempts needs permission to change the
learner's course registrations, held on the learner's organisation or on a cohort the learner
belongs to.

## What extra attempts are

A course author can set an attempt limit on a quiz (the most attempts a learner can make) and a
retry wait (how long a learner waits after a failed attempt). When a learner loses an attempt to
a power cut, a dropped connection or a faulty question, you can give them extra attempts instead
of restarting their whole course.

- **For one learner, at one quiz.** Extra attempts raise that learner's attempt limit at that
  quiz only. The quiz's setting stays the same for everyone else.
- **For the current run of the course.** If the learner's course is restarted, the new run starts
  with no extra attempts. The earlier run keeps its record, read only.
- **What the learner sees.** Their quiz page shows the raised count, such as "Attempts: 2 of 3
  used". Nothing on their pages mentions extra attempts, and they are not notified.
- **When you can't give them.** The button shows only on a quiz with an attempt limit, before the
  learner has passed it. A quiz with a retry wait but no attempt limit has no button. You can't
  give or revoke extra attempts on your own course.

## What you choose

The **Give extra attempts** dialog shows **Attempts used** and **Attempts left** before you
choose.

| Field | What it does |
| --- | --- |
| **Extra attempts** | How many attempts to add, from 1 to 5 each time. It starts at 1. To give more than 5, give again. |
| **Let them start now** | Shows only while the learner is waiting before their next attempt. Ticked, the wait ends and the learner can start their next attempt straight away. It ends this one wait only: the retry wait after any later failure applies as usual. Left clear, the learner waits as normal. |
| **Reason** | Required, up to 500 characters. Only staff see it. It shows in the **Extra attempts** panel, the learner's **History** tab and the **Audit log**. |

The **Revoke extra attempts** dialog shows the learner's **Extra attempts** and how many are
**Unused**. You can revoke only unused extra attempts: an attempt the learner has started or
finished counts as used. **Extra attempts** starts at the unused number, and takes any number
from 1 to it. A reason is required here too. Revoking does not bring back a wait that **Let them
start now** ended.

Nothing is ever edited or deleted. Each give and each revoke is kept as its own entry, with who
did it, when and why.

## Give extra attempts

1. Open the attempt's quick view for one of the learner's attempts at the quiz (see [How to open a learner's quiz attempt](open-a-quiz-attempt.md)).

2. Under **Quiz results**, find the quiz and select **Give extra attempts**. With the quick view
   open, or on a narrow screen, each quiz is a card, with the button at the bottom of the card.
   Otherwise the button sits in the quiz's row, in the **Actions** column.

   ![The Quiz results card for Capped quiz: 2 of 2 used, No attempts left, Failed. Give extra attempts at the bottom is outlined.](../images/educator-give-extra-quiz-attempts-02.png)

   *As Educator with the Organisation admin role: the Attempts line shows the attempt limit and what is left.*

3. In the dialog, choose the number of **Extra attempts**, type your **Reason**, then select
   **Give extra attempts**. This example gives 1 extra attempt, with the reason "Power cut
   during attempt 2".

   ![The Give Sam Extra extra attempts at Capped quiz dialog: 2 of 2 used, 0 left. The Extra attempts field, set to 1, is outlined.](../images/educator-give-extra-quiz-attempts-03.png)

   *As Educator with the Organisation admin role: no Let them start now box shows, because the learner is not waiting.*

   A number outside 1 to 5 shows "Give between 1 and 5 extra attempts." An empty **Reason**
   shows "This field is required." Nothing is given until you fix them, and what you typed stays.

4. The page reloads. Under **Quiz results**, the quiz's **Attempts** shows the raised limit.

   ![The Quiz results table: Capped quiz now reads 2 of 3 used, 1 left, outlined, with Give extra attempts in the Actions column.](../images/educator-give-extra-quiz-attempts-04.png)

   *As Educator with the Organisation admin role: 2 of 2 used became 2 of 3 used.*

5. Read the **Extra attempts** panel, under **Quiz results**. It lists each quiz with extra
   attempts, how many there are and how many are **Unused**. Under each quiz, every give and
   revoke shows with its number, who did it, when and the reason.

   ![The Extra attempts panel: Capped quiz with 1 extra attempt, 1 unused, and a Given entry of 1 by demodev@email.com with the reason.](../images/educator-give-extra-quiz-attempts-05.png)

   *As Educator with the Organisation admin role: the panel shows once the course has any extra attempts.*

## Give extra attempts and let them start now

Use **Let them start now** when the learner is in a retry wait and should not have to sit it
out, such as when their retake is booked for today.

6. Open the attempt's quick view for one of the learner's attempts at the quiz (see [How to open a learner's quiz attempt](open-a-quiz-attempt.md)).

7. Under **Quiz results**, find the quiz. Its **Attempts** shows when the next attempt opens.
   Select **Give extra attempts**.

   ![Quiz results for Wren Extra: Capped quiz with wait, 1 of 3 used, Next attempt opens 19:25. Give extra attempts is outlined.](../images/educator-give-extra-quiz-attempts-07.png)

   *As Educator with the Organisation admin role: Wait-only quiz has no attempt limit, so it has no button.*

8. In the dialog, choose the number of **Extra attempts** and tick **Let them start now**. Type
   your **Reason**, then select **Give extra attempts**. This example gives 1 extra attempt and
   ticks the box.

   ![The give dialog for Capped quiz with wait. Let them start now is ticked and outlined. A line says when the next attempt opens.](../images/educator-give-extra-quiz-attempts-08.png)

   *As Educator with the Organisation admin role: the line under the box says when the next attempt would open.*

   **Let them start now** always comes with a give of at least 1, even when the learner still
   has attempts left, as here.

9. The page reloads. The quiz's **Attempts** shows the raised limit, and the next attempt opens
   time is gone.

   ![Quiz results: Capped quiz with wait now reads 1 of 4 used, 3 left, outlined, with no Next attempt opens line.](../images/educator-give-extra-quiz-attempts-09.png)

   *As Educator with the Organisation admin role: the learner can start their next attempt now.*

   In the **Extra attempts** panel, this give is marked **Let them start now**.

## Revoke unused extra attempts

Revoke extra attempts given by mistake.

10. Open the attempt's quick view for one of the learner's attempts at the quiz (see [How to open a learner's quiz attempt](open-a-quiz-attempt.md)).

11. In the **Extra attempts** panel, find the quiz and select **Revoke extra attempts**. The
    button shows only while some extra attempts are unused.

    ![The Extra attempts card: Capped quiz, 1 extra attempt, 1 unused. Revoke extra attempts is outlined.](../images/educator-give-extra-quiz-attempts-11.png)

    *As Educator with the Organisation admin role: Unused counts only attempts the learner has not started.*

12. In the dialog, choose how many **Extra attempts** to revoke, type your **Reason**, then
    select **Revoke extra attempts**. This example revokes 1, with the reason "Given by mistake:
    the power cut was on another learner's attempt".

    ![The Revoke extra attempts for Sam Extra at Capped quiz dialog: 1 extra attempt, 1 unused. The Reason field is outlined.](../images/educator-give-extra-quiz-attempts-12.png)

    *As Educator with the Organisation admin role: the number starts at all the unused extra attempts.*

    If the learner starts an attempt while the dialog is open, revoking more than are still
    unused is refused with a message giving the number left.

13. The page reloads. The **Extra attempts** panel shows the new totals, with the revoke above
    the give.

    ![The Extra attempts panel: Capped quiz, 0 extra attempts, 0 unused, with a Revoked entry above the Given entry, each with its reason.](../images/educator-give-extra-quiz-attempts-13.png)

    *As Educator with the Organisation admin role: with nothing unused, the Revoke button is gone.*

    Under **Quiz results**, the quiz is back to "2 of 2 used" with **No attempts left**.

## Give extra attempts from an attempt's page

You can also give extra attempts while you review an attempt.

14. Open the attempt's quick view (see [How to open a learner's quiz attempt](open-a-quiz-attempt.md)).

15. In the quick view, select the **Open full page** icon at the top.

    ![The quick view for Capped quiz, attempt 2, beside Sam Extra's course. The Open full page icon at the top of the quick view is outlined.](../images/educator-give-extra-quiz-attempts-15.png)

    *As Educator with the Organisation admin role: the quick view shows the result and times, but not the paper.*

16. In the attempt's **Summary**, read **Attempts (current standing)**, then select **Give extra
    attempts**. The dialog is the same as in step 3.

    ![The attempt's Summary: Attempts (current standing) 2 of 2 used, no attempts left. Give extra attempts at the bottom is outlined.](../images/educator-give-extra-quiz-attempts-16.png)

    *As Educator with the Organisation admin role: the button shows only on an attempt from the learner's current run of the course.*

## Result

The learner's attempt limit at the quiz is raised by the extra attempts, or lowered by a revoke.
The **Extra attempts** panel on their course page lists every give and revoke. Each one is also
recorded in the learner's **History** tab and in the **Audit log** as **Extra quiz attempts
given** or **Extra quiz attempts revoked**, with your reason. The learner sees only the new
count.

## Related pages

- [How to open a learner's quiz attempt](open-a-quiz-attempt.md)
- [How to review a quiz attempt](review-a-quiz-attempt.md)
- [About quiz attempt records](../reference/about-quiz-attempt-records.md)
- [About educator roles](../reference/about-educator-roles.md)
- [How to limit quiz attempts](../author/limit-quiz-attempts.md), for what course authors set
