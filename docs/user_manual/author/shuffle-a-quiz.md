---
flow: shuffle-a-quiz
audience: author
url_paths: []
source_files:
  - claude_plugins/fls-content/skills/content-types/resources/form-files.md
  - claude_plugins/fls-content/validate/schema.py
  - demo_content/functionality_demo_shuffled_quiz/2. quiz/form.md
  - demo_content/functionality_demo_shuffled_quiz/2. quiz/1. the solar system.yaml
  - demo_content/functionality_demo_shuffled_quiz/2. quiz/2. the sky.yaml
  - freedom_ls/form_engine/models.py
  - freedom_ls/form_engine/served_paper.py
  - freedom_ls/content_engine/validate.py
captured: 4a6d767e7
---

# How to shuffle a quiz

Give each learner, and each re-sit, the quiz's pages, questions and answer options in a new order.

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

The quiz page looks the same as for any other quiz. Any introduction text you write shows above
the list, before the learner starts.

![Quiz start page for Stock Counting Check listing Questions 6, Pages 3 and Pass mark 50%, with the Start Form button outlined.](../images/learner-take-a-quiz-02.png)

*As Aisha Khan: this quiz has no introduction. Nothing on the page says the order changes.*

The learner's first page can be any page of the quiz.

![First quiz page, Cycle counts, with question 1, Why count the fastest-moving stock more often?, outlined.](../images/learner-take-a-quiz-03.png)

*As Aisha Khan: this attempt opens with Why count the fastest-moving stock more often?*

Another learner, or the same learner on a re-sit, gets the page in a different order. Here Rachel
Ndlovu sits the same quiz.

![The same page for another learner. Question 1 is now What is a cycle count?, and the other question comes second.](../images/learner-resume-a-form-03.png)

*As Rachel Ndlovu: the two questions, and the options of the second, are in another order.*

This quiz has no groups and no locked options. A group would keep its passage and questions
together, and a locked option would stay where you wrote it.

## Result

The next attempt any learner starts serves the pages, the questions on each page and the answer
options in a new order, as your settings ask. Locked options stay where you wrote them, and
grouped items stay together.

## What happens next

Learners take the quiz as usual. See [How to take a quiz](../learner/take-a-quiz.md).

## Related pages

- [How to take a quiz](../learner/take-a-quiz.md)
- [How to draw quiz questions from a pool](draw-quiz-questions-from-a-pool.md)
- [About quiz attempt records](../reference/about-quiz-attempt-records.md)
- [About loading course content](../reference/about-loading-course-content.md)
- [Course author pages](index.md)
