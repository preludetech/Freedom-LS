---
kind: concept
audience:
  - author
  - admin
source_files:
  - freedom_ls/content_engine/management/commands/content_save.py
  - freedom_ls/content_base/models.py
  - freedom_ls/form_engine/models.py
  - docs/product/content-editing-workflow.md
captured: 8850e3c85
---

# About content ids

Understand why every topic, quiz, question and answer option carries an id, and what happens to
learners' records when it changes.

## Who this is for

- **Course author**, to know which edits keep learners' records linked to your content.
- **Administrator**, to know why a publish asks for ids before new content can go live.

## What an id is

Every course, topic, quiz, question and answer option carries an id: a long code, such as
`6101eb66-18ce-42c1-9966-33ac61fe00da`, that you never need to read or type. A new item is given
its id before it is first published, and keeps it for good. A publish is refused until every
new item has one.

The id is how the learning system tells one item from another. It is not the item's title,
wording or place in the course.

## Why it matters

Learners' progress, quiz answers and revision schedules are tied to the id, not to the words. So
you can:

- **Reword** a question or rename a topic. Learners keep their progress and answers on it.
- **Move** an item to another place in the course. It is still the same item.
- **Fix a typo** in a quiz question. The learning system records a new version of the question,
  and earlier attempts keep the wording the learner saw. See
  [About quiz attempt records](about-quiz-attempt-records.md).

Content that loses its id loses that link:

- **Retyped from scratch.** A question deleted and written again gets a new id. The learning
  system treats it as a new question, and the old one is retired with its answers attached.
- **Retired and brought back.** Retired content comes back with its learners' records only when
  it returns with its old id. See [How to retire course content](../author/retire-course-content.md).

To change an item, edit it where it is rather than deleting it and writing it again.

## Related pages

- [How to retire course content](../author/retire-course-content.md)
- [About loading course content](about-loading-course-content.md)
- [About quiz attempt records](about-quiz-attempt-records.md)
