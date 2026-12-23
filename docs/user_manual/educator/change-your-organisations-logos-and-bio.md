---
flow: organisation-settings
audience: educator
url_paths:
  - /educator/organisations/<id>/dashboard
  - /educator/organisations/<id>/organisation-settings
  - /educator/organisations/<id>/organisation-settings/__tabs/profile
source_files:
  - freedom_ls/educator_interface/scoping.py
  - freedom_ls/educator_interface/panels/organisation_settings/config.py
  - freedom_ls/educator_interface/panels/organisation_settings/instance_view.py
  - freedom_ls/educator_interface/panels/organisation_settings/panels.py
  - freedom_ls/educator_interface/panels/organisation_settings/actions.py
  - freedom_ls/educator_interface/panels/organisation_settings/previews.py
  - freedom_ls/educator_interface/forms.py
  - freedom_ls/educator_interface/templates/educator_interface/panels/organisation_name.html
  - freedom_ls/educator_interface/templates/educator_interface/panels/organisation_logos.html
  - freedom_ls/educator_interface/templates/educator_interface/panels/organisation_about.html
  - freedom_ls/educator_interface/templates/educator_interface/modal/change_organisation_logo.html
  - freedom_ls/educator_interface/templates/educator_interface/modal/remove_organisation_logo.html
  - freedom_ls/educator_interface/templates/educator_interface/partials/organisation_logo_preview.html
  - freedom_ls/educator_interface/templates/educator_interface/partials/organisation_logo_stored.html
  - freedom_ls/organisations/models.py
  - freedom_ls/organisations/forms.py
  - freedom_ls/audit_log/actions.py
  - freedom_ls/organisations/validators.py
  - freedom_ls/content_engine/templates/cotton/organisation-mark.html
  - freedom_ls/learner_interface/templates/learner_interface/course_detail.html
  - freedom_ls/role_based_permissions/roles.py
  - freedom_ls/learner_management/capabilities.py
  - freedom_ls/learner_management/queries.py
captured: 28c5997f9
---

# How to change your organisation's name, logos and bio

Upload, replace or remove your organisation's logos, write the short bio learners read on course
pages, and rename the organisation. Do this when your organisation joins, rebrands, or finds a logo that looks wrong
somewhere. This example signs in as Oliver Grant, the organisation admin at Your Brand.

## Who this is for

Educator.

## Who can do this

| Role | Can do this |
| --- | --- |
| Site admin | Yes |
| Organisation admin | Yes |
| Cohort admin | No |
| Cohort viewer | No |
| Organisation staff viewer | No |
| Organisation staff and roles viewer | No |
| Question bank viewer | No |
| Mark moderator | No |
| Content maintainer | No |

The table shows the standard roles. [About educator roles](../reference/about-educator-roles.md)
says what each role covers. Without one of the first two roles, the sidebar has no
**Organisation settings** item. Ask someone who can give roles to make you an
**Organisation admin** (see [How to give a staff role](give-a-staff-role.md)).

## What each logo is for

Your organisation has three logos. Each one is optional, and each has its own place.

| Logo | Where it shows | When it is missing |
| --- | --- | --- |
| **Logo for light backgrounds** | Course pages and the report cover, on white. | Learners see the organisation's initials. |
| **Logo for dark backgrounds** | Surfaces painted in a strong colour, such as the band on the report cover. | Those surfaces show the organisation's name. |
| **Profile logo** | Course cards, in a circle, and beside your organisation's name in the educator interface. | The logo for light backgrounds stands in, or the initials when there is none. |

Use light-coloured artwork for the dark-backgrounds logo. Dark artwork on the coloured band is
hard to read. The profile logo is cropped to a circle, so make it square, 128 × 128 px or larger.

Every logo must be a PNG, JPEG or WebP file of 2 MiB or less, at least 64 × 32 px.

Beside each logo, the panel shows previews of the places it appears. Check them after every
change.

## Change a logo

1. Open the educator interface's **Dashboard** (see
   [How to navigate to the educator interface](navigate-to-the-educator-interface.md)).
2. In the sidebar, under **Administration**, select **Organisation settings**.

   ![The educator Dashboard. Organisation settings, under Administration in the sidebar, is outlined. The Your Brand logo sits beside its name above the menu.](../images/educator-change-your-organisations-logos-and-bio-02.png)

   *As Oliver Grant: the organisation's profile logo sits beside its name at the top of the sidebar.*

   On a phone: open the sidebar with the **Open navigation panel** button, three lines beside the
   page title. It opens as a panel from the bottom of the screen.

   ![The navigation panel open over the Dashboard on a phone. Organisation settings is outlined.](../images/educator-change-your-organisations-logos-and-bio-02-phone.png)

   *As Oliver Grant, on a phone: the panel holds the same links as the sidebar.*

3. The **Organisation settings** page opens on its **Profile** tab, with a **Name** panel, a **Logos**
   panel and an **About** panel. In the **Logos** panel, under **Logo for dark backgrounds**, select **Change**.

   This example uploads Your Brand's new artwork for dark backgrounds, made for the blue band
   on the report cover.

   ![The Logos panel. The dark-backgrounds logo sits on a blue band in the On the report cover preview, and its Change button is outlined.](../images/educator-change-your-organisations-logos-and-bio-03.png)

   *As Oliver Grant: the preview shows the logo where it appears, before learners see it.*

   A logo with no file yet has **Upload** instead of **Change**. It works the same way.

4. In the dialog, drop the image on the dashed box, or select it and browse to the file. Then
   select **Save**.

   The dialog lists the accepted formats and sizes, and shows your current logo in place.

   ![The Logo for dark backgrounds dialog. your-brand-logo-on-dark.png is chosen. Formats, Max size, Min size and the current logo are shown. Save is outlined.](../images/educator-change-your-organisations-logos-and-bio-04.png)

   *As Oliver Grant: the chosen file's name and size show in the box.*

   On a phone: the dialog opens as a sheet from the bottom of the screen, with **Cancel** and
   **Save** at its foot.

   ![The Logo for dark backgrounds sheet on a phone, with the file chosen and Save outlined.](../images/educator-change-your-organisations-logos-and-bio-04-phone.png)

   *As Oliver Grant, on a phone: scroll the sheet to see the current logo above the buttons.*

5. The dialog closes and **Logo saved** appears. The new logo and its previews show at once.

   ![The Logo for dark backgrounds row, outlined, with the new artwork in the logo itself and in the On the report cover preview. The toast Logo saved shows.](../images/educator-change-your-organisations-logos-and-bio-05.png)

   *As Oliver Grant: the new artwork shows in the preview straight away.*

## Remove a logo

Remove a logo you no longer want shown. The file is deleted, and the places that used it fall
back as the table above says. This example removes the profile logo.

6. Under **Profile logo**, select **Remove**.

   ![The Profile logo row with the round Your Brand mark and a course card preview. Remove is outlined.](../images/educator-change-your-organisations-logos-and-bio-06.png)

   *As Oliver Grant: the course card preview shows the profile logo in its circle.*

7. The dialog says what learners will see instead. Select **Remove**.

   ![The dialog Remove the profile logo? It says the file will be deleted and course cards will show the logo for light backgrounds. Remove is outlined.](../images/educator-change-your-organisations-logos-and-bio-07.png)

   *As Oliver Grant: Cancel keeps the logo.*

   On a phone: the dialog opens as a sheet from the bottom of the screen.

   ![The Remove the profile logo? sheet on a phone. Remove is outlined.](../images/educator-change-your-organisations-logos-and-bio-07-phone.png)

   *As Oliver Grant, on a phone: Remove sits at the bottom right, in red.*

8. **Logo removed** appears. The row reads **No logo uploaded** and offers **Upload**.

   ![The Profile logo row, outlined, reading No logo uploaded, with an Upload button. The course card preview now shows the light-backgrounds logo in its circle.](../images/educator-change-your-organisations-logos-and-bio-08.png)

   *As Oliver Grant: course cards now use the logo for light backgrounds.*

## Write the bio

The bio is a short text about your organisation. Learners see it on each of your organisation's
course pages, under its name.

9. In the **About** panel, type the bio in **Bio**, then select **Save**. Leave a blank line
   between paragraphs. Plain text only, up to 500 characters.

   This example writes two short paragraphs about Your Brand's courses and instructors.

   ![The About panel. The Bio box holds two short paragraphs about Your Brand. Save, at the bottom right, is outlined.](../images/educator-change-your-organisations-logos-and-bio-09.png)

   *As Oliver Grant: the limit shows under the box before you type.*

   **About saved** appears, and the bio stays in the box.

## Rename your organisation

The name is what learners see on your organisation's courses, and what staff see in the educator
interface. No other organisation on your site can have the same name. Renaming changes no web
address, so saved links to your organisation's pages keep working.

10. In the **Name** panel at the top of the tab, change the name in **Name**, then select **Save**.

    This example renames Your Brand to **Your Brand Aviation**.

    ![The Name panel at the top of the Profile tab. The Name box holds Your Brand Aviation, and Save is outlined.](../images/educator-change-your-organisations-logos-and-bio-10.png)

    *As Oliver Grant: the page still has the old name until you save.*

11. **Name saved** appears, and the page heading and the previews show the new name. The name at the
    top of the sidebar changes when you open the next page.

    ![The Organisation settings page headed Your Brand Aviation, outlined. The course page preview shows the new name. The toast Name saved shows.](../images/educator-change-your-organisations-logos-and-bio-11.png)

    *As Oliver Grant: the course page preview has the new name straight away.*

## Result

Your organisation's course pages now show the new name and bio, the replaced logo and the fallbacks
for the removed one. The **Audit log** records each logo and bio change as **Organisation settings
changed**, and the new name as **Organisation renamed**.

## Related pages

- [How to navigate to the educator interface](navigate-to-the-educator-interface.md)
- [How to read the audit log](read-the-audit-log.md)
- [About educator roles](../reference/about-educator-roles.md)
- [How to give a staff role](give-a-staff-role.md)
- [Educator pages](index.md)
