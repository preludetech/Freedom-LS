---
flow: shuffle-a-quiz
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
  - freedom_ls/form_engine/models.py
captured: 4e75d4857
---

# How to take a shuffled quiz

Take a quiz whose pages, questions and answer options come in an order of their own for each
attempt.

Part 2 of 2. Previous: [How to shuffle a quiz](../author/shuffle-a-quiz.md).

## Who this is for

Learner

## What changes in a shuffled quiz

The course author decides whether a quiz shuffles. You take it the same way as any other quiz.

- The pages, the questions on a page and the answer options can each come in a different order
  from another learner's. Every learner gets the same questions.
- The page count and the question numbers follow your order, so your first page is always
  **Page 1**.
- A picture or passage stays with the questions about it, and options such as **All of the
  above** can stay last.
- If you leave and come back, your attempt keeps the same order. A new attempt gets a new order.

## Steps

1. On the **Dashboard** page, under **In progress**, select your course card. Selecting anywhere
   on the card opens the course where you left off. **Details** opens the course overview
   instead.

   ![Dashboard with the shuffled quiz course card outlined under In progress, showing Next up: Shuffled quiz.](../images/learner-take-a-shuffled-quiz-01.png)

   *As Learner: the course card shows the quiz as your next item.*

2. On the quiz page, read the author's note, then select **Start Form**.

   ![Quiz start page with a note that the order changes for every sitting, 9 questions, 3 pages and the Start Form button outlined.](../images/learner-take-a-shuffled-quiz-02.png)

   *As Learner: the quiz page says how many questions and pages the quiz has.*

3. On the first page, answer each question.

   ![First quiz page, Mixed questions, with question 1 outlined and Venus and Mars chosen.](../images/learner-take-a-shuffled-quiz-03.png)

   *As Learner: your first page can be any page of the quiz. Here it is Mixed questions.*

4. At the bottom of the page, select **Next**.

   ![The first page with both questions answered and the Next button outlined.](../images/learner-take-a-shuffled-quiz-04.png)

   *As Learner: the counter at the top shows 2 of 9 answered.*

5. On each page after it, answer the questions, then select **Next**.

   ![Second quiz page, The solar system, with a question outlined whose last option is All of the above.](../images/learner-take-a-shuffled-quiz-05.png)

   *As Learner: the options are shuffled, but All of the above stays last.*

6. On the last page, answer the questions. Here the questions about the picture come straight
   after it.

   ![Last quiz page, The sky, with the picture and the two questions about it outlined together.](../images/learner-take-a-shuffled-quiz-06.png)

   *As Learner: the two questions about the picture come straight after it.*

7. Select **Next**. In the **Ready to submit?** dialog, check that every question is answered,
   then select **Submit**. To change an answer first, select **Go back and review**.

   ![Ready to submit dialog showing 9 answered of 9 total questions, with the Submit button outlined.](../images/learner-take-a-shuffled-quiz-07.png)

   *As Learner: the dialog counts your answered questions before you submit.*

8. On the result page, read your score, then select **Continue** to carry on with the course.

   ![Result page reading Quiz passed! with a score of 100% and 9 of 9 correct, and a Continue button.](../images/learner-take-a-shuffled-quiz-08.png)

   *As Learner: the result page shows your score and whether you passed.*

## Result

Your answers are marked and the quiz shows as completed in the **Course outline**. Your score
counts the same questions as every other learner's, whatever order you saw them in.

## What happens next

Nothing more is needed from you. The course author's part is
[How to shuffle a quiz](../author/shuffle-a-quiz.md).

## Related pages

- [How to continue a course](continue-a-course.md)
- [Learner pages](index.md)
- [User manual](../index.md)
