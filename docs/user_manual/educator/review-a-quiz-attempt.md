---
flow: review-a-quiz-attempt
audience: educator
url_paths:
  - /
  - /educator/organisations/<id>/dashboard
  - /educator/organisations/<id>/learners
  - /educator/organisations/<id>/learners/<id>
  - /educator/organisations/<id>/learners/<id>/__tabs/courses
  - /educator/organisations/<id>/learner-courses/<id>
  - /educator/organisations/<id>/quiz-attempts/<id>
source_files:
  - freedom_ls/educator_interface/panels/learner/instance_view.py
  - freedom_ls/educator_interface/panels/learner/panels.py
  - freedom_ls/educator_interface/panels/learner/data_tables.py
  - freedom_ls/educator_interface/panels/learner/learner_course.py
  - freedom_ls/educator_interface/panels/learner/quiz_attempt.py
  - freedom_ls/educator_interface/panels/common/question_detail.py
  - freedom_ls/educator_interface/panels/common/attempt_status.py
  - freedom_ls/educator_interface/templates/educator_interface/data-table-cells/learner_courses.html
  - freedom_ls/educator_interface/templates/educator_interface/panels/learner_courses.html
  - freedom_ls/educator_interface/templates/educator_interface/partials/learner_course_quiz_title.html
  - freedom_ls/educator_interface/templates/educator_interface/partials/learner_course_quiz_latest.html
  - freedom_ls/educator_interface/templates/educator_interface/partials/learner_course_quiz_attempts.html
  - freedom_ls/educator_interface/templates/educator_interface/partials/attempt_status_lines.html
  - freedom_ls/educator_interface/templates/educator_interface/quick_views/quiz_attempt.html
  - freedom_ls/educator_interface/templates/educator_interface/panels/quiz_attempt_paper_region.html
  - freedom_ls/educator_interface/templates/educator_interface/partials/quiz_attempt_verdict.html
  - freedom_ls/form_engine/templates/form_engine/answers/question.html
  - freedom_ls/form_engine/templates/form_engine/answers/options.html
  - freedom_ls/form_engine/enums.py
  - freedom_ls/form_engine/models.py
  - freedom_ls/form_engine/queries.py
  - freedom_ls/reports/gather.py
  - freedom_ls/reports/at_risk.py
  - freedom_ls/learner_progress/attempts.py
  - freedom_ls/learner_management/capabilities.py
  - freedom_ls/role_based_permissions/roles.py
  - freedom_ls/base/templates/partials/header_bar_user_menu.html
captured: 5c54d2db7
---

# How to review a quiz attempt

Open one of a learner's completed quiz attempts and read its score, why it ended, and the paper
the learner was served with their answers.

## Who this is for

Educator. You can review the attempts of any learner you can see in the educator interface. The
review is read-only. Nothing on it changes the attempt or its score.

The questions, options and correct answers show only to staff with the **Question bank
viewer** role. Without it you still see the score, the result and the **Summary**, but the
**Paper** section reads "Question detail is hidden: you do not have permission to view
questions." See [About educator roles](../reference/about-educator-roles.md).

A superuser sees the paper without the role. An organisation admin gives the role, as in
[How to give access to quiz questions](give-access-to-quiz-questions.md).

## What the attempt shows

| Part | What it tells you |
| --- | --- |
| **Score**, **Percentage** | The score recorded when the attempt ended. It is never recalculated. |
| **Result** | **Passed** or **Failed**, comparing the recorded percentage with the quiz's pass mark today. **No pass mark** when the quiz has none. |
| **Started**, **Completed** | When the learner started the attempt and when it ended. |
| **Completion reason** | **Learner submitted** when the learner selected **Submit**. **Time ran out** when the quiz's time limit ended the attempt. |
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

An option marked **Added after this attempt** was not on the learner's paper, but today's
marking counts it. A note at the top of the **Paper** says when the quiz has changed since the
score was recorded, when served questions have been deleted, or when the attempt predates the
record of the served order.

For everything an attempt keeps, see
[About quiz attempt records](../reference/about-quiz-attempt-records.md).

## Open an attempt

1. On any page, select your initials at the top right. The user menu opens.

   ![The Dashboard page. The circle with the initials DA at the top right of the header is outlined.](../images/educator-review-a-quiz-attempt-01.png)

   *As Educator: your initials sit beside the speech bubble and bell icons.*

2. In the user menu, select **Educator Interface**. The educator **Dashboard** opens.

   ![The user menu with Account, Educator Interface, Admin Panel and Sign Out. Educator Interface is outlined.](../images/educator-review-a-quiz-attempt-02.png)

   *As Educator: the menu shows Educator Interface only to staff with an educator role.*

3. In the sidebar, select **Learners**.

   ![The educator Dashboard. Learners in the sidebar under Teaching is outlined.](../images/educator-review-a-quiz-attempt-03.png)

   *As Educator: Learners sits between Cohorts and Courses.*

4. On the **Learners** page, select the learner's name. To find them in a long list, type their
   name in **Search** first. The eye icon beside the name opens the learner's quick view instead.

   ![The Learners page filtered by the search Lerato. The name Lerato Mokoena is outlined.](../images/educator-review-a-quiz-attempt-04.png)

   *As Educator: each row shows the learner's courses, their progress and any at-risk badges.*

5. On the learner's page, select the **Courses** tab.

   ![Lerato Mokoena's page with the tabs Overview, Courses, Messages, Settings and History. The Courses tab is outlined.](../images/educator-review-a-quiz-attempt-05.png)

   *As Educator: the tabs sit under the learner's name.*

6. On the **Courses** tab, select the course name. The eye icon beside it opens a quick view
   instead.

   ![The Courses tab with one course, QA Attempt Review Course. The course name is outlined.](../images/educator-review-a-quiz-attempt-06.png)

   *As Educator: the course shows its status, progress and the last item completed.*

7. Under **Quiz results**, select the arrow beside the quiz's name. Its attempts open beneath it.

   ![The Quiz results table listing four quizzes. The arrow beside QA Attempt Review Quiz A is outlined.](../images/educator-review-a-quiz-attempt-07.png)

   *As Educator: each quiz shows its number of attempts, best and latest scores, pass mark and result.*

8. Select the attempt you want, such as **Attempt 2**. A quick view opens beside the table.

   ![Quiz A opened to show Attempt 1, Attempt 2 and Attempt 3 with their scores and results. Attempt 2 is outlined.](../images/educator-review-a-quiz-attempt-08.png)

   *As Educator: each attempt row shows its percentage, score, date and result.*

## Read the attempt

9. In the quick view, read the result, score, percentage and pass mark. To see the paper, select
   the **Open full page** icon at the top of the quick view.

   ![The quick view for QA Attempt Review Quiz A, attempt 2, showing Passed, 3/4 and 75%. The Open full page icon is outlined.](../images/educator-review-a-quiz-attempt-09.png)

   *As Educator: the quick view shows the result and times, but not the paper.*

10. On the attempt's page, read the score and result at the top and the **Summary** below.

    ![The attempt page. Its Summary, outlined, shows Started, Completed, Completion reason Learner submitted and Pass mark (current setting) 60%.](../images/educator-review-a-quiz-attempt-10.png)

    *As Educator: this attempt had no time limit, so the Summary has no Time limit row.*

11. Scroll to **Paper** and read each page in the order the learner was served it.

    ![The Paper section over two pages. Each question shows the learner's answer, the correct answer and a mark such as Marked correct.](../images/educator-review-a-quiz-attempt-11.png)

    *As Educator with the Question bank viewer role: each option the learner chose is labelled Learner's answer.*

    Each question shows its number, its wording as the learner read it, and its ID in small grey
    type. Quote the ID when you ask a course author about a question.

## Check how many attempts a learner has left

A course author can give a quiz an attempt limit (the most attempts a learner can submit) and a
retry wait (how long a learner waits after a failed attempt). The **Attempts** column under
**Quiz results** shows where the learner stands at each quiz:

| The cell shows | What it means |
| --- | --- |
| A number, such as **2** | The quiz has no attempt limit. The number is the attempts the learner has submitted. |
| **2 of 3 used** and **1 left** | The quiz has an attempt limit. The learner can try again. |
| **3 of 3 used** and a **No attempts left** badge | The learner has used every attempt without passing, and can't sit the quiz again. |
| **Next attempt opens** and a time | A retry wait is running after a failed attempt. The learner can start again at that time. |
| **1 of 1 used** with nothing under it | The learner passed, so what is left no longer matters. |

A learner with no attempts left at any quiz in a course also gets a **No attempts left** at-risk
badge under that course, on the **Learners** page and on a cohort's **Learners** tab. The other
at-risk badges, such as **Failed most recent quiz** and **No recorded activity**, show there too.

12. In the sidebar, select **Learners**. On the **Learners** page, find the learner with a **No
    attempts left** badge under a course, and select their name.

    ![The Learners page searched for Asha. Asha Spent's name is outlined; her course shows Failed most recent quiz and No attempts left badges.](../images/educator-review-a-quiz-attempt-12.png)

    *As Educator: the badges sit under the course they belong to.*

13. Open the learner's course as in steps 5 and 6. Under **Quiz results**, read the **Attempts**
    column.

    ![The Quiz results table with the Attempts column outlined, showing 3 of 3 used with No attempts left, 2 left, and Next attempt opens times.](../images/educator-review-a-quiz-attempt-13.png)

    *As Educator: each quiz shows its attempts used and left, and when the next attempt opens during a wait.*

14. Open an attempt at a quiz with an attempt limit, as in steps 7 to 9. In the **Summary**, read
    **Attempts (current standing)** and **Next attempt opens**.

    ![The Summary of Waiting quiz, attempt 1. Attempts (current standing) 1 of 3 used, 2 left, and Next attempt opens 7 Dec 2026, 21:25 are outlined.](../images/educator-review-a-quiz-attempt-14.png)

    *As Educator: the standing is the learner's now, whichever attempt you open.*

Nobody can give a learner an extra attempt or reset their count yet.

## Result

You see the attempt's recorded score, its result against today's pass mark, why it ended, and,
with the **Question bank viewer** role, the paper as the learner was served it. On a quiz with an
attempt limit, you also see how many attempts the learner has left, and when the next one opens.

Each time you open the paper, the **Audit log** records it, and the learner's **History** tab
shows that you reviewed their attempt. Select **Back to** and the course name at the top of the
page to return to the learner's course.

The learner's signed declaration is not shown here. An administrator finds it in the Django
admin.

## Related pages

- [About quiz attempt records](../reference/about-quiz-attempt-records.md)
- [About educator roles](../reference/about-educator-roles.md)
- [How to view quiz questions](view-quiz-questions.md)
- [How to message a learner](message-a-learner.md)
- [Educator pages](index.md)
