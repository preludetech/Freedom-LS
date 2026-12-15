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
captured: 13364ba2a
---

# How to sign a quiz declaration

Sign the declaration some quizzes ask for, so you can start the attempt. This example signs in as
Aisha Khan, who signs the declaration on Quiz with its own declaration.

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

1. Open your course at its course page (see [How to open a course](open-a-course.md)).

2. On the quiz page, select **Start Form**.

   ![Quiz start page for Quiz with its own declaration, showing 2 questions and 1 page, with the Start Form button outlined.](../images/learner-sign-a-quiz-declaration-02.png)

   *As Aisha Khan: the quiz page looks the same as any other quiz.*

3. On the declaration page, read the declaration. To go back without signing, select the quiz
   name above the title.

   ![Declaration page with a two-paragraph declaration, an I make this declaration tick box, a Full name box and a Sign and start button.](../images/learner-sign-a-quiz-declaration-03.png)

   *As Aisha Khan: this quiz shows a declaration of its own.*

4. If you select **Sign and start** without ticking the box or typing your name, the page stays
   open and says what is missing under each field. Nothing is saved.

   ![Declaration form outlined, with two red messages: Tick the box to make the declaration, and Type your full name to sign.](../images/learner-sign-a-quiz-declaration-04.png)

   *As Aisha Khan: each missing part has its own message.*

5. Tick **I make this declaration.**, type your full name in **Full name**, then select **Sign
   and start**. Each message goes as soon as you fix its field. This example types **Aisha Khan**.

   ![Declaration form with the box ticked, Aisha Khan in Full name, and the Sign and start button outlined.](../images/learner-sign-a-quiz-declaration-05.png)

   *As Aisha Khan: both parts are filled in and both messages are gone, ready to sign.*

6. Answer the questions on the first page.

   ![First quiz page, Questions, with two unanswered questions and 0 of 2 answered outlined at the top.](../images/learner-sign-a-quiz-declaration-06.png)

   *As Aisha Khan: the quiz opens as soon as she signs.*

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
