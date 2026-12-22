---
flow: comment-on-course-content
audience: educator
url_paths:
  - /educator/organisations/<id>/courses/<id>/__tabs/content
source_files:
  - freedom_ls/educator_interface/panels/course/instance_view.py
  - freedom_ls/educator_interface/panels/course/content_preview.py
  - freedom_ls/educator_interface/panels/course/content_comment_actions.py
  - freedom_ls/educator_interface/panels/course/course_lists.py
  - freedom_ls/educator_interface/forms.py
  - freedom_ls/educator_interface/static/educator_interface/js/alpine-components.js
  - freedom_ls/educator_interface/templates/educator_interface/modal/content_preview.html
  - freedom_ls/educator_interface/templates/educator_interface/partials/content_with_comments.html
  - freedom_ls/educator_interface/templates/educator_interface/partials/content_comments_column.html
  - freedom_ls/educator_interface/templates/educator_interface/partials/content_comment.html
  - freedom_ls/educator_interface/templates/educator_interface/partials/course_outline_actions.html
  - freedom_ls/educator_interface/templates/educator_interface/partials/course_outline_comment_badge.html
  - freedom_ls/content_comments/models.py
  - freedom_ls/content_comments/services.py
  - freedom_ls/content_comments/queries.py
  - freedom_ls/role_based_permissions/roles.py
  - freedom_ls/learner_management/capabilities.py
  - freedom_ls/learner_management/queries.py
captured: c56150f0b
---

# How to comment on course content

Tell other educators what to fix or improve in a course, beside the words you mean. This example
signs in as Nadia Hassan, an educator at Your Brand. She comments on a sentence in the topic
Reading, comments on the whole topic, then replies to a colleague.

## Who this is for

Educator.

## Who can do this

| Role | Can do this |
| --- | --- |
| Site admin | Yes |
| Organisation admin | Yes |
| Cohort admin | Yes, and hidden courses only through cohorts they hold |
| Cohort viewer | Yes, and hidden courses only through cohorts they hold |
| Organisation staff viewer | No |
| Organisation staff and roles viewer | No |
| Question bank viewer | Yes, with another role that opens the course content |
| Mark moderator | Yes |

The table shows the standard roles. [About educator roles](../reference/about-educator-roles.md)
says what each role covers.

A quiz shows a greyed-out **Needs permission** button until you hold **Question bank viewer** or
**Mark moderator**. Without one of them you can't read a quiz's comments or add your own. Ask an
organisation admin to follow [How to give a staff role](give-a-staff-role.md).

## Who sees a comment

- Your name shows on each comment and reply. Without a saved name, your email address shows.
- Every educator who can preview the item can read its comments. When the course is shared with
  other organisations, their educators read them too.
- Learners never see comments.
- Nobody is notified of a comment or a reply. Educators find it by opening the preview.
- You can't edit or delete a comment or a reply once it is saved, so read it through first.

## What the tags mean

A tag tells readers what kind of comment it is before they read it. Tags are optional, and a
comment can carry more than one. A tag shows on the comment and changes nothing else.

| Tag | Choose it when |
| --- | --- |
| **Unclear** | Learners may not understand the text. |
| **Error** | Something is wrong, such as a fact, a spelling or a correct answer. |
| **Outdated** | The text was right once and no longer is. |
| **Urgent** | It should be fixed before other comments. |

## Comment on selected text

1. Open the course's **Content** tab (see [How to view course content](view-course-content.md)).

2. Under **Course content**, select **Preview** on the item's row. The top of the sidebar shows your organisation's logo and name, Your Brand here. The preview that opens shows the item as learners see it, with a **Comments** column beside it.

   ![The Course content table. The Preview button on the topic Reading is outlined. A speech bubble beside it shows 2.](../images/educator-comment-on-course-content-02.png)

   *As Nadia Hassan: the number on the speech bubble counts the comments already on Reading.*

   On a phone: each item is a card. **Preview** sits under the item's type.

   ![The course content cards on a phone. The Preview button on the Reading card is outlined.](../images/educator-comment-on-course-content-02-phone.png)

   *As Nadia Hassan, on a phone: the speech bubble sits beside Preview on the card.*

3. In the preview, drag across the words you want to comment on. A round **Add comment** button, a speech bubble, appears beside them. Text that already has a comment is highlighted in yellow.

   ![The Reading preview. The paragraph that starts Put the main point first is outlined, with two comments in the column beside it.](../images/educator-comment-on-course-content-03.png)

   *As Nadia Hassan: Megan Fourie's comment is about the highlighted words "the main point first".*

   On a phone: press and hold a word, then drag the handles until the words you want are selected.
   The comments come after the content, not beside it.

   ![The Reading preview on a phone. The paragraph to select from is outlined, with Comments below the content.](../images/educator-comment-on-course-content-03-phone.png)

   *As Nadia Hassan, on a phone: the preview fills the screen.*

4. Beside the selected words, select the **Add comment** button. A comment box opens in the **Comments** column. The words stay highlighted, so you can see what you are commenting on.

   ![The sentence A busy reader may stop after one sentence is selected. The round Add comment button beside it is outlined.](../images/educator-comment-on-course-content-04.png)

   *As Nadia Hassan: the button appears once the words are selected.*

5. In the comment box, write your comment.

   ![The open comment box in the Comments column. Its empty text box is outlined, and the selected sentence is highlighted.](../images/educator-comment-on-course-content-05.png)

   *As Nadia Hassan: the comment box opens in the Comments column, in the order of the text.*

   On a phone: the comment box opens at the bottom of the screen, with the words you selected at
   the top of it. The tags and the **Comment** button are in the same box.

   ![The comment box at the bottom of a phone screen, showing the selected sentence. The text box is outlined.](../images/educator-comment-on-course-content-05-phone.png)

   *As Nadia Hassan, on a phone: the sentence stays highlighted above the box.*

6. Under the text box, choose any tags that fit. Select a tag again to take it off. This example chooses **Unclear**, which tells readers that learners may not follow the sentence.

   ![The comment box with the text written. The Unclear tag is outlined, beside Error, Outdated and Urgent.](../images/educator-comment-on-course-content-06.png)

   *As Nadia Hassan: the comment is written and no tag is chosen yet.*

7. In the comment box, select **Comment**. Your comment appears in the column with your name, the time and its tags.

   ![The comment box with Unclear chosen. The Comment button is outlined.](../images/educator-comment-on-course-content-07.png)

   *As Nadia Hassan: a chosen tag turns blue.*

To see which words a comment is about, select the comment. Its words turn a stronger yellow.

## Comment on the whole page

Use this when your comment is about the topic or form as a whole and not about certain words.

8. At the top of the **Comments** column, select the **Comment on the whole page** button, a speech bubble. Have no text selected, or the comment attaches to that text.

   ![Nadia Hassan's saved comment, tagged Unclear, in the column. The speech bubble button at the top of the column is outlined.](../images/educator-comment-on-course-content-08.png)

   *As Nadia Hassan: her first comment sits between her colleagues' comments, in the order of the text.*

   On a phone: scroll past the content to **Comments**. The button is beside that heading.

   ![The Comments heading below the content on a phone. The speech bubble button beside it is outlined.](../images/educator-comment-on-course-content-08-phone.png)

   *As Nadia Hassan, on a phone: comments show the words they are about in quotation marks.*

9. In the comment box, write your comment and select **Comment**. The comment goes above the comments on particular words, and highlights nothing.

   ![The comment box at the top of the column, holding This topic needs a short exercise at the end. The Comment button is outlined.](../images/educator-comment-on-course-content-09.png)

   *As Nadia Hassan: the same four tags are here, and this comment uses none.*

## Reply to a comment

10. Under the comment you want to answer, select **Reply**. A text box opens inside that comment.

    ![Megan Fourie's comment, Show a before and after here. Its Reply button is outlined.](../images/educator-comment-on-course-content-10.png)

    *As Nadia Hassan: every comment has its own Reply button.*

    On a phone: scroll past the content to find the comment, then select **Reply**.

    ![Megan Fourie's comment on a phone, with the words it is about. Its Reply button is outlined.](../images/educator-comment-on-course-content-10-phone.png)

    *As Nadia Hassan, on a phone: the comments follow one another below the content.*

11. In the text box, write your reply and select **Reply**. Your reply shows under the comment, after any earlier replies.

    ![A reply written inside Megan Fourie's comment. The blue Reply button is outlined.](../images/educator-comment-on-course-content-11.png)

    *As Nadia Hassan: the reply stays inside the comment it answers.*

12. At the top of the preview, select **Close**, the cross. If you have text you haven't saved, you are asked before it is lost.

    ![The Reading preview with Nadia Hassan's reply under Megan Fourie's comment. The cross that closes the preview is outlined.](../images/educator-comment-on-course-content-12.png)

    *As Nadia Hassan: the reply shows her name and the time.*

13. On the item's row, read the number on the speech bubble. It counts comments, not replies. Reading went from 2 to 4, for Nadia's two comments.

    ![The Course content table after commenting. The speech bubble on Reading, now showing 4, is outlined.](../images/educator-comment-on-course-content-13.png)

    *As Nadia Hassan: selecting the speech bubble opens the same preview.*

    On a phone: the speech bubble is on the item's card, beside **Preview**.

    ![The Reading card on a phone. Its speech bubble, now showing 4, is outlined.](../images/educator-comment-on-course-content-13-phone.png)

    *As Nadia Hassan, on a phone: selecting the speech bubble opens the preview at its comments.*

## When the content changes

A comment stays when the course is updated. It then says **Content changed since this comment.**
or, on an item that has been retired, **Content retired.** The comment may already have been dealt
with, so check the text before you reply. When the words it was about are gone, the comment moves
above the comments on particular words and shows those words in quotation marks. Sipho Khumalo's
comment in this example does both.

## Result

Your comments and your reply are in the item's preview, with your name on them, for the other
educators to read and answer.

## Related pages

- [How to view course content](view-course-content.md)
- [How to view quiz questions](view-quiz-questions.md)
- [How to give a staff role](give-a-staff-role.md)
- [About educator roles](../reference/about-educator-roles.md)
- [About audit log entries](../reference/about-audit-log-entries.md)
