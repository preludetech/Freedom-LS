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
  - freedom_ls/learner_interface/urls.py
  - freedom_ls/learner_interface/templates/learner_interface/dashboard.html
  - freedom_ls/learner_interface/templates/learner_interface/partials/course_card.html
  - freedom_ls/learner_interface/templates/learner_interface/course_topic.html
  - freedom_ls/learner_interface/templates/learner_interface/course_detail.html
  - freedom_ls/base/templates/account/login.html
  - config/settings_base.py
captured: cf040d834
ends_on: course page
---

# How to open a course

Open a course you are registered on from your dashboard, at the place you left off.

## Who this is for

Learner.

## Before you start

You need to be signed in, and registered on the course, to open its topics and quizzes. Anyone
can read a course's details page, but only a registered learner who is signed in can open the
items in it.

## Steps

1. On your **Dashboard**, find the course under **In progress**. Select the course card. Each card shows the course's status, the next item you will do and your progress. The **Details** link inside the card goes to the course's details page instead.

   ![The Dashboard with the In progress section. The card for Functionality Demo - Course Parts is outlined.](../images/learner-open-a-course-01.png)

   *As Learner: this example opens Functionality Demo - Course Parts, which shows 0% progress.*

2. The course page opens at the next item you have to do. Its breadcrumb at the top names the course, the part and the item. The **Next** button at the bottom moves you on.

   ![The first topic of Functionality Demo - Course Parts, titled Welcome, with the Next button at the bottom right.](../images/learner-open-a-course-02.png)

   *As Learner: a course you have not started opens at its first item. A course you have started opens where you stopped.*

## Open a course item from a link

A topic or quiz has its own address, which you might have saved or been sent.

3. If you open the address while signed out, the **Log in** page opens instead. Sign in with your
   email address and password. Every topic and quiz page, and every page of a quiz attempt, asks
   you to sign in first.

   ![The Log in page, opened from the address of a topic in Functionality Demo - Course Parts.](../images/learner-open-a-course-03.png)

   *As Learner: the item stays closed until you sign in.*

4. After you sign in, the item you opened appears. Items still unlock in order: an item you
   can't open yet sends you to the course's details page instead (see
   [How to continue a course](continue-a-course.md)).

   ![The topic Key Ideas in Functionality Demo - Course Parts, opened straight after signing in.](../images/learner-open-a-course-04.png)

   *As Learner: signing in takes you back to the item whose address you opened.*

5. If you are signed in but not registered on the course, the address opens the course's
   details page instead of the item. To open the course, register from that page, such as with
   **Enrol for free** on a free course. See
   [How to read a course's details page](read-a-course-details-page.md).

   ![The details page of Functionality Demo - Course Parts for a learner who is not registered, with the Enrol for free button outlined.](../images/learner-open-a-course-05.png)

   *As Learner: a learner who isn't registered sees the details page, not the topic.*

## Result

You are on the course page, at the item you will do next. A topic or quiz opens only for a
signed-in learner who is registered on the course.

## Related pages

- [How to continue a course](continue-a-course.md)
- [How to take a timed quiz](take-a-timed-quiz.md)
- [How to take a shuffled quiz](take-a-shuffled-quiz.md)
