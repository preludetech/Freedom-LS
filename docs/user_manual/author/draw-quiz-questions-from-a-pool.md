---
flow: draw-quiz-questions
audience: author
part: 1 of 2
url_paths: []
source_files:
  - claude_plugins/fls-content/skills/content-types/resources/form-files.md
  - claude_plugins/fls-content/validate/schema.py
  - demo_content/functionality_demo_question_pools/01. quiz/form.md
  - demo_content/functionality_demo_question_pools/01. quiz/1. the planets.yaml
  - demo_content/functionality_demo_question_pools/01. quiz/2. short passages.yaml
  - freedom_ls/form_engine/schema.py
  - freedom_ls/form_engine/models.py
  - freedom_ls/form_engine/served_paper.py
  - freedom_ls/form_engine/queries.py
  - freedom_ls/content_engine/validate.py
  - freedom_ls/educator_interface/panels/course/content_preview.py
  - freedom_ls/educator_interface/templates/educator_interface/modal/content_preview.html
captured: cb38d81a3
---

# How to draw quiz questions from a pool

Write more questions than a quiz page asks, so each attempt gets its own set and a re-sit asks
different questions.

Part 1 of 2. Next: [How to take a quiz with a question pool](../learner/take-a-quiz-with-a-question-pool.md).

## Who this is for

Course author. You need to be able to edit the course's content files and load them into the
learning system, or to hand them to the person who loads them.

## Before you start

- The quiz exists as a form folder: a `form.md` file and one numbered `.yaml` file per page.
- The form's `strategy` is `QUIZ`. Drawing works on quizzes only.

## What the setting means

`draw` goes at the top of one page file, not in `form.md`. It sets how many of the page's
questions each attempt gets. A page without `draw` serves all its questions, as before.

The draw picks whole **units** at random:

| On the page | One unit is | Example |
| --- | --- | --- |
| A question with no `group:` | That question | `draw: 3` on a page of 6 questions serves 3 of them |
| Questions and a text block that share a `group:` name | The text block and all its questions together | `draw: 2` on a page of 4 passages, each with 2 questions, serves 2 passages and 4 questions |

Each page draws on its own. Put the questions you want drawn from one pool on one page, and use
one page for each subject you want a fixed share of. For example, a page of 10 navigation
questions with `draw: 4` and a page of 10 weather questions with `draw: 3` give every attempt 4
navigation and 3 weather questions.

How a draw works with the shuffle settings described in
[How to shuffle a quiz](shuffle-a-quiz.md):

- The draw comes first. Without `shuffle_questions`, the drawn questions keep the order you wrote
  them in. With `shuffle_questions: true`, only the drawn questions are shuffled.
- `shuffle_pages` and `shuffle_options` work as before.
- A group drawn from the pool keeps its text block first and its questions in the order you
  wrote them.

What the draw leaves alone:

- Every attempt is scored out of the same total. The check in step 3 makes every unit on a
  drawing page hold the same number of questions, so any draw is worth the same marks.
- The question count on the quiz's start screen counts only what one attempt is served. A
  learner never sees how many questions the pool holds.
- The draw is made when the learner starts the attempt and is kept with it. A learner who
  leaves and comes back gets the same questions. A re-sit gets a new draw, which can repeat
  some questions.
- Educators previewing the quiz from the course outline see every question in the pool. Under
  each drawing page's heading, a line says what one attempt gets, such as "Draws 3 of 6
  questions per attempt" or "Draws 2 of 4 groups (4 questions) per attempt".
- Each attempt keeps a record of the questions it was served. See
  [About quiz attempt records](../reference/about-quiz-attempt-records.md).

## Steps

1. In the page file, add `draw:` to the first section, between the two `---` lines. This
   example asks 3 of the page's 6 questions.

   ```yaml
   ---
   content_type: FORM_PAGE
   title: The planets
   draw: 3
   ---
   question: Which planet is closest to the Sun?
   type: multiple_choice
   options:
   - text: Mercury
     value: mercury
     correct: true
   - text: Venus
     value: venus
   ```

   Write the page's other questions below it, one section each. A draw of 3 from 6 gives a
   learner a fair chance of different questions on a re-sit. A pool only slightly larger than
   the draw repeats most questions.

2. To draw passages or pictures with their questions, give each text block and its questions
   the same `group:` name, and give every group the same number of questions. This example
   draws 2 groups. Each group is a passage and 2 questions.

   ```yaml
   ---
   content_type: FORM_PAGE
   title: Short passages
   draw: 2
   ---
   content: The Moon's pull on the oceans raises the water twice a day on most coasts.
   group: tides
   ---
   question: What causes the tides?
   type: multiple_choice
   group: tides
   options:
   - text: The Moon's pull
     value: the_moon_s_pull
     correct: true
   - text: The wind
     value: the_wind
   ---
   question: How many high tides do most coasts have each day?
   type: multiple_choice
   group: tides
   options:
   - text: Two
     value: two
     correct: true
   - text: One
     value: one
   ```

   Add the other groups the same way, each with its own name. A text block with no `group:` has
   no question to travel with, so the check in step 3 refuses it on a drawing page.

3. Check the content folder. Replace `<content folder>` with the folder that holds your
   courses.

   ```bash
   uv run python manage.py content_validate <content folder>
   ```

   The check stops with an error when a draw can't work as written:

   - `draw` on a form that is not a quiz;
   - `draw` with no number, or a value that is not a whole number of 1 or more;
   - `draw` larger than the number of questions or groups on the page;
   - questions or groups on the page that hold different numbers of questions;
   - a text block on a drawing page that is not in a group with questions.

   For example, `draw: 7` on a page of 6 questions gives:

   ```text
   Problem: draw is 7, but this page has 6 questions or groups to draw from.

   Lower draw to 6 or less, or add questions to the page.
   ```

   A page whose groups differ in size gives:

   ```text
   Problem: questions and groups on a drawing page must each hold the same number of questions; content block 1 holds 2 and content block 4 holds 1.

   Split the page so each page's questions or groups are the same size.
   ```

   To fix it, move the odd-sized groups to a page of their own.

4. Commit your changes, then load them. Replace `<content folder>` and `<site name>` with your
   own values.

   ```bash
   git commit -am "Draw the planets questions from a pool"
   uv run python manage.py content_save <content folder> <site name>
   ```

   The load refuses files that are not committed. A new file needs its ids written in first:
   run the load once with `--generate-uuids`, then commit the result. To stop drawing, remove
   the `draw:` line and load again.

## Result

The next attempt any learner starts gets the number of questions or groups you set from each
drawing page, picked at random. The quiz's start screen shows the number of questions one
attempt is served.

## What happens next

Learners take the quiz as usual. See
[How to take a quiz with a question pool](../learner/take-a-quiz-with-a-question-pool.md).

## Related pages

- [How to take a quiz with a question pool](../learner/take-a-quiz-with-a-question-pool.md)
- [How to shuffle a quiz](shuffle-a-quiz.md)
- [About quiz attempt records](../reference/about-quiz-attempt-records.md)
- [Course author pages](index.md)
- [User manual](../index.md)
