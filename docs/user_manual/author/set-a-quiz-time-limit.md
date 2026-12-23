---
flow: quiz-time-limit
audience: author
url_paths: []
source_files:
  - claude_plugins/fls-content/skills/content-types/resources/form-files.md
  - claude_plugins/fls-content/validate/schema.py
  - docs/product/deployment.md
  - demo_content/functionality_demo_quiz_time_limit/2. quiz/form.md
  - freedom_ls/form_engine/models.py
  - freedom_ls/content_engine/management/commands/content_save.py
  - freedom_ls/content_engine/validate.py
  - freedom_ls/learner_interface/templates/learner_interface/course_form.html
  - freedom_ls/learner_interface/templates/learner_interface/partials/quiz_settings.html
  - freedom_ls/learner_interface/templates/learner_interface/course_form_page.html
  - freedom_ls/educator_interface/panels/course/content_preview.py
  - freedom_ls/educator_interface/panels/learner/quiz_attempt.py
  - freedom_ls/reports/templates/reports/partials/learner_detail.html
captured: 323a28e7a
---

# How to set a quiz time limit

Give a quiz a time limit, so each attempt ends and is marked when the time runs out.

## Who this is for

Course author.

## Settings

This is a quiz setting. Surveys and other forms can't have a time limit.

| Name | Type | Description | Required | Examples |
| --- | --- | --- | --- | --- |
| `time_limit_minutes` | Whole number | The time limit: how many minutes the learner has for one attempt, counted from when they select **Start Form**. Left out, the quiz has no time limit | No | `10`, `45` |

Say the time limit in the quiz's introduction too, so learners know it before they start.

## How the time limit runs

| Name | Type | Description |
| --- | --- | --- |
| `time_limit_minutes` | Whole number | Minutes the learner has for one attempt |

- The clock starts when the learner selects **Start Form**.
- On a quiz longer than 5 minutes, warnings appear with 5 minutes and 1 minute left. A time limit
  of 5 minutes or less shows only the 1-minute warning.
- At 0:00 the quiz submits itself. The answers saved so far, and those on the open page, are
  marked.
- The clock keeps running if the learner leaves, closes the tab or signs out. The learning system
  ends the attempt at the time limit whatever the learner's browser does. The learner sees
  **Time ran out** on the result page the next time they open the quiz.
- An attempt whose learner never comes back is closed by the learning system's scheduled
  housekeeping. Ask whoever runs your learning system to check that it is scheduled.

## What the time limit leaves alone

- There is no way to give one learner extra time, and the learner can't pause the clock.
- The questions, the marking and the pass mark don't change. Unanswered questions count as
  wrong.
- Each attempt records why it ended: **Learner submitted** or **Time ran out**, and the time
  limit that applied. See [About quiz attempt records](../reference/about-quiz-attempt-records.md).
- A change to the time limit also reaches attempts already under way once it is published: a
  shorter limit can end them sooner, and removing the limit leaves them untimed.

## What is checked

| Name | Accepted values |
| --- | --- |
| `time_limit_minutes` | A whole number of 1 or more |

The setting is refused on a form that is not a quiz.

## What learners see

The quiz page shows the time limit, with a line that the clock keeps running if they leave.

![Quiz start page listing Questions 4, Pages 2, Pass mark 50% and Time limit 10 minutes, with the Start Form button outlined.](../images/learner-take-a-timed-quiz-02.png)

*As Aisha Khan: the quiz page shows the time limit before the learner starts.*

A countdown at the top of each quiz page shows the time left.

![First quiz page with two answered questions and the countdown at 9:50 outlined in the top bar.](../images/learner-take-a-timed-quiz-03.png)

*As Aisha Khan: the countdown sits beside the number of questions answered.*

With 5 minutes left, a warning at the bottom right reminds the learner that their saved answers are
submitted when time runs out. With 1 minute left, a second warning replaces it. A warning stays
until the learner closes it, and a closed one doesn't come back in that attempt.

![Quiz page with a warning outlined at the bottom right: 5 minutes left. When time runs out, your saved answers are submitted.](../images/learner-take-a-timed-quiz-04.png)

*As Aisha Khan: the 5-minute warning.*

When the clock runs out, the result page says so.

![Result page reading Quiz passed, with the line Time ran out outlined, a score of 50% and 2 of 4 correct.](../images/learner-take-a-timed-quiz-06.png)

*As Aisha Khan: the result page after the time ran out.*

## What educators see

Educators see the time limit under **Time limit** when they preview the quiz in the course
outline. They see why each attempt ended on the learner's attempt and in the cohort report's
attempts table.

## Result

The quiz page shows the time limit, and every attempt started from now on runs against the
clock.

To remove the time limit, remove the setting. The quiz goes back to untimed.

## What happens next

Learners take the quiz against the clock. See
[How to take a quiz](../learner/take-a-quiz.md).

## Related pages

- [How to take a quiz](../learner/take-a-quiz.md)
- [About quiz attempt records](../reference/about-quiz-attempt-records.md)
- [How to require a quiz declaration](require-a-quiz-declaration.md)
- [About loading course content](../reference/about-loading-course-content.md)
- [Course author pages](index.md)
