---
flow: read-a-course-details-page
audience: learner
url_paths:
  - /
  - /courses/<slug>/detail/
source_files:
  - freedom_ls/learner_interface/views.py
  - freedom_ls/learner_interface/utils.py
  - freedom_ls/learner_interface/urls.py
  - freedom_ls/learner_interface/templates/learner_interface/course_detail.html
  - freedom_ls/learner_interface/templates/learner_interface/partials/course_card.html
  - docs/product/learner-experience.md
captured: a5395568a
---

# How to read a course's details page

Find out what a course covers, how long it takes and what it contains, before or while you take
it. This example signs in as Kofi Mensah, who is registered on Standard Markdown - Demo Finance
but hasn't started it.

## Who this is for

Learner. Anyone can read a course's details page, signed in or not. Only a signed-in learner who
is registered on the course can open its topics and quizzes (see
[How to open a course](open-a-course.md)).

## Steps

1. On your **Dashboard**, find the course's card and select **Details**. Every course card has a
   **Details** link, on any section of the dashboard and on the all courses list. Selecting the
   card itself opens the course instead.

   ![The Dashboard with the In progress section. The Details link on the Standard Markdown - Demo Finance card is outlined.](../images/learner-read-a-course-details-page-01.png)

   *As Kofi Mensah: this example opens the details of Standard Markdown - Demo Finance.*

2. Read the details page. It shows:

   - The course's title and subtitle, with its number of lessons, its level, how long it takes and
     how you join it, such as **Free · open**.
   - **About this course**: the course's description.
   - **What you'll learn**: what you will be able to do by the end.
   - **Course content**: every part and item in the course, in order.
   - A box with the button that starts or continues the course, and what the course includes.

   On a course you are registered on, the button reads **Start course** until you begin. After
   that it reads **Continue** and opens the item you have reached: the first one you haven't
   finished (see [How to continue a course](continue-a-course.md)). Once you finish the course, it
   reads **Review course** and opens the first item.

   **Back**, at the top left, returns you to the page you came from.

   ![The details page of Standard Markdown - Demo Finance: 3 lessons, Beginner, about 1 hour 30 minutes, Free · open, About this course, What you'll learn, Course content, and the Start course button.](../images/learner-read-a-course-details-page-02.png)

   *As Kofi Mensah: a course he has not started offers Start course.*

   On a phone: the page is one column, and the box with the course's button sits straight under
   the title, above **About this course**.

   ![The details page on a phone. The box with the Start course button and This course includes, below the course's facts, is outlined.](../images/learner-read-a-course-details-page-02-phone.png)

   *As Kofi Mensah, on a phone: Start course comes before the description.*

## Result

You know what the course covers, how long it takes and how to start it.

## Related pages

- [How to open a course](open-a-course.md)
- [How to continue a course](continue-a-course.md)
- [Learner pages](index.md)
- [Manual home](../index.md)
