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
  - freedom_ls/role_based_permissions/roles.py
  - freedom_ls/learner_management/capabilities.py
  - freedom_ls/learner_management/queries.py
  - freedom_ls/learner_management/role_assignment.py
captured: a2d725229
---

# How to review a quiz attempt

Open one of a learner's completed quiz attempts and read its score, why it ended, and the paper
the learner was served with their answers. This example signs in as Amara Okafor, an organisation
admin at Your Brand, and reviews Claire Dubois's first attempt at the Mid course Quiz.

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

The table shows the standard roles. [About educator roles](../reference/about-educator-roles.md)
says what each role covers. The review is read-only for everyone except a mark moderator, who can
change a mark one question at a time. The questions, options and correct answers show only to
holders of the **Question bank viewer** role, and to a mark moderator, whose role includes it.

## What the attempt shows

| Part | What it tells you |
| --- | --- |
| **Score**, **Percentage** | The score recorded when the attempt ended. It is never recalculated, but a mark moderator can change a question's mark; see [How to moderate a quiz mark](moderate-a-quiz-mark.md). |
| **Result** | **Passed** or **Failed**, comparing the recorded percentage with the quiz's pass mark today. **No pass mark** when the quiz has none. |
| **Started**, **Completed** | When the learner started the attempt and when it ended. |
| **Completion reason** | **Learner submitted** when the learner selected **Submit**. **Time ran out** when the quiz's time limit ended the attempt. **Disturbance: failed** or **Disturbance: marked** when the learner left a quiz set to end the attempt; see [How to review a disturbed quiz attempt](review-a-disturbed-quiz-attempt.md). |
| **Time limit** | The time limit that applied to this attempt. It shows only when the attempt had one. |
| **Pass mark (current setting)** | The quiz's pass mark as it is set now, which may differ from when the learner sat it. |
| **Attempts (current standing)** | How many attempts the learner has used and how many are left now, not when they sat this attempt. It shows only on a quiz with an attempt limit. |
| **Next attempt opens** | When the learner can start their next attempt, while a retry wait after a failed attempt runs. |
| **Paper** | Every page in the order this learner was served it, with their answers and a mark per question. |

**Pass mark (current setting)** matters because the result follows it. If a course author raises
the pass mark, an attempt that passed can show **Failed**, while its score stays the same.

Each question in the **Paper** ends with one of these marks:

- **Marked correct** or **Marked incorrect**. The answer is marked against the question's
  correct answers as they are today.
- **Not marked**. The question has no correct answer, such as a written answer.
- **Did not answer**. The learner left the question blank.

Above each question, a version line says which version of the question the learner answered,
when that version was saved and the commit it came from. Its label reads:

| Label | What it means |
| --- | --- |
| **Version 1 · Current** | The learner answered the question as it reads now. |
| **Version 1 · Superseded (latest is 2)** | The question has been revised since. The paper still shows the wording the learner answered. |
| **Version 1 · Retired** | The question has been withdrawn from the course, whichever version the learner answered. |
| **Version not recorded** | Nothing records which version the learner was given, such as a question left blank on an attempt made before the learning system kept papers. |

The eye icon beside a mark opens the question's mark details.

An option marked **Added after this attempt** was not on the learner's paper, but today's
marking counts it. A note at the top of the **Paper** says when the quiz has changed since the
score was recorded, when served questions have been deleted, or when the attempt predates the
record of the served order.

For everything an attempt keeps, see
[About quiz attempt records](../reference/about-quiz-attempt-records.md).

## Open an attempt

1. Open the attempt's quick view (see [How to open a learner's quiz attempt](open-a-quiz-attempt.md)).

2. In the quick view, read the result, score, percentage and pass mark. To see the paper, select
   the **Open full page** icon at the top of the quick view.

   ![The quick view for Mid course Quiz, attempt 1, showing Failed, 4/6 and 67%. The Open full page icon is outlined.](../images/educator-review-a-quiz-attempt-02.png)

   *As Amara Okafor: the quick view shows the result and times, but not the paper.*

   On a phone: the quick view opens from the bottom of the screen. The **Open full page** icon
   sits at its top right, beside the cross that closes it.

   ![The quick view on a phone, covering the lower part of the screen. The Open full page icon is outlined.](../images/educator-review-a-quiz-attempt-02-phone.png)

   *As Amara Okafor, on a phone: the quick view holds the same figures as on a larger screen.*

## Read the attempt

3. On the attempt's page, read the score and result at the top and the **Summary** below.

   ![The attempt page, with Score 4/6, Percentage 67% and Result Failed at the top. The Summary, outlined, shows Started, Completed, Completion reason Learner submitted, Pass mark (current setting) 80% and Attempts (current standing) 1 of 3 used, 2 left.](../images/educator-review-a-quiz-attempt-03.png)

   *As Amara Okafor: this attempt had no time limit, so the Summary has no Time limit row.*

4. Scroll to **Paper** and read each page in the order the learner was served it.

   ![The Paper section, outlined. Question 1, What does a METAR report?, has the version line Version 2, Current, and shows the learner's answer, the correct answer and Marked correct.](../images/educator-review-a-quiz-attempt-04.png)

   *As Amara Okafor: each option the learner chose is labelled Learner's answer, and the correct one Correct answer.*

   Each question shows its version line, its number, its wording as the learner read it, and its
   ID in small grey type. Quote the ID when you ask a course author about a question. The eye icon
   beside a mark opens the question's mark details. Without the **Question bank viewer** role, the
   **Paper** reads "Question detail is hidden: you do not have permission to view questions."
   Ask an organisation admin to give you the role (see
   [How to give a staff role](give-a-staff-role.md)).

To see how many attempts a learner has left at each quiz, or to give them more, see
[How to give a learner extra quiz attempts](give-extra-quiz-attempts.md). To change a mark, see
[How to moderate a quiz mark](moderate-a-quiz-mark.md).

## Check which version of a question the learner answered

When a course author edits a question, the attempt keeps the version the learner answered. The
version line above each question in the **Paper** (step 4) tells you whether the question has
changed since. See the labels under [What the attempt shows](#what-the-attempt-shows). Quote the
commit on the line when you ask a course author which edit a version came from.

## Result

You see the attempt's recorded score, its result against today's pass mark, why it ended, and,
with the **Question bank viewer** role, the paper as the learner was served it, with the version
of each question they answered. On a quiz with an attempt limit, the **Summary** also shows how
many attempts the learner has left, and when the next one opens.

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
