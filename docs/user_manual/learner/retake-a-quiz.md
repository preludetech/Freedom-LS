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
  - freedom_ls/learner_interface/templates/learner_interface/partials/quiz_settings.html
  - freedom_ls/base/templates/cotton/outcome-header.html
  - freedom_ls/form_engine/templates/form_engine/question.html
captured: d4da4f9ac
---

# How to retake a quiz

Try a quiz again after failing it, and know how many attempts you have and when you can start
the next one. This example signs in as Aisha Khan, who fails the Schedule Check quiz three times.

Part 2 of 2. Previous: [How to limit quiz attempts](../author/limit-quiz-attempts.md).

## Who this is for

Learner

## How attempts and waits work

The course author decides how many attempts you get at a quiz, and how long you wait after a
failed one. A quiz can have a limit, waits, both or neither.

- **Attempts used.** When a quiz has a limit, the quiz page and the result page show how many
  attempts you have used, such as **1 of 3 used**. An attempt counts once it is submitted. On a
  quiz without a limit there is no count.
- **Waiting after a failure.** The time left counts down beside the **Retry quiz**
  button, such as **Opens in 0:59**. The button stays pale and off until the wait ends. The wait can get longer after each failure.
- **No attempts left.** When your last allowed attempt fails, the page shows a **No
  attempts left** badge and there is no button to try again.
- **After a pass.** On a quiz with a limit or waits, you can't sit the quiz again once you pass.
  The quiz page shows a **Passed** badge beside **Attempts**.

The learning system checks the limit and the wait every time you start an attempt. Opening the
quiz another way, such as in a second tab, doesn't get you in early. You land back on the quiz
page.

An attempt still counts if the time limit ends it, or if the quiz submits itself when you leave
it. Your educators can see each attempt you make.

## Take the quiz

1. Open your course at its course page (see [How to open a course](open-a-course.md)).

2. On the quiz page, read **Attempts**, then select **Start quiz**. Your
   organisation's logo and name appear above the **Course outline**, here **Your Brand**.

   ![Quiz start page listing Pass mark 80% and Attempts 0 of 3 used, with the Start quiz button outlined.](../images/learner-retake-a-quiz-02.png)

   *As Aisha Khan: the quiz page shows her attempts before she starts.*

3. On each page, answer the questions, then select **Next**. On the last page, select **Next**,
   then **Submit**.

   ![The first quiz page with answers chosen for questions 1 to 3 and the Next button outlined.](../images/learner-retake-a-quiz-03.png)

   *As Aisha Khan: Next saves the page and moves on.*

## Try again after a wait

4. If you didn't pass, the result page reads **Quiz failed**, with the score you needed. Below it,
   read how many attempts you have used.

   ![Result page reading Quiz failed, You needed 80% to pass, with the line Attempts: 1 of 3 used outlined above a score of 0%.](../images/learner-retake-a-quiz-04.png)

   *As Aisha Khan: she has used one of her three attempts.*

5. Use the wait to review the incorrect answers further down the page. At the bottom,
   the time left counts down beside the **Retry quiz** button, which is pale until the wait ends.

   ![Bottom of the result page with Opens in 0:59 and the pale Retry quiz button outlined.](../images/learner-retake-a-quiz-05.png)

   *As Aisha Khan: Retry quiz stays off during the wait.*

6. When the time left reaches zero, the countdown goes away and **Retry quiz** turns on. You don't
   need to reload the page. Select **Retry quiz** to start your next attempt.

   ![Bottom of the result page with the Retry quiz button now active and outlined.](../images/learner-retake-a-quiz-06.png)

   *As Aisha Khan: Retry quiz turns on when the wait ends.*

## Come back to the quiz later

You don't need to keep the page open during a wait.

7. Open the quiz again from your course card on the **Dashboard** page. The quiz page lists
   your previous attempts and how many you have used. During a wait, the time left counts down
   beside a pale **Retry quiz** button.

   ![Quiz page with two previous attempts at 0% and Attempts 2 of 3 used. Opens in 1:59 and a pale Retry quiz button are outlined.](../images/learner-retake-a-quiz-07.png)

   *As Aisha Khan: the quiz page shows the same wait as the result page.*

8. When the wait ends, the countdown goes away. Select **Retry quiz**.

   ![Quiz page with the active Retry quiz button outlined and no countdown beside it.](../images/learner-retake-a-quiz-08.png)

   *As Aisha Khan: she can start her third attempt from here.*

## When you have no attempts left

9. If your last allowed attempt fails, the result page shows a **No attempts left** badge. There is
   no button to try again, here or on the quiz page. Select **Return to course** at the bottom of
   the result page to leave the quiz. When the quiz is the last item in the course, the button
   reads **Finish Course**.

   ![Result page reading Quiz failed, You needed 80% to pass, with the No attempts left badge outlined.](../images/learner-retake-a-quiz-09.png)

   *As Aisha Khan: the badge replaces the count when no attempts are left.*

   You can't get another attempt from inside the course. Ask your educator, who can give you
   extra attempts.

## Result

Each attempt you submit is marked and counted. After a pass, the course moves on to the next
item. After a failure, you can try again once any wait ends, until your attempts run out.

## What happens next

Nothing more is needed from you. The course author's part is
[How to limit quiz attempts](../author/limit-quiz-attempts.md).

## Related pages

- [How to take a quiz](take-a-quiz.md)
- [How to continue a course](continue-a-course.md)
- [Learner pages](index.md)
- [User manual](../index.md)
