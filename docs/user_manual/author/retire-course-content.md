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
  - docs/product/content-editing-workflow.md
  - claude_plugins/fls-content/skills/content-types/resources/file-layout.md
  - demo_content/functionality_demo_course_parts/01. Getting Started/02. what-to-expect/content.md
  - demo_content/functionality_demo_shuffled_quiz/2. quiz/2. the sky.yaml
captured: 9b2892c13
---

# How to retire course content

Take a topic, quiz, question, option or whole course away from learners by removing it from your
content files, and bring it back later if you need to.

Part 1 of 2. Next: [How to spot retired content](../educator/spot-retired-content.md).

## Who this is for

Course author. You need to be able to edit the content repository and run the load, or hand the
commands on this page to the person who runs it.

## Before you start

- [How to publish course content](publish-course-content.md) explains the load, its checks and
  its summary. This page builds on it.

## What retiring does

Each load treats the folders you give it as the whole of your site's content. Anything the site
holds that those folders lack is **retired**. Nothing is deleted.

What you remove, and what the load retires:

| You remove | The load retires |
| --- | --- |
| A topic folder or file | The topic |
| A quiz or form folder | The form and its pages, questions and options |
| A question from a page file | That question and its options |
| An option from a question | That option |
| A course part folder | The part and everything in it |
| A course folder | The course and everything in it, but only with `--allow-course-retire` |
| An image or other file | The file |

For learners, retired content is gone:

- It drops out of the course outline, the next and previous buttons and the progress bar.
- A saved link to it shows the same page as a link to something that never existed.
- Progress counts only live content. A learner who has finished everything left can complete
  the course.
- A retired course is closed to every learner, registered or not. It leaves the catalogue and the
  dashboard.
- A retired question is left out of every new quiz attempt and out of revision.

Some things stay as they were:

- **Learners' records.** Progress, quiz attempts and their answers, and registrations all stay.
  A completed course stays completed.
- **Attempts under way.** A quiz attempt started before the load finishes with the questions it
  was given, and keeps its maximum score.
- **What educators see.** Educators still see retired content, marked **Retired**. See
  [How to spot retired content](../educator/spot-retired-content.md).

Retiring a course closes it to everyone at once, so the load refuses to do it by accident. It
retires a course only when you add `--allow-course-retire`.

## Retire content

1. Remove the content from your content folder. This example removes the topic
   `02. what-to-expect` from a course part:

   ```bash
   git rm -r "<content folder>/my_course/01. Getting Started/02. what-to-expect"
   ```

   To retire a question, delete its section from the page file, from its `---` line to the line
   before the next `---`. This example removes one question:

   ```yaml
   ---
   options:
   - correct: true
     text: Blue
     uuid: e5225e03-c1fc-4bd2-be69-db514aad74ba
     value: blue
   - text: Green
     uuid: 320bc911-dd5b-4b69-923e-f3dad3f0657f
     value: green
   - text: Purple
     uuid: a9df0030-cb5d-421e-9c3e-c07248577eb7
     value: purple
   question: What colour is the sky at midday?
   type: multiple_choice
   uuid: 6101eb66-18ce-42c1-9966-33ac61fe00da
   ```

   To retire an option, delete its entry from the question's `options:` list. Keep at least one
   correct option on a scored question.

2. Check the content folder.

   ```bash
   uv run python manage.py content_validate <content folder>
   ```

   The check prints nothing when the content is valid, apart from warnings.

3. Commit the change.

   ```bash
   git add <the files you changed>
   git commit -m "Retire the What to expect topic"
   ```

4. Load the content. Give every folder your site loads from, before the site name. A folder you
   leave out has all its content retired.

   ```bash
   uv run python manage.py content_save <content folder> <site name>
   ```

5. If you removed a course, the load stops before it changes anything and names the course:

   ```text
   ❌ content_save would retire 1 course, which closes it to every learner.

   Courses no source path names:
     <course title> (<course uuid>)

   Restore the course files, or run again with --allow-course-retire.
   ```

   If you meant to retire it, run the load again with the flag:

   ```bash
   uv run python manage.py content_save <content folder> <site name> --allow-course-retire
   ```

   If you didn't, check you gave every folder your site loads from.

## Bring content back

6. Put the content back with its original `uuid`. The quickest way is to restore the files from
   the commit before you removed them:

   ```bash
   git checkout <commit before the removal> -- "<content folder>/my_course/01. Getting Started/02. what-to-expect"
   git commit -m "Bring back the What to expect topic"
   ```

   The `uuid` is how the learning system recognises the content. If you retype the file and
   give it a new id with `--generate-uuids`, the load treats it as new content and the old copy
   stays retired.

7. Load the content as in step 4. The summary counts what came back as **Un-retired**.

   Learners see the content again straight away, with their earlier progress and answers on it.

   One case loses something. If you removed a question from a quiz page file that stayed, the
   learners' revision schedule for that question was cleared. When the question comes back, it
   starts revision afresh. A question that went with its whole quiz, topic or course keeps its
   schedule.

## Result

The load ends with a summary. Its first line counts what it retired and brought back. This example
shows a run that retired one topic and one question:

```text
Retired: 2 (Topic 1, FormQuestion 1). Un-retired: 0.
Question versions: 0 new, 0 revised, 24 unchanged
✓ Successfully saved all content for site: <site name>
Images: 2 seen (2 optimised).
```

The brackets name each kind of content and how many of it changed. A course shows as `Course`, a
course part as `CoursePart`, a quiz or form as `Form`, a page as `FormPage`, a question as
`FormQuestion` and an option as `QuestionOption`. Check the numbers match what you meant to
remove. A large count usually means you left out a folder. Put the folder back in and load again:
the content comes back.

A load that fails or is refused prints no count and retires nothing.

What happens next: educators see the retired content marked **Retired** in their reports and on
each learner's page. See [How to spot retired content](../educator/spot-retired-content.md).

## Related pages

- [How to publish course content](publish-course-content.md)
- [How to spot retired content](../educator/spot-retired-content.md)
- [About quiz attempt records](../reference/about-quiz-attempt-records.md)
- [Course author pages](index.md)
