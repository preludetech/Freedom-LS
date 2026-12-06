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
  - freedom_ls/learner_interface/views.py
  - freedom_ls/learner_interface/templates/learner_interface/partials/attempt_decision.html
  - freedom_ls/educator_interface/panels/course/content_preview.py
  - freedom_ls/content_engine/validate.py
captured: e7c521331
---

# How to limit quiz attempts

Cap how many times a learner can sit a quiz, and make them wait after a failed attempt before
they try again.

Part 1 of 2. Next: [How to retake a quiz](../learner/retake-a-quiz.md).

## Who this is for

Course author. You need to be able to edit the course's content files and load them into the
learning system, or to hand them to the person who loads them.

## Before you start

- The quiz exists as a form folder: a `form.md` file and one numbered `.yaml` file per page.
- The form's `strategy` is `QUIZ`, with a `quiz_pass_percentage`. A wait follows a failed
  attempt, so the quiz needs a pass mark to fail against. Surveys and other forms can't limit
  attempts.

## What the settings mean

Two settings in the quiz's `form.md` control re-sits. Use either one, or both.

| Setting | What it does | When you leave it out |
| --- | --- | --- |
| `max_attempts` | The most attempts a learner can submit. A whole number from 0 to 32767. `0` means no limit | No limit. The learner can sit the quiz as often as they like |
| `retry_wait_minutes` | A list of waits in minutes, one per failed attempt. The first entry follows the first failure, the second entry the second failure, and so on. Each entry is a whole number from 1 to 525600 (one year) | No wait. The learner can try again straight after failing |

### When the list is shorter than the number of failures

The last entry repeats. With `retry_wait_minutes: [60, 120]`, a learner waits 60 minutes after
their first failure and 120 minutes after their second. After every later failure they wait
120 minutes again.

A list with one entry, such as `[30]`, gives the same wait after every failure.

### How the two settings work together

- **Only `max_attempts`.** The learner can try again at once after a failure, until the attempts
  run out.
- **Only `retry_wait_minutes`.** There is no cap. The learner waits after each failure, and can
  keep trying.
- **Both.** The learner waits after each failure until the last attempt is used. When the last
  allowed attempt fails, the learner sees **No attempts left**, not a wait.
- **Neither.** The quiz works as it always has: unlimited attempts, no waits, and the learner
  can sit it again after passing.

### What the learner sees

- **Attempts used and attempts left.** With `max_attempts` set, the quiz page and the result
  page show a line such as **Attempts: 1 of 3 used, 2 left.** Without a cap there is no count
  line.
- **No attempts left.** Once every allowed attempt is used without a pass, a warning reads
  **No attempts left. You have used all 3 attempts.** There is no button to try again.
- **A live countdown.** During a wait, the page reads **You can try again at** a time in the
  learner's own time zone, followed by the time left, such as **(in 1 min 0 s)**. The time left
  counts down each second. The **Try Again** or **Retry quiz** button is greyed out. At zero the
  line changes to **You can try again now.** and the button turns on without a reload.
- **No retake after a pass.** On a quiz with either setting, a learner who passes can't start
  another attempt. The quiz page reads **You passed this quiz, so it can't be retaken.**

### What the server enforces

The learning system checks the cap, the wait and the pass every time a learner starts an
attempt. A learner who types the quiz's start address, opens the quiz in a second tab or
changes the page in their browser is sent back to the quiz page, and no attempt is made. The
greyed-out button and the countdown only show what the server will allow.

### What counts, and what the settings leave alone

- An attempt counts once it is submitted. That includes an attempt a time limit ended, and one
  a quiz submitted when the learner left it. An attempt still open doesn't count.
- The wait runs from the moment the failed attempt was submitted.
- Counts belong to one place in one course. If the same quiz appears twice in a course, each
  place has its own count.
- Every attempt is kept as its own record. See
  [About quiz attempt records](../reference/about-quiz-attempt-records.md).
- Nobody can give a learner an extra attempt or reset their count from the learning system yet.
  Educators can't see a learner's attempts used, attempts left or next opening time either.
- The questions, the marking and the pass mark don't change.

## Steps

1. In the quiz's `form.md`, add `max_attempts`, `retry_wait_minutes` or both to the front
   matter, between the two `---` lines. This example allows 3 attempts, a 1-minute wait after
   the first failure and a 2-minute wait after the second.

   ```yaml
   ---
   content_type: FORM
   strategy: QUIZ
   title: Mid course Quiz
   quiz_show_incorrect: true
   quiz_pass_percentage: 80
   submit_on_exit: true
   max_attempts: 3
   retry_wait_minutes: [1, 2]
   ---
   ```

   The waits in this example are short so you can watch them end. A real assessment would use
   longer ones, such as `[60, 1440]` for an hour and then a day.

2. Check the content folder. Replace `<content folder>` with the folder that holds your
   courses.

   ```bash
   uv run python manage.py content_validate <content folder>
   ```

   The check stops with an error when a setting can't work as written:

   - either setting on a form that is not a quiz;
   - `max_attempts` below 0, above 32767, or not a whole number;
   - a wait of `0`, a negative number, a decimal or more than 525600;
   - an empty list, `retry_wait_minutes: []`.

   For example, an empty list gives:

   ```text
   Problem: Value error, retry_wait_minutes must not be an empty list; remove the key for no wait
   ```

   To have no wait, delete the `retry_wait_minutes` line.

3. Commit your changes, then load them. Replace `<content folder>` and `<site name>` with your
   own values.

   ```bash
   git commit -am "Limit attempts at the module quiz"
   uv run python manage.py content_save <content folder> <site name>
   ```

   The load refuses files that are not committed. A new file needs its ids written in first:
   run the load once with `--generate-uuids`, then commit the result.

## Result

The quiz page shows each learner's attempts used and left, and the server refuses any attempt
past the cap or before a wait ends. Educators see **Attempts allowed** and **Waits after a
failed attempt** when they preview the quiz in the course outline.

To remove a limit, delete its line, then commit and load again. The quiz goes back to no cap or
no wait.

## What happens next

Learners take the quiz, and wait or run out of attempts when they fail. See
[How to retake a quiz](../learner/retake-a-quiz.md).

## Related pages

- [How to retake a quiz](../learner/retake-a-quiz.md)
- [How to set a quiz time limit](set-a-quiz-time-limit.md)
- [About quiz attempt records](../reference/about-quiz-attempt-records.md)
- [Course author pages](index.md)
