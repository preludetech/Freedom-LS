---
kind: concept
audience:
  - admin
source_files:
  - freedom_ls/role_based_permissions/types.py
  - freedom_ls/role_based_permissions/roles.py
  - freedom_ls/role_based_permissions/registry.py
  - freedom_ls/role_based_permissions/loader.py
  - freedom_ls/learner_management/queries.py
  - freedom_ls/learner_management/role_assignment.py
  - freedom_ls/learner_management/capabilities.py
  - freedom_ls/messaging_policy/policy.py
  - freedom_ls/messaging_policy/models.py
captured: 66b3c1e3c
---

# About custom roles

Understand how your site can have roles of its own, what you can decide about each one, and who
sets them up.

## Who this is for

Administrator

## What a custom role is

Every site starts with the standard roles described in
[About educator roles](about-educator-roles.md). Your site can also have roles of its own,
such as a **Senior Teaching Assistant** or a **Guest Reviewer**. Each site has its own set, so a role
added for one site does not appear on another.

You can also change a standard role for your site, for example to let every cohort viewer
download extra reports. The change applies to everyone who holds that role on your site.

## Who sets up a custom role

Custom roles are not set up on a settings page. The development team that installs and runs your
FreedomLS system sets them up. Your part is to decide what the role should be and send them the
details below.

The role becomes available once the team releases the change. When the team changes an existing
role, everyone who already holds it gets the change at that point.

## What you decide for each role

| Part of the role | What it is | Example |
| --- | --- | --- |
| **Display name** | The name people see, such as in the **Offered educator roles** list. | Senior Teaching Assistant |
| **Description** | One sentence on what the role is for. | Supports a cohort's learners and reads their reports. |
| **Where it is given** | Whether the role covers the whole site, or is given on one organisation or one cohort at a time. | One cohort |
| **Starting point** | An existing role to copy. The new role gets everything that role allows. Leave it out to start from nothing. | Cohort viewer |
| **Abilities to add** | Abilities the role has on top of its starting point. | Add and remove learners |
| **Abilities to remove** | Abilities from the starting point the role should not have. | Download the cohort report |

When you change a standard role rather than add one, you decide only the abilities to add and
remove. You can also ask for a new display name or description.

## Abilities a role can have

A role is a list of abilities, chosen from the ones FreedomLS already has. A custom role cannot
do something no standard role could do. An ability works only where the role is given: on one
cohort it covers that cohort's learners, on an organisation it covers every cohort in it.

| Area | Abilities |
| --- | --- |
| Learners | See learners and their progress. Add learners. Change learners' details. Manage many learners at once. |
| Cohorts | See cohorts. Create, change and delete cohorts. Add and remove a cohort's learners. Download the cohort report. |
| Course registrations | Register cohorts and learners on courses, and change those registrations. |
| Deadlines | See learners' deadlines and whether their course is paused. Change and extend deadlines, pause and resume a course, and read the reasons given. |
| Organisations and staff | See the organisation. Change the organisation's settings: its logos, its bio and its messaging settings. See who is on its staff, with or without their roles. Add staff and change their details. |
| Accounts | Change user accounts. |
| History | See the history of changes. |
| Messaging | Read learners' conversations with other educators, for oversight. |
| Quiz questions | See quiz questions, their options and correct answers. Change the mark for one question in a learner's completed quiz attempt. |
| Comments on course content | Read, resolve and reopen the comments on every course on the site, and open any of those courses. It works only in a role given on the whole site. |
| Giving roles | Give or remove each standard role. |

## What a custom role can and cannot do

- **It counts as an educator role when it can see learners.** People who hold it are then the
  educators of the learners it covers, and can message them.
- **It opens the organisation when it can see cohorts.** Given on an organisation, a role that
  can see cohorts lets its holder into that organisation in the educator interface, even without
  the ability to see the organisation. Given on the whole site, it opens every organisation.
- **It can be offered to learners.** A custom role that can see learners appears under
  **Offered educator roles**, and you can tick it like any other. When it is given on an
  organisation or a cohort, it also appears in each organisation's own list of roles its
  learners can message.
- **It is not offered on the staff pages.** When staff are added or their roles changed, only the
  standard roles are listed. Ask the development team to give a custom role to each person who
  needs it, and to remove it later.
- **It cannot give itself out.** **Giving roles** covers the standard roles only, so nobody can
  hand out a custom role from the staff pages.

## Related pages

- [About educator roles](about-educator-roles.md)
- [How to choose who learners can message](../admin/choose-who-learners-can-message.md)
- [Reference](index.md)
