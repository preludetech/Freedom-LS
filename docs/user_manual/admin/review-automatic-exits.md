---
flow: inactivity-auto-exit
audience: admin
part: 3 of 3
url_paths:
  - /
  - /admin/
  - /admin/freedom_ls_learner_progress/autoexit/
  - /admin/freedom_ls_learner_progress/autoexit/<id>/change/
source_files:
  - freedom_ls/base/templates/partials/header_bar_user_menu.html
  - freedom_ls/learner_progress/admin.py
  - freedom_ls/learner_progress/models.py
  - freedom_ls/content_base/enums.py
  - freedom_ls/learner_interface/presence.py
  - freedom_ls/learner_interface/middleware.py
  - freedom_ls/learner_progress/disturbance.py
  - freedom_ls/site_aware_models/admin.py
captured: 4e75d4857
---

# How to review automatic exits

Find each time a presence rule took a learner off a page, and read what the record holds.

Part 3 of 3. Previous: [How to stay active on a timed page](../learner/stay-active-on-a-timed-page.md).

## Who this is for

Administrator. You need staff access to the Django admin.

## What the record shows

A presence rule makes learners keep interacting with a topic or quiz. When a learner stops, the
learning system sends them to their dashboard or signs them out. Each time, it keeps one record.
Nobody can change or delete a record from the admin.

| Field | What it holds |
| --- | --- |
| **Course progress** | The learner and the course |
| **Page** | The page the learner was taken off, after the course or course part that holds it |
| **Last interaction at** | When the learner last clicked, typed, scrolled or moved the pointer on the page |
| **Exited at** | When the rule ran out: the last interaction plus the timeout |
| **Observed at** | When the learning system acted on it |
| **Timeout seconds** | The rule's timeout |
| **Warning seconds** | How long before the end the learner was warned |
| **Exit** | **Dashboard** or **Sign out**: where the rule sent the learner |
| **Trigger** | How the exit was caught. See below |

The trigger tells you whether the learner was there when the time ran out:

- **Page countdown**: the page was still open, and its countdown reached zero.
- **Server check**: the page was closed, or the browser had stopped counting. The server caught
  the exit on the learner's next visit. **Exited at** is still when the rule ran out, and
  **Observed at** is the later visit.

A learner's quiz attempt stays open after an automatic exit, unless the quiz is set to end it. For what the attempt itself keeps,
see [About quiz attempt records](../reference/about-quiz-attempt-records.md).

## Steps

1. On any page, select your initials at the top right. The user menu opens.

   ![The Dashboard page. The circle with the initials DE at the top right of the header is outlined.](../images/admin-review-automatic-exits-01.png)

   *As Administrator: your initials sit at the right of the header.*

2. In the user menu, select **Admin Panel**. The **Site administration** page opens.

   ![The user menu with Account, Educator Interface, Admin Panel and Sign Out. Admin Panel is outlined.](../images/admin-review-automatic-exits-02.png)

   *As Administrator: the menu shows Admin Panel only to staff users.*

3. In the admin sidebar, under **Learner progress**, select **Auto exits**.

   ![The Site administration page. The sidebar is scrolled to Learner progress, and Auto exits is outlined.](../images/admin-review-automatic-exits-03.png)

   *As Administrator: Learner progress holds the auto exit records.*

4. On the **Auto exits** page, find the record you need. The newest exits come first. Each row
   shows the learner, the course, the page, when the exit happened, the exit and the trigger.

   ![The Auto exits list with two rows for one learner. The newest row, a Dashboard exit by Page countdown, is outlined.](../images/admin-review-automatic-exits-04.png)

   *As Administrator: each row is one automatic exit.*

5. To narrow the list, select **Filters**. Choose an exit, a trigger or a range of dates, then
   select **Apply Filters**. For example, choose **Server check** to see exits caught after the
   learner closed the page.

   ![The Filters panel with By exit, By trigger and By exited at, and the Apply Filters button.](../images/admin-review-automatic-exits-05.png)

   *As Administrator: filters narrow the list by exit, trigger and date.*

6. Select the learner's email in a row. The record opens, read-only.

   ![An auto exit record: timeout 150 seconds, warning 60 seconds, exit Dashboard, trigger Page countdown.](../images/admin-review-automatic-exits-06.png)

   *As Administrator: the record keeps the rule that applied and both times.*

## Result

You can say when each learner was taken off a page, which rule applied and whether they were
there when it ran out. Select **Close** to go back to the list.

## What happens next

Nothing more is needed. To change a rule, ask the course author. Their part is
[How to set an inactivity rule](../author/set-an-inactivity-rule.md).

## Related pages

- [About quiz attempt records](../reference/about-quiz-attempt-records.md)
- [How to choose who learners can message](choose-who-learners-can-message.md)
- [Administrator pages](index.md)
- [User manual](../index.md)
