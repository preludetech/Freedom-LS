---
flow: minimum-learning-time
audience: learner
part: 2 of 3
url_paths:
  - /courses/<id>/<id>/
source_files:
  - freedom_ls/learner_interface/views.py
  - freedom_ls/learner_interface/templates/learner_interface/course_topic.html
  - freedom_ls/learner_interface/templates/learner_interface/course_form.html
  - freedom_ls/learner_interface/templates/learner_interface/partials/learning_time_shortfall.html
  - freedom_ls/learner_progress/learning_time.py
  - freedom_ls/learner_interface/presence.py
captured: 4a6d767e7
---

# How to meet a minimum learning time

Work through a page or course that asks for a minimum amount of learning time, and know when
**Next** or a quiz will open. This example signs in as Mina Park, working through Safe Lifting at
Work.

Part 2 of 3. Previous: [How to set a minimum learning time](../author/set-a-minimum-learning-time.md).
Next: [How to see a learner's learning time](../educator/see-a-learners-learning-time.md).

## Who this is for

Learner.

## Why Next or a quiz is not available yet

Some courses ask you to spend a minimum amount of time learning before you move on. The minimum
can sit on one page, on a part of the course, or on the whole course before a quiz. Until you
have spent it:

- **Next** on the page stays pale and off, or **Finish Course** on the last page
- a quiz's **Start Form** stays pale and off

The time you still need shows beside the button. On a page, it counts down as you work, such as
**Time left 0:21**. The button opens when the countdown ends. A quiz shows the time left in whole
minutes.

A quiz that ends a part of the course can wait on two minimums: the part's and the whole
course's. The quiz shows the one with the most time left.

## What counts as learning time

- **Being active on a page.** Time counts while you move the mouse, scroll, tap or type on a
  course page.
- **Not idle time.** After about two and a half minutes with no activity, the clock stops, and
  so does the countdown. It starts again when you interact with the page.
- **Not quiz time.** Time on a quiz never counts as learning time.
- **Not paused time.** While your course is paused, no time counts.

Time you have already spent is kept. You can leave a page or reload it, and the countdown carries
on from where it was. Opening the next page by its address doesn't skip the minimum: you are sent
back until it is met.

## Steps

1. Open your course at its course page (see [How to open a course](open-a-course.md)).

2. On a page with a minimum, read **Time left** beside **Next**. It says how much longer you need
   on this page. **Next** is pale and off until then. Your organisation's logo and name
   appear above the **Course outline**.

   ![The topic Assessing a Load. At the bottom, Time left 0:21 and a pale Next button are outlined.](../images/learner-meet-a-minimum-learning-time-02.png)

   *As Mina Park: the page counts down the time left.*

3. Keep working on the page until the countdown ends, then select **Next**. **Time left** goes
   away and **Next** turns from pale to solid blue. A screen reader announces **Next is now
   available.**

   ![The same page with the time left gone and Next available, outlined.](../images/learner-meet-a-minimum-learning-time-03.png)

   *As Mina Park: Next opens once the minimum is met.*

4. On a quiz held back by a minimum, read the learning time left beside **Start Form**. Go back to
   the course's pages to spend it, then return to the quiz. When a part's minimum holds the quiz
   back, only time on that part's pages counts towards it.

   ![The Safe Lifting Check page. Under a minute of learning time left and a pale Start Form button are outlined.](../images/learner-meet-a-minimum-learning-time-04.png)

   *As Mina Park: the quiz opens after a little more time in this part of the course.*

## Result

You move on once you have spent the minimum learning time. The course keeps your time, so you
never need to spend it twice.

## What happens next

Your educator can see your learning time on each page. See
[How to see a learner's learning time](../educator/see-a-learners-learning-time.md).

## Related pages

- [How to continue a course](continue-a-course.md)
- [How to stay active on a timed page](stay-active-on-a-timed-page.md)
- [How to open a course](open-a-course.md)
