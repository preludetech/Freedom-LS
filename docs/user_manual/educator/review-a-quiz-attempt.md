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
captured: 03ce0df93
---

# How to review a quiz attempt

Open one of a learner's completed quiz attempts and read its score, why it ended, and the paper
the learner was served with their answers.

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
| **Score**, **Percentage** | The score recorded when the attempt ended. It is never recalculated, but a mark moderator can change a question's mark. The score then follows the moderated marks. |
| **System score** | The score the system recorded, before any mark moderator changed a mark. It shows only on a moderated attempt, which carries a **Moderated** label beside its title. |
| **Result** | **Passed** or **Failed**, comparing the recorded percentage with the quiz's pass mark today. **No pass mark** when the quiz has none. |
| **Started**, **Completed** | When the learner started the attempt and when it ended. |
| **Completion reason** | **Learner submitted** when the learner selected **Submit**. **Time ran out** when the quiz's time limit ended the attempt. **Disturbance: failed** or **Disturbance: marked** when the learner left a quiz set to end the attempt; see [How to review a disturbed quiz attempt](review-a-disturbed-quiz-attempt.md). |
| **Time limit** | The time limit that applied to this attempt. It shows only when the attempt had one. |
| **Pass mark (current setting)** | The quiz's pass mark as it is set now, which may differ from when the learner sat it. |
| **System result** | **Passed** or **Failed** on the system score. It shows only on a moderated attempt. |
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

A mark with **Moderated** beside it was changed by a mark moderator. The eye icon beside a
mark opens the question's mark details: the system mark, the moderated mark and the history of
changes.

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

   ![The quick view for QA Attempt Review Quiz A, attempt 2, showing Passed, 3/4 and 75%. The Open full page icon is outlined.](../images/educator-review-a-quiz-attempt-02.png)

   *As Educator: the quick view shows the result and times, but not the paper.*

## Read the attempt

3. On the attempt's page, read the score and result at the top and the **Summary** below.

   ![The attempt page. Its Summary, outlined, shows Started, Completed, Completion reason Learner submitted and Pass mark (current setting) 60%.](../images/educator-review-a-quiz-attempt-03.png)

   *As Educator: this attempt had no time limit, so the Summary has no Time limit row.*

4. Scroll to **Paper** and read each page in the order the learner was served it.

   ![The Paper section, outlined. Question 1 shows the learner's written answer and Not marked. Question 2 lists its options.](../images/educator-review-a-quiz-attempt-04.png)

   *As Educator with the Question bank viewer role: each option the learner chose is labelled Learner's answer.*

   Each question shows its version line, its number, its wording as the learner read it, and its
   ID in small grey type. Quote the ID when you ask a course author about a question. The eye icon
   beside a mark opens the question's mark details. Without the **Question bank viewer** role, the
   **Paper** reads "Question detail is hidden: you do not have permission to view questions."
   Ask an organisation admin to give you the role (see
   [How to give a staff role](give-a-staff-role.md)).

## Check how many attempts a learner has left

A course author can give a quiz an attempt limit (the most attempts a learner can submit) and a
retry wait (how long a learner waits after a failed attempt). The **Attempts** column under
**Quiz results** shows where the learner stands at each quiz:

| The cell shows | What it means |
| --- | --- |
| A number, such as **2** | The quiz has no attempt limit. The number is the attempts the learner has submitted. |
| **2 of 3 used** and **1 left** | The quiz has an attempt limit. The learner can try again. |
| **3 of 3 used** and a **No attempts left** badge | The learner has used every attempt without passing, and can't sit the quiz again unless they are given extra attempts. |
| **Next attempt opens** and a time | A retry wait is running after a failed attempt. The learner can start again at that time. |
| **1 of 1 used** with nothing under it | The learner passed, so what is left no longer matters. |

A learner with no attempts left at any quiz in a course also gets a **No attempts left** at-risk
badge under that course, on the **Learners** page and on a cohort's **Learners** tab. The other
at-risk badges, such as **Failed most recent quiz** and **No recorded activity**, show there too.

5. In the sidebar, select **Learners**. On the **Learners** page, find the learner with a **No
   attempts left** badge under a course. This example searches for **Asha**.

   ![The Learners page searched for Asha. Asha Spent's name is outlined; her course shows Failed most recent quiz and No attempts left badges.](../images/educator-review-a-quiz-attempt-05.png)

   *As Educator: the badges sit under the course they belong to.*

6. Open the attempt's quick view for one of that learner's quizzes (see [How to open a learner's quiz attempt](open-a-quiz-attempt.md)).

7. Beside the quick view, under **Quiz results**, read the **Attempts** column.

   ![Quiz results, outlined, beside the quick view of Spent quiz, attempt 3: Spent quiz 3 of 3 used, No attempts left; Waiting quiz 2 left, next attempt time.](../images/educator-review-a-quiz-attempt-07.png)

   *As Educator: each quiz with an attempt limit shows its attempts used and left, and a Give extra attempts button.*

8. Select the **Open full page** icon in the quick view of a quiz with an attempt limit. In the
   **Summary**, read **Attempts (current standing)** and **Next attempt opens**.

   ![The Summary of Spent quiz, attempt 3, outlined: Attempts (current standing) 3 of 3 used, no attempts left, and a Give extra attempts button.](../images/educator-review-a-quiz-attempt-08.png)

   *As Educator: the standing is the learner's now, whichever attempt you open.*

On a quiz with an attempt limit, staff who can change the learner's course registration see
**Give extra attempts** in the **Summary**, and under **Quiz results**: in the **Actions** column,
or at the bottom of the quiz's card while a quick view is open. It is offered until the learner
passes, and never on your own attempts. See
[How to give a learner extra quiz attempts](give-extra-quiz-attempts.md).

## Read a moderated attempt

A mark moderator can award or remove the mark for one question, giving a reason. The learner is
notified when that turns a pass into a fail or a fail into a pass. To change a mark yourself, see
[How to moderate a quiz mark](moderate-a-quiz-mark.md).

9. Open the moderated attempt's quick view (see [How to open a learner's quiz attempt](open-a-quiz-attempt.md)).

10. In the quick view, select the **Open full page** icon. At the top, read the **Score**,
    **Result** and **System score**. In the **Summary**, read **System result**.

    ![A moderated attempt with a Moderated label. Score 4/5, Percentage 80%, Result Passed and System score 3/5 are outlined.](../images/educator-review-a-quiz-attempt-10.png)

    *As Educator: the moderated result counts; the system's stays beside it.*

11. Under **Paper**, find a mark with **Moderated** beside it, and select the eye icon after it.

    ![Question 4 of the paper, Marked correct with a Moderated label. The eye icon after the mark is outlined.](../images/educator-review-a-quiz-attempt-11.png)

    *As Educator: the learner chose Mayday, and the mark was changed to correct.*

12. In the quick view, read the **System mark**, the **Moderated mark** and the **History**. Each
    change lists who made it, when, and their reason.

    ![The Question 4 quick view: System mark Marked incorrect, Moderated mark Marked correct, and a History entry with a name, time and reason.](../images/educator-review-a-quiz-attempt-12.png)

    *As Educator with the Mark moderator role: a Remove mark button changes the mark again.*

    A later change replaces an earlier one, which the history keeps as **Superseded**. Each
    change is recorded in the **Audit log** and on the learner's **History** tab.

## Check which version of a question the learner answered

When a course author edits a question, the attempt keeps the version the learner answered. The
version line above each question in the **Paper** (step 4) tells you whether the question has
changed since. See the labels under [What the attempt shows](#what-the-attempt-shows). Quote the
commit on the line when you ask a course author which edit a version came from.

## Result

You see the attempt's recorded score, its result against today's pass mark, why it ended, and,
with the **Question bank viewer** role, the paper as the learner was served it, with the version
of each question they answered. On a quiz with an
attempt limit, you also see how many attempts the learner has left, and when the next one opens.
On a moderated attempt, you see the moderated result, the system's result and every mark change.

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
