---
kind: concept
audience:
  - educator
  - admin
source_files:
  - freedom_ls/base_roles/roles.py
  - freedom_ls/messaging_policy/policy.py
  - freedom_ls/educator_interface/panels/learner/messages.py
  - freedom_ls/learner_management/capabilities.py
  - freedom_ls/learner_management/role_assignment.py
  - freedom_ls/learner_management/admin.py
  - freedom_ls/educator_interface/panels/common/question_detail.py
  - freedom_ls/educator_interface/panels/course/course_lists.py
  - freedom_ls/educator_interface/panels/course/content_comment_actions.py
  - freedom_ls/educator_interface/panels/course/config.py
  - freedom_ls/educator_interface/panels/common/content_comment_access.py
  - freedom_ls/educator_interface/panels/content_comments/config.py
  - freedom_ls/educator_interface/panels/learner/form_answers.py
  - freedom_ls/hr_attributes/educator_panels.py
  - docs/product/security-and-data-handling.md
  - freedom_ls/learner_management/queries.py
  - freedom_ls/messaging_policy/models.py
  - freedom_ls/messaging_policy/educator_panels.py
  - freedom_ls/educator_interface/panels/organisation_settings/config.py
  - freedom_ls/educator_interface/scoping.py
  - freedom_ls/base/templates/403_role_without_staff_member.html
  - freedom_ls/educator_interface/panels/audit_log/scope.py
captured: 8d6b44764
---

# About educator roles

Understand what each staff role lets a person see and do, so you can choose who gets which role.

## Who this is for

- **Educator**, to choose which roles to give staff, and to see who can change an organisation's
  settings. Who can give each role is on
  [How to give a staff role](../educator/give-a-staff-role.md).
- **Administrator**, to choose which staff roles learners can message, under **Offered educator
  roles**.

## How roles work

A role is given to a person for one cohort, one organisation or the whole site. It covers only
that:

- A role on a cohort covers that cohort and its learners.
- A role on an organisation covers every cohort in it, including cohorts created later.
- **Site admin** and **Content maintainer** cover every organisation on the site.

A person with several roles gets everything each role allows. A role with nothing after it in
the tables below gives no access to learners.

A role on a cohort or an organisation works only while the person is an active staff member of
that organisation. Deactivating a staff member switches their roles off and keeps them.
Someone whose role is switched off this way sees a page headed **Your role here doesn't open
the educator pages** when they open the educator interface. It names the role and the
organisation. Reactivating them on the **Staff** page brings the role back.

No role lets a person create an organisation. Only a superuser can, from the organisation
switcher.

The roles below are the standard ones every site starts with. Your site can also have custom
roles of its own, and can change what a standard role allows. A custom role appears in lists
such as **Offered educator roles** but not on this page. See
[About custom roles](about-custom-roles.md).

## Roles that work with learners

Staff with one of these roles are the educators of the learners the role covers.

| Role | Covers | What the person can do |
| --- | --- | --- |
| **Cohort viewer** | One cohort | See the cohort's learners, their progress, their deadlines and whether their course is paused, and download the cohort report. Changes nothing about them, and does not see the reasons given for deadline changes. |
| **Cohort admin** | One cohort | Everything a cohort viewer can. Also add and remove learners, manage course registrations, change and extend deadlines, pause and resume a learner's course, see the cohort's history and its learners' history about the cohort, and give the two cohort roles to others. |
| **Organisation admin** | One organisation | Manage the organisation's learners, cohorts and staff, including deadlines, extensions and pauses. Change the organisation's settings: its name, its logos, its bio, who its learners can message and whether its registration rules run. |
| **Mark moderator** | One organisation | See every learner and cohort in the organisation, and each question's correct answer. Award or remove the mark for one question in a learner's completed quiz attempt, giving a reason. Changes nothing else about learners or cohorts. |
| **Site admin** | The whole site | Full access to every organisation, including each organisation's settings. Also sees the site-wide entries in each organisation's **Audit log**, reads and resolves the comments on every course on the site, and can open any of those courses. |

## Roles that do not work with learners

| Role | What the person can do |
| --- | --- |
| **Organisation staff viewer** | See who is on the organisation's staff, without their roles. Changes nothing. |
| **Organisation staff and roles viewer** | See who is on the organisation's staff and the roles they hold. Changes nothing. |
| **Question bank viewer** | See quiz questions and correct answers, and learners' answers to a course's other forms, wherever their other roles already let them look. |
| **Content maintainer** | Look after the courses of the whole site. Read, answer, resolve and reopen the comments on every course, on the **Content comments** page. Open any of those courses and its previews, quiz questions included. Sees no cohorts or learners. |

**Content maintainer** is given on the whole site, never on one organisation, and not on the
**Staff** page. See
[How to give and remove the Content maintainer role](../admin/give-the-content-maintainer-role.md).

## Who can see quiz questions

Quiz questions, options and correct answers show only to staff with **Question bank viewer** or
**Mark moderator** on the organisation, and to a **Content maintainer** in every organisation. **Organisation admin** and **Site admin** do not show
them. A superuser sees them without the role. The same rule covers a learner's answers to a
course's other forms, such as a survey.

| Question bank viewer | Detail |
| --- | --- |
| Where it shows questions | Course content previews, the quiz confusions on a cohort's **Report** tab, a learner's quiz attempts, and a learner's answers under **Form answers** on their course page. |
| What others see there | A greyed-out **Needs permission** button on each quiz row, or the sentence "Question detail is hidden: you do not have permission to view questions." |
| What it covers | The whole organisation. It cannot be given on one cohort. |
| Who can give it | See [How to give a staff role](../educator/give-a-staff-role.md). |
| What is logged | Each grant and removal, as **Role assigned** and **Role deactivated**. Each view of question detail, as **Question detail viewed**, superusers included. |

Cohort report PDFs never include questions or answers, whoever downloads them. Read the
**Question detail viewed** entries in the organisation's **Audit log**.

## Who can comment on course content

Anyone who can open a course's **Content** tab can comment in an item's preview, and reply to
other educators' comments there (see
[How to comment on course content](../educator/comment-on-course-content.md)). **Cohort viewer** and **Mark moderator** can too. Comments on a
quiz follow the rule for quiz questions, because they can quote them. Without **Question bank
viewer**, **Mark moderator** or **Content maintainer**, a person sees how many comments a quiz
has, but not what they say.

Educators in every organisation that can preview the course see the same comments. Learners never
see them.

## Who can resolve comments on course content

Only **Content maintainer** and **Site admin** can resolve a comment or reopen it. They work on the
**Content comments** page of the educator interface, which lists the comments on every course on the
site, whichever organisation is open. They can also download that list as a CSV file.

- **Resolving** needs a note, such as what was changed. The comment then leaves the open comments in
  the item's preview. Educators can still show it there, and read the note.
- **Reopening** puts it back among the open comments. A note is optional.
- **Comments on a quiz.** On this page a **Site admin** sees that a quiz has a comment, but reads
  "Needs permission to view quiz questions" in place of the text, and can't answer or resolve it.
  **Question bank viewer** and **Mark moderator** don't change that, because each covers one
  organisation. **Content maintainer** does.

Opening a course from this page shows a content maintainer no learners or cohorts.

## Who can change a learner's name and email

A learner's name and email belong to their account, which other organisations may share. So the
role alone doesn't decide who can change them. An account counts as used outside the organisation
when it is a learner or on the staff in another organisation, has a role that reaches beyond this
one, or has a course application that another organisation reviews, even a closed one.

| Change | Organisation admin | Site admin |
| --- | --- | --- |
| Name | Yes, unless the account is also used outside the organisation. | Yes |
| Email, until the learner sets up their account | Yes, unless the account is also used outside the organisation, or belongs to someone who is or was on its staff. | Yes, unless the account has system access, such as the Admin Panel. Then only a superuser can. |
| Email, once the account is set up | No | No, not on the learner's page. |

When you can't make a change, its button doesn't show. If someone else can, the **Account** card on
the learner's **Settings** tab says who to ask. **Cohort admin** and the other roles can't
change a learner's name or email. Each change is recorded in the **Audit log**, as **Learner
renamed** or **Learner email changed**.

## Who can change marks

Only **Mark moderator** can change a mark. No other role can, **Organisation admin** included,
so an organisation admin who moderates marks is given **Mark moderator** too. See
[How to give a staff role](../educator/give-a-staff-role.md) for who can give it. Each mark change is recorded in the
**Audit log** with the moderator's reason. See
[How to moderate a quiz mark](../educator/moderate-a-quiz-mark.md) and
[How to review a quiz attempt](../educator/review-a-quiz-attempt.md).

## Who can change organisation settings

An organisation's settings are its name, its logos, its bio, its messaging settings and, where your
site uses them, whether its registration rules run. They are on the
**Organisation settings** page of the educator interface. Only **Organisation admin** and
**Site admin** can open that page and change them.

The same two roles set messaging for one cohort, one learner or one course registration.
**Cohort admin** cannot change any messaging setting. The site's own messaging settings are in
the Admin Panel. [About messaging settings](about-messaging-settings.md) says where each level is
set, and [How to set who learners can message](../educator/set-who-learners-can-message.md)
walks through each one.

## What each role means for messaging

| Role | Can message the learners it covers | Can be offered to learners as someone to message | Can read a learner's conversations with other educators |
| --- | --- | --- | --- |
| **Cohort viewer** | Yes | Yes, when offered | No |
| **Cohort admin** | Yes | Yes, when offered | No |
| **Organisation admin** | Yes | Yes, when offered | Yes |
| **Mark moderator** | Yes | Yes, when offered | No |
| **Site admin** | Yes | Yes, when the site offers it | Yes |
| The other roles | No | No | No |

- **Can message.** Any educator can start a conversation with a learner they can see. No
  messaging setting stops this.
- **Can be offered.** A learner starting a conversation is offered only educators whose role is
  ticked under the site's **Offered educator roles**. An organisation can choose its own roles
  under **Educators learners can message** in its settings. Its choice replaces the site's for
  roles given on an organisation or a cohort, for its own learners. **Site admin** always follows
  the site's list. Give the offered roles to the people who should answer learners' questions.
- **Can read.** Reading is for oversight. The reader cannot reply in the conversation, and each
  viewing is recorded in the learner's history.

## Related pages

- [How to set who learners can message](../educator/set-who-learners-can-message.md)
- [How to choose who learners can message](../admin/choose-who-learners-can-message.md)
- [About messaging settings](about-messaging-settings.md)
- [About custom roles](about-custom-roles.md)
- [How to fix a learner's email](../educator/fix-a-learners-email.md)
- [How to change a learner's or cohort's name](../educator/change-a-learners-or-cohorts-name.md)
- [How to message a learner](../educator/message-a-learner.md)
- [How to start a conversation from the Messages page](../educator/start-a-conversation-from-the-messages-page.md)
- [How to read a learner's conversations](../educator/read-a-learners-conversations.md)
- [How to give a staff role](../educator/give-a-staff-role.md)
- [How to give and remove the Content maintainer role](../admin/give-the-content-maintainer-role.md)
- [How to give access to quiz questions](../educator/give-access-to-quiz-questions.md)
- [How to view quiz questions](../educator/view-quiz-questions.md)
- [How to review a quiz attempt](../educator/review-a-quiz-attempt.md)
- [How to moderate a quiz mark](../educator/moderate-a-quiz-mark.md)
- [How to work through content comments](../educator/triage-content-comments.md)
- [Reference](index.md)
