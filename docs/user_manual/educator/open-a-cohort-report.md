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
  - freedom_ls/reports/services.py
  - freedom_ls/reports/gather.py
  - freedom_ls/reports/templates/reports/partials/mark_moderation_record.html
  - freedom_ls/role_based_permissions/roles.py
  - freedom_ls/learner_management/capabilities.py
  - freedom_ls/learner_management/queries.py
captured: 049c2a7bd
ends_on: Report
---

# How to open a cohort report

Make a cohort's PDF progress report, download it, and read it. The report records how every
learner in the cohort stood at the moment it was made, so you can keep it or send it on. This
example signs in as Nadia Hassan, an educator at Your Brand, and reports on the cohort
Communication Skills March Intake.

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
| Content maintainer | Yes, with another role that opens the cohort report |

The table shows the standard roles. [About educator roles](../reference/about-educator-roles.md)
says what each role covers.

## Steps

1. Open the educator **Dashboard** (see [How to navigate to the educator interface](navigate-to-the-educator-interface.md)).

2. In the sidebar, select **Cohorts**. The **Cohorts** page lists every cohort you can open, with
   its status, learners and courses.

   ![The educator Dashboard. Cohorts in the sidebar under Teaching is outlined.](../images/educator-open-a-cohort-report-02.png)

   *As Nadia Hassan: the sidebar lists the sections of Your Brand she can open.*

   On a phone: the sidebar is hidden. Select the **Open navigation panel** button, three lines
   beside the page title, then select **Cohorts**.

   ![The navigation panel open on a phone, with Cohorts outlined.](../images/educator-open-a-cohort-report-02-phone.png)

   *As Nadia Hassan, on a phone: the navigation panel holds the same sections as the sidebar.*

3. On the **Cohorts** page, select the cohort's name. The eye icon beside it opens a quick view
   instead. The cohort's page opens with tabs under its name.

   ![The Cohorts list. The cohort name Communication Skills March Intake is outlined.](../images/educator-open-a-cohort-report-03.png)

   *As Nadia Hassan: this example opens Communication Skills March Intake, which has 6 learners.*

   On a phone: each cohort is a card instead of a table row. Select the cohort's name at the top
   of its card.

   ![The Cohorts list on a phone, shown as cards. The name Communication Skills March Intake on its card is outlined.](../images/educator-open-a-cohort-report-03-phone.png)

   *As Nadia Hassan, on a phone: each card shows the cohort's status, learners and courses.*

4. On the cohort's page, select the **Report** tab. It shows the cohort at a glance, the learners
   needing attention and a summary of learner progress for each course.

   ![The Communication Skills March Intake page on its Overview tab. The Report tab is outlined.](../images/educator-open-a-cohort-report-04.png)

   *As Nadia Hassan: the tabs sit under the cohort's name.*

5. On the **Downloads** card, select **Generate report**. The PDF report is built while you wait.
   The **Downloads** card shows only to the roles that can download the report. A mark moderator
   sees the **Report** tab without it.

   ![The Report tab. The Downloads card says No reports yet, and its Generate report button is outlined.](../images/educator-open-a-cohort-report-05.png)

   *As Nadia Hassan: the card says No reports yet until the first one is made.*

6. When the report is listed, select **Download** on its row. The PDF is saved to your device.

   ![The Downloads card listing a report generated 24 Dec 2026 by Nadia Hassan. The Download button is outlined.](../images/educator-open-a-cohort-report-06.png)

   *As Nadia Hassan: each report shows when it was made and by whom.*

## What the cohort report shows

The report opens with a cover and a summary, then gives one page to each learner. Every page
carries the organisation's name and the cohort's name.

### Cover page

The cover names the cohort, the courses the report covers, who made the report and when, and how
many learners the cohort had. Its figures are a snapshot: they don't change when the cohort does.

![The cover page: Your Brand's logo, Communication Skills March Intake, the course Professional Communication with 6 items and 2 quizzes, and who generated it.](../images/educator-open-a-cohort-report-07.png)

*As Nadia Hassan: the report made for Communication Skills March Intake.*

### Cohort at a glance

Four headline numbers: learners in the cohort, the median completion, how many haven't started
and how many have completed everything. Under them, **Learners needing attention** lists the
learners the at-risk rules flagged, with the count flagged out of the cohort's size.

![The Cohort at a glance page: 6 learners in cohort, 50% median completion, 0 not started, 1 completed everything, and No learners currently flagged.](../images/educator-open-a-cohort-report-08.png)

*As Nadia Hassan: no learner in this cohort needed attention when the report was made.*

### Contents and definitions

The contents list the report's sections and each learner's page. The definitions page says how
each figure is worked out: completion is recounted from progress records each time, a quiz score
is the learner's latest completed attempt, and abandoned attempts don't count. Its status legend
explains the marks used in the tables, such as ✓ for a passed quiz or full completion, ✗ for a
failed quiz or not started, ● for in progress and ▲ for an at-risk flag.

![The Contents and definitions page, listing Cohort at a glance, Summary of learner progress and one entry per learner with page numbers.](../images/educator-open-a-cohort-report-09.png)

*As Nadia Hassan: the contents give the page of each learner.*

![The Definitions and method page, with the status legend at the bottom.](../images/educator-open-a-cohort-report-10.png)

*As Nadia Hassan: the legend explains each mark the tables use.*

### Summary of learner progress

One table per course, one row per learner: completion, the last item completed and when, then a
column for each quiz in course order. Quiz columns use short codes, explained above the table,
such as MQ for Module quiz. A score is the latest attempt, and ×n under it is the number of
attempts.

![The Summary of learner progress table for Professional Communication, with a row for each of the 6 learners and columns MQ and TATQ.](../images/educator-open-a-cohort-report-11.png)

*As Nadia Hassan: Chidi Abara has completed everything; Amara Okonkwo is in progress at 0%.*

### Details per learner

Each learner gets a page, in surname order: their completion, any at-risk flags, every item they
completed with its date, and every completed quiz attempt with its score. When a mark moderator
has changed a quiz mark in the cohort, the report ends with a **Moderation record** page listing
each moderated mark beside the system mark (see [How to moderate a quiz mark](moderate-a-quiz-mark.md)).

![The details page for Chidi Abara: no flags, 100% with 6 of 6, the items completed, and four quiz attempts with their scores.](../images/educator-open-a-cohort-report-12.png)

*As Nadia Hassan: Chidi Abara's page lists three attempts at Module quiz.*

## Result

You have a PDF of the cohort's progress at the moment you made it. Earlier reports stay listed on
the **Downloads** card, so you can download one again later.

Making a report adds a **Cohort report created** entry, and each download a **Cohort report
exported** entry. Both show on the cohort's **History** tab and on the organisation's **Audit
log** (see [How to read the audit log](read-the-audit-log.md)).

## Related pages

- [How to navigate to the educator interface](navigate-to-the-educator-interface.md)
- [How to spot retired content](spot-retired-content.md)
- [How to view quiz questions](view-quiz-questions.md)
- [How to read the audit log](read-the-audit-log.md)
- [About educator roles](../reference/about-educator-roles.md)
