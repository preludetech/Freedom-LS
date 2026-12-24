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
  - freedom_ls/learner_interface/templates/learner_interface/partials/quiz_settings.html
  - freedom_ls/learner_interface/templates/learner_interface/partials/presence_clock.html
  - freedom_ls/learner_interface/static/learner_interface/js/alpine-components.js
  - freedom_ls/accounts/templates/account/login.html
  - freedom_ls/base/templates/partials/messages.html
captured: 297d14c5f
---

# How to stay active on a timed page

Keep working on a page that needs your activity, and know what happens if you step away. This
example signs in as Aisha Khan, a learner on the Loading Dock Safety course.

Part 2 of 3. Previous: [How to set an inactivity rule](../author/set-an-inactivity-rule.md).

## Who this is for

Learner

## How the rule works

The course author decides which topics and quizzes need your activity, and how often.

- A quiz with the rule lists **Stay active** on its start page, such as **Every 2 minutes 30
  seconds**. Topics and the quiz's question pages don't say so, but the rule still applies there.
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
marked on the answers you saved. See [How to take a quiz](take-a-quiz.md).

## Steps

1. Open your course at its course page (see [How to open a course](open-a-course.md)).

2. In the **Course outline** on the left, select the page you want to work on. This example goes
   back to **Before You Enter the Dock**. The outline lists every page of the course, and the page you are on
   is shown in bold. The logo and name of the organisation that runs the course sit above it.

   ![The Course outline with Before You Enter the Dock outlined at the top. Trucks and Forklifts, the current page, is in bold.](../images/learner-stay-active-on-a-timed-page-02.png)

   *As Aisha Khan: the outline lists every page of the course.*

   On a phone: the outline is hidden. Select the **Open course outline** button, three lines
   beside the page name, and the outline opens from the bottom of the screen.

   ![The course outline open from the bottom of a phone screen, with Before You Enter the Dock outlined.](../images/learner-stay-active-on-a-timed-page-02-phone.png)

   *As Aisha Khan, on a phone: the outline covers the lower part of the page.*

3. Work through the page. On a quiz's start page, read **Stay active** before you select **Start
   Form**: it says how often the quiz needs your activity.

   ![The Dock Safety Check start page, with the row Stay active, Every 2 minutes 30 seconds outlined.](../images/learner-stay-active-on-a-timed-page-03.png)

   *As Aisha Khan: this quiz needs activity at least every 2 minutes 30 seconds.*

4. If the **Are you still there?** window opens, select **I'm still here**, or move the pointer or
   press a key. The window closes and the time starts again.

   ![The Are you still there? window reading We'll sign you out in 0:19 unless you carry on, with I'm still here outlined.](../images/learner-stay-active-on-a-timed-page-04.png)

   *As Aisha Khan: the countdown shows how long you have left.*

5. If you were signed out, a message at the bottom of the sign-in page says why. It stays until you
   close it. Sign in to go back to the course.

   ![Log in page. A message at the bottom right says there was no activity on Before You Enter the Dock for 45 seconds, outlined.](../images/learner-stay-active-on-a-timed-page-05.png)

   *As Aisha Khan: the message names the page and the time.*

6. If you were taken to your dashboard, a message at the bottom of the page says why. Select **Go back to**
   followed by the course name to return to the course.

   ![Dashboard. A message at the bottom right, outlined, says there was no activity on Trucks and Forklifts for 2 minutes 30 seconds.](../images/learner-stay-active-on-a-timed-page-06.png)

   *As Aisha Khan: the message links back to your course.*

## Result

You carry on with the course. Signing in again takes you back to it. Your progress on the page
is kept. A quiz attempt is still open with the answers you saved, unless the quiz ended it.

## What happens next

Nothing more is needed from you. Your educators can see each time the rule took you off a
page. Their part is [How to review automatic exits](../educator/review-automatic-exits.md).

## Related pages

- [How to open a course](open-a-course.md)
- [How to continue a course](continue-a-course.md)
- [How to take a quiz](take-a-quiz.md)
- [Learner pages](index.md)
- [User manual](../index.md)
