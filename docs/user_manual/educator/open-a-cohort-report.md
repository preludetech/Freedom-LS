---
flow: open-a-cohort-report
audience: educator
url_paths:
  - /educator/organisations/<id>/dashboard
  - /educator/organisations/<id>/cohorts
  - /educator/organisations/<id>/cohorts/<id>
  - /educator/organisations/<id>/cohorts/<id>/__tabs/report
  - /educator/organisations/<id>/cohorts/<id>/reports/<id>/download/
source_files:
  - freedom_ls/educator_interface/panels/cohort/config.py
  - freedom_ls/educator_interface/panels/cohort/data_tables.py
  - freedom_ls/educator_interface/panels/cohort/instance_view.py
  - freedom_ls/educator_interface/panels/cohort/report_panels.py
  - freedom_ls/educator_interface/panels/common/request.py
  - freedom_ls/educator_interface/panels/cohort/report_download.py
  - freedom_ls/educator_interface/templates/educator_interface/panels/cohort_report_body_region.html
  - freedom_ls/reports/report_data.py
  - freedom_ls/reports/gather.py
  - freedom_ls/reports/templates/reports/partials/mark_moderation_record.html
  - freedom_ls/role_based_permissions/roles.py
  - freedom_ls/learner_management/capabilities.py
  - freedom_ls/learner_management/queries.py
captured: 5ef913bc0
ends_on: Report
---

# How to open a cohort report

Open a cohort's **Report** tab, where you see how its learners are getting on.

## Who this is for

Educator.

## Who can do this

| Role | Can do this |
| --- | --- |
| Site admin | Yes |
| Organisation admin | Yes |
| Cohort admin | Yes, on cohorts they hold |
| Cohort viewer | Yes, on cohorts they hold |
| Organisation staff viewer | No |
| Organisation staff and roles viewer | No |
| Question bank viewer | Yes, with another role that opens the cohort report |
| Mark moderator | Yes |

The table shows the standard roles. [About educator roles](../reference/about-educator-roles.md)
says what each role covers.

## Steps

1. Open the educator **Dashboard** (see [How to navigate to the educator interface](navigate-to-the-educator-interface.md)).

2. In the sidebar, select **Cohorts**. The **Cohorts** page lists every cohort you can open, with its status, learners and courses.

   ![The educator Dashboard. Cohorts in the sidebar under Teaching is outlined.](../images/educator-open-a-cohort-report-02.png)

   *As Nolan Nonholder (Educator): Cohorts sits between Dashboard and Learners.*

3. On the **Cohorts** page, select the cohort's name. The eye icon beside it opens a quick view instead. The cohort's page opens with tabs under its name.

   ![The Cohorts list. The cohort name QA Report Cohort is outlined.](../images/educator-open-a-cohort-report-03.png)

   *As Nolan Nonholder (Educator): each row shows the cohort's status, learners and courses.*

4. On the cohort's page, select the **Report** tab. The **Report** tab shows the cohort at a glance, the learners needing attention, a summary of learner progress for each course and, further down, the quiz confusions across the cohort.

   ![The QA Report Cohort page on its Report tab, which shows Downloads, then Cohort report and Cohort at a glance. The Report tab is outlined.](../images/educator-open-a-cohort-report-04.png)

   *As Nolan Nonholder (Educator): the tabs sit under the cohort name.*

## See moderated marks

A mark moderator can change the mark for one question in a learner's quiz attempt (see
[How to moderate a quiz mark](moderate-a-quiz-mark.md)). The report then counts the moderated
mark, and keeps the system mark (the mark the learning system gave) beside it.

5. Under the course's name, find the quiz column for the learner. A quiz cell with a moderated
   mark shows **Moderated**, then the moderated score with the system score in brackets. On a
   narrow screen, scroll the table sideways to reach the quiz columns.

   ![The QA Preview Course table. Giulia Marchetti's cell is outlined: 75%, Passed, Moderated, 3/4 (system 2/4), ×1.](../images/educator-open-a-cohort-report-05.png)

   *As Nolan Nonholder (Educator): the percentage and Passed follow the moderated score of 3/4.*

6. On the **Downloads** card, select **Generate report**. The PDF report is built while you wait.
   The **Downloads** card shows only to the roles that can download the report. A mark moderator
   sees the **Report** tab without it.

   ![The Downloads card with the Generate report button outlined.](../images/educator-open-a-cohort-report-06.png)

   *As Nolan Nonholder (Educator): the card says No reports yet until the first one is made.*

7. When the report is listed, select **Download** on its row.

   ![The Downloads card listing a report generated 9 Dec 2026 by Nolan Nonholder. The Download button is outlined.](../images/educator-open-a-cohort-report-07.png)

   *As Nolan Nonholder (Educator): each report shows when it was made and by whom.*

8. Open the PDF and go to the **Moderation record** section. It lists every current moderated
   mark in the cohort: the learner, quiz, attempt, question, the system mark and the moderated
   mark, who moderated it, when, and their reason. The section is left out when no mark has been
   moderated.

   ![The Moderation record page of the PDF: Giulia Marchetti, Module quiz, attempt 1, question 1, system mark Incorrect, moderated mark Correct, with a reason.](../images/educator-open-a-cohort-report-08.png)

   *As Nolan Nonholder (Educator): moderated marks replace system marks everywhere else in the PDF.*

## Result

You are on the cohort's **Report** tab. Each moderated quiz mark shows **Moderated** with the
system score beside it, and the PDF report lists each one in its **Moderation record**.

## Related pages

- [How to navigate to the educator interface](navigate-to-the-educator-interface.md)
- [How to spot retired content](spot-retired-content.md)
- [How to view quiz questions](view-quiz-questions.md)
- [How to moderate a quiz mark](moderate-a-quiz-mark.md)
- [About educator roles](../reference/about-educator-roles.md)
