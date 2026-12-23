---
flow: read-a-learners-form-answers
audience: educator
url_paths:
  - /educator/organisations/<id>/learner-courses/<id>
  - /educator/organisations/<id>/form-answers/<id>
  - /educator/organisations/<id>/form-answers/<id>/files/<id>/download/
source_files:
  - freedom_ls/educator_interface/panels/learner/learner_course.py
  - freedom_ls/educator_interface/panels/learner/form_answers.py
  - freedom_ls/educator_interface/panels/learner/form_answer_download.py
  - freedom_ls/educator_interface/panels/learner/quiz_attempt.py
  - freedom_ls/educator_interface/panels/common/question_detail.py
  - freedom_ls/educator_interface/templates/educator_interface/panels/form_answers_region.html
  - freedom_ls/educator_interface/templates/educator_interface/partials/learner_course_form_completed.html
  - freedom_ls/form_engine/templates/form_engine/answers/file.html
  - freedom_ls/form_engine/queries.py
  - freedom_ls/audit_log/actions.py
  - freedom_ls/role_based_permissions/roles.py
  - freedom_ls/learner_management/capabilities.py
  - freedom_ls/learner_management/queries.py
captured: 28c5997f9
---

# How to read a learner's form answers

Read what a learner wrote, chose and attached when they submitted a form such as a survey, a
report or an application, and download a file they attached. Do this when you need the learner's
own words rather than a score. This example signs in as Amara Okafor and reads the Incident Report
that Naledi Mokoena submitted on Incident Reporting.

## Who this is for

Educator.

## Who can do this

| Role | Can do this |
| --- | --- |
| Site admin | Yes, with another role that shows question detail |
| Organisation admin | Yes, with another role that shows question detail |
| Cohort admin | Yes, on learners in cohorts they hold, with another role that shows question detail |
| Cohort viewer | Yes, on learners in cohorts they hold, with another role that shows question detail |
| Organisation staff viewer | No |
| Organisation staff and roles viewer | No |
| Question bank viewer | Yes, with another role that opens a learner's course page |
| Mark moderator | Yes |
| Content maintainer | Yes, with another role that opens a learner's course page |

The table shows the standard roles. [About educator roles](../reference/about-educator-roles.md)
says what each role covers. The answers show only to staff with **Question bank viewer** or **Mark
moderator** on the organisation, to a content maintainer, and to a superuser. Anyone else who opens the page reads "Question
detail is hidden: you do not have permission to view questions." To get the role, see
[How to give a staff role](give-a-staff-role.md).

## What the page shows

The **Form answers** panel lists the forms the learner has submitted or started on this run of the
course, newest first. It holds every form except a quiz: a quiz attempt is in **Quiz results**
instead (see [How to open a learner's quiz attempt](open-a-quiz-attempt.md)). The panel is missing
from the course page until the learner has a form to show. **Completed** reads **Not completed**
for a form the learner has started and not submitted.

The page for one form lists its questions in the order the form shows them, grouped by the form's
own pages. Each question keeps its number, so a skipped question still has one. The learner's
answer sits in a box labelled **Learner's answer**. Under a choice question, every option shows,
and the learner's choices are marked.

| Under a question | What it means |
| --- | --- |
| **Not answered** | The learner was asked the question and left it blank. |
| **Not asked** | The form never showed the question to this learner, because an earlier answer sent them past it. |
| A file name with a size | The learner attached this file. The name is a link that downloads it. |

Nobody can change an answer here.

## Steps

1. Open the learner's course page (see [How to follow a learner's progress](follow-a-learners-progress.md)).

2. On the course page, scroll to the **Form answers** panel and select the form's name. The panel
   shows when the learner started and completed each form.

   ![The Form answers panel on Naledi Mokoena's Incident Reporting page, with one row. The name Incident Report is outlined.](../images/educator-read-a-learners-form-answers-02.png)

   *As Amara Okafor: one form sitting, completed three days after it was started.*

   On a phone: each form is a card, with its name at the top and the times listed under it.

   ![The Form answers panel on a phone, as a card. The name Incident Report on it is outlined.](../images/educator-read-a-learners-form-answers-02-phone.png)

   *As Amara Okafor, on a phone: the card holds the same details as the table row.*

3. On the form's page, read the **Answers** panel. It loads by itself when the page opens. Your
   organisation shows in the switcher at the top of the sidebar, with its logo. Each question shows
   the learner's answer, and the page title names the learner and the course.

   ![The Answers panel, outlined, for Incident Report. Where did it happen? is answered Loading bay 3, and Describe what happened has a typed answer.](../images/educator-read-a-learners-form-answers-03.png)

   *As Amara Okafor: the answers are grouped under the form's page titles.*

4. Scroll down to the end of the answers. Question 3 shows its three options with **No one**
   marked. Question 4 holds the file the learner attached: select its name to download it. Question
   5 reads **Not answered**.

   ![The lower part of the Answers panel. The file name damaged-pallet-bay-3.png in question 4 is outlined, and question 5 reads Not answered.](../images/educator-read-a-learners-form-answers-04.png)

   *As Amara Okafor: the file name is a link, and the skipped question is still listed.*

   Your browser saves the file under the name the learner gave it.

Select **Back to Incident Reporting** at the top of the page to return to the learner's course.

## Result

You have read what Naledi answered, seen which question she skipped and kept a copy of the photo
she attached.

The learning system keeps a record each time you open a learner's answers, and each time you
download a file from them, in the audit log as **Question detail viewed**. The entry for a download
ends with **downloaded** and the file's name. [About audit log entries](../reference/about-audit-log-entries.md)
says what each entry holds.

## Related pages

- [How to follow a learner's progress](follow-a-learners-progress.md)
- [How to open a learner's quiz attempt](open-a-quiz-attempt.md)
- [How to read the audit log](read-the-audit-log.md)
- [About educator roles](../reference/about-educator-roles.md)
- [Educator pages](index.md)
