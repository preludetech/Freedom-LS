---
flow: message-a-learner
audience: educator
part: 1 of 2
url_paths:
  - /educator/organisations/<id>/dashboard
  - /educator/organisations/<id>/learners
  - /educator/organisations/<id>/learners/<id>
  - /educator/organisations/<id>/learners/<id>/__tabs/messages
  - /messages/
  - /messages/new/
  - /messages/<id>/
source_files:
  - freedom_ls/educator_interface/panels/learner/instance_view.py
  - freedom_ls/educator_interface/panels/learner/messages.py
  - freedom_ls/educator_interface/panels/learner/quick_view.py
  - freedom_ls/educator_interface/messaging.py
  - freedom_ls/educator_interface/templates/educator_interface/panels/learner_messages.html
  - freedom_ls/educator_interface/templates/educator_interface/quick_views/learner.html
  - freedom_ls/messaging_policy/policy.py
  - freedom_ls/comms/messaging_urls.py
  - freedom_ls/comms/messaging_views.py
  - freedom_ls/comms/templatetags/comms_tags.py
  - freedom_ls/comms/templates/comms/thread.html
  - freedom_ls/comms/templates/comms/start.html
  - freedom_ls/comms/templates/comms/partials/messages_button.html
  - freedom_ls/comms/templates/comms/partials/messages_panel.html
  - freedom_ls/comms/templates/comms/partials/messages_panel_row.html
  - freedom_ls/comms/templates/comms/partials/unread_badge.html
  - freedom_ls/comms/templates/comms/partials/conversation_list.html
  - freedom_ls/comms/templates/comms/partials/conversation_row.html
  - freedom_ls/comms/templates/comms/partials/new_message_button.html
  - freedom_ls/comms/templates/comms/partials/new_conversation_pane.html
  - freedom_ls/comms/templates/comms/partials/recipient_picker.html
  - freedom_ls/comms/templates/comms/partials/thread.html
  - freedom_ls/comms/templates/comms/partials/message_entry.html
  - freedom_ls/comms/templates/comms/partials/composer.html
  - freedom_ls/comms/templates/comms/partials/participant_avatar.html
  - freedom_ls/base/templates/partials/header_bar.html
  - freedom_ls/base/templates/partials/header_bar_user_menu.html
  - freedom_ls/base/templates/_base.html
  - freedom_ls/role_based_permissions/roles.py
  - freedom_ls/learner_management/capabilities.py
  - freedom_ls/learner_management/queries.py
  - freedom_ls/learner_management/role_assignment.py
captured: 049c2a7bd
---

# How to message a learner

Write to a learner you look after from their page in the educator interface. You have one
conversation with each learner, so your message joins any you have sent them before. This
example signs in as Elena Rossi, an educator at Your Brand, and writes to Lerato Molefe.

Part 1 of 2. Next: [How to reply to a message](../learner/reply-to-a-message.md).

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
| Question bank viewer | No |
| Mark moderator | Yes |
| Content maintainer | No |

The table shows the standard roles. [About educator roles](../reference/about-educator-roles.md)
says what each role covers. You can message every learner you can see in the educator interface.
Messaging settings do not limit you: they only decide who learners can start a
conversation with.

## Steps

1. Open the educator **Dashboard** (see [How to navigate to the educator interface](navigate-to-the-educator-interface.md)).

2. In the sidebar, select **Learners**. Then select the learner's name. The learner's page opens,
   with the tabs **Overview**, **Courses**, **Messages** and **History**.

   ![The Learners page listing three learners. The name Lerato Molefe is outlined.](../images/educator-message-a-learner-02.png)

   *As Elena Rossi: the list holds the learners in the cohorts she looks after.*

   On a phone: open the sidebar with the **Open navigation panel** button, three lines beside the
   page title, to reach **Learners**. Each learner is then a card: select the learner's name at
   the top of their card.

   ![The Learners list on a phone, shown as cards. The name Lerato Molefe on her card is outlined.](../images/educator-message-a-learner-02-phone.png)

   *As Elena Rossi, on a phone: each card shows the learner's status, cohorts and courses.*

3. On the learner's page, select the **Messages** tab. The tab holds your conversation with the
   learner and a message box.

   ![Lerato Molefe's page with the tabs Overview, Courses, Messages and History. The Messages tab is outlined.](../images/educator-message-a-learner-03.png)

   *As Elena Rossi: the tabs sit under the learner's name.*

4. Type your message in **Message to** the learner, then select **Send**. Earlier messages sit
   above the box, newest at the bottom. Before your first message the tab says there are no
   messages yet.

   ![The Messages tab with earlier messages above the box. A new message is typed in the box and the Send button is outlined.](../images/educator-message-a-learner-04.png)

   *As Elena Rossi: her earlier messages with Lerato sit above the box.*

   On a phone: **Send** is a button with a paper plane on it, under the message box.

   ![The Messages tab on a phone, with a message typed and the paper plane Send button outlined.](../images/educator-message-a-learner-04-phone.png)

   *As Elena Rossi, on a phone: the button sits at the bottom right, beside Ctrl+Enter to send.*

5. Check that your message shows above the message box.

   ![The Messages tab with the sent message outlined under the line You, Just now.](../images/educator-message-a-learner-05.png)

   *As Elena Rossi: her message sits on the right, and the message box is empty again.*

## Result

Your message is at the bottom of the conversation and the message box is empty. The learner sees
it within a few seconds, and can reply even when their settings stop them from starting a
conversation.

## What happens next

The learner reads your message and replies: [How to reply to a message](../learner/reply-to-a-message.md).

## Related pages

- [How to reply to a message](../learner/reply-to-a-message.md)
- [How to choose who learners can message](../admin/choose-who-learners-can-message.md)
- [Educator pages](index.md)
