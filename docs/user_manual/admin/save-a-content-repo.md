---
flow: save-a-content-repo
audience: admin
url_paths:
  - /admin/
  - /admin/freedom_ls_content_engine/contentrepo/
  - /admin/freedom_ls_content_engine/contentrepo/<id>/change/
  - /admin/freedom_ls_content_engine/contentrepo/<id>/save/
  - /
source_files:
  - freedom_ls/content_engine/admin.py
  - freedom_ls/content_engine/admin_views.py
  - freedom_ls/content_engine/content_repo_saves.py
  - freedom_ls/content_engine/tasks.py
  - freedom_ls/content_engine_integration/receivers.py
  - freedom_ls/content_engine/repo_clone.py
  - freedom_ls/content_engine/config.py
  - freedom_ls/content_engine/models/content_repos.py
  - freedom_ls/content_engine/models/content_repo_saves.py
  - freedom_ls/content_engine/management/commands/content_save.py
  - freedom_ls/content_engine/templates/admin/content_engine/contentrepo/save_content.html
  - freedom_ls/content_engine/templates/admin/content_engine/contentrepo/saves.html
  - freedom_ls/content_engine/templates/admin/content_engine/contentrepo/saves_region.html
  - freedom_ls/content_engine/templates/admin/content_engine/contentrepo/save_status.html
  - freedom_ls/base/notification_categories.py
captured: 9e9dfd1b2
---

# How to save a content repo

Bring the latest courses from a git repository onto your site, without anyone working on the
server. Do this when your course authors have pushed changes that learners should see. This
example signs in as Amara Okafor, an administrator, and saves the content repo **Warehouse
courses**. She then reads why a later save failed.

## Who this is for

Administrator. You need staff access to the Admin Panel, with permission to change content repos.
With permission only to view them, you see a repo's saves but no **Save content** button.

## Before you start

- [How to open the Admin Panel](open-the-admin-panel.md)
- Your repository must be listed under **Content repos**.
  [About loading course content](../reference/about-loading-course-content.md#several-content-repos-on-one-site)
  says what a content repo is.

## What you choose

A **content repo** is a git repository your site takes courses from. A **save** copies one branch
of it to your site: the latest commit of the branch, in the folder set as the repo's **Content
path**. You choose two things each time.

| Setting | What it does | When to change it |
| --- | --- | --- |
| **Branch** | The branch to save. It starts as the repo's **Default branch**. Any branch of the repo works, and a tag does not. | To put content on the site that isn't on the default branch, such as on a test site. |
| **Allow retiring courses** | Unticked, a save that would retire a whole course stops with an error and changes nothing. Ticked, the save goes ahead and retires the course. | Tick it only when you mean to close a course. |

**Retiring** hides content from learners and keeps their records. A retired course is closed to
every learner, registered or not.

Whatever you choose, a save retires any other content it saved from this repo before and no longer
finds on the branch: a topic, a quiz, a question or a file. Saving a branch that lacks a topic takes
that topic away from learners. Content from your other repos is left alone.

A save either works completely or changes nothing. Learners never see half of one.

## Save the content

1. Open the **Site administration** page (see [How to open the Admin Panel](open-the-admin-panel.md)).

2. Under **Content engine**, select **Content repos**. The **Content repos** page lists every
   repository your site takes courses from.

   ![The Content engine group on Site administration. The Content repos row is outlined.](../images/admin-save-a-content-repo-02.png)

   *As Amara Okafor: the plus sign adds a repo instead of opening the list.*

3. Select the name of the repo to save.

   ![The Content repos list. The name Warehouse courses is outlined, beside its clone URL, default branch main, content path courses and token Set.](../images/admin-save-a-content-repo-03.png)

   *As Amara Okafor: Token says whether an access token is stored, never what it is.*

4. At the top right, select **Save content**. The repo's page holds its settings, with the list of
   its **Saves** below them. The **Save** button at the foot of the page stores the settings and
   brings in no content.

   ![The Warehouse courses page. Save content, at the top right beside History, is outlined. Saves says the repo has not been saved yet.](../images/admin-save-a-content-repo-04.png)

   *As Amara Okafor: this repo has never been saved.*

5. Check the **Branch**, and choose whether to tick **Allow retiring courses**. Then select **Save
   content**. This example keeps **main** and leaves the box unticked. The top of the page names
   the repo, the site and the folder, so you can check you have the right ones.

   ![The Save content page with Branch set to main and Allow retiring courses unticked. The Save content button is outlined.](../images/admin-save-a-content-repo-05.png)

   *As Amara Okafor: Cancel goes back without saving.*

6. Wait for the save to finish. You are back on the repo's page, with the new save at the top of
   **Saves**. It reads **Waiting to start**, then **Running**. The list updates by itself, and you
   can leave the page. A site runs one save at a time.

   ![The Warehouse courses page with a message that the save of main has started. The new row in Saves, marked Running, is outlined.](../images/admin-save-a-content-repo-06.png)

   *As Amara Okafor: the row has no counts until the save finishes.*

7. Read the outcome. **Succeeded** means learners see the new content now. This first save created
   seven items: two courses and their five topics.

   ![The Saves list. The top row is outlined: main at commit dbe9f1f, Succeeded, 7 created, 0 updated, 0 retired, 0 un-retired.](../images/admin-save-a-content-repo-07.png)

   *As Amara Okafor: Commit is the version of the repository that was saved.*

### What the counts mean

| Count | What it counts |
| --- | --- |
| **Created** | Items your site didn't have before. |
| **Updated** | Items that were already on the site and are still on the branch, changed or not. A save that changes one word still counts every item here. |
| **Retired** | Items taken away from learners, because the branch no longer has them. Check this one after every save. |
| **Un-retired** | Items that were retired and are back. |

An item is a course, a course part, a topic, a quiz or form, a page, question or answer option in
one, or a file such as an image. A **Retired** count you didn't expect usually means you saved the
wrong branch. Save the right one, and the content comes back with learners' records.

## Read why a save failed

A failed save changes nothing on your site. In this example an author adds a topic, Amara saves
**main** again and leaves the page.

8. When the save has finished, select the bell on any page outside the Admin Panel, then select the
   notification. It opens the repo's page. Only the person who started the save is notified, and
   only on a site with notifications turned on. If you see no bell, open the repo's page yourself.

   ![The notifications panel open under the bell. The unread notification, Warehouse courses: the save of main failed, is outlined.](../images/admin-save-a-content-repo-08.png)

   *As Amara Okafor: a save that worked sends a notification too, with its counts.*

9. Read the reason under the failed save. It names each file to fix, by its path in the repository,
   and says what to do. This example's new topic has no uuid, the id every item needs.

   ![The Saves list. Under the top row, marked Failed, the reason is outlined: 1 file has no uuid, the path of content.md, and what to do.](../images/admin-save-a-content-repo-09.png)

   *As Amara Okafor: the earlier save that worked is still what learners see.*

10. Send the reason to your course author, unless the table below gives you the fix. When they
    have pushed a correction, save the repo again.

### Common reasons, and what to do

| The reason says | What to do |
| --- | --- |
| **The git host refused access or has no such repo** | Check the **Clone URL** on the repo's page. If it is right, the access token is missing, wrong or expired: enter a new one in **Token**, then select **Save**. |
| **The repo has no branch named** | Check the spelling of the branch. A tag gives this reason too. |
| The branch **has no folder** of that name | Correct the repo's **Content path**, or save a branch that has the folder. |
| **The git host could not be reached** | Save again later. If it keeps failing, ask whoever runs your server whether it can reach the git host. |
| **The clone URL points to a private network address** | Use a repository on a git host with a public address. |
| Files have **no uuid** | Ask the author to add the ids, commit and push. |
| Rows that **another content repo owns** | The same content is in two repos. Ask the author to remove it from one of them, then save that repo first. |
| **Validation failed** | Ask the author to fix each problem listed, commit and push. |
| **Saving this branch would retire** a course | See [When a save would retire a course](#when-a-save-would-retire-a-course). |
| **This save did not finish** | The server stopped part-way. The content may or may not have been saved, so save again. |
| **The save stopped because of an unexpected error** | Save again. If it happens twice, tell your developer. |

If you change the **Clone URL** to a different git host, the stored token is removed. Enter a token
for the new host at the same time if it needs one.

### When a save would retire a course

The reason names each course the branch lacks. Check with the course's owner before you go on.

![The Saves list. The top row, for the branch remove-racking-inspection, is Failed. Its reason, that saving would retire Racking Inspection, is outlined.](../images/admin-save-a-content-repo-10.png)

*As Amara Okafor: the course is still open to learners, because the save stopped.*

- **To close the course**, save the branch again with **Allow retiring courses** ticked.
- **To keep it**, save a branch that has it, or ask the author to put it back.

### When a save doesn't start or finish

- **Nothing was started.** Another save is running on your site, from this repo or another one. The
  message names its repo. Wait for it to finish, then save again.
- **Taking longer than expected.** The save has been waiting or running for over an hour, unless
  your server is set to a different time. Select **Check again** to refresh its row. If nothing has
  changed, start a new save, which closes the old one as failed. If the new one stays at **Waiting
  to start**, ask whoever runs your server to check that its background worker is running.

## Result

Learners see the content of the branch you saved. The top row of **Saves** reads **Succeeded**, with
the commit and the counts, and the list keeps the repo's newest 20 saves on show.

## Related pages

- [About loading course content](../reference/about-loading-course-content.md)
- [About content ids](../reference/about-content-ids.md)
- [How to retire course content](../author/retire-course-content.md)
- [How to open the Admin Panel](open-the-admin-panel.md)
