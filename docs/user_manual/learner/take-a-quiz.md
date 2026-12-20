---
flow: take-a-quiz
audience: learner
url_paths:
  - /
  - /courses/<id>/<id>/
  - /courses/<id>/<id>/start_form
  - /courses/<id>/<id>/declaration
  - /courses/<id>/<id>/fill_form/<id>
  - /courses/<id>/<id>/complete
source_files:
  - freedom_ls/learner_interface/urls.py
  - freedom_ls/learner_interface/views.py
  - freedom_ls/learner_interface/templates/learner_interface/dashboard.html
  - freedom_ls/learner_interface/templates/learner_interface/partials/course_card.html
  - freedom_ls/learner_interface/templates/learner_interface/_course_base.html
  - freedom_ls/learner_interface/templates/learner_interface/course_form.html
  - freedom_ls/learner_interface/templates/learner_interface/form_declaration.html
  - freedom_ls/learner_interface/templates/learner_interface/_exam_runner_base.html
  - freedom_ls/learner_interface/templates/learner_interface/course_form_page.html
  - freedom_ls/learner_interface/templates/learner_interface/course_form_complete.html
  - freedom_ls/learner_interface/templates/learner_interface/partials/exam_score_ring.html
  - freedom_ls/learner_interface/templates/learner_interface/partials/attempt_decision.html
  - freedom_ls/learner_interface/templates/learner_interface/partials/disturbance_note.html
  - freedom_ls/learner_interface/templates/cotton/player-footer.html
  - freedom_ls/learner_interface/static/learner_interface/js/alpine-components.js
  - freedom_ls/form_engine/templates/form_engine/partials/form_facts.html
  - freedom_ls/form_engine/templates/form_engine/partials/page_children.html
  - freedom_ls/form_engine/templates/form_engine/question.html
  - freedom_ls/form_engine/served_paper.py
  - freedom_ls/form_engine/models.py
captured: 12c53e778
---

# How to take a quiz

Start a quiz, answer each page, submit it and read your result. This example signs in as Aisha
Khan, who takes a quiz on her course.

## Who this is for

Learner

## Steps

1. Open your course at its course page (see [How to open a course](open-a-course.md)).

2. On the quiz page, read how many questions and pages the quiz has, then select **Start Form**.
   Your organisation's logo and name appear above the **Course outline**, here **Your Brand**.

   ![Quiz start page with an author's note, 9 questions, 3 pages and the Start Form button outlined.](../images/learner-take-a-quiz-02.png)

   *As Aisha Khan: the quiz page says how many questions and pages the quiz has.*

3. On the first page, answer each question.

   ![First quiz page, Mixed questions, with question 1, Which planet is third from the Sun?, outlined and Earth chosen.](../images/learner-take-a-quiz-03.png)

   *As Aisha Khan: she picks an answer for each question on the page.*

4. At the bottom of the page, select **Next**.

   ![The first page with both questions answered and the Next button outlined.](../images/learner-take-a-quiz-04.png)

   *As Aisha Khan: the counter at the top shows 2 of 9 answered.*

5. On each page after it, answer the questions, then select **Next**.

   ![Second quiz page, The sky, with a picture outlined between the question What does the Moon orbit? and question 5 about the picture.](../images/learner-take-a-quiz-05.png)

   *As Aisha Khan: a picture or passage comes with the questions about it.*

6. On the last page, answer the questions.

   ![Last quiz page, The solar system, with question 7 outlined, whose last option, All of the above, is chosen.](../images/learner-take-a-quiz-06.png)

   *As Aisha Khan: this is the last of the quiz's three pages.*

7. Select **Next**. In the **Ready to submit?** dialog, check that every question is answered,
   then select **Submit**. To change an answer first, select **Go back and review**.

   ![Ready to submit dialog showing 9 answered of 9 total questions, with the Submit button outlined.](../images/learner-take-a-quiz-07.png)

   *As Aisha Khan: the dialog counts her answered questions before she submits.*

8. On the result page, read your score, then select **Continue** to carry on with the course.

   ![Result page reading Quiz passed!, with the score of 100% and 9 / 9 correct outlined, and a Continue button.](../images/learner-take-a-quiz-08.png)

   *As Aisha Khan: the result page shows her score and whether she passed.*

## If your quiz has extra rules

The quiz page tells you about any of these before you start.

- **Time limit.** The clock starts when you select **Start Form** and doesn't pause, even if you
  leave. A countdown at the top shows the time left, with a warning at 5 minutes and at 1
  minute. At 0:00 the quiz submits itself with your saved answers and the answers on the open
  page. Questions you didn't answer count as wrong.
- **Declaration.** After **Start Form**, read the declaration, tick **I make this declaration.**,
  type your full name, then select **Sign and start**. You sign before every attempt.
- **Leaving ends the attempt.** A notice under the quiz's details says your attempt ends if you
  sign out, are taken off the quiz for no activity, or stay away longer than the time it gives.
  The notice says whether your saved answers are then marked or the attempt fails with 0. The
  result page says how the attempt ended.

## Result

Your answers are marked and the quiz shows as completed in the **Course outline**.

## What happens next

If you didn't pass, see [How to retake a quiz](retake-a-quiz.md). To stop part-way and come back
later, see [How to resume a form](resume-a-form.md).

## Related pages

- [How to continue a course](continue-a-course.md)
- [How to retake a quiz](retake-a-quiz.md)
- [How to resume a form](resume-a-form.md)
- [Learner pages](index.md)
- [User manual](../index.md)
