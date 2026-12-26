---
flow: publish-a-public-profile
audience: learner
url_paths:
  - /
  - /accounts/profile/personal-details
  - /accounts/profile/public-profile
  - /profile-preview/
  - /p/<id>/
source_files:
  - freedom_ls/public_profiles/urls.py
  - freedom_ls/public_profiles/views.py
  - freedom_ls/public_profiles/access.py
  - freedom_ls/public_profiles/forms.py
  - freedom_ls/public_profiles/handles.py
  - freedom_ls/public_profiles/models.py
  - freedom_ls/public_profiles/publishing.py
  - freedom_ls/public_profiles/social_links.py
  - freedom_ls/public_profiles/panels/actions.py
  - freedom_ls/public_profiles/panels/config.py
  - freedom_ls/public_profiles/panels/instance_view.py
  - freedom_ls/public_profiles/panels/panels.py
  - freedom_ls/public_profiles/templates/public_profiles/public_profile.html
  - freedom_ls/public_profiles/templates/public_profiles/modal/change_link.html
  - freedom_ls/public_profiles/templates/public_profiles/panels/link_and_visibility.html
  - freedom_ls/public_profiles/templates/public_profiles/panels/place.html
  - freedom_ls/public_profiles/templates/public_profiles/partials/consent_text.html
  - freedom_ls/public_profiles/templates/public_profiles/widgets/handle_input.html
  - freedom_ls/public_profiles/templates/public_profiles/widgets/month_year.html
  - freedom_ls/accounts/sidebar.py
  - freedom_ls/accounts/templates/accounts/account_page.html
  - freedom_ls/accounts/templates/accounts/partials/sidebar_nav.html
  - freedom_ls/base/templates/partials/header_bar_user_menu.html
captured: ec3ce72a0
---

# How to publish a public profile

Make a page about yourself that you can send to an employer, and share it with a link. At the end
your page is on, and anyone with the link can read it without signing in. This example publishes
the page of Refilwe Maseko, who is looking for warehouse work.

## Who this is for

Learner. An administrator has to [turn public profiles on](../admin/turn-on-public-profiles.md) for
your site, and can give them another name. If your **Account** pages have no such section, ask the
people who run your site.

## What your page shows

Fill in as much or as little as you like. A part you leave empty does not show on your page.

| Part | What visitors see |
| --- | --- |
| **Blurb** | Up to 1,000 characters about you, in your own words. |
| **Open to work** | An "Open to work" label under your name. Tick it while you want job offers. |
| **Place** | Your country, province and city, or only the ones you choose. |
| **Willing to move** | The words "Willing to move" beside your place. Tick it if you would take a job somewhere else. |
| **Work experience** | Each job, internship or volunteer role, with your current ones first. |
| **Links** | A link to each LinkedIn, GitHub, X, Facebook, Instagram or personal website address you add. |
| **Other links** | Links you name yourself, such as a portfolio or a video. |

Your page also shows your name and profile picture, or your initials when you have no picture.
Both come from **Personal details**. Your email address never shows.

## Who can see your page

The label in **Link and visibility** says which state your page is in.

| Label | What it means |
| --- | --- |
| **Off** | Only you can see your page, through **Preview**. A page starts off. |
| **On** | Anyone with the link can see your page, without signing in. |
| **Hidden** | You removed your name while your page was on. Nobody can open it until you add your name again. |

## Fill in your page

1. On any page, select your initials or picture at the top right, then select **Account**.

   ![The Dashboard page with the user menu open at the top right. Account is outlined, above Sign Out.](../images/learner-publish-a-public-profile-01.png)

   *As Refilwe Maseko: her initials, RM, open the menu. Her organisation's logo and name show on her course card, here Your Brand.*

2. In the list on the left, select **Public profile**. The **Public profile** page has one panel for
   each part of your page.

   ![The Personal details page. Public profile is outlined in the list on the left, under Personal details.](../images/learner-publish-a-public-profile-02.png)

   *As Refilwe Maseko: her account opens on Personal details, where her name and profile picture are.*

   On a phone: select the menu icon beside the page title, then select **Public profile**.

   ![The account menu open at the bottom of a phone screen, with Public profile outlined.](../images/learner-publish-a-public-profile-02-phone.png)

   *As Refilwe Maseko, on a phone: the list opens at the bottom of the screen.*

3. In **About**, write your **Blurb**, tick **Open to work** if you want to, then select **Save**. The
   message **About saved.** confirms it.

   ![The About panel with a blurb typed in and Open to work ticked. The Save button is outlined.](../images/learner-publish-a-public-profile-03.png)

   *As Refilwe Maseko: her blurb says what she does and what she is looking for.*

4. In **Place**, select **Edit**. What you put here is separate from any location your organisation
   holds about you.

   ![The Place panel with no country, province or city yet. The Edit button is outlined.](../images/learner-publish-a-public-profile-04.png)

   *As Refilwe Maseko: a dash marks each part she has not filled in.*

5. In the **Edit place** window, choose a **Country** and a **Province**. In **City**, type the start of
   your town's name and select it from the list. Tick **Willing to move** if you would move for work,
   then select **Save**. The window may suggest a country, so check it.

   ![The Edit place window with South Africa, Western Cape and Stellenbosch chosen, and Willing to move ticked. Save is outlined.](../images/learner-publish-a-public-profile-05.png)

   *As Refilwe Maseko: this example chooses Stellenbosch. If your town is not listed, choose the nearest one.*

6. In **Work experience**, select **Add work experience**.

   ![The empty Work experience panel, with the Add work experience button outlined.](../images/learner-publish-a-public-profile-06.png)

   *As Refilwe Maseko: she can add jobs, internships and volunteering.*

7. In the **Add work experience** window, type your **Job title** and **Organisation name**, choose the
   **Start date**, and add a **Description** if you want one. Then select **Add**.

   - For a job you still have, tick **I work here now**. It takes the place of an end date.
   - If you work for yourself, tick **Self-employed**. It takes the place of an organisation name.

   ![The Add work experience window filled in for a warehouse assistant since March 2025, with I work here now ticked. Add is outlined.](../images/learner-publish-a-public-profile-07.png)

   *As Refilwe Maseko: ticking I work here now greys out the end date.*

8. Add each of your other jobs the same way. You don't have to add them in order, because the panel
   puts your current jobs first, then the most recent. **Edit** and **Remove** sit under each one.

   ![The Work experience panel listing two jobs, Warehouse assistant and Retail assistant, each with Edit and Remove.](../images/learner-publish-a-public-profile-08.png)

   *As Refilwe Maseko: her current job is above the one she left in January 2025.*

9. In **Links**, type or paste the address of each profile you want to show, then select **Save**. Each
   box takes only addresses on that site. **Personal website** takes any address.

   ![The Links panel with a LinkedIn address typed in and the other boxes empty. The Save button is outlined.](../images/learner-publish-a-public-profile-09.png)

   *As Refilwe Maseko: she can leave out the https:// at the start.*

10. In **Other links**, select **Add link** if you have something else to show.

    ![The empty Other links panel, with the Add link button outlined.](../images/learner-publish-a-public-profile-10.png)

    *As Refilwe Maseko: she has not added a link of her own yet.*

11. In the **Add link** window, type a **Label** and an **Address**, then select **Add**. Visitors see the
    label, so say what the link opens.

    ![The Add link window with the label Stocktake project and its address. The Add button is outlined.](../images/learner-publish-a-public-profile-11.png)

    *As Refilwe Maseko: she links to a project she wants employers to see.*

## Preview your page

12. At the top of the **Public profile** page, in **Link and visibility**, select **Preview**.

    ![The Link and visibility panel with the label Off. The Preview button is outlined, beside Switch on.](../images/learner-publish-a-public-profile-12.png)

    *As Refilwe Maseko: the label Off means nobody else can open her page yet.*

13. Read your page as a visitor would see it, down to **Links** at the bottom. Then select **Back to
    Public profile** to change something or to go on.

    ![The preview, with a note that only you can see it, above the name, place, blurb and work experience. Back to Public profile is outlined.](../images/learner-publish-a-public-profile-13.png)

    *As Refilwe Maseko: the blue note shows only in the preview, never to visitors.*

## Switch your page on and copy the link

The end of your link is yours to choose, and the window suggests one made from your name. Use 3 to
30 letters, numbers and single hyphens, with no hyphen at either end. Capital letters become small
ones. If someone else has it, or your site keeps it back, you are asked to try another. Pick one you
will be happy to print on a CV.

14. In **Link and visibility**, select **Switch on**. If the button is greyed out, add your name in
    **Personal details** first.

    ![The Link and visibility panel with the label Off. The Switch on button is outlined.](../images/learner-publish-a-public-profile-14.png)

    *As Refilwe Maseko: nothing is public until she confirms in the next window.*

15. In the **Switch on** window, check the end of **Your link**, or type your own. Read the text under it,
    which says who can see your page and what it can show. If you agree, and you are 18 or older, select
    **Switch on**. Your agreement is recorded, with the text and the time.

    ![The Switch on window. Your link ends in refilwe-maseko, above the text about who can see the page. Switch on is outlined.](../images/learner-publish-a-public-profile-15.png)

    *As Refilwe Maseko: in these pictures the link starts with a test address. Yours starts with your site's address.*

16. In **Link and visibility**, the label now says **On**. Select **Copy link**, then paste the link into
    an email, a message or your CV.

    ![The Link and visibility panel with the label On and the full link. The Copy link button beside it is outlined.](../images/learner-publish-a-public-profile-16.png)

    *As Refilwe Maseko: the word Copied shows beside the button once the link is copied.*

17. To see what visitors see, open the link in a private browser window, where you are not signed in.

    ![The public page of Refilwe Maseko, with her place, blurb, two jobs and two links. Login and Sign up are at the top right.](../images/learner-publish-a-public-profile-17.png)

    *As Refilwe Maseko: the page as a visitor sees it, with no sign-in needed.*

You don't need to switch your page off to change it. Anything you save on the **Public profile** page
shows on your page straight away.

## Change your link

Your old link stops working as soon as you save a new one, and visitors who use it are not sent on.
Nobody else can take your old link, so you can change back to it later.

18. In **Link and visibility**, select **Change link**.

    ![The Link and visibility panel with the label On. The Change link button is outlined, beside Switch off.](../images/learner-publish-a-public-profile-18.png)

    *As Refilwe Maseko: the button shows only while her page is on.*

19. In the **Change link** window, type the new end of **Your link**, then select **Save**. Copy the new
    link and send it to anyone who has the old one.

    ![The Change link window warning that the old link will stop working, with refilwe-maseko-logistics typed in. Save is outlined.](../images/learner-publish-a-public-profile-19.png)

    *As Refilwe Maseko: this example adds logistics to the end of her link.*

## Switch your page off

20. In **Link and visibility**, select **Switch off**. It takes effect at once, with no second question.

    ![The Link and visibility panel showing the new link. The Switch off button is outlined, beside Change link.](../images/learner-publish-a-public-profile-20.png)

    *As Refilwe Maseko: the panel shows her new link.*

21. Check that the label says **Off**. The message **Your page is off. The link no longer works.**
    confirms it.

    ![The Public profile page with the label Off, and the message Your page is off. The link no longer works. at the bottom right.](../images/learner-publish-a-public-profile-21.png)

    *As Refilwe Maseko: what she filled in is still there.*

Copies other people made of your page are not removed. To share it again, select **Switch on**: the
window suggests the link you last used, and asks for your agreement again.

## Result

While your page is on, **Link and visibility** says **On** and shows your link, and anyone you send it
to can read your page. After you switch it off, the link opens a page that says **We cannot find
that page**.

## Related pages

- [How to create an account](create-an-account.md)
- [How to open a course](open-a-course.md)
- [How to continue a course](continue-a-course.md)
- [Learner pages](index.md)
