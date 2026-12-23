---
flow: navigate-to-educator-interface
audience: educator
url_paths:
  - /
  - /educator/
  - /educator/organisations/<id>/dashboard
source_files:
  - freedom_ls/base/templates/partials/header_bar_user_menu.html
  - freedom_ls/base/templates/partials/header_avatar.html
  - freedom_ls/learner_management/context_processors.py
  - freedom_ls/educator_interface/urls.py
  - freedom_ls/educator_interface/panels/dashboard/panels.py
  - freedom_ls/role_based_permissions/roles.py
  - freedom_ls/learner_management/capabilities.py
  - freedom_ls/learner_management/queries.py
captured: 28c5997f9
ends_on: Dashboard
---

# How to navigate to the educator interface

Open the educator interface from the page you land on after you sign in. At the end you are on
the educator **Dashboard**, where every educator task starts. This example signs in as Elena
Rossi.

## Who this is for

Educator.

## Who can do this

| Role | Can do this |
| --- | --- |
| Site admin | Yes |
| Organisation admin | Yes |
| Cohort admin | Yes, on cohorts they hold |
| Cohort viewer | Yes, on cohorts they hold |
| Organisation staff viewer | Yes, on the **Staff** page only |
| Organisation staff and roles viewer | Yes, on the **Staff** page only |
| Question bank viewer | Yes, with another role that opens the educator interface |
| Mark moderator | Yes |
| Content maintainer | Yes, on the **Courses** and **Content comments** pages only |

The table shows the standard roles. [About educator roles](../reference/about-educator-roles.md)
says what each role covers.

## Steps

1. On the page you land on after signing in, select your initials at the top right. The user menu opens.

   ![The Dashboard page after sign-in. The circle with the initials ER at the top right of the header is outlined.](../images/educator-navigate-to-the-educator-interface-01.png)

   *As Educator: your initials sit beside the speech bubble and bell icons.*

2. In the user menu, select **Educator Interface**. The educator **Dashboard** opens. It shows counts of your learners and cohorts, the learners who need attention, and each cohort's progress, with the sections you can open in the sidebar.

   ![The user menu with Account, Educator Interface and Sign Out. Educator Interface is outlined.](../images/educator-navigate-to-the-educator-interface-02.png)

   *As Educator: the menu shows Educator Interface only to staff with an educator role.*

## Result

You are on the educator **Dashboard**, and the sidebar lists the sections you can open from here.
Your organisation's name and logo sit at the top of the sidebar, under **Organisation**.

![The educator Dashboard with the sidebar on the left: Your Brand's logo and name under Organisation, then Dashboard, Cohorts, Learners and Courses.](../images/educator-navigate-to-the-educator-interface-03.png)

*As Educator: the Dashboard for Your Brand, with the learners who need attention.*

On a phone: the sidebar is hidden. Select the menu button, three lines beside the page title, to
open it.

![The Dashboard on a phone, with the menu button beside the Dashboard title outlined.](../images/educator-navigate-to-the-educator-interface-03-phone.png)

*As Educator, on a phone: the menu button opens the sidebar.*

With only an organisation staff viewer role, you are on the **Staff** page instead, and it is the
only section in the sidebar.

## Related pages

- [How to message a learner](message-a-learner.md)
- [How to give access to quiz questions](give-access-to-quiz-questions.md)
- [About educator roles](../reference/about-educator-roles.md)
