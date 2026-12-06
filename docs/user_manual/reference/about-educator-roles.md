---
kind: concept
audience:
  - educator
  - admin
source_files:
  - freedom_ls/role_based_permissions/roles.py
  - freedom_ls/messaging_policy/policy.py
  - freedom_ls/educator_interface/panels/learner/messages.py
  - docs/product/educator-interface.md
captured: f76f80974
---

# About educator roles

Understand what each staff role lets a person see and do, so you can choose who gets which role.

## Who this is for

- **Educator**, to choose which roles to give staff. Giving roles to others needs **Cohort
  admin** on the cohort, or **Organisation admin** on the organisation.
- **Administrator**, to choose which staff roles learners can message, under **Offered educator
  roles**.

## How roles work

A role is given to a person for one cohort, one organisation or the whole site. It covers only
that:

- A role on a cohort covers that cohort and its learners.
- A role on an organisation covers every cohort in it, including cohorts created later.
- **Site admin** covers every organisation on the site.

A person with several roles gets everything each role allows. A role with nothing after it in
the tables below gives no access to learners.

The roles below are the standard ones every site starts with. Your site can also have custom
roles of its own, and can change what a standard role allows. A custom role appears in lists
such as **Offered educator roles** but not on this page. See
[About custom roles](about-custom-roles.md).

## Roles that work with learners

Staff with one of these roles are the educators of the learners the role covers.

| Role | Covers | What the person can do |
| --- | --- | --- |
| **Cohort viewer** | One cohort | See the cohort's learners and their progress, and download the cohort report. Changes nothing. |
| **Cohort admin** | One cohort | Everything a cohort viewer can. Also add and remove learners, manage course registrations, see the cohort's history, and give the two cohort roles to others. |
| **Organisation admin** | One organisation | Manage the organisation's learners, cohorts and staff. |
| **Site admin** | The whole site | Full access to every organisation. |

## Roles that do not work with learners

| Role | What the person can do |
| --- | --- |
| **Organisation staff viewer** | See who is on the organisation's staff, without their roles. Changes nothing. |
| **Organisation staff and roles viewer** | See who is on the organisation's staff and the roles they hold. Changes nothing. |
| **Question bank viewer** | See quiz questions and correct answers wherever their other roles already let them look. |

## What each role means for messaging

| Role | Can message the learners it covers | Can be offered to learners as someone to message | Can read a learner's conversations with other educators |
| --- | --- | --- | --- |
| **Cohort viewer** | Yes | Yes, when ticked | No |
| **Cohort admin** | Yes | Yes, when ticked | No |
| **Organisation admin** | Yes | Yes, when ticked | Yes |
| **Site admin** | Yes | Yes, when ticked | Yes |
| The other roles | No | No | No |

- **Can message.** Any educator can start a conversation with a learner they can see. No
  messaging setting stops this.
- **Can be offered.** A learner starting a conversation is offered only educators whose role is
  ticked under **Offered educator roles**. Give the ticked roles to the people who should answer
  learners' questions.
- **Can read.** Reading is for oversight. The reader cannot reply in the conversation, and each
  viewing is recorded in the learner's history.

## Related pages

- [How to choose who learners can message](../admin/choose-who-learners-can-message.md)
- [About custom roles](about-custom-roles.md)
- [How to message a learner](../educator/message-a-learner.md)
- [How to read a learner's conversations](../educator/read-a-learners-conversations.md)
- [Reference](index.md)
