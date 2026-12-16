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
captured: 12c53e778
---

# How to shuffle a quiz

Give each learner, and each re-sit, the quiz's pages, questions and answer options in a new order.

Part 1 of 2. Next: [How to take a shuffled quiz](../learner/take-a-shuffled-quiz.md).

## Who this is for

Course author.

## Settings

Shuffling works on quizzes only. The three shuffle settings are quiz settings. Each is off
unless you set it to `true`, and each works on its own, so you can use any mix. `locked` and
`group` keep a shuffled quiz correct.

| Name | Type | Description | Required | Examples |
| --- | --- | --- | --- | --- |
| `shuffle_pages` | `true` or `false` | A quiz setting. Puts the quiz's pages in a new order. Use it when any page can come first. Left out, pages keep the order you wrote | No | `true` |
| `shuffle_questions` | `true` or `false` | A quiz setting. Puts the questions and text blocks on each page in a new order. A question never moves to another page. Left out, they keep the order you wrote | No | `true` |
| `shuffle_options` | `true` or `false` | A quiz setting. Puts the answer options of each question in a new order. Left out, options keep the order you wrote | No | `true` |
| `locked` | `true` or `false` | A setting of one answer option. Keeps that option where you wrote it while the others move. Use it for "All of the above" and "None of these". Left out, the option moves | No | `true` |
| `group` | Text | A setting of one question or text block. Items on a page with the same group name stay in the order you wrote them and move as one block. Use it to keep a picture or passage with the questions about it. Left out, the item moves on its own | No | `sky-picture` |

## How the order is decided

| Name | Type | Description |
| --- | --- | --- |
| `shuffle_pages` | `true` or `false` | Puts the quiz's pages in a new order |
| `shuffle_questions` | `true` or `false` | Puts the questions and text blocks on each page in a new order |
| `shuffle_options` | `true` or `false` | Puts the answer options of each question in a new order |

- The order is fixed when the learner starts the attempt. A learner who leaves and comes back
  sees the same order. A re-sit gets a new one.
- Every learner gets the same questions, and each answer is marked the same way. Only the order
  changes.
- With `shuffle_pages` on, any page can come first. Put instructions in the quiz's introduction
  text, which shows on the quiz page before the learner starts, and not on a quiz page.
- An attempt already under way keeps its order when you change these settings. The change
  reaches attempts started after it.
- Each attempt keeps a record of the order it was served. See
  [About quiz attempt records](../reference/about-quiz-attempt-records.md).
- Shuffling makes copying from a neighbour harder. It does not stop it, and it is not
  proctoring.

## Keeping options in place

| Name | Type | Description |
| --- | --- | --- |
| `locked` | `true` or `false` | Keeps one answer option where you wrote it while the others move |

A lock works only when the quiz sets `shuffle_options` to `true`. A lock keeps a position, not a
meaning. Reword options such as "Both A and B" or "the first two", because the letters and
positions change for every learner.

## Keeping a picture with its questions

| Name | Type | Description |
| --- | --- | --- |
| `group` | Text | Ties items on one page together, so they stay in order and move as one block |

Give the text block that holds the picture or passage, and each question about it, the same
group name. Write them one after another on the same page.

Remove words that point at a position, such as "see question 3", "the diagram above" or
"option (b)". The order changes for every learner.

## What is checked

| Name | Accepted values |
| --- | --- |
| `shuffle_pages`, `shuffle_questions`, `shuffle_options` | `true` or `false`, on a quiz only |
| `locked` | `true` or `false`, on an option of a quiz that sets `shuffle_options` to `true` |
| `group` | A name of up to 100 characters, on a quiz only. It can't be empty or start or end with a space |

A group is also refused when:

- the same group name is used on two pages;
- another item sits between members of a group.

## What learners see

The quiz page shows the introduction text before the learner starts.

![Quiz start page with a note that the order changes for every sitting, 9 questions, 3 pages and the Start Form button outlined.](../images/learner-take-a-shuffled-quiz-02.png)

*As Aisha Khan: the introduction tells learners the order changes for every sitting.*

The learner's first page can be any page of the quiz.

![First quiz page, Mixed questions, with question 1 outlined and Earth chosen.](../images/learner-take-a-shuffled-quiz-03.png)

*As Aisha Khan: the first page of this attempt is Mixed questions.*

Questions in a group come straight after their picture or passage.

![The second quiz page, The sky, with its own question answered and the picture outlined, followed by the first question about it.](../images/learner-take-a-shuffled-quiz-05.png)

*As Aisha Khan: the picture and its two questions stay together at the end of The sky.*

Options are shuffled, but a locked option stays where you wrote it.

![Last quiz page, The solar system, with a question outlined whose last option is All of the above.](../images/learner-take-a-shuffled-quiz-06.png)

*As Aisha Khan: the options are shuffled, but All of the above stays last.*

## Result

The next attempt any learner starts serves the pages, the questions on each page and the answer
options in a new order, as your settings ask. Locked options stay where you wrote them, and
grouped items stay together.

## What happens next

Learners take the quiz as usual. See [How to take a shuffled quiz](../learner/take-a-shuffled-quiz.md).

## Related pages

- [How to take a shuffled quiz](../learner/take-a-shuffled-quiz.md)
- [How to draw quiz questions from a pool](draw-quiz-questions-from-a-pool.md)
- [About quiz attempt records](../reference/about-quiz-attempt-records.md)
- [About loading course content](../reference/about-loading-course-content.md)
- [Course author pages](index.md)
