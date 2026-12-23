---
flow: inactivity-auto-exit
audience: educator
part: 3 of 3
url_paths:
  - /educator/organisations/<id>/learner-courses/<id>
source_files:
  - freedom_ls/educator_interface/panels/learner/learner_course.py
  - freedom_ls/educator_interface/panels/learner/config.py
  - freedom_ls/learner_progress/learning_time.py
  - freedom_ls/learner_progress/models.py
  - freedom_ls/content_base/enums.py
  - freedom_ls/learner_interface/presence.py
  - freedom_ls/learner_interface/middleware.py
  - freedom_ls/learner_progress/disturbance.py
  - freedom_ls/role_based_permissions/roles.py
  - freedom_ls/learner_management/capabilities.py
  - freedom_ls/learner_management/queries.py
captured: 28c5997f9
---

# How to review automatic exits

Find each time an inactivity rule took a learner off a page of their course, and tell whether they
were there when the time ran out. Do this when a learner says they were signed out, or when you
need to know whether they stayed at the screen. This example signs in as Amara Okafor and reads
the exits of Aisha Khan, a Your Brand learner on Loading Dock Safety.

Part 3 of 3. Previous: [How to stay active on a timed page](../learner/stay-active-on-a-timed-page.md).

## Who this is for

Educator.

## Who can do this

| Role | Can do this |
| --- | --- |
| Site admin | Yes |
| Organisation admin | Yes |
| Cohort admin | Yes, on learners in cohorts they hold |
| Cohort viewer | Yes, on learners in cohorts they hold |
| Organisation staff viewer | No |
| Organisation staff and roles viewer | No |
| Question bank viewer | No |
| Mark moderator | Yes |
| Content maintainer | No |

The table shows the standard roles. [About educator roles](../reference/about-educator-roles.md)
says what each role covers.

## What each exit shows

An inactivity rule makes learners keep interacting with a topic or quiz. When a learner stops, the
learning system sends them to their dashboard or signs them out. Each time, it keeps one record.
Nobody can change a record.

| Column | What it holds |
| --- | --- |
| **Page** | The page the learner was taken off, after the course or course part that holds it. **Removed page** means it is no longer in the course |
| **Exited at** | When the rule ran out: the last interaction plus the timeout |
| **Exit** | **Dashboard** or **Sign out**: where the rule sent the learner |
| **Trigger** | How the exit was caught. See below |
| **Last interaction** | When the learner last clicked, typed, scrolled, touched the page or moved the pointer |
| **Timeout** | How long the rule let the learner go without interacting |
| **Warning** | How long before the end the learner was warned |

The trigger tells you whether the page was still open when the time ran out:

- **Page countdown**: the page was still open, and its countdown reached zero.
- **Server check**: the page was closed, or the browser had stopped counting. The learning system
  caught the exit on the learner's next visit. **Exited at** is still when the rule ran out, not
  the time of that visit.

A learner's quiz attempt stays open after an automatic exit, unless the quiz is set to end it. For
what the attempt itself keeps, see [About quiz attempt records](../reference/about-quiz-attempt-records.md).

## Steps

1. Open the learner's course page (see [How to follow a learner's progress](follow-a-learners-progress.md)).

2. Scroll down to the **Automatic exits** panel. It lists each exit from this course, newest first,
   with the number of exits under the table. The panel shows only once the learner has had an
   exit, so a course page without it means there were none.

   ![The Automatic exits panel, outlined, with three rows for Loading Dock Safety. Each row has a page, times, exit, trigger, timeout and warning.](../images/educator-review-automatic-exits-02.png)

   *As Amara Okafor: Aisha has been taken off a page three times, once with a sign out.*

   On a phone: each exit is a card, with the page as its heading and the other columns listed
   under it.

   ![The Automatic exits panel on a phone, outlined, with a card for each exit.](../images/educator-review-automatic-exits-02-phone.png)

   *As Amara Okafor, on a phone: each card holds the same details as a table row.*

3. Find the exit you need by its **Page** and **Exited at**, then read its **Trigger**. The oldest
   exit here is a **Server check**: Aisha closed Trucks and Forklifts at 16:56 and came back after
   its time had run out. The two **Page countdown** exits happened with the page open.

   ![The Automatic exits table with the last row outlined: Trucks and Forklifts, exit Dashboard, trigger Server check, timeout 2 minutes 30 seconds.](../images/educator-review-automatic-exits-03.png)

   *As Amara Okafor: the row keeps the timeout and warning that applied at the time.*

Each run of a course has its own exits. After a restart, the exits from before it are on the
learner's earlier run (see [How to read a learner's earlier course run](read-an-earlier-course-run.md)).

## Result

You can say when the learner was taken off a page, which rule applied and whether the page was
still open when the time ran out.

## What happens next

Nothing more is needed. To change a rule, ask the course author. Their part is
[How to set an inactivity rule](../author/set-an-inactivity-rule.md).

## Related pages

- [How to follow a learner's progress](follow-a-learners-progress.md)
- [How to review a disturbed quiz attempt](review-a-disturbed-quiz-attempt.md)
- [About quiz attempt records](../reference/about-quiz-attempt-records.md)
- [Educator pages](index.md)
