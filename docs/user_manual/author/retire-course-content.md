---
flow: retire-content
audience: author
part: 1 of 2
url_paths: []
source_files:
  - freedom_ls/content_engine/management/commands/content_save.py
  - freedom_ls/content_engine/signals.py
  - freedom_ls/learner_progress/signals.py
  - freedom_ls/revision/signals.py
  - freedom_ls/content_base/models.py
  - freedom_ls/form_engine/models.py
  - freedom_ls/reports/gather.py
  - docs/product/content-editing-workflow.md
  - claude_plugins/fls-content/skills/content-types/resources/file-layout.md
  - demo_content/functionality_demo_course_parts/01. Getting Started/02. what-to-expect/content.md
  - demo_content/functionality_demo_shuffled_quiz/2. quiz/2. the sky.yaml
captured: 5790fa55c
---

# How to retire course content

Take a topic, quiz, question, answer option or whole course away from learners, without losing
their records, and bring it back later if you need to.

Part 1 of 2. Next: [How to spot retired content](../educator/spot-retired-content.md).

## Who this is for

Course author.

## What retiring means

You retire content by removing it from your course and publishing the course again. The
learning system keeps a copy of everything it has ever published, so nothing is deleted:
whatever is no longer in the course is marked **retired**, and learners stop seeing it.

| You remove | What is retired |
| --- | --- |
| A topic | The topic |
| A quiz or form | The form, with its pages, questions and answer options |
| A question | That question and its answer options |
| An answer option | That option. A scored question still needs at least one correct option |
| A course part | The part and everything in it |
| A whole course | The course and everything in it, only when whoever publishes confirms it |
| An image or other file | The file |

Retiring a whole course closes it to every learner at once. The learning system won't do it
unless whoever publishes the course confirms that they mean to.

## What learners see

For learners, retired content is gone:

- It drops out of the course outline, the next and previous buttons and the progress bar.
- A saved link to it shows the same page as a link to something that never existed.
- Progress counts only content that is still live. A learner who has finished everything left
  can complete the course.
- A retired course is closed to every learner, registered or not. It leaves the catalogue and
  the dashboard.
- A retired question is left out of every new quiz attempt and out of revision.

## What stays the same

- **Learners' records.** Progress, quiz attempts and their answers, and registrations all stay.
  A completed course stays completed.
- **Attempts under way.** A quiz attempt started before the change finishes with the questions
  it was given, and keeps its maximum score.

## What educators see

Educators still see retired content, marked **Retired**, in cohort reports and on each
learner's page.

![The Forklift Operator Induction summary table. The last item completed for Ingrid Olsen, Charging the Battery, is outlined with a Retired badge.](../images/educator-spot-retired-content-02.png)

*As Amara Okafor, an educator: a retired topic keeps its place in the cohort report, with a Retired badge.*

A retired whole course keeps its section in the cohort report, with a **Retired** badge. Its
figures stay as they were on the day it was retired, and the report says that date.

![The Cold Store Procedures summary table. Its heading, with a Retired badge, is outlined above the line Progress as of 19 Dec 2026.](../images/educator-spot-retired-content-03.png)

*As Amara Okafor, an educator: each learner's progress on the retired course, as it stood when it was retired.*

## Bring content back

Put the content back exactly as it was, then publish the course again. Learners see it straight
away, with their earlier progress and answers on it.

"Exactly as it was" matters. Each topic, quiz, question and option carries a hidden id, and the
id is how the learning system knows the content is the same one it retired. Content retyped from
scratch gets a new id: the learning system treats it as new, and the old copy stays retired. See
[About content ids](../reference/about-content-ids.md).

One case loses something. A question removed on its own, from a quiz that stayed, loses each
learner's revision schedule for it. When the question comes back, its revision starts afresh. A
question that went with its whole quiz, topic or course keeps its schedule.

## Result

Learners no longer see what you removed, and educators see it marked **Retired**. Each publish
reports how much it retired and brought back. A count much larger than you expected usually
means part of the course was left out of the publish; put it back and publish again, and the
content comes back.

## What happens next

Educators see the retired content marked **Retired**. See
[How to spot retired content](../educator/spot-retired-content.md).

## Related pages

- [How to spot retired content](../educator/spot-retired-content.md)
- [About content ids](../reference/about-content-ids.md)
- [About loading course content](../reference/about-loading-course-content.md)
- [About quiz attempt records](../reference/about-quiz-attempt-records.md)
- [Course author pages](index.md)
