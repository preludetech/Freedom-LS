---
flow: public-profile-settings
audience: admin
url_paths:
  - /admin/
  - /admin/freedom_ls_public_profiles/sitepublicprofileconfig/
  - /admin/freedom_ls_public_profiles/sitepublicprofileconfig/add/
  - /accounts/profile/public-profile
source_files:
  - freedom_ls/public_profiles/admin.py
  - freedom_ls/public_profiles/models.py
  - freedom_ls/public_profiles/site_config.py
  - freedom_ls/public_profiles/access.py
  - freedom_ls/public_profiles/publishing.py
  - freedom_ls/public_profiles/views.py
  - freedom_ls/public_profiles/panels/config.py
  - freedom_ls/public_profiles/templates/public_profiles/public_profile.html
  - freedom_ls/accounts/sidebar.py
  - freedom_ls/site_aware_models/admin.py
captured: 2a9f693b8
---

# How to turn on public profiles

Let the learners on your site make a public profile, a page about themselves that they can send to
an employer, and choose what your site calls it. Public profiles are off until you do this. This
example signs in as Amara Okafor, an administrator, and names them "Career profile".

## Who this is for

Administrator. You need staff access to the Admin Panel, with permission to add and change site
public profile configs.

## Before you start

- [How to open the Admin Panel](open-the-admin-panel.md)

## What the settings mean

Both settings cover the whole site.

| Setting | What it does | When nobody sets it |
| --- | --- | --- |
| **Enabled** | On, every learner on the site gets a section in their **Account** pages where they can make a page. Off, nobody has the section, and nobody can open any learner's page. | Off |
| **Display name** | The name your site uses for public profiles, up to 100 characters. | Public profile |

### What learners decide

Turning public profiles on publishes nothing. Each learner's page starts off, and only that learner
can switch it on. Before they do, they read who can see the page, agree to it and confirm that they
are 18 or older. [How to publish a public profile](../learner/publish-a-public-profile.md) shows
their side.

A page that is on is public: anyone with its link can read it without signing in.

### Where the name shows

Learners see the **Display name** in the list on their **Account** pages, as the heading of the
section, and in the text they agree to: "Anyone who has this link can see your Career profile page".
Visitors see the learner's own name as the page's title. The **Display name** can show in the
preview an email or chat app makes of the link.

Choose a short name that reads well in that sentence, such as "Career profile". Keep **Public
profile** if you have no name of your own for it.

## Steps

1. Open the **Site administration** page (see [How to open the Admin Panel](open-the-admin-panel.md)).

2. Under **Public profiles**, select **Site public profile configs**. The page lists your site's
   public profile settings, in one row.

   ![The Public profiles group on Site administration. The Site public profile configs row is outlined.](../images/admin-turn-on-public-profiles-02.png)

   *As Amara Okafor: the group holds one list, for the site's settings.*

3. Select **Add site public profile config**. If the list already has a row, select its name
   instead.

   ![An empty Site public profile configs page. The Add site public profile config button is outlined.](../images/admin-turn-on-public-profiles-03.png)

   *As Amara Okafor: an empty list means public profiles are off.*

4. Turn on **Enabled**, type a **Display name** or keep the one that is there, then select **Save**.
   This example types **Career profile**.

   ![The form with Enabled on and the display name Career profile. The Save button is outlined.](../images/admin-turn-on-public-profiles-04.png)

   *As Amara Okafor: the box holds Public profile until she types another name.*

5. Check the row. A tick under **Enabled** means public profiles are on.

   ![The Site public profile configs list with one row, outlined: Career profile, with a tick under Enabled.](../images/admin-turn-on-public-profiles-05.png)

   *As Amara Okafor: in this picture the message names a test address. Yours names your site's address.*

## Change the name or turn public profiles off

On the **Site public profile configs** page, select the name in the row, change either setting, then
select **Save**. The change applies at once, to every learner on the site.

- **A new name** replaces the old one everywhere it shows. Links that learners have shared still
  work.
- **Turning Enabled off** closes every learner's page at once, and takes the section out of their
  **Account** pages. Nothing they wrote is deleted. When you turn it on again, the pages that were on
  can be opened again at the same links, without the learners doing anything.

Deleting the row also turns public profiles off, and sets the name back to **Public profile**.

## Result

Every learner on the site now has the section in their **Account** pages, under the name you chose,
with their page off.

![A learner's account. Career profile is outlined in the list on the left and is also the page heading. The label under Link and visibility is Off.](../images/admin-turn-on-public-profiles-06.png)

*As Refilwe Maseko, a learner: her page is off until she selects Switch on.*

## What happens next

Learners fill in their page and share it:
[How to publish a public profile](../learner/publish-a-public-profile.md).

## Related pages

- [How to open the Admin Panel](open-the-admin-panel.md)
- [How to publish a public profile](../learner/publish-a-public-profile.md)
- [How to force delete a user](force-delete-a-user.md)
- [Administrator pages](index.md)
