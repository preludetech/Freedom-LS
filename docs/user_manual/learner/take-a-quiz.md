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
  - freedom_ls/learner_interface/templates/learner_interface/partials/finish_course_button.html
  - freedom_ls/learner_interface/templates/learner_interface/partials/attempt_decision.html
  - freedom_ls/learner_interface/templates/learner_interface/partials/disturbance_note.html
  - freedom_ls/learner_interface/templates/cotton/player-footer.html
  - freedom_ls/learner_interface/static/learner_interface/js/alpine-components.js
  - freedom_ls/learner_interface/templates/learner_interface/partials/quiz_settings.html
  - freedom_ls/base/templates/cotton/outcome-header.html
  - freedom_ls/form_engine/templates/form_engine/partials/page_children.html
  - freedom_ls/form_engine/templates/form_engine/question.html
  - freedom_ls/form_engine/served_paper.py
  - freedom_ls/form_engine/models.py
captured: d4da4f9ac
---

# How to take a quiz

Start a quiz, answer each page, submit it and read your result. This example signs in as Aisha
Khan, who takes a quiz on her Stock Counting course.

## Who this is for

Learner

## Steps

1. Open your course at its course page (see [How to open a course](open-a-course.md)).

2. On the quiz page, read how many questions and pages the quiz has, and the score you need to
   pass, then select **Start quiz**.
   Your organisation's logo and name appear above the **Course outline**, here **Your Brand**.

   ![Quiz start page for Stock Counting Check listing Questions 6, Pages 3 and Pass mark 50%, with the Start quiz button outlined.](../images/learner-take-a-quiz-02.png)

   *As Aisha Khan: the quiz page lists the quiz's settings before she starts.*

3. On the first page, answer each question.

   ![First quiz page, Cycle counts, with question 1, Why count the fastest-moving stock more often?, outlined and answered.](../images/learner-take-a-quiz-03.png)

   *As Aisha Khan: she picks an answer for each question on the page.*

4. At the bottom of the page, select **Next**.

   ![The first page with both questions answered and the Next button outlined.](../images/learner-take-a-quiz-04.png)

   *As Aisha Khan: the counter at the top shows 2 of 6 answered.*

5. On each page after it, answer the questions, then select **Next**.

   ![Second quiz page, Recording a variance, with question 3, Who approves an adjustment to the system quantity?, outlined and answered.](../images/learner-take-a-quiz-05.png)

   *As Aisha Khan: the counter goes up as she answers each question.*

6. On the last page, answer the questions.

   ![Last quiz page, Counting a location, with question 5, about a half-covered pallet, outlined and answered.](../images/learner-take-a-quiz-06.png)

   *As Aisha Khan: this is the last of the quiz's three pages.*

7. Select **Next**. In the **Ready to submit?** dialog, check that every question is answered,
   then select **Submit**. To change an answer first, select **Go back and review**.

   ![Ready to submit dialog showing 6 answered of 6 total questions, with the Submit button outlined.](../images/learner-take-a-quiz-07.png)

   *As Aisha Khan: the dialog counts her answered questions before she submits.*

8. On the result page, read your score, then select **Next** to carry on with the course. When
   the quiz is the last item in the course, the button reads **Finish Course**, as it does here.

   ![Result page reading Quiz passed, with the score of 100% and 6 / 6 correct outlined, and a Finish Course button.](../images/learner-take-a-quiz-08.png)

   *As Aisha Khan: the result page shows her score and whether she passed.*

## If your quiz has extra rules

The quiz page lists a time limit, an attempt limit or an auto exit before you start.

- **Time limit.** The clock starts when you select **Start quiz** and doesn't pause, even if you
  leave. A countdown at the top shows the time left. Warnings open at the bottom of the page with 5
  minutes and 1 minute left, and stay until you close them. The second replaces the first. A quiz of 5 minutes or less has only
  the 1-minute warning. At 0:00 the quiz submits itself with your saved answers and the answers on the open
  page. Questions you didn't answer count as wrong.
- **Declaration.** After **Start quiz**, read the declaration, tick **I make this declaration.**,
  type your full name, then select **Sign and start**. You sign before every attempt.
- **Leaving ends the attempt.** **Auto exit** on the quiz page says how long you may be away. Your
  attempt ends if you stay away longer, sign out, or are taken off the quiz for no activity. A line
  under the list says whether your saved answers are then marked or the attempt fails with 0. The
  result page says how the attempt ended.
- **Staying active.** **Stay active** on the quiz page says how often the quiz needs your activity.
  See [How to stay active on a timed page](stay-active-on-a-timed-page.md).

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
