---
flow: set-a-deadline-policy
audience: admin
url_paths:
  - /admin/
  - /admin/freedom_ls_deadlines/coursedeadlineconfig/
  - /admin/freedom_ls_deadlines/coursedeadlineconfig/add/
  - /admin/freedom_ls_learner_progress/courseprogress/
  - /admin/freedom_ls_learner_progress/courseprogress/<id>/change/
source_files:
  - freedom_ls/deadlines/models.py
  - freedom_ls/deadlines/admin.py
  - freedom_ls/deadlines/config.py
  - freedom_ls/deadlines/policy.py
  - freedom_ls/deadlines/consequences.py
  - freedom_ls/deadlines/self_pause.py
  - freedom_ls/learner_progress/admin.py
  - docs/product/admin-interface.md
  - docs/product/learner-experience.md
captured: 5b1e0063a
---

# How to set a deadline policy

Decide what happens when learners miss a deadline: whether items close, whether course access ends
and how much time they get first. This example signs in as Amara Okafor, an administrator, sets a
policy for one course, then reads the policy the learner Tumelo Sithole gets.

## Who this is for

Administrator. You need staff access to the Admin Panel, with permission to change deadline
configs.

## Before you start

- [How to open the Admin Panel](open-the-admin-panel.md)

## What a deadline policy does

Course authors set due dates and course time limits in the course content. The deadline policy
decides what a missed deadline leads to. Courses are self-paced: **until you switch something on,
a passed deadline locks nothing and blocks nothing.**

The policy can't be set in the educator interface. It is set here, in the Admin Panel, only.
Educators read it there, on a learner's course page, where they can also
[change that learner's deadlines](../educator/change-a-learners-deadlines.md) and
[pause their course](../educator/pause-a-learners-course.md).

## What the settings mean

Each switch takes **Inherit**, **On** or **Off**. **Inherit** takes the value from the next level
up (see "Where a policy applies" below).

| Setting | What it does | When nobody sets it |
| --- | --- | --- |
| **Mark overdue** | Shows the **Missed deadline** mark on an item past its deadline. Off, the date still shows, without the mark. | On |
| **Close items** | Closes an incomplete topic or quiz once its deadline and the grace window have passed. | Off |
| **End course access** | Ends the learner's access to the course once its time limit and the grace window have passed. | Off |
| **Grace window** | The time after a deadline before items close or access ends, written as days then hours, minutes and seconds, such as `3 00:00:00` for three days. Empty inherits; `0` means no grace. | No grace |
| **After access ended** | What a learner can still open once their access has ended: **Outline and results** (the outline, their completed items and their results) or **Nothing**. | Outline and results |
| **Notify educators** | Tells the learner's educators, in one combined in-app notification, when learners miss deadlines. | Off |
| **Reminder days before** | The days before a deadline on which the learner gets an in-app reminder, written as numbers separated by commas, such as `7, 1`. Empty inherits; `none` sends no early reminder. The learner is also told on the day a deadline is due and when it is missed. | 7 and 1 |

**Mark overdue** is the only switch that is on when nobody has set anything, and learners are reminded 7 days and 1 day before each deadline.

The form also offers **Learners may pause**, **Max pauses** and **Max pause days**. They let
learners pause their own course. A learner can pause only when **Learners may pause** is **On** and
**Max pauses** is 1 or more; **Max pause days** limits how long each pause lasts. Every pause counts
toward **Max pauses**, including one staff made. The limits don't apply to staff.

### Progress is never removed

Closing items and ending access keep everything the learner did:

- A completed item never closes, and a completed course never ends.
- A closed quiz with an attempt in progress lets the learner submit the answers they saved. A
  submitted attempt still shows its results, with no retry.
- A closed item doesn't unlock the items after it.
- Progress, attempts and the registration are kept. An educator can give access back by
  extending the learner's time limit.

## Where a policy applies

You can set a policy at six levels. Each has its own list under **Deadlines** in the Admin Panel:

| Level | List | Applies to |
| --- | --- | --- |
| One learner's course registration | **Learner course registration deadline configs** | One learner, on one course they are registered on by themselves |
| A cohort's course registration | **Cohort course registration deadline configs** | Every learner in a cohort, on one course the cohort is registered on |
| Cohort | **Cohort deadline configs** | Every course a cohort is registered on |
| Organisation | **Organisation deadline configs** | Every learner in the organisation |
| Course | **Course deadline configs** | Everyone on the course |
| Site | **Site deadline configs** | The whole site |

For each setting, the first level in this order that sets a value wins: the registration, then the
cohort, then the organisation, then the course, then the site. A setting left at **Inherit**, or
empty, at every level takes the value in the last column of the table above.

## Steps

1. Open the **Site administration** page (see [How to open the Admin Panel](open-the-admin-panel.md)).

2. Under **Deadlines**, select the list for the level you want. This example selects **Course
   deadline configs**. **Deadlines** lists a deadline config for each level, with the read-only
   **Course pauses** and **Deadline extensions**. The plus sign at the end of a row skips the list
   and opens the add form.

   ![The Deadlines group on Site administration. The Course deadline configs row is outlined.](../images/admin-set-a-deadline-policy-02.png)

   *As Amara Okafor: each level has its own list.*

3. Select **Add course deadline config**. The list shows every course that has a policy of its
   own. This example's list is empty.

   ![An empty Course deadline configs list. Add course deadline config is outlined.](../images/admin-set-a-deadline-policy-03.png)

   *As Amara Okafor: a course with no config inherits from the site.*

4. Choose the **Course** at the top of the form, then the value for each setting below it, then
   select **Save**. This example chooses the course **Warehouse Induction Programme**, **On**
   for **Close items**, a **Grace window** of `3 00:00:00` and **Reminder days before** of `3, 1`. It
   leaves the rest at **Inherit** or empty.

   ![The add form. Course is Warehouse Induction Programme, Close items is On, Grace window is 3 00:00:00, Reminder days before is 3, 1. Save is outlined.](../images/admin-set-a-deadline-policy-04.png)

   *As Amara Okafor: each setting carries its own help text.*

5. Check the list. It shows the new config with each setting's value.

   ![The Course deadline configs list under a message that the config was added. The row for Warehouse Induction Programme, with Close items On and Grace window 3 days, 0:00:00, is outlined.](../images/admin-set-a-deadline-policy-05.png)

   *As Amara Okafor: Inherit means the next level up decides.*

6. To see the policy a learner gets, select **Course progress records** under **Learner progress**
   in the sidebar. If the sidebar is hidden, open it with the panel icon at the top left, beside
   the page's breadcrumbs.

   ![The Admin Panel sidebar. Course progress records under Learner progress is outlined.](../images/admin-set-a-deadline-policy-06.png)

   *As Amara Okafor: course progress records are read-only.*

7. Search for the learner's email, then select their record for the course.

   ![Course progress records searched for tumelo.sithole@yourbrand.test. The row for Warehouse Induction Programme, through the cohort Warehouse Induction Cohort, is outlined.](../images/admin-set-a-deadline-policy-07.png)

   *As Amara Okafor: each of the learner's courses has its own record.*

8. Read **Effective deadline policy**. It gives each setting's value and, in brackets, the level
   that set it: **registration**, **cohort**, **organisation**, **course**, **site**, or
   **settings** when no level did.

   ![Effective deadline policy, outlined: Close items On, Grace window 3 days and Reminder days before 3, 1 (course); End course access On and After access ended Outline and results (cohort); Mark overdue On (settings); the rest Off or No limit (settings).](../images/admin-set-a-deadline-policy-08.png)

   *As Amara Okafor: the course sets Tumelo Sithole's grace, closing and reminders; the cohort ends access.*

## Result

The policy applies at once to every learner it reaches. Their screens show the **Missed deadline**
mark, closed items and ended access as the policy says, and their reminders follow its days.

## Related pages

- [How to open the Admin Panel](open-the-admin-panel.md)
- [How to review automatic exits](../educator/review-automatic-exits.md)
- [About learner progress and at-risk flags](../reference/about-learner-progress-and-at-risk-flags.md)
- [Administrator pages](index.md)
- [Manual home](../index.md)
