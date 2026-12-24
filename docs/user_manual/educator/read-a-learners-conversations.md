---
flow: read-a-learners-conversations
audience: educator
url_paths:
  - /educator/organisations/<id>/dashboard
  - /educator/organisations/<id>/learners
  - /educator/organisations/<id>/learners/<id>
  - /educator/organisations/<id>/learners/<id>/__tabs/messages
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
captured: 049c2a7bd
---

# How to read a learner's conversations

Read the messages a learner and their other educators have sent each other. This example signs in
as Oliver Grant, the organisation admin at Your Brand, and reads Lerato Molefe's conversation
with her cohort admin, Elena Rossi.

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
| Content maintainer | No |

The table shows the standard roles. [About educator roles](../reference/about-educator-roles.md)
says what each role covers. Staff with other roles see only their own conversation with a learner.

## What you can and cannot see

- You see a learner's conversations with the people who are their educators now. A conversation
  with someone who no longer has a role over the learner is not listed.
- You do not see messages between learners.
- You read one learner at a time. There is no single list of every conversation on the site.
- You cannot reply in someone else's conversation. To write to the learner yourself, use your own
  conversation with them on the same tab.
- Each conversation you open is recorded against the learner, with your name and the time.

Use this to check that a learner is getting answers, or to follow up a concern. Open only the
conversations you need, because every opening is on the record.

## Steps

1. Open the educator **Dashboard** (see [How to navigate to the educator interface](navigate-to-the-educator-interface.md)).

2. In the sidebar, select **Learners**. Then select the learner's name. The learner's page opens.
   In a long list, type part of the name in the search box first. Your organisation's name and
   logo show at the top of the sidebar.

   ![The Learners page with Lerato typed in the search box, leaving two learners. The name Lerato Molefe is outlined.](../images/educator-read-a-learners-conversations-02.png)

   *As Oliver Grant: the list holds every learner in Your Brand, and the search narrows it to two.*

   On a phone: open the sidebar with the **Open navigation panel** button, three lines beside the
   page title, to reach **Learners**. Each learner is then a card: select the learner's name at
   the top of their card.

   ![The Learners list on a phone, shown as cards. The name Lerato Molefe on her card is outlined.](../images/educator-read-a-learners-conversations-02-phone.png)

   *As Oliver Grant, on a phone: scroll down the cards to find the learner, or search for them.*

3. On the learner's page, select the **Messages** tab. Find **Other educator conversations**, under
   your own conversation with the learner.

   ![Lerato Molefe's Messages tab. The Other educator conversations panel, outlined, lists Elena Rossi and Victor Ahmed.](../images/educator-read-a-learners-conversations-03.png)

   *As Oliver Grant: each row shows the educator, the start of the latest message and when it was sent.*

4. Select the conversation you want to read.

   ![The Other educator conversations panel. The row for Elena Rossi is outlined.](../images/educator-read-a-learners-conversations-04.png)

   *As Oliver Grant: the whole row opens the conversation.*

5. Read the conversation. To see older messages, select **Load earlier messages**. When you have
   finished, select **Close**.

   ![The Conversation with Elena Rossi dialog, showing messages between Lerato Molefe and Elena Rossi, a Read only notice and an outlined Close button.](../images/educator-read-a-learners-conversations-05.png)

   *As Oliver Grant: the notice at the bottom says he is reading as an organisation admin, and there is no message box.*

   On a phone: the conversation opens as a sheet from the bottom of the screen, with **Close** at
   the bottom left.

   ![The conversation on a phone, as a sheet over the learner's page. The Close button is outlined.](../images/educator-read-a-learners-conversations-05-phone.png)

   *As Oliver Grant, on a phone: the cross at the top right closes the sheet too.*

## Result

You have read the conversation, and nothing in it changed. Your reading is recorded against the
learner, with your name and the time.

If **Other educator conversations** is missing, your role does not include reading other
educators' conversations. If it says **No other educator conversations.**, no other current
educator has exchanged messages with this learner.

## Related pages

- [How to message a learner](message-a-learner.md)
- [About educator roles](../reference/about-educator-roles.md)
- [How to choose who learners can message](../admin/choose-who-learners-can-message.md)
- [Educator pages](index.md)
