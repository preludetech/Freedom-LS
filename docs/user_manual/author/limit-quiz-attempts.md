---
flow: quiz-attempt-limits
audience: author
part: 1 of 2
url_paths: []
source_files:
  - claude_plugins/fls-content/skills/content-types/resources/form-files.md
  - claude_plugins/fls-content/validate/schema.py
  - demo_content/functionality_demo_end_with_quiz/3. quiz/form.md
  - freedom_ls/form_engine/schema.py
  - freedom_ls/form_engine/models.py
  - freedom_ls/learner_progress/attempts.py
  - freedom_ls/learner_progress/extra_attempts.py
  - freedom_ls/learner_interface/views.py
  - freedom_ls/learner_interface/templates/learner_interface/partials/attempt_decision.html
  - freedom_ls/learner_interface/templates/learner_interface/partials/quiz_settings.html
  - freedom_ls/educator_interface/panels/course/content_preview.py
  - freedom_ls/content_engine/validate.py
  - freedom_ls/educator_interface/panels/common/attempt_status.py
  - freedom_ls/educator_interface/panels/learner/learner_course.py
  - freedom_ls/educator_interface/panels/learner/quiz_attempt.py
  - freedom_ls/educator_interface/templates/educator_interface/partials/attempt_status_lines.html
  - freedom_ls/reports/at_risk.py
captured: 4a6d767e7
---

# How to limit quiz attempts

Set the most attempts a learner can make at a quiz, and make them wait after a failed attempt
before they try again.

Part 1 of 2. Next: [How to retake a quiz](../learner/retake-a-quiz.md).

## Who this is for

Course author.

## Settings

Both are quiz settings. They work only on a quiz with a pass mark, because a wait follows a
failed attempt. Use either one, or both.

| Name | Type | Description | Required | Examples |
| --- | --- | --- | --- | --- |
| `max_attempts` | Whole number | The attempt limit: the most attempts a learner can submit. `0` means no limit. Left out, there is no limit | No | `3` |
| `retry_wait_minutes` | List of whole numbers | The retry waits: how many minutes a learner waits after each failed attempt before they can start another. The first number follows the first failure, the second follows the second failure, and so on. Left out, there is no wait | No | `[60]`, `[60, 1440]` |

## How the retry waits are used

| Name | Type | Description |
| --- | --- | --- |
| `retry_wait_minutes` | List of whole numbers | Minutes to wait after each failed attempt |

When a learner has failed more times than the list has numbers, the last number repeats. With
`[60, 120]`, a learner waits 60 minutes after their first failure and 120 minutes after the
second. After every later failure they wait 120 minutes again.

A list of one number, such as `[30]`, gives the same wait after every failure.

The wait starts when the failed attempt is submitted.

## How the two settings work together

| Name | Type | Description |
| --- | --- | --- |
| `max_attempts` | Whole number | The attempt limit: the most attempts a learner can submit |
| `retry_wait_minutes` | List of whole numbers | Minutes to wait after each failed attempt |

![Flowchart: after an attempt, a pass ends the quiz. A failure with attempts left leads to the retry wait, then a new attempt. A failure with none left ends at No attempts left.](../images/author-limit-quiz-attempts-after-an-attempt.drawio.svg)

*What happens after each attempt at a quiz with both settings.*

- **Only `max_attempts`.** After a failure the learner can try again at once, until they reach
  the attempt limit.
- **Only `retry_wait_minutes`.** There is no attempt limit. The learner waits after each failure
  and can keep trying.
- **Both.** The learner waits after each failure until they reach the attempt limit. When the
  last allowed attempt fails, the learner sees **No attempts left**, not a wait.
- **Neither.** The learner can sit the quiz as often as they like, with no waits, even after
  passing.

With either setting, a learner who passes can't start another attempt.

## What counts as an attempt

- An attempt counts once it is submitted. That includes an attempt a time limit ended, and one
  the quiz submitted when the learner left it. An attempt still open doesn't count.
- Counts belong to one place in one course. If the same quiz appears twice in a course, each
  place has its own count.
- Every attempt is kept as its own record. See
  [About quiz attempt records](../reference/about-quiz-attempt-records.md).

The learning system checks the attempt limit, the retry wait and an earlier pass each time a
learner starts an attempt. A learner can't get round them by opening the quiz in a second tab or
going to the quiz's address directly. They are sent back to the quiz page, and no attempt starts.

## What is checked

| Name | Accepted values |
| --- | --- |
| `max_attempts` | A whole number from 0 to 32767 |
| `retry_wait_minutes` | A list of one or more whole numbers, each from 1 to 525600 (one year). For no wait, leave the setting out instead of giving an empty list |

Both settings are refused on a form that is not a quiz.

## What learners see

The quiz page shows the attempts used before the learner starts, such as **Attempts** **0 of 3
used**. Without an attempt limit there is no count.

The learner's organisation shows by logo and name above the course outline, here **Your Brand**.

![Quiz start page listing Pass mark 80% and Attempts 0 of 3 used, with the Start Form button outlined.](../images/learner-retake-a-quiz-02.png)

*As Aisha Khan: the quiz page shows the attempts used and the limit.*

After a failed attempt, the result page shows how many attempts the learner has used.

![Result page reading Quiz failed, You needed 80% to pass, with the line Attempts: 1 of 3 used outlined above a score of 0%.](../images/learner-retake-a-quiz-04.png)

*As Aisha Khan: one of three attempts is used.*

During a retry wait, the time left counts down beside the **Retry quiz** button. The button stays
pale and off until the wait ends, then turns on without a reload.

![Bottom of the result page with Opens in 0:59 and the pale Retry quiz button outlined.](../images/learner-retake-a-quiz-05.png)

*As Aisha Khan: Retry quiz stays off during the wait.*

Once every allowed attempt is used without a pass, a **No attempts left** badge replaces the count,
and there is no button to try again.

![Result page reading Quiz failed, You needed 80% to pass, with the No attempts left badge outlined.](../images/learner-retake-a-quiz-09.png)

*As Aisha Khan: the badge shows when no attempts are left.*

With no attempts left, the quiz stays locked and the learner's course stays where it is. Staff
open the quiz again by giving extra attempts, or start the course over by restarting it. See
[How to give a learner extra quiz attempts](../educator/give-extra-quiz-attempts.md) and
[How to restart a learner's course](../educator/restart-a-learners-course.md).

A learner who passes sees a **Passed** badge beside **Attempts** on the quiz page.

## What educators see

Educators see **Attempts allowed** and **Waits after a failed attempt** when they preview the
quiz in the course outline.

Staff can give a learner extra attempts at a quiz with `max_attempts`, or end a retry wait early. See
[How to give a learner extra quiz attempts](../educator/give-extra-quiz-attempts.md).

On a learner's course page, the **Attempts** column under **Quiz results** shows the learner's
attempts used, a **No attempts left** badge when none are left, and when the next
attempt opens while a retry wait runs. The learner's attempt page shows the same standing. The
**Actions** column offers **Give extra attempts** on each quiz with an attempt limit that the
learner hasn't passed. The organisation switcher at the top of the sidebar names the educator's
organisation, here **Your Brand**.

![The Quiz results table with the Attempts column outlined, showing 3 of 3 used with No attempts left, and Give extra attempts in the Actions column.](../images/author-limit-quiz-attempts-01.png)

*As Amara Okafor, looking at Aisha Khan's course: each quiz shows the attempts used.*

A learner with no attempts left also gets a **No attempts left** at-risk badge, with the quiz's name in it,
under the course on the educator's **Learners** list. See
[How to review a quiz attempt](../educator/review-a-quiz-attempt.md).

## Result

Each learner sees their attempts used, and the learning system refuses any attempt past
the attempt limit or before a retry wait ends. The questions, the marking and the pass mark don't
change.

To remove a limit, remove its setting. The quiz goes back to no attempt limit or no wait.

## What happens next

Learners take the quiz, and wait or run out of attempts when they fail. See
[How to retake a quiz](../learner/retake-a-quiz.md).

## Related pages

- [How to retake a quiz](../learner/retake-a-quiz.md)
- [How to set a quiz time limit](set-a-quiz-time-limit.md)
- [About quiz attempt records](../reference/about-quiz-attempt-records.md)
- [About loading course content](../reference/about-loading-course-content.md)
- [Course author pages](index.md)
