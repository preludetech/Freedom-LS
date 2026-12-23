---
flow: give-the-content-maintainer-role
audience: admin
url_paths:
  - /
  - /admin/
  - /admin/freedom_ls_role_based_permissions/siteroleassignment/
  - /admin/freedom_ls_role_based_permissions/siteroleassignment/add/
  - /admin/freedom_ls_role_based_permissions/siteroleassignment/<id>/change/
source_files:
  - freedom_ls/learner_management/admin.py
  - freedom_ls/learner_management/role_assignment.py
  - freedom_ls/learner_management/capabilities.py
  - freedom_ls/role_based_permissions/roles.py
  - freedom_ls/role_based_permissions/models.py
  - freedom_ls/role_based_permissions/utils.py
captured: 113db755e
---

# How to give and remove the Content maintainer role

Give a person the **Content maintainer** role, so they can look after the comments on every course
on the site. Remove it when they stop doing that work. This example signs in as Amara Okafor, who
gives the role to Anika Jansen and then removes it.

## Who this is for

Administrator. You need to be a superuser, or a **Site admin** whose account is marked as staff.

## What you choose

[About educator roles](../reference/about-educator-roles.md) says what a **Content maintainer** can
do. The role always covers the whole site, so you never choose an organisation or a cohort.

| Field | What it decides |
| --- | --- |
| **User** | Who gets the role. The list shows everyone on the site whose account is switched on, by name and email address. You can't change your own role: saving your own name shows "You can't change your own role." |
| **Is active** | Ticked, the person holds the role. Unticked, the role is removed, and the person's row stays in the list. |

Neither choice changes the person's other roles. Someone who is also a **Site admin** keeps what
that role allows.

## Give the role

1. Open the **Site administration** page (see [How to open the Admin Panel](open-the-admin-panel.md)).

2. Under **Role based permissions**, select **Site role assignments**. The **Site role assignments** page lists each person who holds the Content maintainer role, or held it before. No other role appears here.

   ![The Role based permissions group on the Site administration page. Site role assignments is outlined.](../images/admin-give-the-content-maintainer-role-02.png)

   *As Administrator: the pencil opens the same page, and the plus goes straight to step 4.*

3. Select the plus button at the top right.

   ![The Site role assignments list with three people. The plus button at the top right is outlined.](../images/admin-give-the-content-maintainer-role-03.png)

   *As Administrator: a green tick under Is active marks someone who holds the role now.*

4. In **User**, choose the person. This example chooses **Anika Jansen**, which gives her the role. **Role** already reads **Content maintainer**.

   ![The empty form for a new assignment. The User drop-down is outlined, above Role: Content maintainer.](../images/admin-give-the-content-maintainer-role-04.png)

   *As Administrator: the person is the only thing to choose.*

5. Select **Save**. The list returns with a message that the assignment was added.

   ![The form with Anika Jansen chosen under User. The Save button is outlined.](../images/admin-give-the-content-maintainer-role-05.png)

   *As Administrator: Save sits at the bottom right.*

## Remove the role

6. On the **Site role assignments** page, select the person's email address.

   ![The list after saving. Anika Jansen's email address is outlined, with a green tick under Is active.](../images/admin-give-the-content-maintainer-role-06.png)

   *As Administrator: Assigned by shows who gave Anika Jansen the role, and Assigned at shows when.*

7. Untick **Is active**. It is the switch below **Role**.

   ![Anika Jansen's assignment, with the Is active switch on and outlined.](../images/admin-give-the-content-maintainer-role-07.png)

   *As Administrator: the switch is green while she holds the role.*

8. Select **Save**. The list returns with a message that the assignment was changed.

   ![The assignment with Is active switched off. The Save button is outlined.](../images/admin-give-the-content-maintainer-role-08.png)

   *As Administrator: the switch turns grey, and nothing changes until you save.*

To give the role back, open the row again, tick **Is active** and save. Choosing the same person
through the plus button does the same. A row can't be deleted here.

## Result

Anika Jansen's row stays in the list with a red cross under **Is active**: she no longer holds the
role. Each time you give or remove the role, the **Audit log** records it, as **Role assigned** or
**Role deactivated**.

![The list with Anika Jansen's row outlined. A red cross shows under Is active.](../images/admin-give-the-content-maintainer-role-09.png)

*As Administrator: the row keeps the record that she was given the role.*

## Related pages

- [How to open the Admin Panel](open-the-admin-panel.md)
- [About educator roles](../reference/about-educator-roles.md)
- [How to work through content comments](../educator/triage-content-comments.md)
