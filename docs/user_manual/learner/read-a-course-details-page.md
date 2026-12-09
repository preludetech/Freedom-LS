---
flow: read-a-course-details-page
audience: learner
url_paths:
  - /
  - /courses/<slug>/detail/
  - /courses/<slug>/reference/
  - /courses/<slug>/reference/<part>/<item>/
source_files:
  - freedom_ls/learner_interface/views.py
  - freedom_ls/learner_interface/utils.py
  - freedom_ls/learner_interface/urls.py
  - freedom_ls/learner_interface/templates/learner_interface/course_detail.html
  - freedom_ls/learner_interface/templates/learner_interface/partials/course_card.html
  - docs/product/learner-experience.md
captured: 7d03c570c
---

# How to read a course's details page

Find out what a course covers, how long it takes and what it contains, and read its reference
material, before or while you take it.

## Who this is for

Learner. Anyone can read a course's details page, signed in or not. Only a signed-in learner who
is registered on the course can open its topics, quizzes and reference material (see
[How to open a course](open-a-course.md)).

## Steps

1. On your **Dashboard**, find the course's card and select **Details**. Every course card has a
   **Details** link, on any section of the dashboard and on the all courses list. Selecting the
   card itself opens the course instead. The bar at the top of every page shows your organisation's
   name and logo.

   ![The Dashboard with the In progress section. The Details link on the Standard Markdown - Demo Finance card is outlined.](../images/learner-read-a-course-details-page-01.png)

   *As Learner: this example opens the details of Standard Markdown - Demo Finance.*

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

   *As Learner: a course you have not started offers Start course.*

3. If the course has reference material, such as a glossary or rules, it is listed under
   **Reference**, below **Course content**. This example is the details page of Functionality Demo -
   Reference Material, which has two reference parts: **Airspace Rules** and **Glossary**. Select a
   part's name to show or hide its pages.

   ![The details page of Functionality Demo - Reference Material. The Reference list, with Airspace Rules (Airspace Classes, No-fly Zones) and Glossary (Terms), is outlined.](../images/learner-read-a-course-details-page-03.png)

   *As Learner: reference material sits outside the course's lessons.*

4. Select a reference page to read it. This example selects **Terms**.

   ![The Reference list. The Terms link under Glossary is outlined.](../images/learner-read-a-course-details-page-04.png)

   *As Learner: you don't have to finish any lesson first.*

5. The page opens in the course, with the course outline on the left. The outline lists the
   reference material under **Reference**, so you can open it from the course at any time. Reading
   it doesn't count towards your progress. Select **Back to reference** to see all the course's
   reference material.

   ![The Terms page in the course: a short list of words used across the flying courses. Back to reference is outlined. The outline shows the course at 0% complete.](../images/learner-read-a-course-details-page-05.png)

   *As Learner: the course is still at 0% complete after reading Terms.*

6. The **Reference** page lists every reference page in the course, grouped by part.

   ![The Reference page of Functionality Demo - Reference Material, listing Airspace Rules with Airspace Classes and No-fly Zones, and Glossary with Terms.](../images/learner-read-a-course-details-page-06.png)

   *As Learner: select any page to read it.*

## Result

You know what the course covers and how long it takes, and you have read its reference material.

## Related pages

- [How to open a course](open-a-course.md)
- [How to continue a course](continue-a-course.md)
- [Learner pages](index.md)
- [Manual home](../index.md)
