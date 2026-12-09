---
flow: read-the-audit-log-and-history
audience: educator
url_paths:
  - /educator/organisations/<id>/dashboard
  - /educator/organisations/<id>/audit-log
  - /educator/organisations/<id>/learners
  - /educator/organisations/<id>/learners/<id>
  - /educator/organisations/<id>/learners/<id>/__tabs/history
  - /educator/organisations/<id>/learners/<id>/__tabs/courses
  - /educator/organisations/<id>/cohorts
  - /educator/organisations/<id>/cohorts/<id>
  - /educator/organisations/<id>/cohorts/<id>/__tabs/history
  - /educator/organisations/<id>/learner-courses/<id>
  - /educator/organisations/<id>/quiz-attempts/<id>
source_files:
  - freedom_ls/audit_log/actions.py
  - freedom_ls/audit_log/models.py
  - freedom_ls/audit_log/writer.py
  - freedom_ls/educator_interface/panels/audit_log/config.py
  - freedom_ls/educator_interface/panels/audit_log/data_tables.py
  - freedom_ls/educator_interface/panels/audit_log/data_table_panels.py
  - freedom_ls/educator_interface/panels/audit_log/filters.py
  - freedom_ls/educator_interface/panels/audit_log/targets.py
  - freedom_ls/educator_interface/panels/common/request.py
  - freedom_ls/educator_interface/panels/learner/data_table_panels.py
  - freedom_ls/educator_interface/panels/learner/instance_view.py
  - freedom_ls/educator_interface/panels/learner/learner_course.py
  - freedom_ls/educator_interface/panels/learner/quiz_attempt.py
  - freedom_ls/educator_interface/panels/cohort/data_table_panels.py
  - freedom_ls/educator_interface/panels/cohort/instance_view.py
  - freedom_ls/educator_interface/templates/educator_interface/partials/audit_row_detail.html
  - freedom_ls/educator_interface/templates/educator_interface/partials/audit_person.html
  - freedom_ls/educator_interface/templates/educator_interface/partials/audit_log_card.html
  - freedom_ls/educator_interface/templates/educator_interface/partials/audit_log_card_targeted.html
  - freedom_ls/educator_interface/templates/educator_interface/data-table-cells/audit_who.html
  - freedom_ls/educator_interface/templates/educator_interface/data-table-cells/audit_what.html
  - freedom_ls/educator_interface/templates/educator_interface/data-table-cells/audit_target.html
  - freedom_ls/educator_interface/templates/educator_interface/partials/audit_target_person.html
  - freedom_ls/educator_interface/templates/educator_interface/partials/learner_course_extra_attempts_detail.html
  - freedom_ls/educator_interface/templates/educator_interface/quick_views/quiz_attempt_question.html
  - freedom_ls/role_based_permissions/roles.py
  - freedom_ls/learner_management/capabilities.py
  - freedom_ls/learner_management/queries.py
captured: 5f35a108f
---

# How to read the audit log and history

Find who changed what, when and why, on every audit log and history screen in the educator
interface, and read each kind of entry.

## Who this is for

Educator.

## Who can do this

| Role | Can do this |
| --- | --- |
| Site admin | Yes |
| Organisation admin | Yes |
| Cohort admin | Yes, on cohorts they hold: the learner and cohort **History** tabs only, not the organisation's **Audit log** |
| Cohort viewer | No |
| Organisation staff viewer | No |
| Organisation staff and roles viewer | No |
| Question bank viewer | No |
| Mark moderator | No |

The table shows the standard roles, for the **Audit log** and the **History** tabs.
[About educator roles](../reference/about-educator-roles.md) says what each role covers.

Two smaller histories sit on other pages and follow those pages' own rules. The **Extra
attempts** panel shows to anyone who can open the learner's course page. A question's mark
**History** shows to anyone who can open the quiz attempt.

## Where the records are

The learning system writes one entry each time a staff member, or the system itself, changes
something about a learner, a cohort, a course registration or the staff. Nobody can edit or
delete an entry from the learning system. You read the entries on five screens:

| Screen | Where | What it lists |
| --- | --- | --- |
| **Audit log** | **Administration** in the sidebar | Every entry in the organisation. A bulk action shows as one summary row. |
| A learner's **History** tab | The learner's page | Every entry about that learner. |
| A cohort's **History** tab | The cohort's page | Every entry about that cohort or its members, one row per learner. |
| **Extra attempts** panel | The learner's course page | Each time staff gave or took back extra quiz attempts. |
| A question's **History** | The question's mark details, on a quiz attempt | Each change to that question's mark. |

[About audit log entries](../reference/about-audit-log-entries.md) lists every kind of entry and
what its row says.

## What a row shows

| Column or part | What it means |
| --- | --- |
| **When** | The date and time of the change, in your time zone. Newest first. |
| **Who** | The person who made the change. **System** with a gear icon means the learning system did it, with no person behind it. A name beside a plain person icon means that person's account has since been deleted; the entry keeps their name. |
| **What** | The kind of change, then a short grey summary when the entry has one, such as **From Audit QA Cohort to Audit QA Cohort B**. |
| **Target** | The learner, cohort, staff member or organisation the change was made to. When the change was made to something a learner owns, such as a quiz attempt, the Target names it, then **for**, then the learner. The learner's name opens their page when you can see that learner. A learner's **History** tab leaves this column out, because every row is about that learner. |
| The arrow at the start of a row | Opens the row's details. A row with no arrow has nothing more to show. |
| **Description** | The whole summary, which the **What** column cuts short. |
| **Reason** | The reason the staff member typed, when the action asked for one. Only staff see it. |
| **Entries** | On a bulk action's summary row only: one line per learner or cohort the action changed, up to 50, then **and N more**. |

The labels in an entry are saved when the entry is written. A learner or cohort renamed or
deleted later still shows under the name it had then. The person after **for** is the exception:
they show under their current name, or as **a deleted learner** or **a deleted person** once
they are gone.

## Filter the entries

Every audit log and **History** table has the same three filters under **Add filter**. You can
combine them.

| Filter | What it keeps |
| --- | --- |
| **Who** | Entries by one person, or by **System**. The list holds people who have made a change in this organisation. |
| **What** | Entries of the kinds you tick. The kinds are grouped under headings such as **Learners**, **Cohort membership** and **Staff and roles**. Type in **Search...** to find one. |
| **When** | Entries from **Today**, the **Last 7 days**, **Last 30 days**, **Last 90 days** or **Last 12 months**. |

Select a column heading to sort by **When**, **Who**, **What** or **Target**. **Target** sorts by
the thing the change was made to, not by the person after **for**.

**Export CSV** downloads the entries the filters keep, with the actor's email address and the
reason. A bulk action's export lists each changed learner on its own row. Each export adds an
**Audit log exported** entry to the organisation's **Audit log**.

## Read the organisation's Audit log

1. Open the educator **Dashboard** (see [How to navigate to the educator interface](navigate-to-the-educator-interface.md)).

2. In the sidebar, under **Administration**, select **Audit log**.

   ![The educator Dashboard for Coastal Flight School. Audit log under Administration in the sidebar is outlined.](../images/educator-read-the-audit-log-and-history-02.png)

   *As Educator: Audit log sits under Administration, below Staff.*

3. Read the table. The **Audit log** page lists every entry in the organisation, newest first,
   25 to a page.

   ![The Audit log page: Add filter and Export CSV above a table with When, Who, What and Target columns, and an arrow at the start of most rows.](../images/educator-read-the-audit-log-and-history-03.png)

   *As Educator: each row names when, who, what and to whom.*

4. Select **Add filter**, then **What**. Tick the kinds of change to keep, then select **Apply**.
   This example ticks **Learner deactivated**.

   ![The Add filter menu open on What, with checkboxes grouped under Learners and Cohort membership. Learner deactivated is ticked and outlined.](../images/educator-read-the-audit-log-and-history-04.png)

   *As Educator: the kinds of change are grouped under headings.*

5. Select the arrow at the start of a row.

   ![The Audit log filtered to Learner deactivated, with one row. The arrow at the start of the row is outlined.](../images/educator-read-the-audit-log-and-history-05.png)

   *As Educator: the filter chip above the table shows what the list is narrowed to.*

6. Read the row's details. A **Learner deactivated** entry shows the **Reason** the staff member
   gave.

   ![A Learner deactivated row opened: Priya Naidoo deactivated Amara Okafor, with the Reason "Left the programme after the March intake".](../images/educator-read-the-audit-log-and-history-06.png)

   *As Educator: Who did it, to whom, and why.*

## Read each kind of entry

Use the **What** filter, as in step 4, to find each kind below, then open the row as in step 5.

7. Open a **Learner moved between cohorts** row. The **Description** names the cohort the learner
   left and the one they joined. The entry also shows on both cohorts' **History** tabs.

   ![A Learner moved between cohorts row opened, with the Description "From Audit QA Cohort to Audit QA Cohort B". Target is Amara Okafor.](../images/educator-read-the-audit-log-and-history-07.png)

   *As Educator: one entry records the whole move.*

8. Find a row whose **Who** is **System**. The learning system made this change, with no staff
   member behind it. This row has no arrow, because it has no details.

   ![A Learner reactivated row by System, shown with a gear icon. Target is Amara Okafor. The row has no arrow.](../images/educator-read-the-audit-log-and-history-08.png)

   *As Educator: System means no staff member made the change.*

9. Find a row by someone whose account has been deleted. Their name stays, beside a plain person
   icon in place of their initials.

   ![A Learner added to cohort row by Gone Person, with a plain person icon instead of initials. The Description reads Audit QA Cohort.](../images/educator-read-the-audit-log-and-history-09.png)

   *As Educator: the name is kept when the account goes.*

10. Open a **Bulk action completed** row. The **Description** counts the learners changed,
    skipped and failed. The **Reason** applies to the whole action. **Entries** lists each change,
    up to 50, then **and 6 more** here.

    ![A Bulk action completed row opened: 56 changed, 0 skipped, 0 failed, a Reason, and Entries listing Learner added to cohort for Bulk Learner 56 down to 07, then and 6 more.](../images/educator-read-the-audit-log-and-history-10.png)

    *As Educator: one summary row stands for the whole run in the Audit log.*

    The learners' and cohort's **History** tabs show each change as its own row.

11. Open a **Learner renamed** row. The **Description** gives the old name, then the new one.

    ![A Learner renamed row opened, with the Description "From Sarkissian to Anush Sarkissian".](../images/educator-read-the-audit-log-and-history-11.png)

    *As Educator: the old name is kept in the entry.*

12. Open a **Learner course registration restarted** row. The **Description** names the course.
    When the earlier run came through a cohort, it names that cohort too.

    ![A Learner course registration restarted row opened: QA Report Medium Course (earlier run through QA Report Two Course Cohort), with a Reason.](../images/educator-read-the-audit-log-and-history-12.png)

    *As Educator: a restart keeps the earlier run and records where it came from.*

13. Open a **Question detail viewed** row. The **Description** says where the questions were
    shown and which quizzes they belonged to. Here a staff member opened a cohort report.

    ![A Question detail viewed row opened: Cohort report: Voltage Quiz 01, Erosion Quiz 02, Tempo Quiz 03, Alloys Quiz 04. Target is the cohort.](../images/educator-read-the-audit-log-and-history-13.png)

    *As Educator: each look at quiz questions and answers is recorded.*

14. Open an **Audit log exported** row. The **Description** gives the number of entries in the
    file and the filters that were applied. The target is always the organisation.

    ![An Audit log exported row opened: 2 entries, filtered by What: Learner renamed, When: Last 7 days. Target is Coastal Flight School.](../images/educator-read-the-audit-log-and-history-14.png)

    *As Educator: downloads of the log are themselves logged.*

15. Open a **Role assigned** row. The **Description** names the role and where it applies. This
    one was given by the system, so **Who** reads **System**.

    ![A Role assigned row by System opened: Organisation admin on Coastal Flight School. Target is Ezra Educator.](../images/educator-read-the-audit-log-and-history-15.png)

    *As Educator: the role, then what it covers.*

16. Open a **Learner removed from cohort** row. The **Description** names the cohort, and the
    **Reason** says why.

    ![A Learner removed from cohort row opened: Description Audit QA Cohort, Reason Enrolled in error. Target is Lina Haddad.](../images/educator-read-the-audit-log-and-history-16.png)

    *As Educator: removals from a cohort carry a reason.*

17. Find a **Cohort created** row. It has no arrow: the **What** and **Target** columns say it
    all.

    ![A Cohort created row with no arrow. Target is QA Integration Cohort.](../images/educator-read-the-audit-log-and-history-17.png)

    *As Educator: a row with no arrow has no description and no reason.*

## Read a learner's History

18. In the sidebar, select **Learners**. Search for the learner by their name or email address,
    then select their row.

    ![The Learners list searched for Okafor, with one row for Amara Okafor outlined.](../images/educator-read-the-audit-log-and-history-18.png)

    *As Educator: the row opens the learner's page.*

19. On the learner's page, select the **History** tab.

    ![Amara Okafor's page with Overview, Courses, Messages, Settings and History tabs. History is outlined.](../images/educator-read-the-audit-log-and-history-19.png)

    *As Educator: History is the last tab.*

20. Read the table. The **History** tab lists every entry about this learner, newest first. It has
    no **Target** column.

    ![Amara Okafor's History tab with six rows: added to cohorts, setup email resent, moved between cohorts, deactivated, and reactivated by System.](../images/educator-read-the-audit-log-and-history-20.png)

    *As Educator: the learner's whole story, read from the bottom up.*

21. Select the arrow at the start of the rows you want to read.

    ![The History table with two rows opened: Learner deactivated with its Reason, and Learner moved between cohorts with its Description.](../images/educator-read-the-audit-log-and-history-21.png)

    *As Educator: the details open under each row.*

## Read a cohort's History

22. In the sidebar, select **Cohorts**, then select the cohort's row.

    ![The Cohorts list searched for Audit, with the Audit QA Cohort row outlined.](../images/educator-read-the-audit-log-and-history-22.png)

    *As Educator: the row opens the cohort's page.*

23. On the cohort's page, select the **History** tab.

    ![Audit QA Cohort's page with its tabs. History is outlined.](../images/educator-read-the-audit-log-and-history-23.png)

    *As Educator: History is the last tab.*

24. Read the table. The **History** tab lists every entry about the cohort and its members. Its
    **Target** column names the learner each row is about. A bulk action shows here as one row per
    learner, with no summary row.

    ![Audit QA Cohort's History tab, with When, Who, What and Target columns and one Learner added to cohort row for each bulk learner.](../images/educator-read-the-audit-log-and-history-24.png)

    *As Educator: each learner of a bulk action has a row of their own.*

25. Use the **What** filter to narrow the list, then open the rows. This example keeps **Learner
    removed from cohort** and **Learner moved between cohorts**.

    ![The cohort History filtered to two rows, both opened: Lina Haddad removed with Reason Enrolled in error, and Amara Okafor moved to Audit QA Cohort B.](../images/educator-read-the-audit-log-and-history-25.png)

    *As Educator: a move shows on the History of both cohorts.*

## Read entries in another organisation

Each organisation has its own **Audit log**. These kinds come from quizzes, staff and course
registrations, so this example switches to another organisation.

26. In the sidebar, select the organisation's name, then choose the other organisation.

    ![The organisation menu open in the sidebar, listing organisations. DemoDev is outlined.](../images/educator-read-the-audit-log-and-history-26.png)

    *As Educator: you see only the organisations you work in.*

27. In the sidebar, under **Administration**, select **Audit log**.

    ![The DemoDev Cohorts page. Audit log under Administration in the sidebar is outlined.](../images/educator-read-the-audit-log-and-history-27.png)

    *As Educator: the switch keeps you on the same section, here Cohorts.*

28. Open an **Extra quiz attempts given** row. The **Description** gives how many extra attempts
    and at which quiz. The **Reason** is the one the staff member typed. The **Target** names the
    quiz, then **for** and the learner. The entry also shows on the learner's **History** tab.

    ![An Extra quiz attempts given row opened: 1 extra attempt at Capped quiz, with a Reason. Target reads Capped quiz, extra attempts for Rae Extra.](../images/educator-read-the-audit-log-and-history-28.png)

    *As Educator: when the wait before the next attempt was ended too, the Description says so.*

29. Open an **Extra quiz attempts revoked** row. It reads like a given entry: how many were taken
    back, at which quiz, from which learner, and why.

    ![An Extra quiz attempts revoked row opened: 1 extra attempt at Audit subjects quiz, with a Reason. Target is the quiz for Ada Lovelace.](../images/educator-read-the-audit-log-and-history-29.png)

    *As Educator: only unused extra attempts can be taken back.*

30. Open a **Quiz mark moderated** row. The **Description** names the question, the quiz and the
    attempt, the new mark, and the system's mark in brackets. The **Target** is the quiz attempt,
    then **for** and the learner who sat it.

    ![A Quiz mark moderated row opened: Question 1 of Audit subjects quiz, attempt 1: marked correct (system: incorrect). Target is the attempt for Ada Lovelace.](../images/educator-read-the-audit-log-and-history-30.png)

    *As Educator: the question's own History shows every change to its mark (step 42).*

31. Open a **Cohort course registration deactivated** row. The **Description** names the course;
    the **Target** is the cohort.

    ![A Cohort course registration deactivated row opened: QA Attempt Review Course, with a Reason. Target is QA Cohort A.](../images/educator-read-the-audit-log-and-history-31.png)

    *As Educator: the cohort's learners lose access through this registration.*

32. Open a **Role removed** row. A role is removed, rather than deactivated, when the cohort it
    was on is deleted.

    ![A Role removed row by System: Cohort viewer on Extra attempts QA cohort. Target is Vic Extra.](../images/educator-read-the-audit-log-and-history-32.png)

    *As Educator: the Description names the role and the cohort it covered.*

33. Open a **Learner course registration deactivated** row. The **Description** names the course;
    the **Target** is the learner.

    ![A Learner course registration deactivated row opened: QA Attempt Review Course. Target is QA Learner One.](../images/educator-read-the-audit-log-and-history-33.png)

    *As Educator: the learner's own registration, not a cohort's.*

34. Open a **Learner force deleted** row. An administrator erased the learner's account. The
    target keeps the stored name, beside a plain person icon, and the **Reason** says why.

    ![A Learner force deleted row opened: target qa_bystander@email.com with a plain person icon, Reason Erasure request 2026-11.](../images/educator-read-the-audit-log-and-history-34.png)

    *As Educator: the entry outlives the account.*

## Read a learner's extra attempts

35. In the sidebar, select **Learners**, then select the learner's row.

    ![The DemoDev Learners list searched for extra-spent, with the Sam Extra row outlined.](../images/educator-read-the-audit-log-and-history-35.png)

    *As Educator: search by full name, first name, last name or email address.*

36. On the learner's page, select the **Courses** tab.

    ![Sam Extra's page. The Courses tab is outlined.](../images/educator-read-the-audit-log-and-history-36.png)

    *As Educator: Courses lists every course the learner is registered for.*

37. Select the course's name.

    ![Sam Extra's Courses tab. The course name Extra attempts QA course is outlined.](../images/educator-read-the-audit-log-and-history-37.png)

    *As Educator: the name opens the learner's course page.*

38. Scroll to the **Extra attempts** panel and select the arrow beside a quiz. The quiz row gives
    the extra attempts in force and how many are unused. Each line under it is one change, newest
    first: **Given** or **Revoked**, how many, who, when, and the reason.

    ![The Extra attempts panel: Capped quiz with 0 extra attempts and 0 unused, then Revoked, 1 by qa-staff, Flag back check, and Given, 1 by qa-staff, Cohort flag check.](../images/educator-read-the-audit-log-and-history-38.png)

    *As Educator: the panel shows only when the learner has been given extra attempts on this course.*

## Read a question's mark history

39. Open the attempt's quick view (see [How to open a learner's quiz attempt](open-a-quiz-attempt.md)).

40. In the quick view, select the **Open full page** icon at the top.

    ![A learner's course page with the attempt's quick view open beside it. The Open full page icon at the top of the quick view is outlined.](../images/educator-read-the-audit-log-and-history-40.png)

    *As Educator: the full page shows the paper, question by question.*

41. Under **Paper**, find the question. Select the eye icon after its mark.

    ![The attempt's Paper. The eye icon after Question 2's mark is outlined.](../images/educator-read-the-audit-log-and-history-41.png)

    *As Educator: a changed mark has Moderated beside it.*

42. In the question's quick view, read the **History**, newest first. Each change shows its state,
    the mark it set, who made it, when, and the reason.

    ![A question's quick view: System mark and Moderated mark, then History with Current: Set back to the system mark, and Superseded: Marked incorrect, each with name, time and reason.](../images/educator-read-the-audit-log-and-history-42.png)

    *As Educator: the latest change is Current; each earlier one is Superseded.*

    **Set back to the system mark** means the moderator undid the earlier changes. Every change is
    also recorded as a **Quiz mark moderated** entry (step 30).

## Result

You can find any change in the organisation, see who made it and when, and read the reason and
details the entry keeps.

## Related pages

- [About audit log entries](../reference/about-audit-log-entries.md)
- [How to moderate a quiz mark](moderate-a-quiz-mark.md)
- [How to give a learner extra quiz attempts](give-extra-quiz-attempts.md)
- [How to give a staff role](give-a-staff-role.md)
- [About quiz attempt records](../reference/about-quiz-attempt-records.md)
