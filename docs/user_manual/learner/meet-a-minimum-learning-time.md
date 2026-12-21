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
  - freedom_ls/learner_progress/presence.py
captured: 5186adb90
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

- **Next** on the page stays greyed out, or **Finish Course** on the last page
- a quiz's **Start Form** stays greyed out

A sentence above the button says how much more time you need, where, and how much you have spent.
On a page, the time counts down as you work. The button opens when the countdown ends.

A quiz that ends a part of the course can wait on two minimums: the part's and the whole
course's. The sentence names the one with the most time left.

## What counts as learning time

- **Being active on a page.** Time counts while you move the mouse, scroll, tap or type on a
  course page.
- **Not idle time.** After about two and a half minutes with no activity, the clock stops. The page
  says **Learning time only counts while you're active on the page.** It starts again when you
  interact with the page.
- **Not quiz time.** Time on a quiz never counts as learning time.
- **Not paused time.** While your course is paused, no time counts.

Time you have already spent is kept. You can leave a page or reload it, and the countdown carries
on from where it was. Opening the next page by its address doesn't skip the minimum: you are sent
back until it is met.

## Steps

1. Open your course at its course page (see [How to open a course](open-a-course.md)).

2. On a page with a minimum, read the sentence above **Next**. It says how much longer you need
   on this page, such as "Next opens after 40 seconds more learning time on this page", and how
   much you have spent so far. **Next** is greyed out until then. Your organisation's logo and name
   appear above the **Course outline**.

   ![A topic page with Next greyed out, outlined, under the sentence Next opens after 19 seconds more learning time on this page.](../images/learner-meet-a-minimum-learning-time-02.png)

   *As Mina Park: the page counts down the time left.*

3. Keep working on the page until the countdown ends, then select **Next**. The sentence goes
   away and **Next** turns from pale to solid blue. A screen reader announces **Next is now
   available.**

   ![The same page with the sentence gone and Next available, outlined.](../images/learner-meet-a-minimum-learning-time-03.png)

   *As Mina Park: Next opens once the minimum is met.*

4. On a quiz held back by a minimum, read the sentence above **Start Form**. It names the part,
   or the whole course, where you need more time. Go back to the course's pages to spend it, then
   return to the quiz.

   ![A quiz page with Start Form greyed out, outlined, under the sentence This quiz opens after 12 seconds more learning time in Reporting and Review.](../images/learner-meet-a-minimum-learning-time-04.png)

   *As Mina Park: the quiz names where the missing time must be spent.*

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
