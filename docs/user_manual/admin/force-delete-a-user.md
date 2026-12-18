---
flow: force-delete-a-user
audience: admin
url_paths:
  - /admin/
  - /admin/freedom_ls_accounts/user/
  - /admin/freedom_ls_accounts/user/<id>/change/
  - /admin/freedom_ls_accounts/user/<id>/force-delete-one/
  - /admin/freedom_ls_accounts/user/force-delete/
  - /admin/freedom_ls_audit_log/auditlogentry/
  - /admin/freedom_ls_audit_log/auditlogentry/<id>/change/
  - /educator/organisations/<id>/audit-log
  - /admin/freedom_ls_learner_management/learner/
  - /admin/freedom_ls_learner_management/learner/<id>/change/
  - /admin/freedom_ls_learner_management/learner/force-delete/
source_files:
  - freedom_ls/base/templates/partials/header_bar_user_menu.html
  - freedom_ls/learner_progress/admin.py
  - freedom_ls/learner_progress/force_delete_admin.py
  - freedom_ls/learner_progress/force_delete.py
  - freedom_ls/learner_progress/models.py
  - freedom_ls/learner_progress/templates/admin/learner_progress/force_delete_confirm.html
  - freedom_ls/accounts/admin.py
  - freedom_ls/accounts/config.py
  - freedom_ls/accounts/middleware.py
  - freedom_ls/course_applications/admin.py
  - freedom_ls/audit_log/admin.py
  - freedom_ls/audit_log/actions.py
  - freedom_ls/audit_log/models.py
  - freedom_ls/educator_interface/panels/audit_log/config.py
  - freedom_ls/educator_interface/panels/audit_log/data_tables.py
  - freedom_ls/educator_interface/panels/audit_log/scope.py
  - freedom_ls/site_aware_models/admin.py
  - freedom_ls/form_engine/models.py
captured: f9d0c1c0e
---

# How to force delete a user

Erase a person's account and every record that hangs off it, with a reason the audit log keeps.
This example signs in as Samuel Adeyemi, a superuser, and erases the records of learners who
asked for it.

## Who this is for

Administrator. You need to be a superuser. Other staff see no **Force delete** button and no
force delete action.

## Deactivate or force delete

The admin has no ordinary **Delete** for users, for anyone. Records must be kept, so the usual
way to stop someone using the site is to deactivate them. Force delete is for the rare case
where the records themselves must go, such as a person's request to erase their data.

| Choice | What it does | Pick it when |
| --- | --- | --- |
| Deactivate the user | Clear **Is active** on the user's page. They can no longer sign in. Everything they did stays | The person has left, or must lose access |
| Deactivate a learner | On the learner's page in the educator interface. They can no longer use that organisation, but their account can still sign in | They should leave one organisation only |
| Force delete a user | Erases the account and all of its records, in every organisation | The person's records must be erased |
| Force delete a learner | Erases the person's records in one organisation. The account and their other organisations stay | Only one organisation's records must be erased |

Force delete can't be undone.

### What force delete erases

A user force delete erases the account and everything that points at it. That covers each
learner record in every organisation, with its cohort memberships, course registrations and
course progress. It also covers topic progress, quiz attempts with their answers and mark
moderations, extra attempts staff gave them, uploaded files, email addresses and legal consents.

It also erases records that match only the person's email address. An application someone made
before they had an account is one. The confirmation page lists these under **Also erased, found
by email address**.

A learner force delete erases that one learner record and its progress, quiz attempts,
answers, mark moderations and extra attempts in that organisation. A quiz answered outside any course stays with the account.

### What stays

- The audit log. Every entry stays, including the new ones that record the force delete.
- The person's name and email address in those entries, as their label.
- Mark moderations the person made as a mark moderator, on other learners' attempts. Each
  still names them.
- For a learner force delete: the user account and their learner records in other
  organisations.

### When force delete can't run

Some records are kept on purpose and can't be deleted from the admin. When the person has one of
a kind force delete isn't allowed to erase, the page says **Force delete cannot run** and names
it. Nothing is erased. Ask whoever runs your system.

### What the audit log records

Each force delete writes its entries before anything is erased. Each entry holds who did it, when,
the reason and how many of each record went.

- A user force delete writes one **user.deleted** entry, which belongs to no organisation, plus
  one **Learner force deleted** entry in each organisation the person belonged to.
- A learner force delete writes one **Learner force deleted** entry in that organisation.

The Django admin lists a **Learner force deleted** entry as **learner.removed**, and a **User
force deleted** entry as **user.deleted**. Each organisation's admins see their **Learner force
deleted** entry in that organisation's **Audit log** in the educator interface. The **User force
deleted** entry is site-wide: only site admins see it there, marked **Site-wide**, in every
organisation's **Audit log** (see [About audit log entries](../reference/about-audit-log-entries.md)).

### Last active

The **Users** list shows **Last active**: when the person last used the site while signed in.
It moves at most once every five minutes by default, so it is accurate to a few minutes. A dash
means they have never used the site while signed in. Check it before you deactivate or erase
someone you believe has left.

## Force delete one user

1. Open the **Site administration** page (see [How to open the Admin Panel](open-the-admin-panel.md)).

2. On the **Site administration** page, under **Accounts**, select **Users**.

   ![The Site administration page. Users, under Accounts, is outlined.](../images/admin-force-delete-a-user-02.png)

   *As Samuel Adeyemi: the Accounts group holds the Users page.*

3. On the **Users** page, type part of the person's email address in the search box and press
   `Enter`. This example searches for `dlamini`. The page lists the matching users, with **Is staff**,
   **Is active** and **Last active** columns.

   ![The Users list filtered to three email addresses. The search box is outlined.](../images/admin-force-delete-a-user-03.png)

   *As Samuel Adeyemi: Last active shows when each person last used the site.*

4. Select the person's email address. Their user page opens. The tick box at the start of the
   row selects the row for an action instead.

   ![The users table. The email address nomvula.dlamini@yourbrand.test in the second row is outlined.](../images/admin-force-delete-a-user-04.png)

   *As Samuel Adeyemi: the email address opens the user's page.*

5. On the user's page, select **Force delete** at the top right.

   ![A user's page with History and a red Force delete button at the top right. Force delete is outlined. There is no Delete button.](../images/admin-force-delete-a-user-05.png)

   *As Samuel Adeyemi: Force delete shows only to superusers.*

6. On the **Force delete users** page, read **What will be deleted**. Each line names a kind of
   record and how many will go. Select a line to list the records.

   ![The Force delete users page. What will be deleted is outlined and lists record kinds with counts, such as Learners (2) and Question answers (5).](../images/admin-force-delete-a-user-06.png)

   *As Samuel Adeyemi: the page lists every record the force delete erases.*

   To keep the records, select **deactivate the user** at the top and clear **Is active**
   instead.

7. In **Reason**, say why the records must go. The reason is kept with every audit entry. This
   example enters a reference to the person's erasure request.

   ![The Reason box holding an example reason, outlined, above the red Force delete button and Cancel.](../images/admin-force-delete-a-user-07.png)

   *As Samuel Adeyemi: the reason is required.*

8. Select **Force delete**. The **Users** list opens with the message **Force deleted 1 user.**

   ![The Users list with the message Force deleted 1 user. outlined at the top.](../images/admin-force-delete-a-user-08.png)

   *As Samuel Adeyemi: the person no longer appears in the list.*

## Find the audit entries

9. In the admin sidebar, under **Audit log**, select **Audit log entries**. The newest entries
   come first. Find the **user.deleted** row for the person, and the **learner.removed** row for
   each of their organisations.

   ![Audit log entries. Three rows are outlined: two learner.removed rows with an organisation each, and one user.deleted row with none.](../images/admin-force-delete-a-user-09.png)

   *As Samuel Adeyemi: one entry for the account, and one for each organisation.*

10. Select the date in the **user.deleted** row. The entry opens, read-only. It shows the
    **Reason** and, under **Details**, how many of each record went and the person's
    organisations.

    ![A user.deleted entry scrolled to its Reason field, outlined, with Details listing record counts below it.](../images/admin-force-delete-a-user-10.png)

    *As Samuel Adeyemi: the entry keeps the reason and the counts.*

11. To see what an organisation's admins see, select your initials, then **Educator Interface**.
    The sidebar names the organisation at the top. Choose another one there if you need it.
    Select **Audit log** under **Administration**. The **Learner force deleted** row is at the
    top. Select its arrow to read the reason. As a site admin you also see the **User force
    deleted** row, marked **Site-wide**. The organisation's own admins don't see that row.

    ![The educator Audit log for Your Brand. The Learner force deleted row, open on its reason, and the User force deleted row marked Site-wide are outlined.](../images/admin-force-delete-a-user-11.png)

    *As Samuel Adeyemi: each organisation's audit log shows its own loss, and site admins see the site-wide entry too.*

## Force delete several users at once

Use this when one reason covers everyone, such as a batch of erasure requests. You can select up
to 500 users at a time.

12. On the **Users** page, tick the box at the start of each person's row. In the bar at the
    bottom, choose **Force delete selected users**, then select **Run**.

    ![The Users list with two rows ticked. The bottom bar, outlined, shows Force delete selected users, Run and 2 of 8 selected.](../images/admin-force-delete-a-user-12.png)

    *As Samuel Adeyemi: the action opens the same confirmation page for all the selected users.*

13. On the **Force delete users** page, check **What will be deleted** and **Also erased, found
    by email address**. Enter one reason, then select **Force delete**, or select **Cancel** to
    go back.

    ![The confirmation page for two users. Also erased, found by email address, outlined, lists Anonymous applicants (1).](../images/admin-force-delete-a-user-13.png)

    *As Samuel Adeyemi: records found by email address go too.*

If your own account is among those selected, the page warns you. You are signed out when it goes.

## Force delete a learner in one organisation

14. In the admin sidebar, under **Learner management**, select **Learners**. Search for the
    person. They have one row for each organisation. Select the email address in the row for the
    organisation whose records must go.

    ![The Learners list with two rows for one email address, one for Your Brand and one for Northwind Logistics. The Your Brand email is outlined.](../images/admin-force-delete-a-user-14.png)

    *As Samuel Adeyemi: each row is one person in one organisation.*

15. On the learner's page, select **Force delete** at the top right.

    ![A read-only learner page showing email, organisation Your Brand and Is active. The Force delete button is outlined.](../images/admin-force-delete-a-user-15.png)

    *As Samuel Adeyemi: the learner's page changes nothing else.*

16. On the **Force delete learners** page, read what stays and what goes. Enter a reason and
    select **Force delete**.

    ![Force delete learners. The line saying the user account and other organisations stay is outlined, above What will be deleted.](../images/admin-force-delete-a-user-16.png)

    *As Samuel Adeyemi: the account and the person's other organisations stay.*

## Result

The person's records are gone, and the audit log holds who erased them, when, why and how many of
each. The **Users** or **Learners** list confirms how many were force deleted.

## Related pages

- [About quiz attempt records](../reference/about-quiz-attempt-records.md)
- [About audit log entries](../reference/about-audit-log-entries.md)
- [How to open the Admin Panel](open-the-admin-panel.md)
- [How to review automatic exits](review-automatic-exits.md)
- [Administrator pages](index.md)
- [User manual](../index.md)
