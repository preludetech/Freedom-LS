---
flow: quiz-declaration
audience: learner
part: 2 of 2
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
  - freedom_ls/learner_interface/forms.py
  - freedom_ls/learner_interface/templates/learner_interface/dashboard.html
  - freedom_ls/learner_interface/templates/learner_interface/partials/course_card.html
  - freedom_ls/learner_interface/templates/learner_interface/_course_base.html
  - freedom_ls/learner_interface/templates/learner_interface/course_form.html
  - freedom_ls/learner_interface/templates/learner_interface/form_declaration.html
  - freedom_ls/learner_interface/templates/learner_interface/partials/presence_clock.html
  - freedom_ls/learner_interface/templates/learner_interface/_exam_runner_base.html
  - freedom_ls/learner_interface/templates/learner_interface/course_form_page.html
  - freedom_ls/learner_interface/templates/learner_interface/course_form_complete.html
  - freedom_ls/learner_interface/templates/cotton/player-footer.html
  - freedom_ls/base/templates/cotton/back-link.html
  - freedom_ls/base/templates/cotton/callout.html
  - freedom_ls/form_engine/declarations.py
  - freedom_ls/form_engine/config.py
  - freedom_ls/form_engine/models.py
  - freedom_ls/learner_progress/attempts.py
captured: 2fded642a
---

# How to sign a quiz declaration

Sign the declaration some quizzes ask for, so you can start the attempt.

Part 2 of 2. Previous: [How to require a quiz declaration](../author/require-a-quiz-declaration.md).

## Who this is for

Learner

## What the declaration asks of you

The course author decides whether a quiz asks for a declaration, and what it says. Some quizzes
use wording of their own. Others use your site's standard wording.

- You sign before every attempt, a re-sit included. If you leave an attempt and come back to it,
  you carry on without signing again.
- To sign, tick **I make this declaration.** and type your full name. You need both. The quiz
  doesn't open until you sign.
- The learning system keeps the declaration you read, the name you typed, the time you signed
  and your IP address. Administrators can see that record.
- **Sign and start** opens the first page, so start the attempt only when you are ready to sit it.

## Steps

1. On the **Dashboard** page, under **In progress**, select your course card. Selecting anywhere
   on the card opens the course where you left off. **Details** opens the course overview
   instead.

   ![Dashboard with the quiz declaration course card outlined under In progress, showing Next up: Quiz with its own declaration.](../images/learner-sign-a-quiz-declaration-01.png)

   *As Learner: the course card shows the quiz as your next item.*

2. On the quiz page, select **Start Form**.

   ![Quiz start page for Quiz with its own declaration, showing 2 questions and 1 page, with the Start Form button outlined.](../images/learner-sign-a-quiz-declaration-02.png)

   *As Learner: the quiz page looks the same as any other quiz.*

3. On the declaration page, read the declaration. To go back without signing, select the quiz
   name above the title.

   ![Declaration page with a two-paragraph declaration, an I make this declaration tick box, a Full name box and a Sign and start button.](../images/learner-sign-a-quiz-declaration-03.png)

   *As Learner: this quiz shows a declaration of its own.*

4. If you select **Sign and start** without ticking the box or typing your name, the page stays
   open and says what is missing under each field. Nothing is saved.

   ![Declaration form with two red messages: Tick the box to make the declaration, and Type your full name to sign.](../images/learner-sign-a-quiz-declaration-04.png)

   *As Learner: each missing part has its own message.*

5. Tick **I make this declaration.**, type your full name in **Full name**, then select **Sign
   and start**. This example types **QA Declaration A**.

   ![Declaration form with the box ticked, QA Declaration A in Full name, and the Sign and start button outlined.](../images/learner-sign-a-quiz-declaration-05.png)

   *As Learner: both parts are filled in, ready to sign.*

6. Answer the questions on the first page.

   ![First quiz page, Questions, with two unanswered questions and 0 of 2 answered at the top.](../images/learner-sign-a-quiz-declaration-06.png)

   *As Learner: the quiz opens as soon as you sign.*

7. Finish the quiz as usual. On the result page, select **Continue** to go on to the next item.

8. On the next quiz's page, select **Start Form**, then read its declaration.

   ![Declaration page for Quiz with the default declaration, with the site's standard one-paragraph declaration outlined.](../images/learner-sign-a-quiz-declaration-08.png)

   *As Learner: this quiz uses the site's standard declaration.*

9. If you tick the box but leave **Full name** empty, the page keeps your tick and asks only for
   your name.

   ![Declaration form with the box still ticked and Type your full name to sign under an empty, outlined Full name box.](../images/learner-sign-a-quiz-declaration-09.png)

   *As Learner: only the missing part is flagged.*

10. Type your full name, then select **Sign and start**. The quiz opens on its first page.

If the page says **The declaration has changed. Read it again and sign.**, the author changed the
wording while you had the page open. Read the new wording, then tick the box and type your name
again.

## Result

The quiz opens on its first page and your signature is kept with this attempt. Your next attempt
asks you to sign again.

## What happens next

Nothing more is needed from you. The course author's part is
[How to require a quiz declaration](../author/require-a-quiz-declaration.md).

## Related pages

- [How to continue a course](continue-a-course.md)
- [How to take a shuffled quiz](take-a-shuffled-quiz.md)
- [Learner pages](index.md)
- [User manual](../index.md)
