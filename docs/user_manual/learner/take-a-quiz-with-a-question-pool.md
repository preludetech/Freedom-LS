---
flow: draw-quiz-questions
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
  - freedom_ls/learner_interface/templates/learner_interface/partials/attempt_decision.html
  - freedom_ls/learner_interface/templates/cotton/player-footer.html
  - freedom_ls/form_engine/templates/form_engine/partials/form_facts.html
  - freedom_ls/form_engine/templates/form_engine/partials/page_children.html
  - freedom_ls/form_engine/templates/form_engine/question.html
  - freedom_ls/form_engine/served_paper.py
  - freedom_ls/form_engine/queries.py
  - freedom_ls/form_engine/models.py
captured: 4e75d4857
---

# How to take a quiz with a question pool

Take a quiz that picks its questions from a larger set, so each attempt can ask different
questions.

Part 2 of 2. Previous: [How to draw quiz questions from a pool](../author/draw-quiz-questions-from-a-pool.md).

## Who this is for

Learner

## What changes when a quiz draws its questions

The course author decides whether a quiz draws its questions from a pool. You take it the same
way as any other quiz.

- The quiz page shows how many questions your attempt has. That is all you answer. You are not
  marked on questions you were never asked.
- Every attempt has the same number of questions and is scored out of the same total.
- Another learner may get different questions from yours.
- If you leave and come back, your attempt keeps the same questions. A new attempt gets a new
  set, which may repeat some questions.
- A passage or picture always comes with the questions about it.

## Steps

1. On the **Dashboard** page, under **In progress**, select your course card. Selecting anywhere
   on the card opens the course where you left off. **Details** opens the course overview
   instead.

   ![Dashboard with the question pools course card outlined under In progress, showing Next up: Question pool quiz.](../images/learner-take-a-quiz-with-a-question-pool-01.png)

   *As Learner: the course card shows the quiz as your next item.*

2. On the quiz page, check how many questions your attempt has, then select **Start Form**.

   ![Quiz start page reading 7 questions and 2 pages, with the Start Form button outlined.](../images/learner-take-a-quiz-with-a-question-pool-02.png)

   *As Learner: the question count is the number in your attempt, not the size of the pool.*

3. On the first page, answer each question, then select **Next**.

   ![First quiz page, The planets, with three questions and the first one outlined.](../images/learner-take-a-quiz-with-a-question-pool-03.png)

   *As Learner: this attempt asks three planet questions.*

4. On each page after it, answer the questions, then select **Next**.

   ![Second quiz page, Short passages, with a passage about Earth's seasons and its two questions outlined.](../images/learner-take-a-quiz-with-a-question-pool-04.png)

   *As Learner: each passage comes with its own questions.*

5. On the last page, select **Next**. In the **Ready to submit?** dialog, check that every
   question is answered, then select **Submit**. To change an answer first, select **Go back and
   review**.

   ![Ready to submit dialog showing 7 answered of 7 total questions, with the Submit button outlined.](../images/learner-take-a-quiz-with-a-question-pool-05.png)

   *As Learner: the total counts only the questions in your attempt.*

6. On the result page, read your score.

   ![Result page reading Quiz not passed, with a score of 0% and 0 of 7 correct, above the incorrect answers.](../images/learner-take-a-quiz-with-a-question-pool-06.png)

   *As Learner: this example attempt did not pass.*

## Take the quiz again

You can take the quiz again when you didn't pass, unless the quiz has closed or you have used
all your attempts. A quiz you passed can't be taken again.

7. At the bottom of the result page, select **Retry quiz**.

   ![The end of the incorrect answers list, with the Retry quiz button outlined.](../images/learner-take-a-quiz-with-a-question-pool-07.png)

   *As Learner: Retry quiz starts a new attempt.*

8. Answer the questions on each page, then submit as before. The new attempt draws its own
   questions.

   ![First quiz page of the new attempt, with a question about the planet closest to the Sun, which the first attempt did not ask, outlined.](../images/learner-take-a-quiz-with-a-question-pool-08.png)

   *As Learner: the new attempt asks a question the first one did not.*

9. On the result page, read your score, then select **Continue** to carry on with the course.

   ![Result page reading Quiz passed! with a score of 100% and 7 of 7 correct, and the Continue button outlined.](../images/learner-take-a-quiz-with-a-question-pool-09.png)

   *As Learner: the new attempt is scored out of 7, the same as the first.*

## Result

Your answers are marked and the quiz shows as completed in the **Course outline**. Each attempt
is scored out of the same total, whichever questions it drew.

## What happens next

Nothing more is needed from you. The course author's part is
[How to draw quiz questions from a pool](../author/draw-quiz-questions-from-a-pool.md).

## Related pages

- [How to take a shuffled quiz](take-a-shuffled-quiz.md)
- [How to continue a course](continue-a-course.md)
- [Learner pages](index.md)
- [User manual](../index.md)
