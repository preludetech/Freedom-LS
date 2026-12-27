---
flow: resume-a-form
audience: learner
url_paths:
  - /
  - /courses/<slug>/<id>/
  - /courses/<slug>/<id>/start_form
  - /courses/<slug>/<id>/fill_form/<id>
  - /courses/<slug>/<id>/save-and-exit
source_files:
  - freedom_ls/learner_interface/views.py
  - freedom_ls/learner_interface/utils.py
  - freedom_ls/learner_interface/templates/learner_interface/course_form.html
  - freedom_ls/learner_interface/templates/learner_interface/partials/quiz_settings.html
  - freedom_ls/learner_interface/templates/learner_interface/course_form_page.html
  - freedom_ls/form_engine/page_flow.py
  - freedom_ls/form_engine/paging.py
  - freedom_ls/form_engine/models.py
  - freedom_ls/learner_interface/templates/learner_interface/partials/course_minimal_toc.html
captured: d4da4f9ac
---

# How to resume a form

Leave a form or quiz part-way through, and come back later to the answers you saved. This example
signs in as Rachel Ndlovu, who stops part-way through Stock Counting Check and comes back to it.

## Who this is for

Learner.

## When your answers are saved

Your answers on a page are saved when you select **Next**, and when you leave with **Leave and
save**. **Previous** takes you back without saving the page you are on.

A saved form waits for you. You can come back the same day or weeks later, from any device you
sign in on.

Some quizzes run differently while you are away:

- **A quiz with a time limit.** The clock keeps running while you are away. See
  [How to take a quiz](take-a-quiz.md).
- **A quiz that ends when you leave.** Leaving submits your answers and marks the attempt, or gives
  you a set time to come back. The quiz's page tells you before you start. See
  [How to take a quiz](take-a-quiz.md).

## Steps

1. Open the course page at the form (see [How to open a course](open-a-course.md)).

2. On the form's page, select **Start**. On a quiz, the button reads **Start quiz**. The page says how many questions and pages the form has.

   ![The Stock Counting Check page, listing Questions 6, Pages 3 and Pass mark 50%, with the Start quiz button outlined.](../images/learner-resume-a-form-02.png)

   *As Rachel Ndlovu: the form's page before she starts.*

3. Answer the questions on the first page, and select **Next**. The count at the top right shows
   how many questions you have answered.

   ![Page 1 of 3 with two questions answered, the count reading 2 of 6 answered, and the Next button outlined.](../images/learner-resume-a-form-03.png)

   *As Rachel Ndlovu: Next saves this page's answers and opens the next page.*

4. Answer the questions on page 2. To stop, select **Exit test**, the cross at the top left.

   ![Page 2 of 3 answered, with the Exit test cross outlined at the top left. The count reads 4 of 6 answered.](../images/learner-resume-a-form-04.png)

   *As Rachel Ndlovu: page 2 answered, but not yet saved with Next.*

5. In **Leave the test?**, select **Leave and save**. The answers on the page you are on are saved,
   and you go back to the form's page. **Keep going** returns you to the page you were on.

   ![The Leave the test? dialog saying Your progress is saved — you can resume later, with Leave and save outlined.](../images/learner-resume-a-form-05.png)

   *As Rachel Ndlovu: the dialog for a form with no time limit.*

6. When you come back, open the course page again, which opens at the form (see [How to open a course](open-a-course.md)).

7. On the form's page, select **Continue**. On a quiz, the button reads **Continue quiz**. In the course outline, the form now reads
   **In progress**.

   ![The Stock Counting Check page with the Continue quiz button outlined. In the course outline, the quiz reads In progress.](../images/learner-resume-a-form-07.png)

   *As Rachel Ndlovu: this form is a quiz, so Continue quiz takes the place of Start quiz.*

8. The form opens at the first page with questions still to answer. The count shows the answers
   you saved.

   ![Page 3 of 3 with 4 of 6 answered outlined at the top right.](../images/learner-resume-a-form-08.png)

   *As Rachel Ndlovu: the form reopened on page 3, with 4 answers saved.*

9. To check an earlier page, select **Previous**. Your saved answers are selected.

   ![Page 2 of 3 with The supervisor, after the recount selected for question 3, the question outlined.](../images/learner-resume-a-form-09.png)

   *As Rachel Ndlovu: page 2 keeps the answers she saved when she left.*

## Result

You carry on from where you stopped, with your saved answers in place. Finish the last page to
submit the form.

## Related pages

- [How to open a course](open-a-course.md)
- [How to continue a course](continue-a-course.md)
- [How to take a quiz](take-a-quiz.md)
- [How to retake a quiz](retake-a-quiz.md)
