---
flow: continue-a-course
audience: learner
url_paths:
  - /
  - /courses/<id>/
  - /courses/<id>/<id>/
source_files:
  - freedom_ls/learner_interface/urls.py
  - freedom_ls/learner_interface/views.py
  - freedom_ls/learner_interface/dashboard_sections.py
  - freedom_ls/learner_interface/templates/learner_interface/dashboard.html
  - freedom_ls/learner_interface/templates/learner_interface/partials/course_list.html
  - freedom_ls/learner_interface/templates/learner_interface/partials/course_card.html
  - freedom_ls/learner_interface/templates/learner_interface/partials/card_title_link.html
  - freedom_ls/learner_interface/templates/learner_interface/partials/course_status_eyebrow.html
  - freedom_ls/learner_interface/templates/learner_interface/partials/course_footer_line.html
  - freedom_ls/learner_interface/templates/learner_interface/partials/course_details_link.html
  - freedom_ls/learner_interface/templates/learner_interface/course_topic.html
  - freedom_ls/learner_interface/templates/learner_interface/_course_base.html
  - freedom_ls/learner_interface/templates/learner_interface/partials/course_toc_header.html
  - freedom_ls/learner_interface/templates/learner_interface/partials/course_minimal_toc.html
  - freedom_ls/learner_interface/templates/learner_interface/partials/player_breadcrumbs.html
  - freedom_ls/learner_interface/templates/learner_interface/partials/deadline_labels.html
  - freedom_ls/learner_interface/templates/cotton/course-card-shell.html
  - freedom_ls/learner_interface/templates/cotton/course-progress-bar.html
  - freedom_ls/learner_interface/templates/cotton/deadline-label.html
  - freedom_ls/learner_interface/templates/cotton/player-footer.html
  - freedom_ls/base/templates/cotton/page.html
  - freedom_ls/base/templates/cotton/button.html
  - freedom_ls/base/templates/cotton/markdown-container.html
  - freedom_ls/base/templates/partials/page_title.html
  - freedom_ls/base/templates/_base.html
  - freedom_ls/base/templates/_base_interface.html
captured: 4e75d4857
---

# How to continue a course

Pick up a course where you left off and work through its topics in order.

## Who this is for

Learner

## Steps

1. On the **Dashboard** page, under **In progress**, select your course card. Selecting anywhere on
   the card opens the course where you left off. **Details** opens the course overview instead.

   ![Dashboard with two course cards under In progress. The whole card of one course is outlined.](../images/learner-continue-a-course-01.png)

   *As Learner: your courses are listed under In progress, each with its progress and next item.*

2. On the course page, read the topic, then select **Next**.

   ![A course topic titled Welcome, with the Course outline on the left and the Next button outlined below the text.](../images/learner-continue-a-course-02.png)

   *As Learner: the course opens at the topic you reached last. Next sits below the topic text.*

3. In the **Course outline**, check your progress. To reread a completed topic, select its title.

   ![Course outline showing 14% complete, the next deadline, and three course parts. The completed topic Welcome is outlined.](../images/learner-continue-a-course-03.png)

   *As Learner: the Course outline shows your progress, your next deadline and every course part.*

4. When you want to stop, select the logo at the top left to return to the **Dashboard** page.

   ![Course card marked In progress at 14%, with a Next up line and the deadline for the topic What to Expect.](../images/learner-continue-a-course-04.png)

   *As Learner: the course card now shows In progress, your new percentage and what is next up.*

## Result

The topic you finished is marked as completed in the **Course outline**, and the next topic is open. Your
course card on the **Dashboard** page shows **In progress** and your percentage. Select the course card
again at any time to return to the topic you reached.

## Related pages

- [Learner pages](index.md)
- [User manual](../index.md)
