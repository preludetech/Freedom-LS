---
flow: read-a-learners-conversations
audience: educator
url_paths:
  - /educator/organisations/<id>/dashboard
  - /educator/organisations/<id>/learners
  - /educator/organisations/<id>/learners/<id>
  - /educator/organisations/<id>/learners/<id>/__tabs/messages
  - /educator/organisations/<id>/learners/<id>/__tabs/history
source_files:
  - freedom_ls/base/templates/partials/header_bar_user_menu.html
  - freedom_ls/educator_interface/panels/learner/instance_view.py
  - freedom_ls/educator_interface/panels/learner/messages.py
  - freedom_ls/educator_interface/messaging.py
  - freedom_ls/educator_interface/templates/educator_interface/panels/learner_messages.html
  - freedom_ls/educator_interface/templates/educator_interface/panels/learner_other_conversations.html
  - freedom_ls/educator_interface/templates/educator_interface/modal/conversation_oversight.html
  - freedom_ls/comms/templates/comms/partials/thread.html
  - freedom_ls/comms/templates/comms/partials/message_entry.html
  - freedom_ls/role_based_permissions/roles.py
  - freedom_ls/learner_management/capabilities.py
  - freedom_ls/learner_management/queries.py
  - freedom_ls/learner_management/role_assignment.py
  - freedom_ls/messaging_policy/policy.py
captured: e80027c67
---

# How to read a learner's conversations

Read the messages a learner and their other educators have sent each other.

## Who this is for

Educator.

## Who can do this

| Role | Can do this |
| --- | --- |
| Site admin | Yes |
| Organisation admin | Yes |
| Cohort admin | No |
| Cohort viewer | No |
| Organisation staff viewer | No |
| Organisation staff and roles viewer | No |
| Question bank viewer | No |
| Mark moderator | No |

The table shows the standard roles. [About educator roles](../reference/about-educator-roles.md)
says what each role covers. Staff with other roles see only their own conversation with a learner.

## What you can and cannot see

- You see a learner's conversations with the people who are their educators now. A conversation
  with someone who no longer has a role over the learner is not listed.
- You do not see messages between learners.
- You read one learner at a time. There is no single list of every conversation on the site.
- You cannot reply in someone else's conversation. To write to the learner yourself, use your own
  conversation with them on the same tab.
- Each conversation you open is recorded in the learner's history, with your name and the time.
  Anyone who can open the learner's **History** tab can see that record.

Use this to check that a learner is getting answers, or to follow up a concern. Open only the
conversations you need, because every opening is on the record.

## Steps

1. Open the educator **Dashboard** (see [How to navigate to the educator interface](navigate-to-the-educator-interface.md)).

2. In the sidebar, select **Learners**. Then select the learner's name. The learner's page opens.

   ![The Learners page listing the learners in the organisation. The name Lena Learner is outlined.](../images/educator-read-a-learners-conversations-02.png)

   *As Educator: the list holds every learner in your organisation.*

3. On the learner's page, select the **Messages** tab. Find **Other educator conversations**, under
   your own conversation with the learner.

   ![Lena Learner's Messages tab. The Other educator conversations panel, outlined, lists Eve Educator and Vic Viewer.](../images/educator-read-a-learners-conversations-03.png)

   *As Educator: each row shows the educator, the start of the latest message and when it was sent.*

4. Select the conversation you want to read.

   ![The Other educator conversations panel. The row for Eve Educator is outlined.](../images/educator-read-a-learners-conversations-04.png)

   *As Educator: the whole row opens the conversation.*

5. Read the conversation. To see older messages, select **Load earlier messages**. When you have
   finished, select **Close**.

   ![The Conversation with Eve Educator dialog, showing messages between Lena Learner and Eve Educator, a Read only notice and a Close button.](../images/educator-read-a-learners-conversations-05.png)

   *As Educator: the notice at the bottom says you are reading as an organisation admin, and there is no message box.*

6. To see who has read the learner's conversations, select the **History** tab. The tab lists each change and each reading of the learner's records, newest first.

   ![Lena Learner's History tab. The newest entry, outlined, reads Conversation viewed, by Orla Admin, with the date and time.](../images/educator-read-a-learners-conversations-06.png)

   *As Educator: every opening of a conversation adds a Conversation viewed entry.*

## Result

You have read the conversation, and nothing in it changed. The learner's **History** tab holds a
**Conversation viewed** entry with your name.

If **Other educator conversations** is missing, your role does not include reading other
educators' conversations. If it says **No other educator conversations.**, no other current
educator has exchanged messages with this learner.

## Related pages

- [How to message a learner](message-a-learner.md)
- [About educator roles](../reference/about-educator-roles.md)
- [How to choose who learners can message](../admin/choose-who-learners-can-message.md)
- [Educator pages](index.md)
