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
  - freedom_ls/comms/templates/comms/partials/new_conversation_pane.html
  - freedom_ls/comms/templates/comms/partials/recipient_picker.html
  - freedom_ls/comms/templates/comms/partials/thread.html
  - freedom_ls/comms/templates/comms/partials/message_entry.html
  - freedom_ls/comms/templates/comms/partials/composer.html
  - freedom_ls/comms/templates/comms/partials/participant_avatar.html
  - freedom_ls/base/templates/cotton/page.html
  - freedom_ls/base/templates/cotton/button.html
  - freedom_ls/base/templates/_base.html
captured: e80027c67
---

# How to start a conversation

Send a message to one of your educators, or to another learner when your cohort allows it.

Part 2 of 2. Previous: [How to choose who learners can message](../admin/choose-who-learners-can-message.md).

## Who this is for

Learner

## Steps

1. On any page, select the speech bubble icon at the top right. The **Messages** panel opens.

   ![The Dashboard page. The speech bubble icon in the header is outlined.](../images/learner-start-a-conversation-01.png)

   *As Learner: a red number on the icon counts your unread conversations.*

2. In the **Messages** panel, select **See all messages**. The **Messages** page lists your conversations on the left.

   ![The Messages panel listing two conversations. See all messages at the bottom of the panel is outlined.](../images/learner-start-a-conversation-02.png)

   *As Learner: the panel shows your latest conversations.*

3. On the **Messages** page, select **New message**. The **New message** pane lists the people you can write to.

   ![The Messages page with two conversations listed on the left. The New message button beside the Messages heading is outlined.](../images/learner-start-a-conversation-03.png)

   *As Learner: your conversations are listed on the left, newest first.*

4. In the **New message** pane, select the person you want to message. To find someone, type their
   name in **To**.

   ![The New message pane listing people under Cohort admin, Cohort viewer and a course title. Eve Educator is outlined.](../images/learner-start-a-conversation-04.png)

   *As Learner: the list holds only the people you are allowed to message, grouped by how you know them.*

5. The conversation with that person opens. Type your message in the box at the bottom, then select **Send**.

   ![A conversation with Eve Educator. A message is typed in the box at the bottom and the Send button is outlined.](../images/learner-start-a-conversation-05.png)

   *As Learner: if you have messaged this person before, your earlier messages show above the box.*

6. Check that your message shows at the bottom of the conversation.

   ![The conversation with the new message outlined at the bottom, and Eve Educator marked Just now in the list.](../images/learner-start-a-conversation-06.png)

   *As Learner: your message sits on the right, and the conversation moves to the top of your list.*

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
