---
flow: educator-messaging-settings
audience: educator
url_paths:
  - /educator/organisations/<id>/dashboard
  - /educator/organisations/<id>/organisation-settings
  - /educator/organisations/<id>/organisation-settings/__tabs/settings
  - /educator/organisations/<id>/cohorts
  - /educator/organisations/<id>/cohorts/<id>
  - /educator/organisations/<id>/cohorts/<id>/__tabs/settings
  - /educator/organisations/<id>/cohorts/<id>/__tabs/courses
  - /educator/organisations/<id>/learners
  - /educator/organisations/<id>/learners/<id>
  - /educator/organisations/<id>/learners/<id>/__tabs/settings
source_files:
  - freedom_ls/educator_interface/scoping.py
  - freedom_ls/educator_interface/panels/organisation_settings/config.py
  - freedom_ls/educator_interface/panels/organisation_settings/instance_view.py
  - freedom_ls/educator_interface/panels/cohort/instance_view.py
  - freedom_ls/educator_interface/panels/cohort/data_table_panels.py
  - freedom_ls/educator_interface/panels/learner/instance_view.py
  - freedom_ls/educator_interface/panels/learner/panels.py
  - freedom_ls/educator_interface/contributions.py
  - freedom_ls/messaging_policy/educator_panels.py
  - freedom_ls/messaging_policy/forms.py
  - freedom_ls/messaging_policy/inherited.py
  - freedom_ls/messaging_policy/models.py
  - freedom_ls/messaging_policy/config.py
  - freedom_ls/messaging_policy/policy.py
  - freedom_ls/messaging_policy/editing.py
  - freedom_ls/messaging_policy/templates/messaging_policy/panels/messaging_settings.html
  - freedom_ls/messaging_policy/templates/messaging_policy/partials/messaging_settings_form.html
  - freedom_ls/messaging_policy/templates/messaging_policy/partials/messaging_setting_row.html
  - freedom_ls/messaging_policy/templates/messaging_policy/partials/offered_roles_row.html
  - freedom_ls/messaging_policy/templates/messaging_policy/partials/default_line.html
  - freedom_ls/messaging_policy/templates/messaging_policy/modal/registration_messaging_settings.html
  - freedom_ls/role_based_permissions/roles.py
  - freedom_ls/learner_management/capabilities.py
  - freedom_ls/learner_management/queries.py
  - freedom_ls/educator_interface/templates/educator_interface/data-table-cells/deactivate_registration.html
captured: 66b3c1e3c
---

# How to set who learners can message

Choose who your learners can start a conversation with: their educators, others in their cohort,
or others on their course. Set it for your whole organisation, then change it for one cohort, one
learner or one course registration where they need something different.

This example signs in as Oliver Grant, the organisation admin at Your Brand. His learners include
Lerato Molefe, who is in two cohorts: Spring Intake and Evening Class.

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
says what each role covers. Without one of the first two roles, you see no **Messaging
settings** anywhere. Ask someone who can give roles to make you an **Organisation admin** (see
[How to give a staff role](give-a-staff-role.md)).

## What the settings mean

Every level has the same settings. A course registration has only the last one.

| Setting | When it is Open, a learner can start a conversation with |
| --- | --- |
| **Learners can message their educators** | Their educators who hold a role in **Educators learners can message**. |
| **Learners can message others in their cohort** | Other learners in the same cohort. |
| **Learners can message others on their course** | Other learners registered for the same course. |

These settings never stop you messaging a learner, and a learner can always reply.

Each setting has a **Current setting**:

- **Open** allows it.
- **Closed** stops it.
- **Use default** leaves it to the level above, in this order: learner, course registration,
  cohort, organisation, site, platform default.

The line under each setting, such as **Default: Closed (platform default)**, says what **Use
default** gives here and which level it comes from. A learner's own setting beats every
other level. [About messaging settings](../reference/about-messaging-settings.md) explains the
levels and the default line in full.

Only the organisation has **Educators learners can message**:

| Choice | Effect |
| --- | --- |
| **Use default** | Learners are offered the roles the site offers. The default line names them. |
| **Choose roles**, with roles ticked | Learners are offered their educators who hold a ticked role. |
| **Choose roles**, with nothing ticked | Learners are offered none of these roles. |

Tick a role when the people who hold it should take learners' questions. **Site admin** is not
in the list: it always follows the site's choice.

## Set your organisation's messaging settings

The site already offers learners their cohort admins and cohort viewers. This example adds Your
Brand's senior teaching assistants, who also take learners' questions.

1. Open the educator interface's **Dashboard** (see
   [How to navigate to the educator interface](navigate-to-the-educator-interface.md)).
2. In the sidebar, under **Administration**, select **Organisation settings**.

   ![The educator Dashboard. Organisation settings, under Administration in the sidebar, is outlined. Your Brand's logo sits beside its name above the menu.](../images/educator-set-who-learners-can-message-02.png)

   *As Oliver Grant: the organisation's logo and name sit at the top of the sidebar.*

   On a phone: open the sidebar with the **Open navigation panel** button, three lines beside the
   page title. It opens as a panel from the bottom of the screen.

   ![The navigation panel open over the Dashboard on a phone. Organisation settings is outlined.](../images/educator-set-who-learners-can-message-02-phone.png)

   *As Oliver Grant, on a phone: the panel holds the same links as the sidebar.*

3. The **Organisation settings** page opens on its **Profile** tab. Select the **Settings** tab.

   ![The Profile tab of Your Brand's Organisation settings, showing the Name and Logos panels. The Settings tab is outlined.](../images/educator-set-who-learners-can-message-03.png)

   *As Oliver Grant: Profile holds the name, logos and bio; Settings holds messaging.*

4. On the **Settings** tab, scroll to the **Messaging settings** panel. Under **Educators learners can
   message**, choose **Choose roles**.

   ![The Messaging settings panel. Three settings on Use default, and Educators learners can message with Default: Cohort admin, Cohort viewer (site). Choose roles is outlined.](../images/educator-set-who-learners-can-message-04.png)

   *As Oliver Grant: every setting starts on Use default, which follows the site.*

5. The roles your organisation can offer appear. Tick each role learners should be offered.
   This example ticks **Cohort admin**, **Cohort viewer** and **Senior Teaching Assistant**.

   ![Choose roles is selected. The role list is outlined, with Cohort admin, Cohort viewer and Senior Teaching Assistant ticked.](../images/educator-set-who-learners-can-message-05.png)

   *As Oliver Grant: the list shows every role that can see learners, custom roles such as Senior Teaching Assistant included.*

6. Select **Save**. **Messaging settings saved** appears, and the panel shows what is now stored.

   ![The Settings tab after saving, with the Registration rules and Messaging settings panels. The toast Messaging settings saved is outlined.](../images/educator-set-who-learners-can-message-06.png)

   *As Oliver Grant: Your Brand's learners can now message their cohort admins, cohort viewers and senior teaching assistants.*

## Set a cohort's messaging settings

This example lets the learners in Spring Intake message each other, for their study groups.

7. In the sidebar, select **Cohorts**. On the **Cohorts** page, select the cohort's name. The eye
   beside it opens a quick view instead.

   ![The Cohorts page listing Your Brand's cohorts. The name Spring Intake is outlined.](../images/educator-set-who-learners-can-message-07.png)

   *As Oliver Grant: the Cohorts page lists every cohort in Your Brand.*

   On a phone: each cohort is a card. Select the cohort's name at the top of its card.

   ![The Cohorts list on a phone, shown as cards. The name Spring Intake is outlined.](../images/educator-set-who-learners-can-message-07-phone.png)

   *As Oliver Grant, on a phone: each card shows the cohort's status, learners and courses.*

8. The cohort's page opens on its **Overview** tab. Select the **Settings** tab.

   ![The Spring Intake cohort page on its Overview tab. The Settings tab is outlined.](../images/educator-set-who-learners-can-message-08.png)

   *As Oliver Grant: the tabs run from Overview to History.*

   On a phone: the tabs do not all fit. Swipe the row of tabs to the left to reach **Settings**.

   ![The cohort page on a phone, with the tab row swiped left. The Settings tab is outlined.](../images/educator-set-who-learners-can-message-08-phone.png)

   *As Oliver Grant, on a phone: Settings and History sit past the right edge until you swipe.*

9. Scroll to the **Messaging settings** panel, below the cohort's staff and status. For
   **Learners can message others in their cohort**, choose a **Current setting**. This example
   chooses **Open**, which beats the **Closed** the platform default gives.

   ![The cohort's Messaging settings panel. Learners can message others in their cohort shows Default: Closed (platform default). Its select, set to Open, is outlined.](../images/educator-set-who-learners-can-message-09.png)

   *As Oliver Grant: the default line shows what the cohort gets if he leaves it on Use default.*

10. Select **Save**. **Messaging settings saved** appears.

    ![The cohort's Messaging settings panel with Open saved for others in their cohort. The toast Messaging settings saved is outlined.](../images/educator-set-who-learners-can-message-10.png)

    *As Oliver Grant: learners in Spring Intake can now message each other.*

An inactive cohort or learner shows its settings as text, with no **Save**. Reactivate it to
change them.

## Set one course registration's messaging settings

A course registration has one setting, **Learners can message others on their course**. This
example opens it for the cohort's Warehouse Induction registration.

11. On the cohort's page, select the **Courses** tab. On the course's row, select **Messaging
    settings**.

    ![The cohort's Courses tab, with a row for each of its two courses. The Messaging settings button on the Warehouse Induction row is outlined.](../images/educator-set-who-learners-can-message-11.png)

    *As Oliver Grant: each course the cohort is registered for has its own row.*

12. The dialog's title names the course, such as **Messaging settings for Warehouse
    Induction**. Choose a **Current setting**, then select **Save**. This example chooses **Open**.

    ![The dialog Messaging settings for Warehouse Induction, with Default: Closed (platform default). The select, set to Open, is outlined.](../images/educator-set-who-learners-can-message-12.png)

    *As Oliver Grant: Cancel closes the dialog without saving.*

    On a phone: the dialog opens as a sheet from the bottom of the screen, with **Cancel** and
    **Save** at its foot.

    ![The messaging settings sheet on a phone. The select, set to Open, is outlined.](../images/educator-set-who-learners-can-message-12-phone.png)

    *As Oliver Grant, on a phone: the cross at the top right closes the sheet without saving.*

13. The dialog closes and **Messaging settings saved** appears.

    ![The cohort's Courses tab after saving. The toast Messaging settings saved is outlined.](../images/educator-set-who-learners-can-message-13.png)

    *As Oliver Grant: the row looks the same; the setting is inside the dialog.*

A learner registered on a course by themselves, not through a cohort, has the same **Messaging
settings** button. It is on the **Registration** card of the learner's course page.

## Set a learner's messaging settings

This example opens **Learners can message others in their cohort** for Lerato Molefe, who runs a
study group across both her cohorts.

14. In the sidebar, select **Learners**. On the **Learners** page, select the learner's name.
    When the learner is not on the first page of the list, type their name in **Search**. This
    example searches for Lerato.

    ![The Learners page with Lerato typed in Search, listing two learners. Lerato Molefe's name is outlined.](../images/educator-set-who-learners-can-message-14.png)

    *As Oliver Grant: Lerato is in both Spring Intake and Evening Class.*

    On a phone: each learner is a card. Select the learner's name at the top of their card.

    ![The Learners list on a phone, shown as cards. Lerato Molefe's name is outlined.](../images/educator-set-who-learners-can-message-14-phone.png)

    *As Oliver Grant, on a phone: scroll down the cards to find the learner, or search for them.*

15. The learner's page opens on its **Overview** tab. Select the **Settings** tab.

    ![Lerato Molefe's page on its Overview tab. The Settings tab is outlined.](../images/educator-set-who-learners-can-message-15.png)

    *As Oliver Grant: the tabs run from Overview to History.*

16. Scroll to the **Messaging settings** panel. For **Learners can message others in their
    cohort**, choose a **Current setting**. This example chooses **Open**.

    A learner in two cohorts can get a different default from each, so the default line lists
    them. Here Spring Intake is open and Evening Class is closed. **Open** on Lerato applies to
    both.

    ![Lerato's Messaging settings. Under others in their cohort, Default lists Spring Intake: Open (cohort) and Evening Class: Closed (platform default). The select, set to Open, is outlined.](../images/educator-set-who-learners-can-message-16.png)

    *As Oliver Grant: the course setting lists one default per course for the same reason.*

17. Select **Save**. **Messaging settings saved** appears.

## Result

Each save shows **Messaging settings saved**, and each select keeps the value you chose. In the
example, Your Brand's learners are offered their cohort admins, cohort viewers and senior
teaching assistants. Learners in Spring Intake can message each other and others on Warehouse
Induction. Lerato can message the learners in both her cohorts.

Each save is recorded in the **Audit log** as **Messaging settings changed**. A change to a
cohort, a learner or a registration also shows on the cohort's or learner's **History** tab.

## Related pages

- [About messaging settings](../reference/about-messaging-settings.md)
- [How to choose who learners can message](../admin/choose-who-learners-can-message.md)
- [How to start a conversation](../learner/start-a-conversation.md)
- [About educator roles](../reference/about-educator-roles.md)
- [Educator pages](index.md)
