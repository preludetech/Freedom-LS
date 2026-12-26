---
flow: configure-messaging
audience: learner
part: 2 of 2
url_paths:
  - /
  - /messages/
  - /messages/new/
  - /messages/<id>/
source_files:
  - freedom_ls/comms/messaging_urls.py
  - freedom_ls/comms/messaging_views.py
  - freedom_ls/messaging_policy/policy.py
  - freedom_ls/comms/templates/comms/thread.html
  - freedom_ls/comms/templates/comms/partials/messages_button.html
  - freedom_ls/comms/templates/comms/partials/messages_panel.html
  - freedom_ls/comms/templates/comms/partials/conversation_list.html
  - freedom_ls/comms/templates/comms/partials/conversation_row.html
  - freedom_ls/comms/templates/comms/partials/new_message_button.html
  - freedom_ls/comms/templates/comms/partials/thread_placeholder.html
  - freedom_ls/comms/templates/comms/modal/new_message.html
  - freedom_ls/comms/templates/comms/partials/recipient_picker.html
  - freedom_ls/comms/templates/comms/partials/thread.html
  - freedom_ls/comms/templates/comms/partials/conversation_header.html
  - freedom_ls/comms/templates/comms/partials/message_entry.html
  - freedom_ls/comms/templates/comms/partials/composer.html
  - freedom_ls/comms/templates/comms/partials/participant_avatar.html
  - freedom_ls/base/templates/cotton/page.html
  - freedom_ls/base/templates/cotton/button.html
  - freedom_ls/base/templates/_base.html
captured: 8d6b44764
---

# How to start a conversation

Send a message to one of your educators, or to another learner when your cohort allows it. This
example signs in as Lerato Molefe, a learner in Spring Intake, and writes to Victor Ahmed,
who supports her cohort.

Part 2 of 2. Previous: [How to choose who learners can message](../admin/choose-who-learners-can-message.md).

## Who this is for

Learner

## Steps

1. On any page, select the speech bubble icon at the top right. The **Messages** panel opens.

   ![The Dashboard page. The speech bubble icon in the header is outlined.](../images/learner-start-a-conversation-01.png)

   *As Lerato Molefe: the red number on the icon counts her unread conversations.*

2. In the **Messages** panel, select **See all messages**. The **Messages** page lists your
   conversations on the left, each with the start of its newest message.

   ![The Messages panel listing two conversations. See all messages at the bottom of the panel is outlined.](../images/learner-start-a-conversation-02.png)

   *As Lerato Molefe: the panel shows her latest conversations.*

   On a phone: the **Messages** panel fills the screen, with **See all messages** at the bottom.

   ![The Messages panel filling a phone screen. See all messages at the bottom is outlined.](../images/learner-start-a-conversation-02-phone.png)

   *As Lerato Molefe, on a phone: select the cross at the top right to close the panel without going on.*

3. On the **Messages** page, select **New message**. The **New message** dialog lists
   the people you can write to.

   ![The Messages page with two conversations listed on the left. The New message button beside the Messages heading is outlined.](../images/learner-start-a-conversation-03.png)

   *As Lerato Molefe: her conversations are listed on the left, newest first.*

4. In the **New message** dialog, select the person you want to message. To find someone, type at
   least two letters of their name in **To**. The list narrows as you type.

   ![The New message dialog listing people under Cohort admin, Cohort viewer and a course title. Victor Ahmed is outlined.](../images/learner-start-a-conversation-04.png)

   *As Lerato Molefe: the list holds only the people she may message, grouped by how she knows them.*

   On a phone: the dialog opens as a sheet from the bottom of the screen, with **Cancel** at its
   foot.

   ![The New message sheet on a phone, listing the same people. Victor Ahmed is outlined.](../images/learner-start-a-conversation-04-phone.png)

   *As Lerato Molefe, on a phone: the cross at the top right closes the sheet too.*

5. The conversation with that person opens. If you have never written to each other, it says
   **No messages yet.** Type your message in the box at the bottom, then select **Send**.
   **Staff** beside the person's name shows that they are a member of staff.

   ![The conversation with Victor Ahmed, marked Staff. A message is typed in the box at the bottom and the Send button is outlined.](../images/learner-start-a-conversation-05.png)

   *As Lerato Molefe: Victor's earlier welcome message shows above the box.*

   On a phone: **Send** is a button with a paper plane on it, under the message box. The arrow
   beside the person's name goes back to your conversations.

   ![The conversation on a phone, with a message typed and the paper plane Send button outlined.](../images/learner-start-a-conversation-05-phone.png)

   *As Lerato Molefe, on a phone: the button sits at the bottom right, beside Ctrl+Enter to send.*

6. Check that your message shows at the bottom of the conversation.

   ![The conversation with the new message outlined at the bottom, and Victor Ahmed marked Just now in the list.](../images/learner-start-a-conversation-06.png)

   *As Lerato Molefe: her message sits on the right, and the conversation moves to the top of her list.*

## Result

Your message is at the bottom of the conversation, and the message box is empty. The conversation
is first in your list on the **Messages** page. A reply can take a few seconds to show.

If **New message** is missing, or the person is not in the list, your site or cohort has closed
messaging to them. You can still reply to any educator who messages you.

## What happens next

Your educator reads your message and replies from their own messages: [How to message a learner](../educator/message-a-learner.md).
When the reply arrives, see [How to reply to a message](reply-to-a-message.md).

## Related pages

- [How to choose who learners can message](../admin/choose-who-learners-can-message.md)
- [How to reply to a message](reply-to-a-message.md)
- [How to continue a course](continue-a-course.md)
- [Learner pages](index.md)
- [User manual](../index.md)
