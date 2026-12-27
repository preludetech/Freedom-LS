---
flow: open-a-course
audience: learner
url_paths:
  - /
  - /courses/<slug>/<id>/
source_files:
  - freedom_ls/learner_interface/views.py
  - freedom_ls/learner_interface/utils.py
  - freedom_ls/learner_interface/urls.py
  - freedom_ls/learner_interface/templates/learner_interface/dashboard.html
  - freedom_ls/learner_interface/templates/learner_interface/partials/course_card.html
  - freedom_ls/learner_interface/templates/learner_interface/course_topic.html
  - freedom_ls/learner_interface/templates/learner_interface/_course_base.html
captured: d4da4f9ac
ends_on: course page
---

# How to open a course

Open a course you are registered on from your dashboard. The course opens at the next item you
have to do, so you carry on where your progress stands. This example signs in as Ines Duarte,
who is part-way through Receiving Goods.

## Who this is for

Learner.

## Before you start

- [How to create an account](create-an-account.md)
- [How to read a course's details page](read-a-course-details-page.md), to register on a course

## Steps

1. On your **Dashboard**, find the course under **In progress**. Select the course card, or its **Continue** button, which opens the same page. On a course you haven't started, the button reads **Start**. A course with no lessons yet has no button. Each card shows the course's status, the next item you will do and your progress. The **Details** link inside the card goes to the course's details page instead.

   ![The Dashboard with the In progress section. The card for Receiving Goods, at 25% with Next up: Recording damaged stock, is outlined.](../images/learner-open-a-course-01.png)

   *As Ines Duarte: this example opens Receiving Goods, which shows 25% progress and Next up: Recording damaged stock.*

2. The course page opens at the next item you have to do. This is the first item you haven't
   finished, which may not be the last item you looked at. Its breadcrumb at the top names the
   course and the item, with the part between them in a course that has parts. The **Next**
   button at the bottom moves you on.

   ![The topic Recording damaged stock in Receiving Goods, highlighted in the Course outline on the left.](../images/learner-open-a-course-02.png)

   *As Ines Duarte: the course opens at Recording damaged stock, the item named under Next up on the card.*

   On a phone: the course outline is hidden. Select the **Open course outline** button, three
   lines beside the breadcrumb, to see the outline.

   ![The topic Recording damaged stock on a phone, with the Open course outline button beside the breadcrumb outlined.](../images/learner-open-a-course-02-phone.png)

   *As Ines Duarte, on a phone: the outline button sits beside the breadcrumb.*

A course that is paused, or that you can no longer open, has no button on its card.

## Result

You are on the course page, at the item you will do next.

## Related pages

- [How to continue a course](continue-a-course.md)
- [How to take a quiz](take-a-quiz.md)
