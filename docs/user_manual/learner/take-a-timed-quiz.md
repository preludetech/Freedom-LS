---
flow: quiz-time-limit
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
  - freedom_ls/learner_interface/templates/learner_interface/dashboard.html
  - freedom_ls/learner_interface/templates/learner_interface/partials/course_card.html
  - freedom_ls/learner_interface/templates/learner_interface/_course_base.html
  - freedom_ls/learner_interface/templates/learner_interface/course_form.html
  - freedom_ls/learner_interface/templates/learner_interface/_exam_runner_base.html
  - freedom_ls/learner_interface/templates/learner_interface/course_form_page.html
  - freedom_ls/learner_interface/templates/learner_interface/course_form_complete.html
  - freedom_ls/learner_interface/templates/learner_interface/partials/exam_score_ring.html
  - freedom_ls/learner_interface/templates/cotton/player-footer.html
  - freedom_ls/learner_interface/static/learner_interface/js/alpine-components.js
  - freedom_ls/form_engine/templates/form_engine/partials/form_facts.html
  - freedom_ls/form_engine/templates/form_engine/partials/page_children.html
  - freedom_ls/form_engine/templates/form_engine/question.html
  - freedom_ls/form_engine/models.py
captured: 2fded642a
---

# How to take a timed quiz

Take a quiz that has a time limit, and know what happens when the time runs out.

Part 2 of 2. Previous: [How to set a quiz time limit](../author/set-a-quiz-time-limit.md).

## Who this is for

Learner

## How the time limit works

The course author decides whether a quiz has a time limit, and how long it is.

- The quiz page shows the limit before you start. The clock starts when you select **Start
  Form**.
- The clock keeps running if you leave the quiz, close the tab or sign out. It does not pause.
- A countdown at the top of each quiz page shows the time left.
- On a quiz longer than 5 minutes, a warning appears with 5 minutes left and again with 1
  minute left. A screen reader announces each warning once.
- At 0:00 the quiz submits itself. The answers on the page you have open are saved and
  marked, along with the pages you finished earlier.
- If you are away when time runs out, your quiz is still submitted at the limit. Next time you
  open it, you see your result.
- You can't ask for more time.

Answers count once they are saved. Selecting **Next** saves the page. An answer you have chosen
on the open page is saved when time runs out, but not if you leave the quiz first.

## Steps

1. On the **Dashboard** page, under **In progress**, find your course card. If you have more
   courses than fit, select the right arrow beside **In progress** to see the next ones.

   ![Dashboard In progress section with the right arrow outlined beside 1 to 2 of 2.](../images/learner-take-a-timed-quiz-01.png)

   *As Learner: the right arrow shows more of your courses in progress.*

2. Select your course card. Selecting anywhere on the card opens the course where you left off.
   **Details** opens the course overview instead.

   ![Dashboard with the timed quiz course card outlined, showing Next up: Timed quiz.](../images/learner-take-a-timed-quiz-02.png)

   *As Learner: the course card shows the quiz as your next item.*

3. On the quiz page, read how long you have, then select **Start Form** when you are ready.

   ![Quiz start page showing 4 questions, 2 pages, 10 minutes, a time limit note and the Start Form button outlined.](../images/learner-take-a-timed-quiz-03.png)

   *As Learner: the quiz page shows the time limit before you start.*

4. On each page, answer the questions, then select **Next**. The countdown at the top right shows
   the time left.

   ![First quiz page with two answered questions and the countdown at 9:40 outlined in the top bar.](../images/learner-take-a-timed-quiz-04.png)

   *As Learner: the countdown sits beside the number of questions you have answered.*

5. When 5 minutes are left, a warning appears under the top bar. Keep working.

   ![Quiz page with the warning 5 minutes left. When time runs out, your quiz is submitted with your saved answers.](../images/learner-take-a-timed-quiz-05.png)

   *As Learner: the 5-minute warning reminds you that saved answers are submitted.*

6. When 1 minute is left, a second warning appears. Answer what you can on the page.

   ![Quiz page with the warning 1 minute left. This page is saved and submitted when time runs out, and one question answered.](../images/learner-take-a-timed-quiz-06.png)

   *As Learner: the 1-minute warning says the open page will be saved.*

7. If you finish in time, select **Next** on the last page, then **Submit**. If time runs out
   first, the quiz submits itself and opens the result page. Read your score, then select
   **Continue** to carry on with the course.

   ![Result page reading Quiz passed! with the line Time ran out outlined, a score of 75% and 3 of 4 correct.](../images/learner-take-a-timed-quiz-07.png)

   *As Learner: when the clock ran out, the result page says so.*

## Result

Your answers are marked and the quiz shows as completed in the **Course outline**. When the
clock ended the quiz, the result page reads **Time ran out. Your quiz was submitted with the
answers you had saved.** Questions you didn't answer count as wrong.

## What happens next

Nothing more is needed from you. Your educators can see whether you submitted the quiz or the
time ran out. The course author's part is
[How to set a quiz time limit](../author/set-a-quiz-time-limit.md).

## Related pages

- [How to continue a course](continue-a-course.md)
- [How to take a shuffled quiz](take-a-shuffled-quiz.md)
- [Learner pages](index.md)
- [User manual](../index.md)
