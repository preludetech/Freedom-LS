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
captured: 2ad2f9088
---

# How to deactivate a learner

Stop a learner's access to your organisation's courses without losing anything they have done,
and give the access back when they return.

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

On your site's default organisation, a deactivated learner who registers themselves for an open
course is reactivated. The dialog says so when it applies.

## Deactivate one learner

1. Open the educator **Dashboard** (see [How to navigate to the educator interface](navigate-to-the-educator-interface.md)).

2. In the sidebar, under **Organisation**, check that your learner's organisation is shown. If it
   isn't, select the organisation name and choose your learner's organisation from the list. This
   example chooses **Northside**.

   ![The educator Dashboard with the Organisation list open. Northside, in the list of organisations, is outlined.](../images/educator-deactivate-a-learner-02.png)

   *As DemoDev Admin (Educator): the list shows every organisation you can open.*

3. In the sidebar, select **Learners**.

   ![The Northside Dashboard. Learners in the sidebar is outlined.](../images/educator-deactivate-a-learner-03.png)

   *As DemoDev Admin (Educator): the sidebar lists the organisation's sections.*

4. On the **Learners** page, select the learner's name. To find them in a long list, type their
   name in **Search** first. The eye icon beside the name opens the learner's quick view instead.
   The **Learners** page lists each learner with their status, cohorts and courses.

   ![The Learners page. Ben Brown's name and email are outlined. His row shows Active, Cohort B and two courses.](../images/educator-deactivate-a-learner-04.png)

   *As DemoDev Admin (Educator): each row shows the learner's status, cohorts and courses.*

5. On the learner's page, select the **Settings** tab. The learner's page opens on its
   **Overview** tab, with the tabs under their name.

   ![Ben Brown's page on the Overview tab, with his details and cohorts. The Settings tab is outlined.](../images/educator-deactivate-a-learner-05.png)

   *As DemoDev Admin (Educator): the tabs sit under the learner's name.*

6. On the **Settings** tab, in the **Account** card, select **Deactivate**. The **Settings** tab
   holds the learner's name and their **Account** card.

   ![The Settings tab. The Account card says deactivating stops access and keeps progress. Its Deactivate button is outlined.](../images/educator-deactivate-a-learner-06.png)

   *As DemoDev Admin (Educator): the Account card says what deactivating does.*

7. In the dialog, type a reason if you want one, then select **Deactivate**. This example types
   **Left the programme**.

   ![The Deactivate Ben Brown dialog, with the reason Left the programme typed. The Deactivate button is outlined.](../images/educator-deactivate-a-learner-07.png)

   *As DemoDev Admin (Educator): the dialog says the learner's cohorts, registrations and progress are kept.*

The learner's page now shows an **Inactive** badge beside their name. The **Account** card offers
**Reactivate** in place of **Deactivate**.

## Reactivate a learner

The **Learners** page hides inactive learners until you add them to the **Status** filter.

8. Open the **Learners** page, as in steps 1 to 3. Select the **Status** filter, then choose
   **Inactive**. The **Status** filter shows **Active** and **Pending** learners until you change
   it.

   ![The Learners page with the Status filter open. Active and Pending are ticked. Inactive is outlined.](../images/educator-deactivate-a-learner-08.png)

   *As DemoDev Admin (Educator): the Status filter starts on Active and Pending.*

9. Select the learner's name. Their row shows **Inactive**, with the cohorts and courses they
   kept.

   ![The Learners page with inactive learners shown. Ben Brown's row shows Inactive, Cohort B and two courses. His name is outlined.](../images/educator-deactivate-a-learner-09.png)

   *As DemoDev Admin (Educator): an inactive learner keeps their cohorts and courses.*

10. On the learner's page, select the **Settings** tab. In the **Account** card, select
    **Reactivate**.

    ![Ben Brown's Settings tab, with an Inactive badge beside his name. The Account card's Reactivate button is outlined.](../images/educator-deactivate-a-learner-10.png)

    *As DemoDev Admin (Educator): the Account card says reactivating restores access.*

11. In the dialog, select **Reactivate**.

    ![The Reactivate Ben Brown dialog. It says access returns through existing cohorts and registrations. Reactivate is outlined.](../images/educator-deactivate-a-learner-11.png)

    *As DemoDev Admin (Educator): access returns through the learner's existing cohorts and registrations.*

The **Inactive** badge goes, and the **Account** card offers **Deactivate** again.

## Deactivate several learners at once

12. On the **Learners** page, tick the box at the start of each learner's row. A bar above the
    table counts the learners you have selected and lists what you can do to them.

    ![The Learners page with Pat Pick and Sol Solo ticked and outlined. The bar above the table says 2 selected.](../images/educator-deactivate-a-learner-12.png)

    *As DemoDev Admin (Educator): the bar counts your selection.*

13. In the bar above the table, select **Deactivate**. To reactivate several learners, show
    inactive learners as in step 8, tick them, and select **Reactivate** instead.

    ![The selection bar with 2 selected. Deactivate is outlined, beside Add to cohort, Reactivate and Register for a course.](../images/educator-deactivate-a-learner-13.png)

    *As DemoDev Admin (Educator): Deactivate and Reactivate sit side by side in the bar.*

14. In the dialog, select **Deactivate**. A learner who is already inactive is skipped.

    ![The Deactivate 2 learners dialog. It says their cohorts, registrations and progress are kept. Deactivate is outlined.](../images/educator-deactivate-a-learner-14.png)

    *As DemoDev Admin (Educator): the dialog names how many learners change.*

The dialog then says how many learners changed. Select **Close**.

## Result

The learner has no access to your organisation's courses, and shows as **Inactive**. Their
cohorts, course registrations, progress and quiz attempts are all kept. Reactivating them gives
their access back through the same cohorts and registrations.

## Related pages

- [How to follow a learner's progress](follow-a-learners-progress.md)
- [How to read the audit log and history](read-the-audit-log-and-history.md)
- [How to give a staff role](give-a-staff-role.md)
- [About educator roles](../reference/about-educator-roles.md)
