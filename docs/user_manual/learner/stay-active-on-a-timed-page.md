---
flow: inactivity-auto-exit
audience: learner
part: 2 of 3
url_paths:
  - /
  - /courses/<slug>/<id>/
  - /accounts/login/
source_files:
  - freedom_ls/learner_interface/urls.py
  - freedom_ls/learner_interface/views.py
  - freedom_ls/learner_interface/presence.py
  - freedom_ls/learner_interface/middleware.py
  - freedom_ls/learner_progress/disturbance.py
  - freedom_ls/learner_interface/templates/learner_interface/dashboard.html
  - freedom_ls/learner_interface/templates/learner_interface/partials/course_card.html
  - freedom_ls/learner_interface/templates/learner_interface/_course_base.html
  - freedom_ls/learner_interface/templates/learner_interface/partials/course_minimal_toc.html
  - freedom_ls/learner_interface/templates/learner_interface/course_topic.html
  - freedom_ls/learner_interface/templates/learner_interface/course_form.html
  - freedom_ls/learner_interface/templates/learner_interface/course_form_page.html
  - freedom_ls/learner_interface/templates/learner_interface/partials/presence_notice.html
  - freedom_ls/learner_interface/templates/learner_interface/partials/presence_clock.html
  - freedom_ls/learner_interface/static/learner_interface/js/alpine-components.js
  - freedom_ls/base/templates/account/login.html
  - freedom_ls/base/templates/partials/auto_exit_callout.html
captured: 13364ba2a
---

# How to stay active on a timed page

Keep working on a page that needs your activity, and know what happens if you step away. This
example signs in as Aisha Khan, a learner on the Loading Bay Safety course.

Part 2 of 3. Previous: [How to set an inactivity rule](../author/set-an-inactivity-rule.md).

## Who this is for

Learner

## How the rule works

The course author decides which topics and quizzes need your activity, and how often.

- A page with the rule shows one line under its title, such as "This page needs some activity at
  least every 45 seconds." Quiz pages with questions don't show the line, but the rule still
  applies there.
- Clicking, typing, scrolling, touching the screen and moving the pointer all count as activity.
  Clicking into a video or PDF on the page counts once.
- Watching a video or reading a PDF does not count. Move the pointer or scroll now and then.
- Some time before the end, an **Are you still there?** window opens with a countdown. The author
  sets how long before the end it opens.
- Any activity closes the window and starts the time again: select **I'm still here**, press a
  key such as Escape, or move the pointer.
- If the countdown reaches 0:00, you are taken to your dashboard or signed out. The author
  chooses which.
- Going to another page of the course, or signing out, stops the page's clock. Your activity in
  another tab of the course also counts.
- If you close the tab, the clock keeps running. If you come back after the time is up, you are
  taken to your dashboard or signed out at that point.

On most quizzes, your attempt stays open, and you carry on where you left off. Answers you have
chosen on the page but not yet saved with **Next** are lost. A time limit on the quiz keeps
running. Some quizzes end your attempt when you are taken off them: it is marked as a fail, or
marked on the answers you saved. See [How to leave a timed quiz](leave-a-timed-quiz.md).

## Steps

1. Open your course at its course page (see [How to open a course](open-a-course.md)).

2. In the **Course outline** on the left, select the page you want to work on. This example goes
   back to **Before you enter the bay**. The outline lists every page of the course, and the page you are on
   is shown in bold.

   ![The Course outline with Before you enter the bay outlined at the top. Right of way, the current page, is in bold.](../images/learner-stay-active-on-a-timed-page-02.png)

   *As Aisha Khan: the outline lists every page of the course.*

   On a phone: the outline is hidden. Select the **Open course outline** button, three lines
   beside the page name, and the outline opens from the bottom of the screen.

   ![The course outline open from the bottom of a phone screen, with Before you enter the bay outlined.](../images/learner-stay-active-on-a-timed-page-02-phone.png)

   *As Aisha Khan, on a phone: the outline covers the lower part of the page.*

3. Under the page title, read how often the page needs your activity. Then work through the page.

   ![The Before you enter the bay topic. The line This page needs some activity at least every 45 seconds is outlined under the title.](../images/learner-stay-active-on-a-timed-page-03.png)

   *As Aisha Khan: this example page needs activity at least every 45 seconds.*

4. If the **Are you still there?** window opens, select **I'm still here**, or move the pointer or
   press a key. The window closes and the time starts again.

   ![The Are you still there? window reading We'll sign you out in 0:18 unless you carry on, with I'm still here outlined.](../images/learner-stay-active-on-a-timed-page-04.png)

   *As Aisha Khan: the countdown shows how long you have left.*

5. If you were signed out, the sign-in page says why. Sign in to go back to the course.

   ![Log in page with a notice: You were signed out because there was no activity on Before you enter the bay for 45 seconds. Sign in to carry on.](../images/learner-stay-active-on-a-timed-page-05.png)

   *As Aisha Khan: the notice names the page and the time.*

6. If you were taken to your dashboard, a notice at the top says why. Select **Go back to**
   followed by the course name to return to the course.

   ![Dashboard with a notice: There was no activity on Right of way for 2 minutes 30 seconds, so we brought you back here.](../images/learner-stay-active-on-a-timed-page-06.png)

   *As Aisha Khan: the notice links back to your course.*

## Result

You carry on with the course. Signing in again takes you back to it. Your progress on the page
is kept. A quiz attempt is still open with the answers you saved, unless the quiz ended it.

## What happens next

Nothing more is needed from you. Your site's administrators can see each time the rule took you
off a page. The administrator's part is
[How to review automatic exits](../admin/review-automatic-exits.md).

## Related pages

- [How to open a course](open-a-course.md)
- [How to continue a course](continue-a-course.md)
- [How to take a timed quiz](take-a-timed-quiz.md)
- [How to leave a timed quiz](leave-a-timed-quiz.md)
- [Learner pages](index.md)
- [User manual](../index.md)
