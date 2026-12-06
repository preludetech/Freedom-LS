---
flow: configure-messaging
audience: admin
part: 1 of 2
url_paths:
  - /
  - /admin/
  - /admin/freedom_ls_messaging_policy/sitemessagingconfig/
  - /admin/freedom_ls_messaging_policy/sitemessagingconfig/add/
  - /admin/freedom_ls_messaging_policy/cohortmessagingconfig/add/
  - /admin/freedom_ls_messaging_policy/learnermessagingconfig/add/
source_files:
  - freedom_ls/base/templates/partials/header_bar_user_menu.html
  - freedom_ls/messaging_policy/admin.py
  - freedom_ls/messaging_policy/forms.py
  - freedom_ls/messaging_policy/models.py
  - freedom_ls/messaging_policy/config.py
  - freedom_ls/messaging_policy/resolver.py
  - freedom_ls/messaging_policy/policy.py
  - freedom_ls/learner_management/admin_forms.py
  - freedom_ls/site_aware_models/admin.py
captured: 5a3762305
---

# How to choose who learners can message

Set who learners can start a conversation with, for the whole site, one cohort or one learner.

Part 1 of 2. Next: [How to start a conversation](../learner/start-a-conversation.md).

## Who this is for

Administrator

## What the settings mean

These settings decide one thing: who a learner can start a conversation with. They never stop an
educator from messaging their learners, and a learner can always reply to a message they get.

### The three settings

| Setting | When it is Open, a learner can start a conversation with | Open it when |
| --- | --- | --- |
| **Learner to educator** | Their educators who hold an offered role. See "Offered educator roles" below. | Learners should be able to ask staff for help. |
| **Learner to cohort peer** | Other learners in the same cohort. | A cohort works as a group and should talk to each other. |
| **Learner to course peer** | Other learners registered for the same course. | Learners on a course should find each other, across cohorts. |

### Open, Closed and Inherit

- **Open** allows it.
- **Closed** stops it. The learner can still reply to people who message them.
- **Inherit** makes no decision at this level. The system uses the next level that has decided.

Each setting can be made at several levels. The system looks at them in this order and uses the
first one that is **Open** or **Closed**:

1. The learner.
2. The learner's cohort.
3. The learner's organisation.
4. The site.
5. The built-in default.

So a learner's own setting beats their cohort's, a cohort's beats its organisation's, and so on.
A level you have never set behaves like **Inherit**.

The built-in default applies when every level is on **Inherit**. Unless whoever installed your
system changed it, **Learner to educator** is **Open** and both peer settings are **Closed**.

Two details:

- **Learner to course peer** can also be set for one course registration. That sits between the
  learner and the cohort.
- A cohort's **Learner to educator** setting covers educators who hold a role on that cohort. For
  an organisation admin or site admin, the system skips the cohort level.

A common pattern is to close a setting for the site, then open it for the cohorts that need it.

### Offered educator roles

When **Learner to educator** is open, a learner does not see every staff member. They are offered
only their educators who hold one of the roles you tick here. This setting exists for the site
only.

| Choice | Effect |
| --- | --- |
| **Use the settings default** | Uses the list your system was installed with. Unless that was changed, it is **Cohort admin** only. |
| One or more roles | Learners are offered their educators who hold any ticked role. |
| Nothing ticked | Learners are offered no educators, even where **Learner to educator** is open. |

Tick a role when the people who hold it should take questions from learners. For example, tick
**Cohort viewer** if your cohort viewers are tutors, and leave it clear if they are observers.
You cannot tick **Use the settings default** together with a role.

[About educator roles](../reference/about-educator-roles.md) explains what each role is. The list also shows
any custom role your site has that can see learners. See [About custom roles](../reference/about-custom-roles.md).

## Steps

The steps set the site first, then one cohort, then one learner. Stop after the level you need.

1. On any page, select your initials at the top right. The user menu opens.

   ![The Dashboard page. The circle with the initials DA at the top right of the header is outlined.](../images/admin-choose-who-learners-can-message-01.png)

   *As Administrator: your initials sit at the right of the header.*

2. In the user menu, select **Admin Panel**. The **Site administration** page opens.

   ![The user menu with Account, Educator Interface, Admin Panel and Sign Out. Admin Panel is outlined.](../images/admin-choose-who-learners-can-message-02.png)

   *As Administrator: the menu shows Admin Panel only to staff users.*

3. In the admin sidebar, under **Messaging policy**, select **Site messaging configs**.

   ![The Site administration page. The sidebar is scrolled to Messaging policy, and Site messaging configs is outlined.](../images/admin-choose-who-learners-can-message-03.png)

   *As Administrator: Messaging policy lists one page for each level you can set.*

4. On the **Site messaging configs** page, select **Add site messaging config**.

   ![The Site messaging configs page with no results. The Add site messaging config button is outlined.](../images/admin-choose-who-learners-can-message-04.png)

   *As Administrator: the list is empty until the site has its own messaging settings.*

5. On the **Add site messaging config** page, choose a value for each of the three settings.
   This example chooses **Closed** for **Learner to educator**, so no learner can start a
   conversation with an educator unless a cohort or learner setting opens it. It leaves the other
   two on **Inherit**, which keeps the built-in default.

   ![Site messaging settings. Learner to educator is outlined and set to Closed. The two peer settings are on Inherit.](../images/admin-choose-who-learners-can-message-05.png)

   *As Administrator: Closed stops learners across the site from starting a conversation with an educator.*

6. Under **Offered educator roles**, choose which educators learners are offered. To pick roles
   yourself, clear **Use the settings default**, then tick each role. This example ticks
   **Cohort admin** and **Cohort viewer**, so learners can message both.

   ![The Offered educator roles checkboxes, outlined. Cohort admin and Cohort viewer are ticked.](../images/admin-choose-who-learners-can-message-06.png)

   *As Administrator: only educators with a ticked role are offered to learners as people to message.*

7. Select **Save**.

   ![The Site messaging configs list with one row, outlined: Messaging config for DemoDev, Closed, Inherit, Inherit.](../images/admin-choose-who-learners-can-message-07.png)

   *As Administrator: the site now has one row, showing each of its three settings.*

8. To give one cohort its own settings, select **Cohort messaging configs** under **Messaging
   policy**, then the plus icon at the top right. Choose the cohort in **Cohort**, choose a value
   for each setting, and select **Save**. This example chooses **Open** for **Learner to educator**
   and **Learner to cohort peer**, so this cohort's learners can message their educators and each
   other although the site is closed.

   ![Cohort messaging settings, outlined. Learner to educator and Learner to cohort peer are Open, and Cohort is Cohort A.](../images/admin-choose-who-learners-can-message-08.png)

   *As Administrator: this cohort overrides the site, so its learners can message educators and each other.*

9. To give one learner their own settings, select **Learner messaging configs** under **Messaging
   policy**, then the plus icon at the top right. Enter the learner's email in **Learner email**,
   choose a value for each setting, and select **Save**. Choose an **Organisation** only when the
   email belongs to learners in more than one organisation. This example chooses **Closed** for
   **Learner to educator** and **Learner to cohort peer**, which beats the cohort's **Open**.

   ![Learner messaging settings, outlined. Learner email is filled in, and the educator and cohort peer settings are Closed.](../images/admin-choose-who-learners-can-message-09.png)

   *As Administrator: this one learner cannot start conversations, while the rest of the cohort still can.*

## Result

Each list under **Messaging policy** shows one row for every site, cohort or learner you set, with
its three values.

In the example, learners across the site cannot start a conversation with an educator. Learners
in the open cohort can message their cohort admins, their cohort viewers and each other. The one
closed learner cannot start a conversation with anyone, but can still reply to an educator.

To set an organisation's level, use **Organisation messaging configs** in the same way. To go
back to the level above, set a value to **Inherit** or delete the row.

## What happens next

A learner in the open cohort starts a conversation: [How to start a conversation](../learner/start-a-conversation.md).

## Related pages

- [About educator roles](../reference/about-educator-roles.md)
- [How to start a conversation](../learner/start-a-conversation.md)
- [How to message a learner](../educator/message-a-learner.md)
- [How to read a learner's conversations](../educator/read-a-learners-conversations.md)
- [Administrator pages](index.md)
