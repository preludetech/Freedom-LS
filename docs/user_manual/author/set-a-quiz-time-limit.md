---
flow: quiz-time-limit
audience: author
part: 1 of 2
url_paths: []
source_files:
  - claude_plugins/fls-content/skills/content-types/resources/form-files.md
  - claude_plugins/fls-content/validate/schema.py
  - docs/product/content-editing-workflow.md
  - docs/product/deployment.md
  - demo_content/functionality_demo_quiz_time_limit/2. quiz/form.md
  - freedom_ls/form_engine/models.py
  - freedom_ls/content_engine/management/commands/content_save.py
  - freedom_ls/content_engine/validate.py
  - freedom_ls/learner_interface/templates/learner_interface/course_form.html
  - freedom_ls/learner_interface/templates/learner_interface/course_form_page.html
  - freedom_ls/educator_interface/panels/course/content_preview.py
  - freedom_ls/educator_interface/panels/learner/quiz_attempt.py
  - freedom_ls/reports/templates/reports/partials/learner_detail.html
captured: 67e3db2c4
---

# How to set a quiz time limit

Give a quiz a time limit, so each attempt ends and is marked when the time runs out.

Part 1 of 2. Next: [How to take a timed quiz](../learner/take-a-timed-quiz.md).

## Who this is for

Course author. You need to be able to edit the course's content files and load them into the
learning system, or to hand them to the person who loads them.

## Before you start

- The quiz exists as a form folder: a `form.md` file and one numbered `.yaml` file per page.
- The form's `strategy` is `QUIZ`. Surveys and other forms can't have a time limit.

## What the setting means

One setting in the quiz's `form.md` sets the limit.

| Setting | What it does | When to use it |
| --- | --- | --- |
| `time_limit_minutes` | How many minutes the learner has for one attempt, counted from when they select **Start Form**. A whole number greater than 0. Leave it out for no limit | An assessment where every learner must get the same amount of time |

What the learner sees and what happens:

- The quiz page shows the limit, with a note that the clock does not stop if they leave.
- A countdown at the top of each quiz page shows the time left.
- On a quiz longer than 5 minutes, warnings appear with 5 minutes and 1 minute left. A limit
  of 5 minutes or less shows the countdown only.
- At 0:00 the quiz submits itself. The answers saved so far, and those on the open page, are
  marked.
- The clock keeps running if the learner leaves, closes the tab or signs out. The server ends
  the attempt at the limit whatever the learner's browser does. The learner sees "Time ran out"
  on the result page the next time they open the quiz.

What the limit leaves alone:

- Each attempt records why it ended: **Learner submitted** or **Time ran out**. Educators see
  the reason on the learner's attempt and in the cohort report's attempts table. The attempt
  also shows the limit that applied. See [About quiz attempt records](../reference/about-quiz-attempt-records.md).
- There is no way to give one learner extra time, and the learner can't pause the clock.
- The questions, the marking and the pass mark don't change. Unanswered questions count as
  wrong.
- A change to the limit reaches attempts already under way at the next load: a shorter limit
  can end them sooner, and removing the limit leaves them untimed.
- An attempt whose learner never comes back is closed by the learning system's scheduled
  housekeeping. Ask whoever runs your learning system to check that it is scheduled.

## Steps

1. In the quiz's `form.md`, add `time_limit_minutes` to the front matter, between the two `---`
   lines. This example gives learners 10 minutes.

   ```yaml
   ---
   content_type: FORM
   strategy: QUIZ
   title: Timed quiz
   quiz_pass_percentage: 50
   quiz_show_incorrect: true
   time_limit_minutes: 10
   ---

   You have ten minutes. The clock starts when you press Start and keeps running if you leave.
   When time runs out, your quiz is submitted with the answers you have saved.
   ```

   Say the limit in the text under the front matter too, so learners know it before they start.

2. Check the content folder. Replace `<content folder>` with the folder that holds your
   courses.

   ```bash
   uv run python manage.py content_validate <content folder>
   ```

   The check stops with an error when the setting can't work as written:

   - `time_limit_minutes` on a form that is not a quiz;
   - `0`, a negative number or a number that isn't whole.

   For example, `time_limit_minutes: 0` gives:

   ```text
   Field: time_limit_minutes
   Problem: Input should be greater than 0
   Given value: 0
   ```

3. Commit your changes, then load them. Replace `<content folder>` and `<site name>` with your
   own values.

   ```bash
   git commit -am "Give the module quiz a time limit"
   uv run python manage.py content_save <content folder> <site name>
   ```

   The load refuses files that are not committed. A new file needs its ids written in first:
   run the load once with `--generate-uuids`, then commit the result.

## Result

The quiz page shows the limit, and every attempt started from now on runs against the clock.
Educators see the limit under **Time limit** when they preview the quiz in the course outline.

To remove the limit, delete the `time_limit_minutes` line, then commit and load again.

## What happens next

Learners take the quiz against the clock. See
[How to take a timed quiz](../learner/take-a-timed-quiz.md).

## Related pages

- [How to take a timed quiz](../learner/take-a-timed-quiz.md)
- [About quiz attempt records](../reference/about-quiz-attempt-records.md)
- [How to require a quiz declaration](require-a-quiz-declaration.md)
- [Course author pages](index.md)
