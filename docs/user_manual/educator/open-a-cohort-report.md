---
flow: open-a-cohort-report
audience: educator
url_paths:
  - /educator/organisations/<id>/dashboard
  - /educator/organisations/<id>/cohorts
  - /educator/organisations/<id>/cohorts/<id>
  - /educator/organisations/<id>/cohorts/<id>/__tabs/report
source_files:
  - freedom_ls/educator_interface/panels/cohort/config.py
  - freedom_ls/educator_interface/panels/cohort/data_tables.py
  - freedom_ls/educator_interface/panels/cohort/instance_view.py
  - freedom_ls/educator_interface/panels/cohort/report_panels.py
  - freedom_ls/educator_interface/panels/common/request.py
  - freedom_ls/educator_interface/templates/educator_interface/panels/cohort_report_body_region.html
  - freedom_ls/role_based_permissions/roles.py
  - freedom_ls/learner_management/capabilities.py
  - freedom_ls/learner_management/queries.py
captured: 8e0baf70e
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

## Result

You are on the cohort's **Report** tab.

## Related pages

- [How to navigate to the educator interface](navigate-to-the-educator-interface.md)
- [How to spot retired content](spot-retired-content.md)
- [How to view quiz questions](view-quiz-questions.md)
- [About educator roles](../reference/about-educator-roles.md)
