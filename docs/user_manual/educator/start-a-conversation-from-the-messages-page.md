---
flow: start-a-conversation-from-the-messages-page
audience: educator
url_paths:
  - /
  - /messages/
  - /messages/new/
  - /messages/<id>/
source_files:
  - freedom_ls/comms/messaging_urls.py
  - freedom_ls/comms/messaging_views.py
  - freedom_ls/comms/messaging.py
  - freedom_ls/accounts/search.py
  - freedom_ls/messaging_policy/policy.py
  - freedom_ls/comms/templates/comms/thread.html
  - freedom_ls/comms/templates/comms/partials/messages_button.html
  - freedom_ls/comms/templates/comms/partials/messages_panel.html
  - freedom_ls/comms/templates/comms/partials/conversation_list.html
  - freedom_ls/comms/templates/comms/partials/conversation_row.html
  - freedom_ls/comms/templates/comms/partials/new_message_button.html
  - freedom_ls/comms/templates/comms/modal/new_message.html
  - freedom_ls/comms/templates/comms/partials/recipient_picker.html
  - freedom_ls/comms/templates/comms/partials/thread.html
  - freedom_ls/comms/templates/comms/partials/conversation_header.html
  - freedom_ls/comms/templates/comms/partials/message_entry.html
  - freedom_ls/comms/templates/comms/partials/composer.html
  - freedom_ls/base/templates/_base.html
  - freedom_ls/base_roles/roles.py
  - freedom_ls/learner_management/capabilities.py
  - freedom_ls/learner_management/queries.py
  - freedom_ls/learner_management/role_assignment.py
captured: 6aec3aad5
---

# How to start a conversation from the Messages page

Find a learner or a colleague by name, email or cohort, and write to them without opening their
page. Use this when you know only part of someone's details, or want to pick from a cohort.
This example signs in as Elena Rossi, who looks after three cohorts, and writes to Grace Mbeki
for the first time.

If you already have the learner's page open, message them there: see
[How to message a learner](message-a-learner.md). Both ways lead to the same conversation.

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
says what each role covers. You can write to every learner you can see in the educator interface,
and to your colleagues. Colleagues are the other educators in your organisation.

## What you can search by

The search looks in three places. Type at least two characters.

| Type | Example | Who it finds |
| --- | --- | --- |
| All or part of a name | **grace** | People with that in their first or last name. |
| All or part of an email address | **grace.mbeki@yourbrand.test** | The learner your role lets you see, or the colleague, with that address. Use it to tell apart two people with the same name. |
| All or part of a cohort's name | **forklift** | Everyone in a cohort you look after with that in its name. |

You can combine them. Each word you type has to match, so **forklift grace** finds only Grace in
the **Forklift Refresher** cohort.

## Steps

1. On any page, select the speech bubble icon at the top right. The **Messages** panel opens.

   ![The Dashboard page. The speech bubble icon in the header is outlined.](../images/educator-start-a-conversation-from-the-messages-page-01.png)

   *As Elena Rossi: the red number on the icon counts her unread conversations.*

2. In the **Messages** panel, select **See all messages**. The **Messages** page lists your
   conversations on the left. **New message** at the top of the panel is a shortcut to step 4.

   ![The Messages panel listing five conversations. See all messages at the bottom of the panel is outlined.](../images/educator-start-a-conversation-from-the-messages-page-02.png)

   *As Elena Rossi: the panel shows her latest conversations.*

   On a phone: the **Messages** panel fills the screen, with **See all messages** at the bottom.

   ![The Messages panel filling a phone screen. See all messages at the bottom is outlined.](../images/educator-start-a-conversation-from-the-messages-page-02-phone.png)

   *As Elena Rossi, on a phone: the cross at the top right closes the panel.*

3. On the **Messages** page, select **New message**. The **New message** dialog lists the learners
   and colleagues you can write to.

   ![The Messages page with conversations listed on the left. The New message button beside the Messages heading is outlined.](../images/educator-start-a-conversation-from-the-messages-page-03.png)

   *As Elena Rossi: Grace is not in the list, because they have never written to each other.*

4. In **To**, type a name, an email address or a cohort's name. The list narrows as you type. This
   example types **forklift**, which lists the learners in the **Forklift Refresher** cohort under
   the cohort's name. An email address shows under the name of
   each learner your role lets you see, and of each colleague.

   ![The New message dialog with forklift typed in the outlined To box. Four learners show under Forklift Refresher, each with an email address.](../images/educator-start-a-conversation-from-the-messages-page-04.png)

   *As Elena Rossi: four learners belong to a cohort with forklift in its name.*

   On a phone: the dialog opens as a sheet from the bottom of the screen.

   ![The New message sheet on a phone, with forklift typed in the outlined To box and the same four learners below.](../images/educator-start-a-conversation-from-the-messages-page-04-phone.png)

   *As Elena Rossi, on a phone: the people sit under the search box, and a long list scrolls.*

5. Select the person you want to write to. Check the email address if two names look alike.

   ![The New message dialog with the row for Grace Mbeki and her email address outlined.](../images/educator-start-a-conversation-from-the-messages-page-05.png)

   *As Elena Rossi: the whole row opens the conversation with Grace.*

6. Check that you have the right person. The labels beside a learner's name are the cohorts they
   are in that you look after. Two show at first: select the number after them, such as **+1**, to
   see the rest. A colleague has the label **Staff**. **No messages yet.** means neither of you has
   written to the other. Nothing is sent until you select **Send**.

   ![An empty conversation with Grace Mbeki that says No messages yet. Beside her name are two cohorts and an outlined +1.](../images/educator-start-a-conversation-from-the-messages-page-06.png)

   *As Elena Rossi: Grace is in First Aid at Work, Forklift Refresher and one more cohort.*

7. Type your message in **Message to** the person, then select **Send**.

   ![The conversation with three cohorts beside Grace Mbeki's name, a message typed in the box, and the Send button outlined.](../images/educator-start-a-conversation-from-the-messages-page-07.png)

   *As Elena Rossi: selecting +1 has shown Grace's third cohort, Spring Intake.*

   On a phone: **Send** is a button with a paper plane on it, under the message box. The arrow
   beside the person's name goes back to your conversations.

   ![The conversation on a phone, with a message typed and the paper plane Send button outlined.](../images/educator-start-a-conversation-from-the-messages-page-07-phone.png)

   *As Elena Rossi, on a phone: the cohorts sit under Grace's name.*

8. Check that your message shows in the conversation.

   ![The conversation with the sent message outlined under You, Just now, and Grace Mbeki marked Just now in the list.](../images/educator-start-a-conversation-from-the-messages-page-08.png)

   *As Elena Rossi: her message replaces No messages yet, and the message box is empty again.*

## Result

Your message is in the conversation, and the person is first in your list on the **Messages**
page. They can reply from their own messages.

If you have written to each other before, step 5 opens that conversation with its earlier
messages. You have one conversation with each person.

If the dialog says **No one you can message matches** your search, check the spelling first. Then
check that the person is in a cohort you look after. **New message** is missing when there is
no one you can write to.

## Related pages

- [How to message a learner](message-a-learner.md)
- [How to read a learner's conversations](read-a-learners-conversations.md)
- [How to reply to a message](../learner/reply-to-a-message.md)
- [About educator roles](../reference/about-educator-roles.md)
- [Educator pages](index.md)
