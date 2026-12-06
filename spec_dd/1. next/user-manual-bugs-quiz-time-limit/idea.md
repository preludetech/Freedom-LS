# User manual bugs found documenting quiz-time-limit

Found while driving the `quiz-time-limit` manual flow in the browser at 1280x800, signed in as a
learner (`qa-decl-a@example.com`, seeded by `qa_create_quiz_declaration_scenario --extra-course-slug
functionality-demo-timed-quiz`).

## The time limit note names a Start button the page doesn't have

**Observed:** on the start page of a timed quiz, the note above the buttons reads "The clock
starts when you press Start and does not stop if you leave." The button below it reads
**Start Form**. No control on the page is labelled **Start**.

**Expected:** the note names the button the learner sees, so a learner reading it knows which
control starts the clock.

**Steps to reproduce:**

1. Sign in as a learner registered on Functionality Demo - timed quiz.
2. Open the course and go to **Timed quiz**.
3. Read the blue note under the quiz facts, then the button at the bottom right.

The note's wording comes from `learner_interface/course_form.html`. The demo quiz's intro text
in `demo_content/functionality_demo_quiz_time_limit` says "press Start" too. The manual tells
learners to select **Start Form**.
