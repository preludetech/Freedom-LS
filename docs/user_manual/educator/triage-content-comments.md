---
flow: triage-content-comments
audience: educator
url_paths:
  - /
  - /educator/organisations/<id>/courses
  - /educator/organisations/<id>/content-comments
source_files:
  - freedom_ls/base/templates/partials/header_bar_user_menu.html
  - freedom_ls/educator_interface/views.py
  - freedom_ls/educator_interface/panels/content_comments/config.py
  - freedom_ls/educator_interface/panels/content_comments/data_tables.py
  - freedom_ls/educator_interface/panels/content_comments/filters.py
  - freedom_ls/educator_interface/panels/content_comments/quick_view.py
  - freedom_ls/educator_interface/panels/content_comments/actions.py
  - freedom_ls/educator_interface/panels/common/content_comment_access.py
  - freedom_ls/educator_interface/panels/course/course_lists.py
  - freedom_ls/educator_interface/forms.py
  - freedom_ls/educator_interface/templates/educator_interface/panels/content_comments_intro.html
  - freedom_ls/educator_interface/templates/educator_interface/quick_views/content_comment.html
  - freedom_ls/educator_interface/templates/educator_interface/partials/content_comment_thread.html
  - freedom_ls/educator_interface/templates/educator_interface/partials/content_comment_card.html
  - freedom_ls/educator_interface/templates/educator_interface/partials/content_comment_status_change.html
  - freedom_ls/content_comments/services.py
  - freedom_ls/content_comments/audit.py
  - freedom_ls/role_based_permissions/roles.py
  - freedom_ls/learner_management/capabilities.py
  - freedom_ls/learner_management/queries.py
  - freedom_ls/learner_management/role_assignment.py
captured: 936560213
---

# How to work through content comments

Work through the comments educators leave on courses: find one, answer it, resolve it with a note,
and download the list. This example signs in as Nomvula Dube, the content maintainer. She deals
with an urgent comment on the topic Welcome, then reopens it because the change isn't live yet.

## Who this is for

Educator.

## Who can do this

| Role | Can do this |
| --- | --- |
| Site admin | Yes, except reading or answering comments on a quiz |
| Organisation admin | No |
| Cohort admin | No |
| Cohort viewer | No |
| Organisation staff viewer | No |
| Organisation staff and roles viewer | No |
| Question bank viewer | No |
| Mark moderator | No |
| Content maintainer | Yes |

The table shows the standard roles. [About educator roles](../reference/about-educator-roles.md)
says what each role covers.

## What the filters and buttons do

The list starts with **Status: Open**, so resolved comments are left out until you ask for them.
A comment must pass every filter you use. Within one filter, it can match any option you tick.

| Filter | What it keeps |
| --- | --- |
| **Status** | **Open** comments, **Resolved** comments or both. |
| **Tag** | Comments with a tag you choose: **Unclear**, **Error**, **Outdated** or **Urgent**. **No tags** keeps comments without one. [How to comment on course content](comment-on-course-content.md) says what each tag means. |
| **Course** | Comments on the courses you choose. It lists only courses that have a comment. |
| **Age** | Comments written **Under 7 days**, **7 to 29 days**, **30 to 89 days** or **90 days or more** ago. |

A comment is either open or resolved, and the buttons under it follow.

| Button | When you see it | What it does |
| --- | --- | --- |
| **Reply** | On an open comment | Adds your text under the comment, which stays open. It needs text. |
| **Resolve** | On an open comment | Saves your text as a note and marks the comment resolved. It needs a note of up to 500 characters, such as what you changed. |
| **Reopen** | On a resolved comment | Marks the comment open again. A note is optional. |

Resolving doesn't change the course. Everyone who can comment on the course can read your replies
and notes.

## Find a comment

1. On the page you land on after signing in, select your initials at the top right.

   ![The page after sign-in. The circle with Nomvula Dube's initials at the top right is outlined.](../images/educator-triage-content-comments-01.png)

   *As Nomvula Dube: her initials sit beside the bell.*

2. In the user menu, select **Educator Interface**. The educator pages open with two sections in the sidebar, **Courses** and **Content comments**. A content maintainer sees no cohorts or learners.

   ![The user menu with Account, Educator Interface and Sign Out. Educator Interface is outlined.](../images/educator-triage-content-comments-02.png)

   *As Nomvula Dube: the menu shows Educator Interface to staff with an educator role.*

3. In the sidebar, select **Content comments**. The organisation named at the top of the sidebar, Your Brand here, makes no difference to this list.

   ![The Courses page for Your Brand. Content comments in the sidebar is outlined.](../images/educator-triage-content-comments-03.png)

   *As Nomvula Dube: your organisation's logo and name appear at the top of the sidebar.*

   On a phone: the sidebar is hidden. Select the **Open navigation panel** button, three lines
   beside the page title, then **Content comments**.

   ![The navigation panel on a phone. Content comments is outlined.](../images/educator-triage-content-comments-03-phone.png)

   *As Nomvula Dube, on a phone: the panel opens from the bottom of the screen.*

4. Read the list. The **Content comments** page lists the comments on every course on the site, newest first, ten to a page.

   ![The Content comments table with Content, Course, Tags, Status, Age and Source file columns, filtered to open comments.](../images/educator-triage-content-comments-04.png)

   *As Nomvula Dube: each row names the content and shows the start of the comment.*

   On a phone: each comment is a card with the same facts.

   ![The comments as cards on a phone, each with Course, Status, Age and Source file.](../images/educator-triage-content-comments-04-phone.png)

   *As Nomvula Dube, on a phone: the filter chips and buttons sit above the cards.*

   **Source file** is the course file to edit, and a dash means there is none to name. A comment
   on a course as a whole reads **Whole course**. **Content changed** or **Content retired** warns
   you that the course has moved on since the comment. Select the **Course**, **Status** or **Age**
   column heading to sort by it, or the **Sort** button on a phone.

5. Select **Add filter**, then **Tag**, then choose a tag. This example chooses **Urgent**, which keeps the comments marked to be fixed first.

   ![The Add filter menu open on Tag. Urgent is outlined among Unclear, Error, Outdated and No tags.](../images/educator-triage-content-comments-05.png)

   *As Nomvula Dube: Course and Age sit in the same menu.*

   On a phone: select **Filter**. Under **Tag**, select **Urgent**, then **Show results**.

   ![The Filter sheet on a phone with Course, Tag, Status and Age. Urgent is outlined.](../images/educator-triage-content-comments-05-phone.png)

   *As Nomvula Dube, on a phone: the sheet holds every filter together.*

## Answer and resolve it

6. Select the title of the comment's content, here **Welcome**. A **Quick view** opens with the whole comment, the words it is about and any replies.

   ![The list filtered to Urgent, with one comment. The title Welcome is outlined.](../images/educator-triage-content-comments-06.png)

   *As Nomvula Dube: the Tag: Urgent chip shows the filter in use.*

   On a phone: select the title on the card. The quick view opens from the bottom of the screen.

   ![The comment's card on a phone. The title Welcome is outlined.](../images/educator-triage-content-comments-06-phone.png)

   *As Nomvula Dube, on a phone: one card matches the filter.*

7. In the box under the comment, write a reply, then select **Reply**. Your reply shows under the comment, and it stays open. To see the words on the course page first, select **Open preview**.

   ![The quick view of Sipho Khumalo's comment with a reply typed in the box. Reply is outlined.](../images/educator-triage-content-comments-07.png)

   *As Nomvula Dube: she says what she is about to do.*

   On a phone: scroll down the quick view to reach the box.

   ![The quick view on a phone with a reply typed. Reply is outlined.](../images/educator-triage-content-comments-07-phone.png)

   *As Nomvula Dube, on a phone: Reply and Resolve sit under the box.*

8. When the problem is dealt with, write what you did in the box, then select **Resolve**. If the box is empty, you are asked to write a note.

   ![The quick view with Nomvula Dube's reply shown and a note typed in the box. Resolve is outlined.](../images/educator-triage-content-comments-08.png)

   *As Nomvula Dube: the note says which word changed and where.*

   On a phone: scroll to the box under your reply.

   ![The quick view on a phone with the note typed. Resolve is outlined.](../images/educator-triage-content-comments-08-phone.png)

   *As Nomvula Dube, on a phone: the reply stays above the box.*

9. Check that **Status** reads **Resolved** and your note shows under **Resolved by**. Then close the quick view with the cross. The comment leaves the open list.

   ![The quick view with Status Resolved, the reply and the resolve note. The cross that closes it is outlined.](../images/educator-triage-content-comments-09.png)

   *As Nomvula Dube: the box now offers Reopen.*

   On a phone: the cross is at the top of the quick view.

   ![The resolved comment's quick view on a phone. The cross is outlined.](../images/educator-triage-content-comments-09-phone.png)

   *As Nomvula Dube, on a phone: the list behind already leaves the comment out.*

## Reopen it

Reopen a comment when the problem is still there, such as a change that isn't live yet.

10. Select **Status: Open**, then **Resolved**. The list now shows open and resolved comments.

    ![The Status menu with Open ticked. Resolved is outlined, and the list behind it has no matching comments.](../images/educator-triage-content-comments-10.png)

    *As Nomvula Dube: the Urgent filter is still on, so no open comment matches.*

    On a phone: select **Filter**. Under **Status**, select **Resolved**, then **Show results**.

    ![The Filter sheet on a phone. Resolved under Status is outlined.](../images/educator-triage-content-comments-10-phone.png)

    *As Nomvula Dube, on a phone: Open and Urgent are still selected.*

11. Select the resolved comment's title.

    ![The list showing one resolved comment. Its title, Welcome, is outlined.](../images/educator-triage-content-comments-11.png)

    *As Nomvula Dube: the Status column reads Resolved.*

    On a phone: select the title on the card.

    ![The resolved comment's card on a phone. The title Welcome is outlined.](../images/educator-triage-content-comments-11-phone.png)

    *As Nomvula Dube, on a phone: the card reads Resolved.*

12. In the **Note** box, say why if you like, then select **Reopen**. The comment is open again. Your earlier note stays above the new one, under **Resolved by** and **Reopened by**.

    ![The resolved comment with a reason typed in the Note box. Reopen is outlined.](../images/educator-triage-content-comments-12.png)

    *As Nomvula Dube: learners still see the old word, so she says so.*

    On a phone: scroll to the bottom of the quick view.

    ![The quick view on a phone with the reason typed. Reopen is outlined.](../images/educator-triage-content-comments-12-phone.png)

    *As Nomvula Dube, on a phone: the resolve note sits above the box.*

## Download the list

The download holds the comments your filters keep, from every page, in the order on screen. To
download all open comments, clear the filters first.

13. Close the quick view, then select **Clear all**. The list goes back to every open comment.

    ![The list filtered to Urgent. Clear all beside the filter chips is outlined.](../images/educator-triage-content-comments-13.png)

    *As Nomvula Dube: the comment she reopened reads Open again.*

    On a phone: there is no **Clear all**. Select the cross on the **Tag: Urgent** chip.

    ![The filter chips on a phone. The cross on the Tag: Urgent chip is outlined.](../images/educator-triage-content-comments-13-phone.png)

    *As Nomvula Dube, on a phone: removing the chip brings the other comments back.*

14. Select **Export CSV**. A CSV file downloads, which a spreadsheet program opens. Each download is recorded in the audit log.

    ![The list of open comments. The Export CSV button is outlined.](../images/educator-triage-content-comments-14.png)

    *As Nomvula Dube: she can send this file to an author who works outside the learning system.*

## What the CSV file holds

The file has one row for each comment. Replies are not in it.

| Columns | What they hold |
| --- | --- |
| **Content title**, **Content type**, **Course**, **Source file** | What the comment is on, and which file to edit. |
| **Tags**, **Status**, **Date**, **Author** | The comment's tags, whether it is open, and who wrote it and when. |
| **Text**, **Quote** | The comment, and the words it is about. |
| **Content changed**, **Content retired** | **Yes** or **No**: whether the course has moved on since the comment. |
| **Latest resolve note**, **Latest resolve person**, **Latest resolve date** | The newest resolve. A reopened comment keeps these, so check **Status**. |

Each time in the file carries its offset from UTC, such as `+00:00`. In a site admin's file, a
quiz comment's text, quote and note read **Needs permission to view quiz questions**.

## Result

You have answered, resolved and reopened a comment, and you have a file of every open comment.
Educators read your replies and notes beside the content in the course's preview.

## Related pages

- [How to comment on course content](comment-on-course-content.md)
- [How to view course content](view-course-content.md)
- [About educator roles](../reference/about-educator-roles.md)
