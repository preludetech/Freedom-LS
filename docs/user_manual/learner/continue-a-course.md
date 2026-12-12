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
  - freedom_ls/learner_interface/utils.py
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
  - freedom_ls/learner_interface/templates/learner_interface/partials/locked_item_notice.html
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
  - freedom_ls/learner_interface/templates/learner_interface/_course_base.html
captured: 7d03c570c
---

# How to continue a course

Pick up a course at the item you have reached and work through its items in order. The item you
have reached is the first one you haven't finished, even if you last looked at an earlier one.

## Who this is for

Learner

## Steps

1. Open your course at its course page (see [How to open a course](open-a-course.md)).

2. On the course page, read the topic, then select **Next**. **Next** marks the topic as finished
   and opens the item after it. The bar at the top of the page shows your organisation's name and
   logo.

   ![The topic Welcome in Functionality Demo - Course Parts, with the Course outline on the left and the Next button outlined below the text.](../images/learner-continue-a-course-02.png)

   *As Learner: the course opens at Welcome, the first item you haven't finished. Next sits below the topic text.*

3. In the **Course outline**, items you can't open yet are locked. A locked item's title is grey
   and isn't a link. Items unlock in order: each one opens when you finish the item before it.

   ![The Course outline at 0% complete. The locked item What to Expect, shown in grey with no link, is outlined.](../images/learner-continue-a-course-03.png)

   *As Learner: only Welcome is open in a course you have just started.*

4. If you open a locked item another way, such as from a saved link, the course opens at the
   item you have reached instead. A callout at the top names the locked item and the item you
   are on.

   ![The topic Welcome in Functionality Demo - Course Parts, with a callout at the top: What to Expect is locked. Finish the items before it first. You're on Welcome.](../images/learner-continue-a-course-04.png)

   *As Learner: opening the address of What to Expect brings you to Welcome, with a callout that says why.*

5. Check your progress in the **Course outline**. A completed item turns green. To reread one,
   select its title.

   ![The Course outline at 14% complete, with the next deadline and three course parts. The completed topic Welcome is outlined.](../images/learner-continue-a-course-05.png)

   *As Learner: the Course outline shows your progress, your next deadline and every course part.*

6. Each course part in the **Course outline** has a folder icon whose colour shows where you are
   in the part. Select a part's row to show or hide its items.

   | Icon | The part is |
   | --- | --- |
   | Green | Completed: you have finished every item in it |
   | Blue | Open: you have started it, or it is the next part to start |
   | Red | Needs retry: you failed a quiz in it |
   | Grey | Closed or paused: a deadline has closed what is left in it, or your course is paused |
   | Faded grey | Locked: it opens when you finish the part before it |

   ![The Course outline at 29% complete. The rows for the parts Getting Started, with a green folder, Core Concepts, with a blue folder, and Wrapping Up, with a faded folder, are outlined.](../images/learner-continue-a-course-06.png)

   *As Learner: Getting Started is finished, Core Concepts is open and Wrapping Up is locked.*

7. If you fail a quiz, the **Course outline** marks it **Needs retry**: its icon and its part's icon
   turn red. Every item after it stays locked until you pass. Select **Retry quiz** at the bottom
   of the results to try again (see [How to retake a quiz](retake-a-quiz.md) for how many attempts
   you have).

   ![The results of a failed Knowledge Check quiz: Quiz not passed, 0 of 3 correct. In the Course outline, Knowledge Check is outlined with a red icon, and the locked part Wrapping Up, with Summary and Course Feedback in grey, is outlined.](../images/learner-continue-a-course-07.png)

   *As Learner: Summary and Course Feedback stay locked after the failed Knowledge Check.*

8. When you want to stop, select the logo at the top left to return to the **Dashboard** page.

   ![The course card for Functionality Demo - Course Parts, marked In progress at 57%, with Next up: Knowledge Check and its deadline.](../images/learner-continue-a-course-08.png)

   *As Learner: the course card shows In progress, the item you have reached, your percentage and your next deadline.*

## Result

The items you finished are marked as completed in the **Course outline**, and the next item is
open. A failed quiz keeps the items after it locked until you pass it. Your course card on the
**Dashboard** page shows **In progress** and your percentage. Select the course card again at any
time to return to the item you have reached, even after rereading an earlier item.

## Related pages

- [How to retake a quiz](retake-a-quiz.md)
- [How to read a course's details page](read-a-course-details-page.md)
- [Learner pages](index.md)
- [User manual](../index.md)
