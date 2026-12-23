---
flow: turn-registration-rules-on-or-off
audience: educator
url_paths:
  - /educator/organisations/<id>/dashboard
  - /educator/organisations/<id>/organisation-settings
  - /educator/organisations/<id>/organisation-settings/__tabs/settings
source_files:
  - freedom_ls/educator_interface/panels/organisation_settings/config.py
  - freedom_ls/educator_interface/panels/organisation_settings/instance_view.py
  - freedom_ls/educator_interface/panels/organisation_settings/actions.py
  - freedom_ls/educator_interface/contributions.py
  - freedom_ls/hr_attributes/educator_panels.py
  - freedom_ls/hr_attributes/forms.py
  - freedom_ls/hr_attributes/models.py
  - freedom_ls/registration_rules/evaluation.py
  - freedom_ls/registration_rules/signals.py
  - freedom_ls/audit_log/actions.py
  - freedom_ls/role_based_permissions/roles.py
  - freedom_ls/learner_management/capabilities.py
  - freedom_ls/learner_management/queries.py
captured: 28c5997f9
---

# How to turn your organisation's registration rules on or off

Choose whether your organisation's registration rules act. A registration rule keeps every learner
who matches a job title, department or location registered on a course, or recommends the course
to them. This example signs in as Oliver Grant, the organisation admin at Your Brand, and turns the
rules on.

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
**Organisation settings** item. To get the role, see [How to give a staff role](give-a-staff-role.md).

## What the switch does

The switch is off until you turn it on. Your organisation's rules are written elsewhere, by an
administrator. This page only decides whether they act.

| State | What happens |
| --- | --- |
| Off | No rule registers or recommends anything for your organisation. Changes to a rule are held. |
| On | Every rule acts. Turning it on checks all of your organisation's learners against all of its rules. After that, a learner is checked again when they join, move or are deactivated, or when their job title, department or location changes. |

Rules run in the background, so registrations and recommendations can take a short while to
appear after you save.

Turning the switch off stops the rules acting. It does not undo what they have already done:
learners they registered stay registered, and their progress is kept.

## Steps

1. Open the educator **Dashboard** (see [How to navigate to the educator interface](navigate-to-the-educator-interface.md)).

2. In the sidebar, under **Administration**, select **Organisation settings**. The page opens on
   its **Profile** tab. Your organisation shows in the switcher at the top of the sidebar, with
   its logo.

   ![The educator Dashboard. Organisation settings, under Administration in the sidebar, is outlined. The Your Brand logo sits beside its name above the menu.](../images/educator-turn-registration-rules-on-or-off-02.png)

   *As Oliver Grant: Organisation settings is the last item in the sidebar.*

   On a phone: open the sidebar with the **Open navigation panel** button, three lines beside the
   page title. It opens as a panel from the bottom of the screen.

   ![The navigation panel open over the Dashboard on a phone. Organisation settings is outlined.](../images/educator-turn-registration-rules-on-or-off-02-phone.png)

   *As Oliver Grant, on a phone: the panel holds the same links as the sidebar.*

3. Select the **Settings** tab, beside **Profile**. The **Registration rules** panel is the first
   panel on it, above the messaging settings.

   ![The Organisation settings page on its Profile tab. The Settings tab is outlined.](../images/educator-turn-registration-rules-on-or-off-03.png)

   *As Oliver Grant: the tabs sit under the organisation's name.*

4. In the **Registration rules** panel, tick **Use registration rules**, then select **Save**. To
   turn the rules off, clear the box and save.

   ![The Registration rules panel with Use registration rules ticked. The checkbox and the Save button are outlined.](../images/educator-turn-registration-rules-on-or-off-04.png)

   *As Oliver Grant: the box is the only setting in the panel.*

5. Check the message **Registration rules saved** at the bottom right of the page. The box stays
   ticked.

   ![The Settings tab with Use registration rules ticked and the message Registration rules saved at the bottom right.](../images/educator-turn-registration-rules-on-or-off-05.png)

   *As Oliver Grant: the message confirms the switch is saved.*

## Result

Your organisation's registration rules now act, and the audit log shows who changed the switch and
when. [About audit log entries](../reference/about-audit-log-entries.md) lists the entry, **Organisation
settings changed**, which reads **Registration rules changed from Off to On**.

## Related pages

- [How to change your organisation's name, logos and bio](change-your-organisations-logos-and-bio.md)
- [How to set who learners can message](set-who-learners-can-message.md)
- [How to read the audit log](read-the-audit-log.md)
- [About educator roles](../reference/about-educator-roles.md)
- [Educator pages](index.md)
