---
flow: message-a-learner
audience: educator
part: 1 of 2
url_paths:
  - /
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
captured: 5a3762305
---

# How to message a learner

Start a conversation with a learner you look after, and reply when a learner writes to you.

Part 1 of 2. Next: [How to reply to a message](../learner/reply-to-a-message.md).

## Who this is for

Educator. You can message every learner you can see in the educator interface. The site's
messaging settings do not limit you: they only decide who learners can start a conversation with.

## Start a conversation

There are three ways in. All of them reach the same conversation, so use whichever is closest.

| Start from | Use it when |
| --- | --- |
| The learner's page | You are already looking at the learner. The steps below use this way. |
| The quick view on the **Learners** page | You want to send a short message without leaving the list. |
| **New message** in the **Messages** panel | You are in your messages, or you want to write to a colleague. |

You have one conversation with each person. If you have written to this learner before, each way
opens that conversation, with your earlier messages above the message box.

1. On any page, select your initials at the top right. The user menu opens.

   ![The Dashboard page. The circle with the initials EE at the top right of the header is outlined.](../images/educator-message-a-learner-01.png)

   *As Educator: your initials sit beside the speech bubble and bell icons.*

2. In the user menu, select **Educator Interface**. The educator **Dashboard** opens.

   ![The user menu with Account, Educator Interface and Sign Out. Educator Interface is outlined.](../images/educator-message-a-learner-02.png)

   *As Educator: the menu shows Educator Interface only to staff with an educator role.*

3. In the sidebar, select **Learners**. Then select the learner's name.

   ![The Learners page listing three learners. The name Lara Learner is outlined.](../images/educator-message-a-learner-03.png)

   *As Educator: the list holds the learners in the cohorts and organisations you look after.*

4. On the learner's page, select the **Messages** tab.

   ![Lara Learner's page with the tabs Overview, Courses and Messages. The Messages tab is outlined.](../images/educator-message-a-learner-04.png)

   *As Educator: the tabs sit under the learner's name.*

5. Type your message in **Message to** the learner, then select **Send**.

   ![The Messages tab, reading No messages with Lara Learner yet. A message is typed in the box and the Send button is outlined.](../images/educator-message-a-learner-05.png)

   *As Educator: the tab says there are no messages yet until you send the first one.*

6. Check that your message shows above the message box.

   ![The Messages tab with the sent message outlined under the line You, Just now.](../images/educator-message-a-learner-06.png)

   *As Educator: your message sits under today's date, and the message box is empty again.*

### From the quick view

7. On the **Learners** page, select the eye icon on the learner's row. In the quick view, type in
   the box under **Messages** and select the send icon. The open icon beside **Messages** opens
   the full conversation.

   ![The Learners page with the quick view open for Luis Learner. Its Messages section, outlined, shows two earlier messages and a message box.](../images/educator-message-a-learner-07.png)

   *As Educator: the quick view shows your latest messages with the learner above the message box.*

### From the Messages page

8. Select the speech bubble icon at the top right, then **New message** at the top of the
   **Messages** panel. On the **Messages** page, select the person. To find someone, type their
   name in **To**. Then type your message and select **Send**.

   ![The Messages page with the New message pane open. It lists three learners under Cohort A and three staff under Colleagues.](../images/educator-message-a-learner-08.png)

   *As Educator: learners are grouped by cohort, and other staff are listed under Colleagues.*

## Reply to a message

9. On any page, select the speech bubble icon at the top right. A red number on it counts your
   unread conversations.

   ![The educator Dashboard. The speech bubble icon in the header is outlined and carries a red badge showing 1.](../images/educator-message-a-learner-09.png)

   *As Educator: the red badge shows one conversation with unread messages.*

10. In the **Messages** panel, select the conversation marked **Unread**.

    ![The Messages panel listing five conversations. The second, from Lena Learner, is marked Unread and outlined.](../images/educator-message-a-learner-10.png)

    *As Educator: each row shows the person, the start of the latest message and when it arrived.*

11. Type your reply in the box at the bottom, then select **Send**.

    ![The conversation with Lena Learner. A reply is typed in the box at the bottom and the Send button is outlined.](../images/educator-message-a-learner-11.png)

    *As Educator: the learner's latest message sits just above the message box.*

12. Check that your reply shows at the bottom of the conversation.

    ![The conversation with the reply outlined at the bottom right, under the line You, Just now.](../images/educator-message-a-learner-12.png)

    *As Educator: your reply sits on the right, and the unread badge has cleared.*

You can also reply from the learner's **Messages** tab or the quick view. Both show the same
conversation.

## Result

Your message is at the bottom of the conversation and the message box is empty. The learner sees
it on their **Messages** page within a few seconds, and can reply even when their settings stop
them from starting a conversation.

A conversation marked **Read only** is with someone you can no longer message, such as a learner
who has left your cohort.

Organisation admins and site admins can read your conversations with learners. See
[How to read a learner's conversations](read-a-learners-conversations.md).

## What happens next

The learner reads your message and replies: [How to reply to a message](../learner/reply-to-a-message.md).

## Related pages

- [How to read a learner's conversations](read-a-learners-conversations.md)
- [How to reply to a message](../learner/reply-to-a-message.md)
- [How to choose who learners can message](../admin/choose-who-learners-can-message.md)
- [Educator pages](index.md)
