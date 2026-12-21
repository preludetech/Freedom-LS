---
flow: quiz-pass-mark
audience: author
url_paths: []
source_files:
  - claude_plugins/fls-content/skills/content-types/resources/form-files.md
  - claude_plugins/fls-content/validate/schema.py
  - freedom_ls/form_engine/schema.py
  - freedom_ls/form_engine/models.py
  - freedom_ls/form_engine/queries.py
  - freedom_ls/learner_progress/attempts.py
  - freedom_ls/learner_interface/views.py
  - freedom_ls/learner_interface/utils.py
  - freedom_ls/learner_interface/templates/learner_interface/course_form_complete.html
  - freedom_ls/learner_interface/templates/learner_interface/partials/exam_score_ring.html
  - freedom_ls/educator_interface/panels/course/content_preview.py
  - freedom_ls/educator_interface/panels/learner/learner_course.py
  - freedom_ls/educator_interface/panels/learner/quiz_attempt.py
  - freedom_ls/reports/at_risk.py
  - freedom_ls/reports/templates/reports/partials/methodology.html
captured: 5186adb90
---

# How to set a quiz pass mark

Set the score a learner needs to pass a quiz, and see what learners get when they pass or fail.
The examples show two learners on the Complaint Handling Essentials course: Daniel Smit, who fails
its quiz, and Grace Mokoena, who passes it.

## Who this is for

Course author.

## Settings

| Name | Type | Description | Required | Examples |
| --- | --- | --- | --- | --- |
| `quiz_pass_percentage` | Whole number | The pass mark: the percentage of the quiz's marks a learner needs to pass. A score equal to the pass mark passes | Yes, on every quiz | `50`, `80` |

A learner's score is the marks they earned as a percentage of the quiz's total marks. With a pass
mark of `50`, a learner who gets 2 of 4 marks scores 50% and passes.

## What the pass mark decides

| Name | Type | Description |
| --- | --- | --- |
| `quiz_pass_percentage` | Whole number | The percentage a learner needs to pass |

- **Moving on.** A learner who fails can't open the course items after the quiz. The course
  outline marks the quiz **Needs retry** until they pass.
- **Finishing the course.** A course counts as complete only when every quiz in it is passed.
- **Retakes.** A failed attempt offers the learner another try. A pass ends the quiz when it
  also has an attempt limit or a retry wait. See
  [How to limit quiz attempts](limit-quiz-attempts.md).
- **Changes later.** Each attempt is judged against the pass mark the quiz has now. If you
  change the pass mark, earlier attempts keep their scores, but may change from failed to
  passed or back.

The pass mark leaves the questions, the marking and the scores alone.

Some values have a special effect:

| Pass mark | Effect |
| --- | --- |
| `0` | Every attempt passes, whatever the score |
| `100` | Only an attempt with every mark earned passes |

## A quiz with no pass mark

Every quiz you write in a content file needs a pass mark. A quiz saved before pass marks became
required can still have none. Quizzes cannot be set up or changed in the Admin Panel. Such a quiz gives a score and no verdict: no pass and no
fail.

- The learner sees their score, with **Quiz complete** in place of passed or not passed.
- Finishing an attempt is enough to move on, whatever the score.
- Educators see that no pass mark is set, such as **No pass mark** on an attempt's summary.

## What is checked

| Name | Accepted values |
| --- | --- |
| `quiz_pass_percentage` | A whole number from 0 to 100, on every quiz |

The setting is refused on a form that is not a quiz.

## What learners see

The results page opens when the learner submits an attempt. A learner below the pass mark sees
**Quiz not passed**, with the pass mark they needed and an invitation to try again. The learner's
organisation shows by logo and name above the course outline, here **Your Brand**.

![Results page for Complaint Handling Quiz reading Quiz not passed, You need 50% to pass, outlined, above a score of 0%, with Your Brand in the sidebar.](../images/author-set-a-quiz-pass-mark-01.png)

*As Daniel Smit: a score below the pass mark shows Quiz not passed.*

A learner at or above the pass mark sees **Quiz passed!** and can continue.

![Results page reading Quiz passed! Well done for completing Complaint Handling Quiz, outlined, above a score of 50% and 2 / 4 correct.](../images/author-set-a-quiz-pass-mark-02.png)

*As Grace Mokoena: a score of 50% passes a quiz whose pass mark is 50.*

A learner who sat a quiz with no pass mark sees **Quiz complete** and their score, with a line
that says there is no pass or fail.

![Results page for Warehouse Safety Check reading Quiz complete, the quiz has no pass mark so there is no pass or fail, outlined, above a score of 100%.](../images/author-set-a-quiz-pass-mark-03.png)

*As Grace Mokoena: a quiz with no pass mark shows the score and no verdict.*

## What educators see

Educators see the **Pass mark** when they preview the quiz in the course outline, and beside
each quiz on a learner's course page. A learner whose latest quiz attempt failed gets an at-risk
badge on the educator's **Learners** list. A quiz with no pass mark never raises it. See
[How to review a quiz attempt](../educator/review-a-quiz-attempt.md).

## Result

Each attempt at the quiz is passed or not passed against the pass mark, and learners must pass
to move on.

## Related pages

- [How to limit quiz attempts](limit-quiz-attempts.md)
- [How to set a quiz time limit](set-a-quiz-time-limit.md)
- [About quiz attempt records](../reference/about-quiz-attempt-records.md)
- [About loading course content](../reference/about-loading-course-content.md)
- [Course author pages](index.md)
