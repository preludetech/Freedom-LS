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
captured: 09a1da319
---

# About messaging settings

Understand what each messaging setting allows, how the levels combine, and what the
inherited value shown under each setting means.

## Who this is for

- **Educator**, to choose settings for an organisation, a cohort, a learner or one course
  registration, and to read the value each one inherits.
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

Each setting is **Open**, **Closed** or **Inherit**.

- **Open** allows it.
- **Closed** stops it. The learner can still reply to people who message them.
- **Inherit** makes no decision at this level. The level above decides.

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

![Six levels from the learner down to the platform default, joined by Inherit arrows. The first level set to Open or Closed decides.](../images/reference-about-messaging-settings-levels.drawio.svg)

*How the system finds the value that applies to a learner.*

So a learner's own setting beats their cohort's, and a cohort's beats its organisation's. A
level nobody has set behaves like **Inherit**.

The platform default applies when every level is on **Inherit**. Unless whoever installed your
system changed it, **Learners can message their educators** is **Open** and both settings for
other learners are **Closed**.

A cohort's **Learners can message their educators** covers the educators who hold a role on that
cohort. For an educator whose role is on the organisation or the whole site, such as an
**Organisation admin**, the system skips the cohort level.

## What the inherited line says

Under each setting, the line starting **Inherited from** says which level **Inherit** takes its
value from, and what that value is. For example, **Inherited from the cohort: Open** under a course
registration's setting means the registration's cohort opened it.

| The line names | The value comes from |
| --- | --- |
| **the platform** | The platform default. Nobody has set it at any level above. |
| **the site** | The site's settings in the Admin Panel. |
| **the organisation** | The organisation's **Messaging settings**. |
| **the cohort** | The cohort's **Messaging settings**. |
| **the registration** | The **Messaging settings** of the course registration. |
| **more than one place** | Different levels that all give the same value. |

A learner in two cohorts, or on two courses, can inherit a different value from each. The line
then reads **Inherited:**, over a list with one entry per cohort or course, such as **Spring
Intake: Open, from the cohort**. A learner in a cohort also gets an entry for **Organisation and
site educators** when its value differs, because those educators skip the cohort level. A setting you choose for the learner applies to all of them.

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
