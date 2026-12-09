---
flow: continue-a-course
audience: learner
url_paths:
  - /
  - /courses/<id>/
  - /courses/<id>/<id>/
  - /courses/<id>/detail/
  - /courses/<id>/<id>/complete
source_files:
  - freedom_ls/learner_interface/urls.py
  - freedom_ls/learner_interface/views.py
  - freedom_ls/learner_progress/queries.py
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
captured: 5961f643f
---

# How to continue a course

Pick up a course where you left off and work through its topics in order.

## Who this is for

Learner

## Steps

1. Open your course at its course page (see [How to open a course](open-a-course.md)).

2. On the course page, read the topic, then select **Next**.

   ![The topic Welcome in Functionality Demo - Course Parts, with the Course outline on the left and the Next button outlined below the text.](../images/learner-continue-a-course-02.png)

   *As Learner: the course opens at the topic you reached last. Next sits below the topic text.*

3. In the **Course outline**, items you can't open yet are locked. A locked item's title is grey
   and isn't a link. Items unlock in order: each one opens when you finish the item before it.

   ![The Course outline at 0% complete. The locked item What to Expect, shown in grey with no link, is outlined.](../images/learner-continue-a-course-03.png)

   *As Learner: only Welcome is open in a course you have just started.*

4. If you open a locked item another way, such as from a saved link, you land on the course's
   details page instead. No message tells you why. To go back to the item you have reached,
   select the course card on your **Dashboard** page. The **Continue** button on the details page
   opens the course at its first item.

   ![The details page of Functionality Demo - Course Parts, reached by opening the address of the locked item What to Expect.](../images/learner-continue-a-course-04.png)

   *As Learner: the details page opens with no message.*

5. Check your progress in the **Course outline**. A completed item turns green. To reread one,
   select its title.

   ![The Course outline at 14% complete, with the next deadline and three course parts. The completed topic Welcome is outlined.](../images/learner-continue-a-course-05.png)

   *As Learner: the Course outline shows your progress, your next deadline and every course part.*

6. If you fail a quiz, the **Course outline** marks it **Needs retry**: its icon and its part's icon
   turn red. Every item after it stays locked until you pass. Select **Retry quiz** at the bottom
   of the results to try again (see [How to retake a quiz](retake-a-quiz.md) for how many attempts
   you have).

   ![The results of a failed Knowledge Check quiz: Quiz not passed, 0 of 3 correct. In the Course outline, Knowledge Check is outlined with a red icon, and the locked part Wrapping Up, with Summary and Course Feedback in grey, is outlined.](../images/learner-continue-a-course-06.png)

   *As Learner: Summary and Course Feedback stay locked after the failed Knowledge Check.*

7. When you want to stop, select the logo at the top left to return to the **Dashboard** page.

   ![The course card for Functionality Demo - Course Parts, marked In progress at 57%, with the deadline for Knowledge Check.](../images/learner-continue-a-course-07.png)

   *As Learner: the course card shows In progress, your percentage and your next deadline.*

## Result

The items you finished are marked as completed in the **Course outline**, and the next item is
open. A failed quiz keeps the items after it locked until you pass it. Your course card on the
**Dashboard** page shows **In progress** and your percentage. Select the course card again at any
time to return to the item you reached.

## Related pages

- [How to retake a quiz](retake-a-quiz.md)
- [How to read a course's details page](read-a-course-details-page.md)
- [Learner pages](index.md)
- [User manual](../index.md)
