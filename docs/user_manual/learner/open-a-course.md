---
flow: open-a-course
audience: learner
url_paths:
  - /
  - /courses/<slug>/<id>/
source_files:
  - freedom_ls/learner_interface/views.py
  - freedom_ls/learner_interface/urls.py
  - freedom_ls/learner_interface/templates/learner_interface/dashboard.html
  - freedom_ls/learner_interface/templates/learner_interface/partials/course_card.html
  - freedom_ls/learner_interface/templates/learner_interface/course_topic.html
captured: 19aa9abc6
ends_on: course page
---

# How to open a course

Open a course you are registered on from your dashboard, at the place you left off.

## Who this is for

Learner.

## Steps

1. On your **Dashboard**, find the course under **In progress**. Select the course card. Each card shows the course's status, the next item you will do and your progress. The **Details** link inside the card goes to the course's details page instead.

   ![The Dashboard with the In progress section. The card for Functionality Demo - Course Parts is outlined.](../images/learner-open-a-course-01.png)

   *As Learner: this example opens Functionality Demo - Course Parts, which shows 0% progress.*

2. The course page opens at the next item you have to do. Its breadcrumb at the top names the course, the part and the item. The **Next** button at the bottom moves you on.

   ![The first topic of Functionality Demo - Course Parts, titled Welcome, with the Next button at the bottom right.](../images/learner-open-a-course-02.png)

   *As Learner: a course you have not started opens at its first item. A course you have started opens where you stopped.*

## Result

You are on the course page, at the item you will do next.

## Related pages

- [How to continue a course](continue-a-course.md)
- [How to take a timed quiz](take-a-timed-quiz.md)
- [How to take a shuffled quiz](take-a-shuffled-quiz.md)
