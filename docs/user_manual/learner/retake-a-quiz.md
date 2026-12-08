---
flow: quiz-attempt-limits
audience: learner
part: 2 of 2
url_paths:
  - /
  - /courses/<id>/<id>/
  - /courses/<id>/<id>/start_form
  - /courses/<id>/<id>/fill_form/<id>
  - /courses/<id>/<id>/complete
source_files:
  - freedom_ls/learner_interface/urls.py
  - freedom_ls/learner_interface/views.py
  - freedom_ls/learner_interface/utils.py
  - freedom_ls/learner_interface/templates/learner_interface/dashboard.html
  - freedom_ls/learner_interface/templates/learner_interface/partials/course_card.html
  - freedom_ls/learner_interface/templates/learner_interface/_course_base.html
  - freedom_ls/learner_interface/templates/learner_interface/course_form.html
  - freedom_ls/learner_interface/templates/learner_interface/partials/exam_previous_attempts.html
  - freedom_ls/learner_interface/templates/learner_interface/partials/attempt_decision.html
  - freedom_ls/learner_interface/templates/learner_interface/_exam_runner_base.html
  - freedom_ls/learner_interface/templates/learner_interface/course_form_page.html
  - freedom_ls/learner_interface/templates/learner_interface/course_form_complete.html
  - freedom_ls/learner_interface/templates/cotton/player-footer.html
  - freedom_ls/learner_interface/static/learner_interface/js/alpine-components.js
  - freedom_ls/learner_progress/attempts.py
  - freedom_ls/learner_progress/extra_attempts.py
  - freedom_ls/learner_progress/mark_moderation.py
  - freedom_ls/base/templatetags/time_tags.py
  - freedom_ls/form_engine/templates/form_engine/partials/form_facts.html
  - freedom_ls/form_engine/templates/form_engine/question.html
captured: 2fded642a
---

# How to retake a quiz

Try a quiz again after failing it, and know how many attempts you have and when you can start
the next one.

Part 2 of 2. Previous: [How to limit quiz attempts](../author/limit-quiz-attempts.md).

## Who this is for

Learner

## How attempts and waits work

The course author decides how many attempts you get at a quiz, and how long you wait after a
failed one. A quiz can have a limit, waits, both or neither.

- **Attempts used and left.** When a quiz has a limit, the quiz page and the result page show a
  line such as **Attempts: 1 of 3 used, 2 left.** An attempt counts once it is submitted. On a
  quiz without a limit there is no count line.
- **Waiting after a failure.** The result page says when you can try again, in your own time
  zone, and counts down the time left. The **Retry quiz** or **Try Again** button stays greyed
  out until the wait ends. The wait can get longer after each failure.
- **No attempts left.** When your last allowed attempt fails, the page reads **No attempts
  left** and there is no button to try again.
- **Extra attempts.** Your educators can give you extra attempts at a quiz with a limit, such
  as when a dropped connection cost you one. Your count then shows the higher limit. They can
  also end a wait early, for your next attempt only.
- **After a pass.** On a quiz with a limit or waits, you can't sit the quiz again once you pass.
  The quiz page reads **You passed this quiz, so it can't be retaken.**

The learning system checks the limit and the wait every time you start an attempt. Opening the
quiz another way, such as in a second tab, doesn't get you in early. You land back on the quiz
page.

An attempt still counts if the time limit ends it, or if the quiz submits itself when you leave
it. Your educators can see each attempt you make.

## Take the quiz

1. On the **Dashboard** page, under **In progress**, select your course card. Selecting anywhere
   on the card opens the course where you left off. **Details** opens the course overview
   instead.

   ![Dashboard with the course card outlined, showing Next up: Mid course Quiz and 25% progress.](../images/learner-retake-a-quiz-01.png)

   *As Learner: the course card shows the quiz as your next item.*

2. On the quiz page, read how many attempts you have, then select **Start Form**.

   ![Quiz start page reading Attempts: 0 of 3 used, 3 left, with the Start Form button outlined.](../images/learner-retake-a-quiz-02.png)

   *As Learner: the quiz page shows the attempts you have before you start.*

3. On each page, answer the questions, then select **Next**. On the last page, select **Next**,
   then **Submit**.

   ![First quiz page with an answer chosen for question 1 and the Next button outlined.](../images/learner-retake-a-quiz-03.png)

   *As Learner: Next saves the page and moves on.*

## Try again after a wait

4. If you didn't pass, the result page reads **Quiz not passed**. Below it, read your attempts
   used and left, and when you can try again. The time left counts down while you watch.

   ![Result page reading Attempts: 1 of 3 used, 2 left, and You can try again at 8 Dec 2026, 07:44 (in 47 s), outlined.](../images/learner-retake-a-quiz-04.png)

   *As Learner: the result page says when your next attempt opens.*

5. Use the wait to review the incorrect answers further down the page. At the bottom, the
   **Retry quiz** button is greyed out until the wait ends.

   ![Bottom of the result page with the greyed-out Retry quiz button outlined.](../images/learner-retake-a-quiz-05.png)

   *As Learner: Retry quiz stays off during the wait.*

6. When the time left reaches zero, the line reads **You can try again now.** and **Retry quiz**
   turns on. You don't need to reload the page. Select **Retry quiz** to start your next
   attempt.

   ![Bottom of the result page with the Retry quiz button now active and outlined.](../images/learner-retake-a-quiz-06.png)

   *As Learner: Retry quiz turns on when the wait ends.*

## Come back to the quiz later

You don't need to keep the page open during a wait.

7. Open the quiz again from your course card on the **Dashboard** page. The quiz page lists
   your previous attempts and your attempts used and left. During a wait, it shows the time you
   can try again and a greyed-out **Try Again** button.

   ![Quiz page with two previous attempts at 0%, Attempts: 2 of 3 used, 1 left, the next time and a greyed-out Try Again button outlined.](../images/learner-retake-a-quiz-07.png)

   *As Learner: the quiz page shows the same wait as the result page.*

8. When the wait ends, the line reads **You can try again now.** Select **Try Again**.

   ![Quiz page reading You can try again now, with the active Try Again button outlined.](../images/learner-retake-a-quiz-08.png)

   *As Learner: Try Again turns on when the wait ends.*

## When you have no attempts left

9. If your last allowed attempt fails, the result page reads **No attempts left. You have used
   all 3 attempts.** There is no button to try again, here or on the quiz page.

   ![Result page reading Quiz not passed, with the warning No attempts left. You have used all 3 attempts outlined.](../images/learner-retake-a-quiz-09.png)

   *As Learner: the warning replaces the countdown when no attempts are left.*

   You can't get another attempt from inside the course. Ask your educator: staff can give you
   extra attempts.

## When you are given extra attempts

You get no notification when staff give you extra attempts. Your attempt count changes instead.
Extra attempts count only for this quiz in your current run of the course.

10. Open the quiz from your course. Your attempts line shows the higher limit, such as
    **Attempts: 3 of 5 used, 2 left.** Select **Try Again** to start your next attempt.

    ![Quiz page with three previous attempts at 0%, Attempts: 3 of 5 used, 2 left outlined, and an active Try Again button.](../images/learner-retake-a-quiz-10.png)

    *As Learner: the count shows the limit raised by extra attempts.*

    If staff also ended your wait, **Try Again** is active at once. Staff can take back extra
    attempts you haven't used, and your count then goes down again.

## When your result is moderated

After you submit, a mark moderator can change the mark for a question, such as one marked wrong
by mistake. Your score and result then follow the new mark. If that turns a fail into a pass, the
course moves on as if you had passed, and a pass turned into a fail locks the content after the
quiz again. You get a notification when your result changes between passed and failed.

11. Open the quiz from your course. Under **Previous attempts**, a changed attempt reads
    **Moderated** beside its score.

    ![The Previous attempts list with one attempt on 6 Dec 2026, labelled Moderated, at 80% (4/5).](../images/learner-retake-a-quiz-11.png)

    *As Learner: the score shown is the moderated one.*

    The result page also says **Moderated** by the score, and a question whose mark was changed
    says so under the incorrect answers. You are not told who changed the mark or why.

## Result

Each attempt you submit is marked and counted. After a pass, the course moves on to the next
item. After a failure, you can try again once any wait ends, until your attempts run out. Extra
attempts from staff raise your limit.

## What happens next

Nothing more is needed from you. The course author's part is
[How to limit quiz attempts](../author/limit-quiz-attempts.md).

## Related pages

- [How to take a timed quiz](take-a-timed-quiz.md)
- [How to continue a course](continue-a-course.md)
- [Learner pages](index.md)
- [User manual](../index.md)
