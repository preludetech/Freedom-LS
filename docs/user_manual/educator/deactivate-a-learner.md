---
flow: deactivate-a-learner
audience: educator
url_paths:
  - /educator/organisations/<id>/dashboard
  - /educator/organisations/<id>/learners
  - /educator/organisations/<id>/learners/<id>
  - /educator/organisations/<id>/learners/<id>/__tabs/settings
source_files:
  - freedom_ls/educator_interface/scoping.py
  - freedom_ls/educator_interface/panels/learner/config.py
  - freedom_ls/educator_interface/panels/learner/data_tables.py
  - freedom_ls/educator_interface/panels/learner/instance_view.py
  - freedom_ls/educator_interface/panels/learner/panels.py
  - freedom_ls/educator_interface/panels/learner/actions.py
  - freedom_ls/educator_interface/panels/learner/bulk_actions.py
  - freedom_ls/educator_interface/panels/common/actions.py
  - freedom_ls/educator_interface/forms.py
  - freedom_ls/educator_interface/templates/educator_interface/panels/learner_account.html
  - freedom_ls/educator_interface/templates/educator_interface/modal/deactivate_learner_confirmation.html
  - freedom_ls/educator_interface/templates/educator_interface/modal/reactivate_learner_confirmation.html
  - freedom_ls/learner_management/learner_actions.py
  - freedom_ls/role_based_permissions/roles.py
  - freedom_ls/learner_management/capabilities.py
  - freedom_ls/learner_management/queries.py
captured: 049c2a7bd
---

# How to deactivate a learner

Stop a learner's access to your organisation's courses without losing anything they have done,
and give the access back when they return. This example signs in as Amara Okafor, an
administrator, and deactivates learners at Your Brand.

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
says what each role covers. Without one of these roles, you see no **Deactivate** or
**Reactivate**. Ask someone who can [give a staff role](give-a-staff-role.md) for one.

## What deactivating does

A deactivated learner loses access to every course they reach through your organisation. That
covers courses they reach through a cohort and courses they are registered on by themselves. The
learner's status shows as **Inactive** across the educator interface.

Deactivating changes the learner's status and nothing else. Everything they had stays in place:

| Kept | What happens to it |
| --- | --- |
| Cohorts | The learner stays a member of each cohort. Their cohorts still show on their page and on the **Learners** page. |
| Course registrations | Each registration, through a cohort or on its own, stays as it was. |
| Progress | Every topic and quiz they completed stays completed. |
| Quiz attempts | Every quiz attempt, with its answers and score, stays on record. |

When you reactivate the learner, their access returns through those same cohorts and
registrations. They pick up where they stopped. You don't need to add them to cohorts or register
them again.

Deactivating affects your organisation only. The learner can still sign in, and keeps any courses
they take through another organisation.

The single-learner dialog asks for an optional **Reason**. Only staff can see it, and it is shown
in the learner's history. Deactivating several learners at once asks for no reason.

## Deactivate one learner

1. Open the educator **Dashboard** (see [How to navigate to the educator interface](navigate-to-the-educator-interface.md)).

2. In the sidebar, under **Organisation**, check that your learner's organisation is shown. If it
   isn't, select the organisation name and choose your learner's organisation from the list. This
   example chooses **Your Brand**.

   ![The educator Dashboard with the Organisation list open. Your Brand, in the list of organisations, is outlined.](../images/educator-deactivate-a-learner-02.png)

   *As Amara Okafor: the list shows every organisation you can open.*

   On a phone: the sidebar is hidden. Select the **Open navigation panel** button, three lines beside
   the page title. The **Organisation** list is at the top of the panel.

   ![The navigation panel open on a phone with the Organisation list open. Your Brand is outlined.](../images/educator-deactivate-a-learner-02-phone.png)

   *As Amara Okafor, on a phone: the organisation list sits at the top of the panel.*

3. In the sidebar, select **Learners**.

   ![The Your Brand Dashboard. Learners in the sidebar is outlined.](../images/educator-deactivate-a-learner-03.png)

   *As Amara Okafor: the sidebar lists the organisation's sections.*

   On a phone: select **Learners** in the navigation panel.

   ![The navigation panel open on a phone, with Learners under Teaching outlined.](../images/educator-deactivate-a-learner-03-phone.png)

   *As Amara Okafor, on a phone: the panel lists the same sections as the sidebar.*

4. On the **Learners** page, select the learner's name. To find them in a long list, type their
   name in **Search** first. The eye icon beside the name opens the learner's quick view instead.
   The **Learners** page lists each learner with their status, cohorts and courses.

   ![The Learners page searched for Ben. Ben Carter's name and email are outlined. The row shows Active, Weekend Cohort and Workplace Communication.](../images/educator-deactivate-a-learner-04.png)

   *As Amara Okafor: each row shows the learner's status, cohorts and courses.*

   On a phone: each learner is a card. Select the name at the top of the card.

   ![The Learners list on a phone, shown as cards. Ben Carter's name at the top of the card is outlined.](../images/educator-deactivate-a-learner-04-phone.png)

   *As Amara Okafor, on a phone: each card shows the learner's status, cohorts and courses.*

5. On the learner's page, select the **Settings** tab. The learner's page opens on its
   **Overview** tab, with the tabs under their name.

   ![Ben Carter's page on the Overview tab, with the learner's details and cohorts. The Settings tab is outlined.](../images/educator-deactivate-a-learner-05.png)

   *As Amara Okafor: the tabs sit under the learner's name.*

6. On the **Settings** tab, in the **Account** card, select **Deactivate**. The **Settings** tab
   holds the learner's **Account** card and their **Messaging settings**. If the learner hasn't set
   up their account yet, or someone else must change their name or email, the card says that
   instead of what deactivating does.

   ![The Settings tab. The Account card says deactivating stops access and keeps progress. Its Deactivate button is outlined.](../images/educator-deactivate-a-learner-06.png)

   *As Amara Okafor: the Account card says what deactivating does.*

7. In the dialog, type a reason if you want one, then select **Deactivate**. This example types
   **Left the programme**.

   ![The Deactivate Ben Carter dialog, with the reason Left the programme typed. The Deactivate button is outlined.](../images/educator-deactivate-a-learner-07.png)

   *As Amara Okafor: the dialog says the learner's cohorts, registrations and progress are kept.*

   On a phone: the dialog opens as a sheet from the bottom of the screen.

   ![The Deactivate Ben Carter sheet at the bottom of a phone screen, with the reason typed and Deactivate outlined.](../images/educator-deactivate-a-learner-07-phone.png)

   *As Amara Okafor, on a phone: the buttons sit at the bottom of the sheet.*

The learner's page now shows an **Inactive** badge beside their name. The **Account** card offers
**Reactivate** in place of **Deactivate**.

## Reactivate a learner

The **Learners** page hides inactive learners until you add them to the **Status** filter.

8. Open the **Learners** page, as in steps 1 to 3. Select the **Status** filter, then choose
   **Inactive**. The **Status** filter shows **Active** and **Pending** learners until you change
   it.

   ![The Learners page with the Status filter open. Active and Pending are ticked. Inactive is outlined.](../images/educator-deactivate-a-learner-08.png)

   *As Amara Okafor: the Status filter starts on Active and Pending.*

   On a phone: select **Filter** under the search box. In the sheet, select **Inactive** under
   **Status**, then select **Show results**.

   ![The Filter sheet on a phone. Active and Pending are chosen, and Inactive is outlined.](../images/educator-deactivate-a-learner-08-phone.png)

   *As Amara Okafor, on a phone: choose Inactive, then select Show results.*

9. Select the learner's name. Their row shows **Inactive**, with the cohorts and courses they
   kept.

   ![The Learners page searched for Ben, with inactive learners shown. Ben Carter's row shows Inactive, Weekend Cohort and Workplace Communication. The name is outlined.](../images/educator-deactivate-a-learner-09.png)

   *As Amara Okafor: an inactive learner keeps their cohorts and courses.*

10. On the learner's page, select the **Settings** tab. In the **Account** card, select
    **Reactivate**.

    ![Ben Carter's Settings tab, with an Inactive badge beside the name. The Account card's Reactivate button is outlined.](../images/educator-deactivate-a-learner-10.png)

    *As Amara Okafor: the Account card says reactivating restores access.*

11. In the dialog, select **Reactivate**.

    ![The Reactivate Ben Carter dialog. It says access returns through existing cohorts and registrations. Reactivate is outlined.](../images/educator-deactivate-a-learner-11.png)

    *As Amara Okafor: access returns through the learner's existing cohorts and registrations.*

    On a phone: the dialog opens as a sheet from the bottom of the screen.

    ![The Reactivate Ben Carter sheet at the bottom of a phone screen. Reactivate is outlined.](../images/educator-deactivate-a-learner-11-phone.png)

    *As Amara Okafor, on a phone: the sheet says the same as the dialog.*

The **Inactive** badge goes, and the **Account** card offers **Deactivate** again.

## Deactivate several learners at once

12. On the **Learners** page, tick the box at the start of each learner's row. A bar above the
    table counts the learners you have selected and lists what you can do to them.

    ![The Learners page filtered to Weekend Cohort, with Ben Carter and Patrick Lombard ticked and outlined. The bar above the table says 2 selected.](../images/educator-deactivate-a-learner-12.png)

    *As Amara Okafor: the bar counts your selection.*

13. In the bar above the table, select **Deactivate**. To reactivate several learners, show
    inactive learners as in step 8, tick them, and select **Reactivate** instead.

    ![The selection bar with 2 selected. Deactivate is outlined, beside Add to cohort, Reactivate and Register for a course.](../images/educator-deactivate-a-learner-13.png)

    *As Amara Okafor: Deactivate and Reactivate sit side by side in the bar.*

    On a phone: tick the box at the top left of each learner's card. The bar lists its actions one
    under another above the cards.

    ![The selection bar on a phone, listing its actions one under another, with Deactivate outlined.](../images/educator-deactivate-a-learner-13-phone.png)

    *As Amara Okafor, on a phone: the bar lists its actions above the learners' cards.*

14. In the dialog, select **Deactivate**. A learner who is already inactive is skipped.

    ![The Deactivate 2 learners dialog. It says their cohorts, registrations and progress are kept. Deactivate is outlined.](../images/educator-deactivate-a-learner-14.png)

    *As Amara Okafor: the dialog names how many learners change.*

    On a phone: the dialog opens as a sheet from the bottom of the screen.

    ![The Deactivate 2 learners sheet at the bottom of a phone screen. Deactivate is outlined.](../images/educator-deactivate-a-learner-14-phone.png)

    *As Amara Okafor, on a phone: the sheet says the same as the dialog.*

The dialog then says how many learners changed. Select **Close**.

## Result

The learner has no access to your organisation's courses, and shows as **Inactive**. Their
cohorts, course registrations, progress and quiz attempts are all kept. Reactivating them gives
their access back through the same cohorts and registrations.

## Related pages

- [How to follow a learner's progress](follow-a-learners-progress.md)
- [How to read a learner's history](read-a-learners-history.md)
- [How to give a staff role](give-a-staff-role.md)
- [About educator roles](../reference/about-educator-roles.md)
