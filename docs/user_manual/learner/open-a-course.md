---
flow: open-a-course
audience: learner
url_paths:
  - /
  - /courses/<slug>/<id>/
  - /accounts/login/
  - /courses/<slug>/detail/
source_files:
  - freedom_ls/learner_interface/views.py
  - freedom_ls/learner_interface/utils.py
  - freedom_ls/learner_interface/urls.py
  - freedom_ls/learner_interface/templates/learner_interface/dashboard.html
  - freedom_ls/learner_interface/templates/learner_interface/partials/course_card.html
  - freedom_ls/learner_interface/templates/learner_interface/course_topic.html
  - freedom_ls/learner_interface/templates/learner_interface/_course_base.html
  - freedom_ls/learner_interface/templates/learner_interface/partials/locked_item_notice.html
  - freedom_ls/learner_interface/templates/learner_interface/course_detail.html
  - freedom_ls/base/templates/account/login.html
  - config/settings_base.py
captured: 7d03c570c
ends_on: course page
---

# How to open a course

Open a course you are registered on from your dashboard, at the item you have reached. You can
also open a topic or quiz straight from its address, such as a link someone sent you.

## Who this is for

Learner.

## Before you start

- [How to create an account](create-an-account.md)
- [How to read a course's details page](read-a-course-details-page.md), to register on a course

## Steps

1. On your **Dashboard**, find the course under **In progress**. Select the course card. Each card shows the course's status, the next item you will do and your progress. The **Details** link inside the card goes to the course's details page instead. The bar at the top of every page shows your organisation's name and logo.

   ![The Dashboard with the In progress section. The card for Functionality Demo - show end with Topic, at 43% with Next up: Pictures, is outlined.](../images/learner-open-a-course-01.png)

   *As Learner: this example opens Functionality Demo - show end with Topic, which shows 43% progress and Next up: Pictures.*

2. The course page opens at the next item you have to do. This is the first item you haven't
   finished, which may not be the last item you looked at. Its breadcrumb at the top names the
   course and the item, with the part between them in a course that has parts. The **Next**
   button at the bottom moves you on.

   ![The topic Pictures in Functionality Demo - show end with Topic, with Pictures highlighted in the Course outline on the left.](../images/learner-open-a-course-02.png)

   *As Learner: the course opens at Pictures, the item named under Next up on the card.*

## Open a course item from a link

A topic or quiz has its own address, which you might have saved or been sent.

3. If you open the address while signed out, the **Log in** page opens instead. Sign in with your
   email address and password. Every topic and quiz page, and every page of a quiz attempt, asks
   you to sign in first.

   ![The Log in page, opened from the address of the topic Callouts, with the email and password filled in.](../images/learner-open-a-course-03.png)

   *As Learner: the item stays closed until you sign in.*

4. After you sign in, the item you opened appears.

   ![The topic Callouts in Functionality Demo - show end with Topic, opened straight after signing in.](../images/learner-open-a-course-04.png)

   *As Learner: signing in takes you back to the item whose address you opened.*

5. Items still unlock in order. If the item you opened is locked, the course opens at the item
   you have reached instead, with a callout that names both (see
   [How to continue a course](continue-a-course.md)).

   ![The topic Pictures, with a callout at the top: Markdown Tables is locked. Finish the items before it first. You're on Pictures.](../images/learner-open-a-course-05.png)

   *As Learner: the address of Markdown Tables opens Pictures, because Markdown Tables is still locked.*

6. If you are signed in but not registered on the course, the address opens the course's
   details page instead of the item. To open the course, register from that page, such as with
   **Enrol for free** on a free course. See
   [How to read a course's details page](read-a-course-details-page.md).

   ![The details page of Functionality Demo - Reference Material for a learner who is not registered, with the Enrol for free button outlined.](../images/learner-open-a-course-06.png)

   *As Learner: a learner who isn't registered sees the details page, not the topic.*

## Result

You are on the course page, at the item you will do next. A topic or quiz opens only for a
signed-in learner who is registered on the course.

## Related pages

- [How to continue a course](continue-a-course.md)
- [How to take a timed quiz](take-a-timed-quiz.md)
- [How to take a shuffled quiz](take-a-shuffled-quiz.md)
