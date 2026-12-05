---
flow: configure-messaging
audience: admin
part: 1 of 3
url_paths:
  - /admin/freedom_ls_messaging_policy/sitemessagingconfig/
  - /admin/freedom_ls_messaging_policy/sitemessagingconfig/add/
  - /admin/freedom_ls_messaging_policy/cohortmessagingconfig/add/
  - /admin/freedom_ls_messaging_policy/learnermessagingconfig/add/
source_files:
  - freedom_ls/messaging_policy/admin.py
  - freedom_ls/messaging_policy/forms.py
  - freedom_ls/messaging_policy/models.py
  - freedom_ls/learner_management/admin_forms.py
  - freedom_ls/site_aware_models/admin.py
captured: 4710bee30
---

# How to choose who learners can message

Set who learners can start a conversation with, for the whole site, one cohort or one learner.

Part 1 of 3. Next: [How to start a conversation](../learner/start-a-conversation.md).

## Who this is for

Administrator

## How the settings fit together

Each setting is **Open**, **Closed** or **Inherit**. **Inherit** uses the next level up.
The most specific level wins: a learner, then a cohort, then an organisation, then the site.

- **Learner to educator** lets learners start a conversation with their educators.
- **Learner to cohort peer** lets learners message other learners in their cohort.
- **Learner to course peer** lets learners message other learners on the same course.

These settings control who a learner can start a conversation with. Educators can always
message their learners, and a learner can always reply.

## Steps

1. In the admin sidebar, under **Messaging policy**, select **Site messaging configs**. Then select
   **Add site messaging config**.

   ![The Site messaging configs page with no results. The Add site messaging config button is outlined.](../images/admin-choose-who-learners-can-message-01.png)
   *As Administrator: the list is empty until the site has its own messaging settings.*

2. On the **Add site messaging config** page, set **Learner to educator** to **Closed**. Leave the
   other two settings on **Inherit**.

   ![Site messaging settings. Learner to educator is outlined and set to Closed. The two peer settings are on Inherit.](../images/admin-choose-who-learners-can-message-02.png)
   *As Administrator: Closed stops learners across the site from starting a conversation with an educator.*

3. Under **Offered educator roles**, clear **Use the settings default**. Then select **Cohort admin**
   and **Cohort viewer**.

   ![The Offered educator roles checkboxes, outlined. Cohort admin and Cohort viewer are ticked.](../images/admin-choose-who-learners-can-message-03.png)
   *As Administrator: only educators with a ticked role are offered to learners as people to message.*

4. Select **Save**.

   ![The Site messaging configs list with one row, outlined: Messaging config for DemoDev, Closed, Inherit, Inherit.](../images/admin-choose-who-learners-can-message-04.png)
   *As Administrator: the site now has one row, showing each of its three settings.*

5. Under **Messaging policy**, select **Cohort messaging configs**, then the plus icon at the top right.
   Choose the cohort in **Cohort**, set **Learner to educator** and **Learner to cohort peer** to
   **Open**, and select **Save**.

   ![Cohort messaging settings, outlined. Learner to educator and Learner to cohort peer are Open, and Cohort is Cohort A.](../images/admin-choose-who-learners-can-message-05.png)
   *As Administrator: this cohort overrides the site, so its learners can message educators and each other.*

6. Under **Messaging policy**, select **Learner messaging configs**, then the plus icon at the top right.
   Enter the learner's email in **Learner email**, set **Learner to educator** and
   **Learner to cohort peer** to **Closed**, and select **Save**.

   ![Learner messaging settings, outlined. Learner email is filled in, and the educator and cohort peer settings are Closed.](../images/admin-choose-who-learners-can-message-06.png)
   *As Administrator: this one learner cannot start conversations, while the rest of the cohort still can.*

## Result

Learners across the site cannot start a conversation with an educator. Learners in the cohort
you opened can message their cohort admins, their cohort viewers and each other. The one learner
you closed cannot start a conversation with anyone, but can still reply to an educator.

To set an organisation's level, use **Organisation messaging configs** in the same way.

## What happens next

A learner in the open cohort starts a conversation: [How to start a conversation](../learner/start-a-conversation.md).

## Related pages

- [How to start a conversation](../learner/start-a-conversation.md)
- [How to reply to a learner](../educator/reply-to-a-learner.md)
- [Administrator pages](index.md)
- [User manual](../index.md)
