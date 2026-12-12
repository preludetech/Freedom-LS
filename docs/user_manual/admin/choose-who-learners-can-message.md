---
flow: configure-messaging
audience: admin
part: 1 of 2
url_paths:
  - /admin/
  - /admin/freedom_ls_messaging_policy/sitemessagingconfig/
  - /admin/freedom_ls_messaging_policy/sitemessagingconfig/add/
source_files:
  - freedom_ls/base/templates/partials/header_bar_user_menu.html
  - freedom_ls/messaging_policy/admin.py
  - freedom_ls/messaging_policy/forms.py
  - freedom_ls/messaging_policy/models.py
  - freedom_ls/messaging_policy/config.py
  - freedom_ls/messaging_policy/resolver.py
  - freedom_ls/messaging_policy/chains.py
  - freedom_ls/messaging_policy/policy.py
  - freedom_ls/site_aware_models/admin.py
captured: 0fc2996ae
---

# How to choose who learners can message

Set who learners across the whole site can start a conversation with, and which educators they are offered.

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
2. The course registration. Only **Learner to course peer** can be set here.
3. The learner's cohort.
4. The learner's organisation.
5. The site.
6. The built-in default.

So a learner's own setting beats their cohort's, a cohort's beats its organisation's, and so on.
A level nobody has set behaves like **Inherit**.

The built-in default applies when every level is on **Inherit**. Unless whoever installed your
system changed it, **Learner to educator** is **Open** and both peer settings are **Closed**.

A cohort's **Learner to educator** setting covers educators who hold a role on that cohort. For
an organisation admin or site admin, the system skips the cohort level.

This page sets the site level, in the Admin Panel. The levels below it are set in the educator
interface, by an organisation admin or site admin. Cohort admins cannot change them.

- **Organisation:** the **Settings** tab of the **Organisation settings** page.
- **Cohort** and **learner:** the **Settings** tab of the cohort or learner.
- **Course registration:** the **Messaging settings** action on the registration's row.

There the choice reads **Use default** instead of **Inherit**, and each setting shows the value it
would take from the level above.

A common pattern is to close a setting for the site, then open it for the cohorts that need it.

### Offered educator roles

When **Learner to educator** is open, a learner does not see every staff member. They are offered
only their educators who hold one of the roles you tick here.

| Choice | Effect |
| --- | --- |
| **Use the settings default** | Uses the list your system was installed with. Unless that was changed, it is **Cohort admin** only. |
| One or more roles | Learners are offered their educators who hold any ticked role. |
| Nothing ticked | Learners are offered no educators, even where **Learner to educator** is open. |

Tick a role when the people who hold it should take questions from learners. For example, tick
**Cohort viewer** if your cohort viewers are tutors, and leave it clear if they are observers.
You cannot tick **Use the settings default** together with a role.

An organisation can choose its own list in its organisation settings. Its list replaces yours
for roles given on an organisation or a cohort, such as **Organisation admin**, **Cohort admin**
and **Cohort viewer**, for that organisation's learners. Roles that cover the whole site, such as
**Site admin**, always follow your list.

[About educator roles](../reference/about-educator-roles.md) explains what each role is. The list also shows
any custom role your site has that can see learners. See [About custom roles](../reference/about-custom-roles.md).

## Steps

1. Open the **Site administration** page (see [How to open the Admin Panel](open-the-admin-panel.md)).

2. On the **Site administration** page, under **Messaging policy**, select **Site messaging configs**. The page lists the site's own messaging settings, one row for each.

   ![The Site administration page, scrolled to Messaging policy. Site messaging configs is outlined.](../images/admin-choose-who-learners-can-message-02.png)

   *As Administrator: Messaging policy holds one page, for the site's settings.*

3. On the **Site messaging configs** page, select **Add site messaging config**. The form for the site's settings opens.

   ![The Site messaging configs page with no results. The Add site messaging config button is outlined.](../images/admin-choose-who-learners-can-message-03.png)

   *As Administrator: the list is empty until the site has its own messaging settings.*

4. On the **Add site messaging config** page, choose a value for each of the three settings.
   This example chooses **Closed** for **Learner to educator**, so no learner can start a
   conversation with an educator unless a level below the site opens it. It leaves the other
   two on **Inherit**, which keeps the built-in default.

   ![Site messaging settings. Learner to educator is outlined and set to Closed. The two peer settings are on Inherit.](../images/admin-choose-who-learners-can-message-04.png)

   *As Administrator: Closed stops learners across the site from starting a conversation with an educator.*

5. Under **Offered educator roles**, choose which educators learners are offered. To pick roles
   yourself, clear **Use the settings default**, then tick each role. This example ticks
   **Cohort admin** and **Cohort viewer**, so learners can message both.

   ![The Offered educator roles checkboxes, outlined. Cohort admin and Cohort viewer are ticked.](../images/admin-choose-who-learners-can-message-05.png)

   *As Administrator: only educators with a ticked role are offered to learners as people to message.*

6. Select **Save**. The list shows the new row.

   ![The Site messaging configs list with one row, outlined: Messaging config for DemoDev, Closed, Inherit, Inherit.](../images/admin-choose-who-learners-can-message-06.png)

   *As Administrator: the site now has one row, showing each of its three settings.*

## Result

The **Site messaging configs** list shows one row for the site, with its three values. The site
can have only one row. To change it, select the row, and to go back to the built-in defaults,
delete it.

In the example, learners across the site cannot start a conversation with an educator. In the
next part, an organisation admin has opened **Learner to educator** and **Learner to cohort
peer** for one cohort in the educator interface. Learners in that cohort can message their cohort
admins, their cohort viewers and each other.

## What happens next

A learner in the open cohort starts a conversation: [How to start a conversation](../learner/start-a-conversation.md).

## Related pages

- [About educator roles](../reference/about-educator-roles.md)
- [How to start a conversation](../learner/start-a-conversation.md)
- [How to message a learner](../educator/message-a-learner.md)
- [How to read a learner's conversations](../educator/read-a-learners-conversations.md)
- [Administrator pages](index.md)
