---
flow: change-a-learners-or-cohorts-name
audience: educator
url_paths:
  - /educator/organisations/<id>/dashboard
  - /educator/organisations/<id>/learners
  - /educator/organisations/<id>/learners/<id>
  - /educator/organisations/<id>/cohorts
  - /educator/organisations/<id>/cohorts/<id>
source_files:
  - freedom_ls/educator_interface/panels/learner/instance_view.py
  - freedom_ls/educator_interface/panels/learner/actions.py
  - freedom_ls/educator_interface/panels/learner/panels.py
  - freedom_ls/educator_interface/panels/cohort/instance_view.py
  - freedom_ls/educator_interface/panels/cohort/actions.py
  - freedom_ls/educator_interface/forms.py
  - freedom_ls/learner_management/models.py
  - freedom_ls/learner_management/queries.py
  - freedom_ls/learner_management/capabilities.py
  - freedom_ls/accounts/models.py
  - freedom_ls/audit_log/actions.py
  - freedom_ls/role_based_permissions/roles.py
captured: dfce55811
---

# How to change a learner's or cohort's name

Correct a learner's name, or rename a cohort, from the page about them. This example signs in as
Oliver Grant, an organisation administrator, and changes one of each at Your Brand.

## Who this is for

Educator.

## Who can do this

| Role | Can do this |
| --- | --- |
| Site admin | Yes |
| Organisation admin | Yes, but not a learner whose account is used elsewhere |
| Cohort admin | No |
| Cohort viewer | No |
| Organisation staff viewer | No |
| Organisation staff and roles viewer | No |
| Question bank viewer | No |
| Mark moderator | No |
| Content maintainer | No |

The table shows the standard roles.
[About educator roles](../reference/about-educator-roles.md#who-can-change-a-learners-name-and-email)
says what used elsewhere means. When you can't change a learner's name, there is no **Edit**
beside it. The **Account** card on their **Settings** tab says who to ask.

An inactive cohort has no **Edit** either. Reactivate the cohort to rename it.

## Change a learner's name

A learner's name belongs to their account. Changing it leaves their email, cohorts, courses and
progress as they are.

1. Open the educator **Dashboard** (see [How to navigate to the educator interface](navigate-to-the-educator-interface.md)).

2. In the sidebar, check that your organisation is shown under **Organisation**. Its logo and name
   are where your own organisation appears. Then select **Learners**.

   ![The Your Brand Dashboard. Learners in the sidebar is outlined.](../images/educator-change-a-learners-or-cohorts-name-02.png)

   *As Oliver Grant: the sidebar lists the organisation's sections.*

   On a phone: select the **Open navigation panel** button, three lines beside the page title.
   Then select **Learners**.

   ![The navigation panel open on a phone, with Learners under Teaching outlined.](../images/educator-change-a-learners-or-cohorts-name-02-phone.png)

   *As Oliver Grant, on a phone: the panel shows the organisation and its sections.*

3. On the **Learners** page, type the learner's name in **Search**, then select their name. The
   **Learners** page lists each learner with their status, cohorts and courses.

   ![The Learners page searched for Amara Nkosi. Her name and email are outlined.](../images/educator-change-a-learners-or-cohorts-name-03.png)

   *As Oliver Grant: each row shows the learner's status, cohorts and courses.*

   On a phone: each learner is a card. Select the name at the top of the card.

   ![The Learners list on a phone, with Amara Nkosi's name at the top of her card outlined.](../images/educator-change-a-learners-or-cohorts-name-03-phone.png)

   *As Oliver Grant, on a phone: the card shows the same details as the row.*

4. Beside the learner's name, select **Edit**. It is there on every tab of their page.

   ![Amara Nkosi's page, with the Edit button beside her name outlined.](../images/educator-change-a-learners-or-cohorts-name-04.png)

   *As Oliver Grant: **Edit** sits beside the name.*

5. In the dialog, change **First name** or **Last name**, then select **Save**. This example
   changes the first name to **Amarachi**.

   ![The Edit Amara Nkosi dialog with the first name Amarachi typed. The Save button is outlined.](../images/educator-change-a-learners-or-cohorts-name-05.png)

   *As Oliver Grant: the dialog starts with the current names filled in.*

   On a phone: the dialog opens as a sheet from the bottom of the screen.

   ![The Edit Amara Nkosi sheet at the bottom of a phone screen, with Save outlined.](../images/educator-change-a-learners-or-cohorts-name-05-phone.png)

   *As Oliver Grant, on a phone: the sheet holds the same two fields.*

6. Check the new name at the top of the page. A message confirms **Name saved**.

   ![The learner's page, now headed Amarachi Nkosi and outlined, with the Name saved message.](../images/educator-change-a-learners-or-cohorts-name-06.png)

   *As Oliver Grant: the page shows the new name straight away.*

You can leave both names empty. The learner then shows by their email address.

## Rename a cohort

Two cohorts in the same organisation can't share a name. If you type a name already in use, the
dialog says **Another cohort already has this name**.

7. In the sidebar, select **Cohorts**.

   ![The Your Brand Dashboard. Cohorts in the sidebar is outlined.](../images/educator-change-a-learners-or-cohorts-name-07.png)

   *As Oliver Grant: **Cohorts** sits above **Learners**.*

   On a phone: open the navigation panel, then select **Cohorts**.

   ![The navigation panel open on a phone, with Cohorts under Teaching outlined.](../images/educator-change-a-learners-or-cohorts-name-07-phone.png)

   *As Oliver Grant, on a phone: the panel lists the same sections.*

8. On the **Cohorts** page, type the cohort's name in **Search**, then select the name. The
   **Cohorts** page lists each cohort with its status, learners and courses.

   ![The Cohorts page searched for Graduate. The name Graduate Programme is outlined.](../images/educator-change-a-learners-or-cohorts-name-08.png)

   *As Oliver Grant: each row shows the cohort's status and courses.*

   On a phone: each cohort is a card. Select the name at the top of the card.

   ![The Cohorts list on a phone, with the name Graduate Programme on its card outlined.](../images/educator-change-a-learners-or-cohorts-name-08-phone.png)

   *As Oliver Grant, on a phone: the card shows the same details as the row.*

9. Beside the cohort's name, select **Edit**.

   ![The Graduate Programme page, with the Edit button beside the cohort's name outlined.](../images/educator-change-a-learners-or-cohorts-name-09.png)

   *As Oliver Grant: a cohort's **Edit** sits in the same place as a learner's.*

10. In the dialog, change **Name**, then select **Save**. This example types
    **Graduate Programme 2027**.

    ![The Edit Graduate Programme dialog with the name Graduate Programme 2027 typed. Save is outlined.](../images/educator-change-a-learners-or-cohorts-name-10.png)

    *As Oliver Grant: the dialog starts with the current name filled in.*

    On a phone: the dialog opens as a sheet from the bottom of the screen.

    ![The Edit Graduate Programme sheet at the bottom of a phone screen, with Save outlined.](../images/educator-change-a-learners-or-cohorts-name-10-phone.png)

    *As Oliver Grant, on a phone: the sheet holds the same field.*

11. Check the new name at the top of the page. A message confirms **Name saved**.

    ![The cohort's page, now headed Graduate Programme 2027 and outlined, with the Name saved message.](../images/educator-change-a-learners-or-cohorts-name-11.png)

    *As Oliver Grant: the page shows the new name straight away.*

## Result

The learner and the cohort show their new names. The **Audit log** records each change, as
**Learner renamed** or **Cohort renamed**.

## Related pages

- [How to fix a learner's email](fix-a-learners-email.md)
- [How to deactivate a learner](deactivate-a-learner.md)
- [About educator roles](../reference/about-educator-roles.md)
- [About audit log entries](../reference/about-audit-log-entries.md)
