---
flow: quiz-disturbance
audience: educator
part: 2 of 2
url_paths:
  - /educator/organisations/<id>/learners
  - /educator/organisations/<id>/learners/<id>/__tabs/courses
  - /educator/organisations/<id>/learner-courses/<id>
  - /educator/organisations/<id>/quiz-attempts/<id>
source_files:
  - freedom_ls/educator_interface/panels/learner/learner_course.py
  - freedom_ls/educator_interface/panels/learner/quiz_attempt.py
  - freedom_ls/educator_interface/panels/common/attempt_status.py
  - freedom_ls/educator_interface/panels/learner/extra_attempts_actions.py
  - freedom_ls/educator_interface/templates/educator_interface/partials/learner_course_quiz_actions.html
  - freedom_ls/educator_interface/templates/educator_interface/panels/learner_courses.html
  - freedom_ls/educator_interface/templates/educator_interface/partials/learner_course_quiz_attempts.html
  - freedom_ls/educator_interface/templates/educator_interface/partials/attempt_status_lines.html
  - freedom_ls/educator_interface/templates/educator_interface/quick_views/quiz_attempt.html
  - freedom_ls/educator_interface/templates/educator_interface/panels/quiz_attempt_paper_region.html
  - freedom_ls/educator_interface/templates/educator_interface/partials/quiz_attempt_version.html
  - freedom_ls/base/templates/cotton/datetime.html
  - freedom_ls/form_engine/enums.py
  - freedom_ls/learner_progress/disturbance.py
  - freedom_ls/role_based_permissions/roles.py
  - freedom_ls/learner_management/capabilities.py
  - freedom_ls/learner_management/queries.py
captured: 049c2a7bd
---

# How to review a disturbed quiz attempt

Read why a learner's quiz attempt ended when they left it, what made them leave, and when. This
example signs in as Amara Okafor, an administrator at Your Brand, and reads David Botha's attempts
on the Timed Quiz Practice course.

Part 2 of 2. Previous: [How to end a quiz attempt when the learner leaves](../author/set-quiz-disturbance.md).

## Who this is for

Educator.

## Who can do this

| Role | Can do this |
| --- | --- |
| Site admin | Yes |
| Organisation admin | Yes |
| Cohort admin | Yes, on learners in cohorts they hold |
| Cohort viewer | Yes, on learners in cohorts they hold |
| Organisation staff viewer | No |
| Organisation staff and roles viewer | No |
| Question bank viewer | Yes, with another role that opens a learner's attempt |
| Mark moderator | Yes |
| Content maintainer | Yes, with another role that opens a learner's attempt |

The table shows the standard roles. [About educator roles](../reference/about-educator-roles.md)
says what each role covers. The questions and answers on the **Paper** show only to holders of the
**Question bank viewer** role, and to a mark moderator or a content maintainer, whose roles
include it.

## Before you start

- [How to review a quiz attempt](review-a-quiz-attempt.md), for opening an attempt and reading
  the rest of it

## What a disturbed attempt shows

A course author can set a quiz to end an attempt the learner leaves without submitting. See
[How to end a quiz attempt when the learner leaves](../author/set-quiz-disturbance.md). An attempt
ended that way shows three extra rows in its **Summary**:

| Row | What it tells you |
| --- | --- |
| **Completion reason** | **Disturbance: failed** when the attempt was failed with a score of 0. **Disturbance: marked** when the answers saved by then were marked |
| **Triggered by** | **Signed out** when the learner signed out. **No activity (auto exit)** when the inactivity rule took them off the quiz. **Away from the quiz** when they stayed away for longer than the rule's timeout |
| **Disturbed at** | When the learner left. For **Away from the quiz**, that is when the timeout ran out after their last activity |

On a **Disturbance: failed** attempt, the **Paper** still shows the learner's answers and a mark
for each question, under the note "Failed because of a disturbance. These marks are not counted."
The score is 0, whatever the marks say.

An attempt's times show in your own time zone. The learner sees the same times in theirs, so the
two can read differently.

## Open the attempt

A disturbed attempt is listed like any other, with its score and result.

1. Open the attempt's quick view for an attempt the learner left (see [How to open a learner's quiz attempt](open-a-quiz-attempt.md)).

2. In the quick view, select the **Open full page** icon at the top. Your organisation's logo
   and name show under **Organisation** in the sidebar.

   ![The quick view for Fire Safety Assessment, attempt 1: Failed, 0/2, 0%. The Open full page icon is outlined.](../images/educator-review-a-disturbed-quiz-attempt-02.png)

   *As Amara Okafor: the quick view shows the result and times, but not why the attempt ended.*

   On a phone: the quick view opens as a sheet from the bottom of the screen. The **Open full
   page** icon sits at its top right, beside the close button.

   ![The quick view as a sheet at the bottom of a phone screen. The Open full page icon is outlined.](../images/educator-review-a-disturbed-quiz-attempt-02-phone.png)

   *As Amara Okafor, on a phone: the learner's course page stays above the sheet.*

## Read why it ended

3. On the attempt's page, read **Completion reason**, **Triggered by** and **Disturbed at** in
   the **Summary**.

   ![The Summary, outlined: Completion reason Disturbance: failed, Triggered by Away from the quiz, Disturbed at 23 Dec 2026, 20:51, and the attempt standing.](../images/educator-review-a-disturbed-quiz-attempt-03.png)

   *As Amara Okafor: David stayed away from the quiz past the timeout, and the attempt failed.*

   A disturbed attempt uses one of the learner's attempts, like a submitted one. On a quiz with
   an attempt limit (the most attempts a learner can submit), staff who can change the learner's
   course registration see **Give extra attempts** in the **Summary**, and in the **Actions**
   column of **Quiz results**. It is offered until the learner passes, and never on your own
   attempts. See
   [About quiz attempt records](../reference/about-quiz-attempt-records.md).

4. Scroll to **Paper**. On a failed attempt, read the note at the top before the marks. The
   line above each question names the version the learner answered; see
   [Check which version of a question the learner answered](review-a-quiz-attempt.md#check-which-version-of-a-question-the-learner-answered).

   ![The Paper section. The note Failed because of a disturbance. These marks are not counted. is outlined, above question 1 marked correct.](../images/educator-review-a-disturbed-quiz-attempt-04.png)

   *As Amara Okafor: question 1 is marked correct, but the score stays 0.*

5. Open the attempt's quick view for an attempt that was marked (see [How to open a learner's quiz attempt](open-a-quiz-attempt.md)).

6. In the quick view, select the **Open full page** icon. The attempt's **Summary** shows
   **Disturbance: marked**.

   ![The Summary of Manual Handling Assessment, attempt 1, outlined: Completion reason Disturbance: marked, Triggered by Signed out, Disturbed at 23 Dec 2026, 20:43.](../images/educator-review-a-disturbed-quiz-attempt-06.png)

   *As Amara Okafor: David signed out, and the answers saved by then were marked.*

## Result

You can tell an attempt the learner left from one they submitted, see how they left and when,
and tell a failed attempt's uncounted marks from its score.

## Related pages

- [How to open a learner's quiz attempt](open-a-quiz-attempt.md)
- [How to review a quiz attempt](review-a-quiz-attempt.md)
- [About quiz attempt records](../reference/about-quiz-attempt-records.md)
- [About educator roles](../reference/about-educator-roles.md)
- [How to moderate a quiz mark](moderate-a-quiz-mark.md)
