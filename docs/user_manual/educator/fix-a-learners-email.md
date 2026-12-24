---
flow: fix-a-learners-email
audience: educator
url_paths:
  - /educator/organisations/<id>/dashboard
  - /educator/organisations/<id>/learners
  - /educator/organisations/<id>/learners/<id>
  - /educator/organisations/<id>/learners/<id>/__tabs/settings
source_files:
  - freedom_ls/educator_interface/panels/learner/instance_view.py
  - freedom_ls/educator_interface/panels/learner/panels.py
  - freedom_ls/educator_interface/panels/learner/actions.py
  - freedom_ls/educator_interface/panels/learner/data_tables.py
  - freedom_ls/educator_interface/forms.py
  - freedom_ls/educator_interface/templates/educator_interface/panels/learner_account.html
  - freedom_ls/learner_management/learner_actions.py
  - freedom_ls/learner_management/queries.py
  - freedom_ls/learner_management/capabilities.py
  - freedom_ls/accounts/account_setup.py
  - freedom_ls/role_based_permissions/roles.py
captured: f1606e5d3
---

# How to fix a learner's email

Correct the email address of a learner who has not set up their account yet, so their setup email
reaches them. This example signs in as Oliver Grant, an organisation administrator, and moves
Paul Ferreira to a new address at Your Brand.

## Who this is for

Educator.

## Who can do this

| Role | Can do this |
| --- | --- |
| Site admin | Yes, unless the account has system access |
| Organisation admin | Yes, unless the account is used elsewhere or has a staff role |
| Cohort admin | No |
| Cohort viewer | No |
| Organisation staff viewer | No |
| Organisation staff and roles viewer | No |
| Question bank viewer | No |
| Mark moderator | No |
| Content maintainer | No |

The table shows the standard roles.
[About educator roles](../reference/about-educator-roles.md#who-can-change-a-learners-name-and-email)
says what counts as used elsewhere, a staff role and system access.

## When you can change an email

You can change the email only until the learner sets up their account. A learner who has not done
so shows as **Pending**. Once they set it up, their email can no longer be changed here.

Changing the email does two things:

- A new setup email goes to the new address. Any setup link sent earlier stops working.
- The old address no longer belongs to the account. Nothing is sent to it.

The change is recorded in the **Audit log** as **Learner email changed**, with both addresses.

## Change the email

1. Open the educator **Dashboard** (see [How to navigate to the educator interface](navigate-to-the-educator-interface.md)).

2. In the sidebar, check that your learner's organisation is shown under **Organisation**. Its
   logo and name are where your own organisation appears. Then select **Learners**.

   ![The Your Brand Dashboard. Learners in the sidebar is outlined.](../images/educator-fix-a-learners-email-02.png)

   *As Oliver Grant: the sidebar lists the organisation's sections.*

   On a phone: select the **Open navigation panel** button, three lines beside the page title.
   Then select **Learners**.

   ![The navigation panel open on a phone, with Learners under Teaching outlined.](../images/educator-fix-a-learners-email-02-phone.png)

   *As Oliver Grant, on a phone: the panel shows the organisation and its sections.*

3. On the **Learners** page, type the learner's name in **Search**, then select their name. The
   **Learners** page lists each learner with their status, cohorts and courses.

   ![The Learners page searched for Paul. Paul Ferreira's name and email are outlined, and the row shows Pending.](../images/educator-fix-a-learners-email-03.png)

   *As Oliver Grant: Paul shows as Pending, so his account is not set up.*

   On a phone: each learner is a card. Select the name at the top of the card.

   ![The Learners list on a phone, with Paul Ferreira's name at the top of his card outlined.](../images/educator-fix-a-learners-email-03-phone.png)

   *As Oliver Grant, on a phone: the card shows the same details as the row.*

4. On the learner's page, select the **Settings** tab. The page opens on its **Overview** tab,
   with the email address under the learner's name.

   ![Paul Ferreira's page with a Pending badge and his email under his name. The Settings tab is outlined.](../images/educator-fix-a-learners-email-04.png)

   *As Oliver Grant: check the address under the name before you change it.*

5. In the **Account** card, select **Change email**. The card says
   **They have not set up their account yet**.

   ![The Settings tab. The Account card says the account is not set up. Its Change email button is outlined.](../images/educator-fix-a-learners-email-05.png)

   *As Oliver Grant: **Change email** sits between **Resend setup email** and **Deactivate**.*

6. In the dialog, replace the address in **Email**, then select **Change email**. This example
   types **p.ferreira@yourbrand.test**.

   ![The Change Paul Ferreira's email dialog with the new address typed. The Change email button is outlined.](../images/educator-fix-a-learners-email-06.png)

   *As Oliver Grant: the dialog starts with the current address filled in.*

   On a phone: the dialog opens as a sheet from the bottom of the screen.

   ![The Change Paul Ferreira's email sheet at the bottom of a phone screen, with Change email outlined.](../images/educator-fix-a-learners-email-06-phone.png)

   *As Oliver Grant, on a phone: the sheet says the same as the dialog.*

7. Check the new address under the learner's name. A message confirms
   **Email changed and setup email sent**.

   ![Paul Ferreira's page showing the new address under his name, outlined, and the confirmation message.](../images/educator-fix-a-learners-email-07.png)

   *As Oliver Grant: the page shows the new address straight away.*

The dialog refuses the address the learner already has. It also refuses an address that another
account uses, and asks you to enter a different one.

## When there is no Change email button

The **Account** card on the learner's **Settings** tab tells you why, or who to ask.

8. Open the learner's **Settings** tab, as in steps 2 to 4, and read the **Account** card. This
   example opens Amara Nkosi, who has already set up her account.

   ![Amara Nkosi's Settings tab. The Account card, outlined, offers Deactivate and no Change email.](../images/educator-fix-a-learners-email-08.png)

   *As Oliver Grant: a set-up account has no **Change email**.*

| The **Account** card says | What to do |
| --- | --- |
| **This account is also used elsewhere. Ask a site admin to change its name or email.** | Ask a site admin. |
| **This account has a staff role. Ask a site admin to change its email.** | Ask a site admin. |
| **This account has system access. Ask a site admin to change its name. Only a superuser can change its email.** | Ask a superuser. |
| **This account has system access. Only a superuser can change its email.** (a site admin reads this) | Ask a superuser. |
| None of these, and no **Change email** | The account is set up. The email can't be changed here. |

## Result

The learner's account has the new address, and a setup email is on its way to it. The learner
sets their password from that email, then signs in with the new address.

## Related pages

- [About educator roles](../reference/about-educator-roles.md)
- [About sign-in and passwords](../reference/about-sign-in-and-passwords.md)
- [About audit log entries](../reference/about-audit-log-entries.md)
- [How to deactivate a learner](deactivate-a-learner.md)
