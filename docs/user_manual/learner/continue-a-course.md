---
flow: continue-a-course
audience: learner
url_paths:
  - /
  - /courses/<id>/
  - /courses/<id>/<id>/
  - /courses/<id>/detail/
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
  - freedom_ls/content_engine/templates/content_engine/partials/course_organisation_chip.html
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
captured: d4da4f9ac
---

# How to continue a course

Work through a course's items in order, and use the **Course outline** to see which items you
have finished and which are still locked. The course always opens at the item you have reached:
the first one you haven't finished. This example signs in as Chloe Martin, who has just started
Warehouse Induction.

## Who this is for

Learner

## Steps

1. Open your course at its course page (see [How to open a course](open-a-course.md)).

2. On the course page, read the topic, then select **Next**. **Next** marks the topic as finished
   and opens the item after it. Your organisation's logo and name appear above the
   **Course outline**. When the course has deadlines, your next one shows there too, as **Next
   deadline**.

   ![The topic Welcome in Warehouse Induction, with the Course outline on the left and the Next button outlined below the text.](../images/learner-continue-a-course-02.png)

   *As Chloe Martin: the course opens at Welcome, the first item she hasn't finished.*

3. In the **Course outline**, items you can't open yet are locked. A locked item's title is grey
   and isn't a link. Items unlock in order: each one opens when you finish the item before it.

   ![The Course outline at 0% complete. The locked item What to Expect, shown in grey with no link, is outlined.](../images/learner-continue-a-course-03.png)

   *As Chloe Martin: only Welcome is open in a course she has just started.*

   On a phone: the **Course outline** is hidden. Select the **Open course outline** button, three
   lines beside the breadcrumb, and the outline slides up from the bottom of the screen.

   ![The Course outline open on a phone, sliding up over the topic. The locked item What to Expect is outlined.](../images/learner-continue-a-course-03-phone.png)

   *As Chloe Martin, on a phone: the outline shows the same items, locks and deadlines.*

4. Check your progress in the **Course outline**. A completed item turns green. To reread one,
   select its title.

   ![The Course outline at 14% complete. The completed topic Welcome is outlined.](../images/learner-continue-a-course-04.png)

   *As Chloe Martin: Welcome is finished, and What to Expect is now open.*

   On a phone: open the outline with the **Open course outline** button first.

   ![The Course outline on a phone at 14% complete, with the completed topic Welcome outlined.](../images/learner-continue-a-course-04-phone.png)

   *As Chloe Martin, on a phone: the outline shows her progress at the top.*

5. Each course part in the **Course outline** has a folder icon whose colour shows where you are
   in the part. Select a part's row to show or hide its items.

   | Icon | The part is |
   | --- | --- |
   | Green | Completed: you have finished every item in it |
   | Blue | Open: you have started it, or it is the next part to start |
   | Red | Needs retry: you failed a quiz in it (see [How to retake a quiz](retake-a-quiz.md)) |
   | Grey | Closed or paused: a deadline has closed what is left in it, or your course is paused |
   | Faded grey | Locked: it opens when you finish the part before it |

   ![The Course outline at 29% complete. The rows for the parts Getting Started, with a green folder, Core Concepts, with a blue folder, and Wrapping Up, with a faded folder, are outlined.](../images/learner-continue-a-course-05.png)

   *As Chloe Martin: Getting Started is finished, Core Concepts is open and Wrapping Up is locked.*

   On a phone: open the outline with the **Open course outline** button first.

   ![The Course outline on a phone at 29% complete, with the rows for the three course parts outlined.](../images/learner-continue-a-course-05-phone.png)

   *As Chloe Martin, on a phone: the part rows and their folder colours match the desktop outline.*

6. When you want to stop, select the logo at the top left to return to the **Dashboard** page.

   ![The topic Key Ideas, with the logo at the top left of the header outlined.](../images/learner-continue-a-course-06.png)

   *As Chloe Martin: the logo takes her back to the Dashboard from any course page.*

## Result

The items you finished are marked as completed in the **Course outline**, and the next item is
open. Your course card on the **Dashboard** page shows **In progress**, the item you have reached,
your percentage and your next deadline. Select the course card, or its **Continue** button, at any time to return to the
item you have reached, even after rereading an earlier item.

![The course card for Warehouse Induction, marked In progress at 29%, with Next up: Key Ideas, its deadline and a Continue button.](../images/learner-continue-a-course-07.png)

*As Chloe Martin: the card shows where she stopped.*

## Related pages

- [How to retake a quiz](retake-a-quiz.md)
- [How to read a course's details page](read-a-course-details-page.md)
- [Learner pages](index.md)
- [User manual](../index.md)
