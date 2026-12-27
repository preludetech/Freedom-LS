---
flow: review-a-quiz-attempt
audience: educator
url_paths:
  - /educator/organisations/<id>/learners
  - /educator/organisations/<id>/learners/<id>/__tabs/courses
  - /educator/organisations/<id>/learner-courses/<id>
  - /educator/organisations/<id>/quiz-attempts/<id>
source_files:
  - freedom_ls/educator_interface/panels/learner/quiz_attempt.py
  - freedom_ls/educator_interface/panels/learner/learner_course.py
  - freedom_ls/educator_interface/panels/learner/data_tables.py
  - freedom_ls/educator_interface/panels/learner/panels.py
  - freedom_ls/educator_interface/panels/learner/extra_attempts_actions.py
  - freedom_ls/educator_interface/panels/common/question_detail.py
  - freedom_ls/educator_interface/panels/common/attempt_status.py
  - freedom_ls/educator_interface/panels/common/badges.py
  - freedom_ls/educator_interface/templates/educator_interface/data-table-cells/learner_courses.html
  - freedom_ls/educator_interface/templates/educator_interface/panels/learner_courses.html
  - freedom_ls/educator_interface/templates/educator_interface/partials/learner_course_quiz_attempts.html
  - freedom_ls/educator_interface/templates/educator_interface/partials/learner_course_quiz_actions.html
  - freedom_ls/educator_interface/templates/educator_interface/partials/attempt_status_lines.html
  - freedom_ls/educator_interface/templates/educator_interface/quick_views/quiz_attempt.html
  - freedom_ls/educator_interface/templates/educator_interface/quick_views/quiz_attempt_question.html
  - freedom_ls/educator_interface/templates/educator_interface/panels/quiz_attempt_paper_region.html
  - freedom_ls/educator_interface/templates/educator_interface/partials/quiz_attempt_verdict.html
  - freedom_ls/educator_interface/templates/educator_interface/partials/quiz_attempt_version.html
  - freedom_ls/learner_progress/mark_moderation.py
  - freedom_ls/learner_progress/attempts.py
  - freedom_ls/form_engine/enums.py
  - freedom_ls/form_engine/models.py
  - freedom_ls/reports/at_risk.py
  - freedom_ls/base_roles/roles.py
  - freedom_ls/learner_management/capabilities.py
  - freedom_ls/learner_management/queries.py
  - freedom_ls/learner_management/role_assignment.py
captured: d4da4f9ac
---

# How to review a quiz attempt

Open one of a learner's completed quiz attempts and read its score, why it ended, and the paper
the learner was served with their answers. This example signs in as Amara Okafor, an organisation
admin at Your Brand, and reviews Lerato Mokoena's second attempt at Instruments and
Pre-flight Checks.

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
says what each role covers. The review is read-only for everyone except a mark moderator, who can
change a mark one question at a time. The questions, options and correct answers show only to
holders of the **Question bank viewer** role, and to a mark moderator or a content maintainer,
whose roles include it.

## What the attempt shows

| Part | What it tells you |
| --- | --- |
| **Score**, **Percentage** | The score recorded when the attempt ended. It is never recalculated, but a mark moderator can change a question's mark; see [How to moderate a quiz mark](moderate-a-quiz-mark.md). |
| **Result** | **Passed** or **Failed**, comparing the recorded percentage with the quiz's pass mark today. **No pass mark** when the quiz has none. |
| **Started**, **Completed** | When the learner started the attempt and when it ended. |
| **Completion reason** | **Learner submitted** when the learner selected **Submit**. **Time ran out** when the quiz's time limit ended the attempt. **Disturbance: failed** or **Disturbance: marked** when the learner left a quiz set to end the attempt; see [How to review a disturbed quiz attempt](review-a-disturbed-quiz-attempt.md). |
| **Time limit** | The time limit that applied to this attempt. It shows only when the attempt had one. |
| **Pass mark** | The quiz's pass mark as it is set now. When it was different as the attempt ended, both show, such as "50%. It was 70% when this attempt was completed." **No pass mark** when the quiz has none. |
| **Attempts used** | How many attempts the learner has used by now, not when they sat this attempt, such as "1 of 2" or "2 of 2, no attempts left". It shows only on a quiz with an attempt limit. |
| **Next attempt opens** | When the learner can start their next attempt, while a retry wait after a failed attempt runs. |
| **Paper** | Every page in the order this learner was served it, with their answers and a mark per question. |

**Pass mark** matters because the result follows the pass mark set now. If a course author raises
the pass mark, an attempt that passed can show **Failed**, while its score stays the same. Attempts
completed before the learning system recorded this show only the pass mark set now.

Each question in the **Paper** ends with one of these marks:

- **Marked correct** or **Marked incorrect**. The answer is marked against the question's
  correct answers as they are today.
- **Not marked**. The question has no correct answer, such as a written answer.
- **Did not answer**. The learner left the question blank.

A badge above a question means the question has changed since the learner answered it:

| Badge | What it means |
| --- | --- |
| **Changed since this attempt** | The question has been revised since. The paper still shows the wording the learner answered. |
| **Retired** | The question has been withdrawn from the course. |

A question with no badge has no change to report.

The clipboard icon beside a mark opens the question's mark details.

An option marked **Added after this attempt** was not on the learner's paper, but today's
marking counts it.

A note at the top of the **Paper** shows when there is something to know before you read the
marks. See [Read the note above the paper](#read-the-note-above-the-paper).

For everything an attempt keeps, see
[About quiz attempt records](../reference/about-quiz-attempt-records.md).

## Open an attempt

1. Open the attempt's quick view (see [How to open a learner's quiz attempt](open-a-quiz-attempt.md)).

2. In the quick view, read the result, score, percentage and pass mark. To see the paper, select
   the **Open full page** icon at the top of the quick view.

   ![The quick view for Instruments and Pre-flight Checks, attempt 2, showing Passed, 3/4 and 75%. The Open full page icon is outlined.](../images/educator-review-a-quiz-attempt-02.png)

   *As Amara Okafor: the quick view shows the result and times, but not the paper.*

   On a phone: the quick view opens from the bottom of the screen. The **Open full page** icon
   sits at its top right, beside the cross that closes it.

   ![The quick view on a phone, covering the lower part of the screen. The Open full page icon is outlined.](../images/educator-review-a-quiz-attempt-02-phone.png)

   *As Amara Okafor, on a phone: the quick view holds the same figures as on a larger screen.*

## Read the attempt

3. On the attempt's page, read the score and result at the top and the **Summary** below.

   ![The attempt page, with Score 3/4, Percentage 75% and Result Passed. The outlined Summary shows the times, Learner submitted and a 60% pass mark.](../images/educator-review-a-quiz-attempt-03.png)

   *As Amara Okafor: this attempt had no time limit, so the Summary has no Time limit row.*

4. Scroll to **Paper** and read each page in the order the learner was served it.

   ![The Paper, outlined. Question 2, What does VFR stand for?, shows the learner's correct answer and the mark Marked correct.](../images/educator-review-a-quiz-attempt-04.png)

   *As Amara Okafor: each option the learner chose is labelled Learner's answer, and the correct one Correct answer.*

   Each question shows its number and its wording as the learner read it. The
   clipboard icon beside a mark opens the question's mark details. Without the **Question bank viewer**
   role, the **Paper** reads "Question detail is hidden: you do not have permission to view questions."
   Ask an organisation admin to give you the role (see
   [How to give a staff role](give-a-staff-role.md)).

To see how many attempts a learner has used at each quiz, or to give them more, see
[How to give a learner extra quiz attempts](give-extra-quiz-attempts.md). To change a mark, see
[How to moderate a quiz mark](moderate-a-quiz-mark.md).

## Check whether a question has changed

When a course author edits a question, the attempt keeps the version the learner answered.

5. In the **Paper**, look for a badge above the question. **Changed since this attempt** means the
   question reads differently now.

   ![Question 2 on Lerato's Radio Procedures attempt. The badge Changed since this attempt, above the question, is outlined.](../images/educator-review-a-quiz-attempt-05.png)

   *As Amara Okafor: question 1 has no badge, so only question 2 has changed.*

   To read the question as it is now, open the quiz in the course's content. See
   [How to view quiz questions](view-quiz-questions.md).

## Read the note above the paper

6. When a note shows at the top of the **Paper**, read it before the marks. Select **Details**, when
   it shows, to read what else applies to this attempt.

   ![The Paper of a Weather for Pilots attempt. The note The order this learner saw was not recorded, with Details open, is outlined.](../images/educator-review-a-quiz-attempt-06.png)

   *As Amara Okafor: this attempt is older than the record of question order.*

One note shows at a time, the most serious first. The others move under **Details**.

| Note | What it means for you |
| --- | --- |
| "Failed because of a disturbance. These marks are not counted." | The score is 0, whatever the marks say. See [How to review a disturbed quiz attempt](review-a-disturbed-quiz-attempt.md). |
| "This quiz changed after the attempt was marked. The score was not recalculated, but the marks below use the current answers." | The marks may not add up to the score. The score is the one that counts. |
| "Parts of this attempt were later removed from the quiz and are not shown." | The paper is shorter than the one the learner sat. |
| "The order this learner saw was not recorded. The paper follows the quiz's current order." | The learner may have seen the questions in another order. |

## Result

You see the attempt's recorded score, its result against today's pass mark, why it ended, and,
with the **Question bank viewer** role, the paper as the learner was served it, with a badge on
each question that has changed since. On a quiz with an attempt limit, the **Summary** also shows how
many attempts the learner has used, and when the next one opens.

Each time you open the paper, the **Audit log** records it, and the learner's **History** tab
shows that you reviewed their attempt. Select **Back to** and the course name at the top of the
page to return to the learner's course.

The learner's signed declaration is not shown here. An administrator finds it in the Django
admin.

## Related pages

- [How to open a learner's quiz attempt](open-a-quiz-attempt.md)
- [About quiz attempt records](../reference/about-quiz-attempt-records.md)
- [About educator roles](../reference/about-educator-roles.md)
- [How to moderate a quiz mark](moderate-a-quiz-mark.md)
- [How to review a disturbed quiz attempt](review-a-disturbed-quiz-attempt.md)
