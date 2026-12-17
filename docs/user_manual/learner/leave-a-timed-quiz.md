---
flow: quiz-disturbance
audience: learner
part: 2 of 3
url_paths:
  - /courses/<id>/<id>/
  - /courses/<id>/<id>/fill_form/<id>
  - /courses/<id>/<id>/complete
  - /accounts/login/
source_files:
  - freedom_ls/learner_interface/urls.py
  - freedom_ls/learner_interface/views.py
  - freedom_ls/learner_interface/disturbance.py
  - freedom_ls/learner_interface/presence.py
  - freedom_ls/learner_interface/receivers.py
  - freedom_ls/learner_progress/disturbance.py
  - freedom_ls/learner_interface/templates/learner_interface/_course_base.html
  - freedom_ls/learner_interface/templates/learner_interface/course_form.html
  - freedom_ls/learner_interface/templates/learner_interface/course_form_page.html
  - freedom_ls/learner_interface/templates/learner_interface/course_form_complete.html
  - freedom_ls/learner_interface/templates/learner_interface/partials/disturbance_note.html
  - freedom_ls/base/templates/partials/header_bar_user_menu.html
  - freedom_ls/base/templatetags/time_tags.py
captured: cc2764d4c
---

# How to leave a timed quiz

Know what happens to your quiz attempt when you sign out or step away, and read how it ended.
This example signs in as David Botha, a learner on the Timed Quiz Practice course.

Part 2 of 3. Previous: [How to end a quiz attempt when the learner leaves](../author/set-quiz-disturbance.md).

## Who this is for

Learner.

## Before you start

- [How to stay active on a timed page](stay-active-on-a-timed-page.md)

## What happens when you leave

Some quizzes end your attempt if you leave before you submit. The quiz's start page says so in a
notice under the quiz's details. Your attempt ends if you do any of these:

- sign out while the attempt is open
- are taken off the quiz because there was no activity
- stay away from the quiz for longer than the time the notice gives

The notice says which of two things then happens:

| The notice says | What happens to your attempt |
| --- | --- |
| **...your attempt ends and is marked with the answers you have saved** | Your saved answers are marked. Questions you had not answered score nothing. You can still pass |
| **...your attempt ends and is failed with a score of 0** | Your attempt fails, whatever you had answered |

Either way, the attempt counts as one of your attempts. **Next** and **Leave and save** save the
page you are on. If you sign out or are taken off the quiz, answers on that page are lost.

The attempt ends even if you never come back. A quiz without the notice keeps your attempt open
when you leave.

## Leave a quiz that marks your saved answers

1. Open your course at its course page (see [How to open a course](open-a-course.md)).

2. On the quiz's start page, read the notice under the quiz's details, then select **Start Form**. The page lists the quiz's questions and pages, and the notice says what happens if you leave. Your organisation's logo and name sit above the course outline.

   ![The Auto-mark quiz start page. The notice is outlined: If you sign out, or leave this quiz for more than 2 minutes 30 seconds, your attempt ends and is marked.](../images/learner-leave-a-timed-quiz-02.png)

   *As David Botha: the notice sits under the quiz's questions and pages.*

3. Answer the questions on the page. You do not need to select **Next** before you leave:
   **Leave and save** saves this page too.

   ![The first page of the Auto-mark quiz. The answer Yes is chosen and outlined.](../images/learner-leave-a-timed-quiz-03.png)

   *As David Botha: the counter at the top right shows 1 of 2 answered.*

4. To step away, select the close button at the top left. In the **Leave the test?** window,
   read when you need to be back, then select **Leave and save**. Your answers on the page are
   saved, and you return to the quiz's start page. **Keep going** takes you back to the question.

   ![The Leave the test? window: Come back within 2 minutes 30 seconds, or your attempt ends and is marked with the answers you have saved. Leave and save is outlined.](../images/learner-leave-a-timed-quiz-04.png)

   *As David Botha: the window says how long you have to come back.*

5. On the quiz's start page, select your initials at the top right, then select **Sign Out**.
   Your attempt ends now and your saved answers are marked.

   ![The Auto-mark quiz start page with Continue Form, and the user menu open. Sign Out is outlined.](../images/learner-leave-a-timed-quiz-05.png)

   *As David Botha: until you sign out or the time runs out, Continue Form takes you back to the quiz.*

## Read how your attempt ended

6. Sign in, and open the course from its card on your dashboard. In the course outline, select
   the quiz.

   ![A course page with the course outline. The Auto-mark quiz row is outlined.](../images/learner-leave-a-timed-quiz-06.png)

   *As David Botha: an ended attempt counts in the course's progress.*

   On a phone: the outline is hidden. Select the **Open course outline** button, three lines
   beside the page name, then select the quiz.

   ![The course outline open from the bottom of a phone screen, with Auto-mark quiz outlined.](../images/learner-leave-a-timed-quiz-06-phone.png)

   *As David Botha, on a phone: the outline opens from the bottom of the screen.*

7. On the quiz's results page, read the note under the result. It says how you left, when the
   attempt ended in your own time, and how it was scored.

   ![Quiz passed. An outlined note reads: You signed out during the quiz at 17 Dec 2026, 04:51. Your quiz was marked with the answers you had saved.](../images/learner-leave-a-timed-quiz-07.png)

   *As David Botha: the score counts only the saved answers, here 1 of 2.*

## Leave a quiz that fails your attempt

8. On a quiz's start page, read the notice. This quiz fails an attempt you leave.

   ![The Limited auto-fail quiz start page. The notice is outlined: your attempt ends and is failed with a score of 0. Finish and submit before you leave.](../images/learner-leave-a-timed-quiz-08.png)

   *As David Botha: this quiz also has an attempt limit, shown above the notice.*

   Finish and submit before you leave. If you must stop, the **Leave the test?** window tells you
   how long you have to come back.

9. If you stay away for longer than that, the results page says so when you come back.

   ![Quiz not passed. An outlined note reads: You were away from the quiz for more than 2 minutes 30 seconds, so it ended. Your attempt was failed with a score of 0.](../images/learner-leave-a-timed-quiz-09.png)

   *As David Botha: a failed attempt shows when you can try again.*

   A failed attempt shows no list of incorrect answers. On a quiz with an attempt limit, it uses
   one attempt, and you may have to wait before the next one. See
   [How to retake a quiz](retake-a-quiz.md).

## Result

You know before you start whether leaving ends your attempt. When it does, the results page says
how you left, when, and whether your saved answers were marked or the attempt failed.

## What happens next

Your educators see the same reasons on your attempt. See
[How to review a disturbed quiz attempt](../educator/review-a-disturbed-quiz-attempt.md).

## Related pages

- [How to stay active on a timed page](stay-active-on-a-timed-page.md)
- [How to open a course](open-a-course.md)
- [How to retake a quiz](retake-a-quiz.md)
- [How to take a timed quiz](take-a-timed-quiz.md)
- [Learner pages](index.md)
