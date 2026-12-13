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
captured: a42ea7952
ends_on: course page
---

# How to open a course

Open a course you are registered on from your dashboard. The course opens at the next item you
have to do, so you carry on where your progress stands. This example signs in as Ines Duarte,
who is part-way through Functionality Demo - show end with Topic.

## Who this is for

Learner.

## Before you start

- [How to create an account](create-an-account.md)
- [How to read a course's details page](read-a-course-details-page.md), to register on a course

## Steps

1. On your **Dashboard**, find the course under **In progress**. Select the course card. Each card shows the course's status, the next item you will do and your progress. The **Details** link inside the card goes to the course's details page instead.

   ![The Dashboard with the In progress section. The card for Functionality Demo - show end with Topic, at 43% with Next up: Pictures, is outlined.](../images/learner-open-a-course-01.png)

   *As Learner: this example opens Functionality Demo - show end with Topic, which shows 43% progress and Next up: Pictures.*

2. The course page opens at the next item you have to do. This is the first item you haven't
   finished, which may not be the last item you looked at. Its breadcrumb at the top names the
   course and the item, with the part between them in a course that has parts. The **Next**
   button at the bottom moves you on.

   ![The topic Pictures in Functionality Demo - show end with Topic, with Pictures highlighted in the Course outline on the left.](../images/learner-open-a-course-02.png)

   *As Learner: the course opens at Pictures, the item named under Next up on the card.*

   On a phone: the course outline is hidden. Select the **Open course outline** button, three
   lines beside the breadcrumb, to see the outline.

   ![The topic Pictures on a phone, with the Open course outline button beside the breadcrumb outlined.](../images/learner-open-a-course-02-phone.png)

   *As Learner, on a phone: the outline button sits beside the breadcrumb.*

## Result

You are on the course page, at the item you will do next.

## Related pages

- [How to continue a course](continue-a-course.md)
- [How to take a timed quiz](take-a-timed-quiz.md)
- [How to take a shuffled quiz](take-a-shuffled-quiz.md)
