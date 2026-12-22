---
kind: concept
audience:
  - educator
  - admin
source_files:
  - freedom_ls/messaging_policy/models.py
  - freedom_ls/messaging_policy/config.py
  - freedom_ls/messaging_policy/resolver.py
  - freedom_ls/messaging_policy/inherited.py
  - freedom_ls/messaging_policy/forms.py
  - freedom_ls/messaging_policy/policy.py
  - freedom_ls/messaging_policy/educator_panels.py
  - freedom_ls/messaging_policy/editing.py
  - freedom_ls/audit_log/actions.py
  - freedom_ls/messaging_policy/templates/messaging_policy/partials/default_line.html
  - freedom_ls/messaging_policy/admin.py
captured: 115ac3cc4
---

# About messaging settings

Understand what each messaging setting allows, how the levels combine, and what the default
shown beside each setting means.

## Who this is for

- **Educator**, to choose settings for an organisation, a cohort, a learner or one course
  registration, and to read the default each one shows.
- **Administrator**, to choose the site's settings in the Admin Panel, knowing what the levels
  below can change.

## What the settings decide

Messaging settings decide one thing: who a learner can start a conversation with. They never
stop an educator from messaging their learners. A learner can always reply to a message they
get.

| Setting in the educator interface | In the Admin Panel | When it is Open, a learner can start a conversation with |
| --- | --- | --- |
| **Learners can message their educators** | **Learner to educator** | Their educators who hold an offered role. See "Which educators are offered" below. |
| **Learners can message others in their cohort** | **Learner to cohort peer** | Other learners in the same cohort. |
| **Learners can message others on their course** | **Learner to course peer** | Other learners registered for the same course, across cohorts. |

Each setting is **Open**, **Closed** or **Use default**. The Admin Panel calls **Use default**
**Inherit**.

- **Open** allows it.
- **Closed** stops it. The learner can still reply to people who message them.
- **Use default** makes no decision at this level. The level above decides.

## How the levels combine

A setting can be made at several levels. The system starts with the most specific level and
uses the first one that is **Open** or **Closed**:

1. The learner.
2. The course registration. Only **Learners can message others on their course** has this
   level.
3. The learner's cohort.
4. The learner's organisation.
5. The site.
6. The platform default.

![Six levels from the learner down to the platform default, joined by Use default arrows. The first level set to Open or Closed decides.](../images/reference-about-messaging-settings-levels.drawio.svg)

*How the system finds the value that applies to a learner.*

So a learner's own setting beats their cohort's, and a cohort's beats its organisation's. A
level nobody has set behaves like **Use default**.

The platform default applies when every level uses the default. Unless whoever installed your
system changed it, **Learners can message their educators** is **Open** and both settings for
other learners are **Closed**.

A cohort's **Learners can message their educators** covers the educators who hold a role on that
cohort. For an educator whose role is on the organisation or the whole site, such as an
**Organisation admin**, the system skips the cohort level.

## What the default line says

Under each setting, the line starting **Default:** says what **Use default** would give at this
level, and which level it comes from. For example, **Default: Open (cohort Spring Intake)**
means the cohort Spring Intake opened it.

| The line names | The value comes from |
| --- | --- |
| **platform default** | The platform default. Nobody has set it at any level above. |
| **site** | The site's settings in the Admin Panel. |
| **organisation** and a name | That organisation's **Messaging settings**. |
| **cohort** and a name | That cohort's **Messaging settings**. |
| **registration** and a course | The **Messaging settings** of that course registration. |

A learner in two cohorts, or on two courses, can get different defaults from each. The line
then lists one default per cohort or course, such as **Spring Intake: Open (cohort)**.
Where the value comes from the line's own cohort or registration, the line names only the
level. A learner in a cohort also gets a line for
**Organisation and site educators** when that line differs, because those educators skip the
cohort level. A setting you choose for the learner applies to all of them.

## Which educators are offered

When **Learners can message their educators** is open, a learner does not see every staff
member. They are offered only their educators who hold an offered role.

- **The site's list.** An administrator ticks the roles under **Offered educator roles** in the
  Admin Panel. Unless the site has its own list, it is the platform default: **Cohort admin**
  only.
- **The organisation's list.** An organisation can choose its own roles under **Educators
  learners can message** in its organisation settings. Its list replaces the site's for roles
  given on an organisation or a cohort, such as **Organisation admin**, **Cohort admin** and
  **Cohort viewer**, for that organisation's learners.
- **Site-wide roles.** A role that covers the whole site, such as **Site admin**, always follows
  the site's list.

An organisation that chooses roles and ticks none offers its learners none of those roles.
[About educator roles](about-educator-roles.md) says what each role is.

## Who sets each level, and where

| Level | Where | Who |
| --- | --- | --- |
| Site | **Site messaging configs** in the Admin Panel | An administrator |
| Organisation | The **Settings** tab of **Organisation settings** | **Organisation admin**, **Site admin** |
| Cohort | The cohort's **Settings** tab | **Organisation admin**, **Site admin** |
| Learner | The learner's **Settings** tab | **Organisation admin**, **Site admin** |
| Course registration | **Messaging settings** on the registration's row on a cohort's **Courses** tab, or on the **Registration** card of a learner's course page | **Organisation admin**, **Site admin** |

**Cohort admin** cannot change any messaging setting. Each save in the educator interface is
recorded in the organisation's **Audit log** as **Messaging settings changed**. A change to a
cohort, a learner or one of their course registrations also shows on that cohort's or learner's
**History** tab. The log also records a change at the site level in the Admin Panel, as a
site-wide entry that only site admins see in each organisation's **Audit log**.

## Related pages

- [How to set who learners can message](../educator/set-who-learners-can-message.md)
- [How to choose who learners can message](../admin/choose-who-learners-can-message.md)
- [How to start a conversation](../learner/start-a-conversation.md)
- [About educator roles](about-educator-roles.md)
- [Reference](index.md)
