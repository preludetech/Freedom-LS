---
flow: shuffle-a-quiz
audience: author
part: 1 of 2
url_paths: []
source_files:
  - claude_plugins/fls-content/skills/content-types/resources/form-files.md
  - claude_plugins/fls-content/validate/schema.py
  - docs/product/content-editing-workflow.md
  - demo_content/functionality_demo_shuffled_quiz/2. quiz/form.md
  - demo_content/functionality_demo_shuffled_quiz/2. quiz/1. the solar system.yaml
  - demo_content/functionality_demo_shuffled_quiz/2. quiz/2. the sky.yaml
  - freedom_ls/form_engine/models.py
  - freedom_ls/form_engine/served_paper.py
  - freedom_ls/content_engine/validate.py
captured: 5a3762305
---

# How to shuffle a quiz

Give each learner, and each re-sit, the quiz's pages, questions and answer options in a new order.

Part 1 of 2. Next: [How to take a shuffled quiz](../learner/take-a-shuffled-quiz.md).

## Who this is for

Course author. You need to be able to edit the course's content files and load them into the
learning system, or to hand them to the person who loads them.

## Before you start

- The quiz exists as a form folder: a `form.md` file and one numbered `.yaml` file per page.
- The form's `strategy` is `QUIZ`. Shuffling works on quizzes only.

## What the settings mean

Three settings in the quiz's `form.md` turn shuffling on. Each one is off unless you set it to
`true`, and each works on its own, so you can use any mix.

| Setting | What it shuffles | When to use it |
| --- | --- | --- |
| `shuffle_pages` | The order of the pages | The pages don't depend on each other, so any page can come first |
| `shuffle_questions` | The order of the questions and text blocks on each page | The questions on a page stand alone. A question never moves to another page |
| `shuffle_options` | The order of the answer options in each question | The options make sense in any order |

Two settings on a single question or option keep a shuffled quiz correct:

- **`locked: true` on an option** keeps that option where you wrote it while the others move.
  Use it for "All of the above" and "None of these", which only make sense last. It works only
  when the quiz sets `shuffle_options: true`.
- **`group:` on a text block or question** ties items on one page together. Items with the same
  group name stay in the order you wrote them and move as one block. Use it to keep a picture or
  passage with the questions about it.

What shuffling leaves alone:

- Every learner gets the same questions, and each answer is marked the same way. Only the order
  changes.
- The order is fixed when the learner starts the attempt. A learner who leaves and comes back
  sees the same order. A re-sit gets a new one.
- An attempt already under way keeps its order when you change these settings. The change
  reaches attempts started after the next load.
- Each attempt keeps a record of the order it was served. See
  [About quiz attempt records](../reference/about-quiz-attempt-records.md).
- Shuffling makes copying from a neighbour harder. It does not stop it, and it is not
  proctoring.

## Steps

1. In the quiz's `form.md`, add the shuffle settings you want to the front matter, between the
   two `---` lines. This example turns on all three.

   ```yaml
   ---
   content_type: FORM
   strategy: QUIZ
   title: Shuffled quiz
   quiz_pass_percentage: 50
   quiz_show_incorrect: true
   shuffle_pages: true
   shuffle_questions: true
   shuffle_options: true
   ---

   The pages, the questions on each page and the answer options are put in a new order for
   every sitting.
   ```

   With `shuffle_pages` on, any page can come first. Put instructions in the text under the
   front matter, as here, and not on the first page.

2. In the page file, add `locked: true` to any option that must stay in place. This example
   keeps "All of the above" last.

   ```yaml
   ---
   question: Which of these are planets?
   type: multiple_choice
   options:
   - text: Jupiter
     value: jupiter
   - text: Saturn
     value: saturn
   - text: Neptune
     value: neptune
   - text: All of the above
     value: all
     correct: true
     locked: true
   ```

   A lock keeps a position, not a meaning. Reword options such as "Both A and B" or "the first
   two", because the letters and positions change for every learner.

3. To keep a picture or passage with its questions, give the text block and each of its
   questions the same `group:` name. Write them one after another on the same page. This
   example names the group `sky-picture`.

   ```yaml
   ---
   content: |-
     Look at the picture, then answer the next two questions.

     <c-picture src="../images/shuffled-quiz-picture.svg" alt="A blue sky over a dark horizon with a yellow sun in the upper right"></c-picture>
   group: sky-picture
   ---
   question: What is the yellow shape in the picture?
   type: multiple_choice
   group: sky-picture
   options:
   - text: The Sun
     value: sun
     correct: true
   - text: The Moon
     value: moon
   ---
   question: Where is the yellow shape in the picture?
   type: multiple_choice
   group: sky-picture
   options:
   - text: Upper right
     value: upper_right
     correct: true
   - text: Lower left
     value: lower_left
   ```

   Remove words that point at a position, such as "see question 3", "the diagram above" or
   "option (b)". The order changes for every learner.

4. Check the content folder. Replace `<content folder>` with the folder that holds your
   courses.

   ```bash
   uv run python manage.py content_validate <content folder>
   ```

   The check stops with an error when a setting can't work as written:

   - a shuffle setting, a `locked` option or a `group` on a form that is not a quiz;
   - `locked: true` on a quiz without `shuffle_options: true`;
   - a group name used on two pages, or another item placed between members of a group;
   - a group name that is empty or starts or ends with a space.

   For example, a locked option on a quiz without `shuffle_options` gives:

   ```text
   Problem: option "All of the above" is locked, but shuffle_options is off for this form, so it never moves.
   Set shuffle_options: true in the form front matter, or remove locked.
   ```

5. Commit your changes, then load them. Replace `<content folder>` and `<site name>` with your
   own values.

   ```bash
   git commit -am "Shuffle the planets quiz"
   uv run python manage.py content_save <content folder> <site name>
   ```

   The load refuses files that are not committed. A new file needs its ids written in first:
   run the load once with `--generate-uuids`, then commit the result.

## Result

The next attempt any learner starts serves the pages, the questions on each page and the answer
options in a new order. Locked options stay where you wrote them, and grouped items stay
together.

## What happens next

Learners take the quiz as usual. See [How to take a shuffled quiz](../learner/take-a-shuffled-quiz.md).

## Related pages

- [How to take a shuffled quiz](../learner/take-a-shuffled-quiz.md)
- [About quiz attempt records](../reference/about-quiz-attempt-records.md)
- [Course author pages](index.md)
- [User manual](../index.md)
