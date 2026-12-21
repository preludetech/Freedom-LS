---
flow: quiz-disturbance
audience: author
part: 1 of 2
url_paths: []
source_files:
  - claude_plugins/fls-content/skills/content-types/resources/form-files.md
  - freedom_ls/form_engine/schema.py
  - freedom_ls/form_engine/enums.py
  - freedom_ls/content_engine/validate.py
  - freedom_ls/learner_progress/disturbance.py
  - freedom_ls/learner_interface/disturbance.py
  - freedom_ls/learner_interface/templates/learner_interface/course_form.html
  - freedom_ls/learner_interface/templates/learner_interface/course_form_page.html
  - freedom_ls/learner_interface/templates/learner_interface/partials/disturbance_note.html
  - freedom_ls/educator_interface/templates/educator_interface/panels/quiz_attempt_paper_region.html
  - docs/product/content-editing-workflow.md
  - docs/product/learner-experience.md
captured: 5186adb90
---

# How to end a quiz attempt when the learner leaves

Decide what happens to a quiz attempt when the learner walks away from it before they submit.

Part 1 of 2. Next: [How to review a disturbed quiz attempt](../educator/review-a-disturbed-quiz-attempt.md).

## Who this is for

Course author.

## Settings

The learning system calls this setting the quiz's disturbance rule. It works only on a quiz under
an [inactivity rule](set-an-inactivity-rule.md), because that rule is what notices the learner
has gone.

| Name | Type | Description | Required | Examples |
| --- | --- | --- | --- | --- |
| `disturbance` | `none`, `auto_fail` or `auto_mark` | What happens to an attempt the learner leaves without submitting. `auto_fail` ends it as a fail with a score of 0. `auto_mark` ends it and marks the answers saved so far. `none` leaves it open for the learner to come back to. Left out, it is `none` | No | `auto_fail`, `auto_mark` |
| `quiz_pass_percentage` | Whole number | The quiz's pass mark, as a percentage. `auto_fail` needs it above 0 | Yes, on every quiz | `50`, `80` |

## What counts as leaving

| Name | Type | Description |
| --- | --- | --- |
| `disturbance` | `none`, `auto_fail` or `auto_mark` | What happens to an attempt the learner leaves without submitting |

![Flowchart: the learner leaves an open attempt by signing out, by an automatic exit or by staying away past the timeout. none keeps the attempt open, auto_mark marks the saved answers, auto_fail fails it with a score of 0.](../images/author-set-quiz-disturbance-outcomes.drawio.svg)

*What each value does to an attempt the learner leaves.*

An attempt with `auto_fail` or `auto_mark` ends the moment the learner does one of these:

- **Signs out** while the attempt is open, from any page.
- **Is taken off the quiz** by the inactivity rule, after its warning runs out.
- **Stays away from the quiz** for longer than the inactivity rule's timeout, by leaving for
  another page or closing the browser.

The attempt ends even if the learner never comes back. Its end time is the moment they left, not
the moment someone next looks at it.

## Which value to choose

| Name | Type | Description |
| --- | --- | --- |
| `disturbance` | `none`, `auto_fail` or `auto_mark` | What happens to an attempt the learner leaves without submitting |

| Value | What happens | Choose it when |
| --- | --- | --- |
| `none` | The attempt stays open. The learner picks it up where they left off | Leaving the quiz is allowed, as on a practice quiz |
| `auto_mark` | The attempt ends and the saved answers are marked. Unanswered questions score nothing, so the learner may still pass | You want a learner's work counted, but not left open for days |
| `auto_fail` | The attempt ends as a fail with a score of 0, whatever was answered. Its marks are kept, but not counted | Your rules say an assessment must be sat in one go, without the learner stepping away |

An `auto_fail` or `auto_mark` attempt uses up one of the learner's attempts, like a submitted one.
On a quiz with an [attempt limit](limit-quiz-attempts.md), a failed attempt also starts the retry
wait.

Choose a timeout on the inactivity rule that leaves a learner time to reconnect after a dropped
connection. With `auto_fail`, a learner who loses their connection for longer than the timeout
fails the attempt.

An older setting, `submit_on_exit: true`, acts as `auto_mark` on a quiz under an inactivity rule.
Use `disturbance` instead. Setting `disturbance: none` beside it does not turn it off; remove
`submit_on_exit` to leave attempts open.

## What the setting leaves alone

- Answers not yet saved on the page the learner is on are lost, whichever value you choose. An
  answer is saved when the learner moves to the next page or leaves with **Leave and save**.
- A time limit on the quiz keeps running while the learner is away, and ends the attempt when it
  runs out.
- The rule does not apply while the course is paused for the learner.

## What is checked

| Name | Accepted values |
| --- | --- |
| `disturbance` | `none`, `auto_fail` or `auto_mark`. Only on a quiz. `auto_fail` or `auto_mark` only where an inactivity rule covers every place the quiz sits in a course, set on the quiz or on its course part |
| `quiz_pass_percentage` | Above 0 when `disturbance` is `auto_fail` |

A quiz placed straight under a course, with no course part, needs its own inactivity rule.

## What learners see

The quiz's start page tells the learner what happens if they leave.

![The Fire Safety Assessment start page. A notice is outlined: If you sign out, or leave this quiz for more than 2 minutes 30 seconds, your attempt ends and is failed with a score of 0.](../images/learner-leave-a-timed-quiz-08.png)

*As David Botha: an `auto_fail` quiz tells the learner to finish and submit before they leave.*

When the learner selects the close button to exit the quiz, the window that asks them to confirm
repeats the rule.

![The Leave the test? window: Come back within 2 minutes 30 seconds, or your attempt ends and is marked with the answers you have saved. Leave and save is outlined.](../images/learner-leave-a-timed-quiz-04.png)

*As David Botha: an `auto_mark` quiz says the saved answers will be marked.*

A learner who comes back sees the quiz's results page, which says how and when the attempt
ended.

![Quiz not passed. An outlined note reads: You were away from the quiz for more than 2 minutes 30 seconds, so it ended at 21 Dec 2026, 18:31. Your attempt was failed with a score of 0.](../images/learner-leave-a-timed-quiz-09.png)

*As David Botha: an auto-failed attempt shows no list of incorrect answers.*

## What educators see

The attempt's **Summary** shows why it ended, what made the learner leave and when.

![An attempt Summary with Completion reason Disturbance: failed, Triggered by Away from the quiz and Disturbed at 21 Dec 2026, 18:31.](../images/educator-review-a-disturbed-quiz-attempt-03.png)

*As Amara Okafor: the Summary of an auto-failed attempt.*

## Result

Learners see the rule on the quiz before they start. An attempt they leave ends as a fail or is
marked, and both the learner and educators can see how and when it ended.

To let learners leave a quiz and come back to it, remove `disturbance` or set it to `none`.

## What happens next

Learners sit the quiz with the rule in place. See
[How to take a quiz](../learner/take-a-quiz.md). Educators read the attempts that
ended this way. See [How to review a disturbed quiz attempt](../educator/review-a-disturbed-quiz-attempt.md).

## Related pages

- [How to set an inactivity rule](set-an-inactivity-rule.md)
- [How to limit quiz attempts](limit-quiz-attempts.md)
- [About quiz attempt records](../reference/about-quiz-attempt-records.md)
- [About loading course content](../reference/about-loading-course-content.md)
- [Course author pages](index.md)
