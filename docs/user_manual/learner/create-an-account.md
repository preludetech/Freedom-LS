---
flow: create-an-account
audience: learner
url_paths:
  - /
  - /accounts/signup/
  - /accounts/confirm-email/
  - /accounts/confirm-email/<id>/
source_files:
  - config/settings_base.py
  - freedom_ls/accounts/models.py
  - freedom_ls/accounts/forms.py
  - freedom_ls/accounts/allauth_account_adapter.py
  - freedom_ls/accounts/utils.py
  - freedom_ls/accounts/templates/account/signup.html
  - freedom_ls/base/templates/partials/password_rules.html
  - freedom_ls/accounts/templates/account/login.html
  - freedom_ls/base/templates/allauth/layouts/base.html
  - freedom_ls/learner_interface/templates/learner_interface/dashboard.html
captured: 4a6d767e7
---

# How to create an account

Sign up with your email address and a password, confirm your email, and reach your dashboard.
At the end you have an account you can sign in with, and your dashboard lists the courses you
can open. This example signs up Sam Taylor.

## Who this is for

Learner.

## Before you start

You need an email address that you can open. You sign in with it, and the learning system sends
a confirmation link to it.

## Choosing a password

The sign-up page lists the password rules, and the learning system checks your password when you
create your account. It refuses a password that:

- has fewer than 10 characters
- is on a list of commonly used passwords
- is made only of numbers
- is too like your email address

[About sign-in and passwords](../reference/about-sign-in-and-passwords.md) lists the message for
each rule.

## Steps

1. At the top of any page, select **Sign up**.

   ![The home page with the Sign up link outlined at the top right, beside Login.](../images/learner-create-an-account-01.png)

   *As Learner: Sign up is at the top right when you are not signed in.*

2. On the **Create an account** page, fill in your email address, your first name, your last name,
   and your password twice. The rules for a password are listed above the first **Password** field. If the page shows **I accept the Terms and Conditions** and **I accept
   the Privacy Policy**, tick both: you can't create an account without them. Each label links to
   the document. To check what you typed in a password field, select the eye button at its right
   end, and select it again to hide the password. Then select **Create account**.

   ![The Create an account form filled in, with the password rules above the Password field and the Create account button outlined.](../images/learner-create-an-account-02.png)

   *As Learner: the form with every field filled in. Your first name is required.*

3. If your password breaks a rule, the page opens again with a red message above the **Password**
   field, and both password fields are empty. Choose a password that keeps the rules, type it
   twice, and select **Create account** again. Only the first broken rule is shown, so a second
   message can appear when you try again.

   ![The Create an account form with the red message This password is too short. It must contain at least 10 characters. outlined.](../images/learner-create-an-account-03.png)

   *As Learner: this example's password had 9 characters.*

4. The **Verify Your Email Address** page opens, and the learning system sends you an email. You
   can't sign in until you confirm your email address. If you try, you come back to this page and
   another email is sent.

   ![The Verify Your Email Address page, saying an email has been sent to you for verification.](../images/learner-create-an-account-04.png)

   *As Learner: the page tells you to look for the email, and to check your spam folder.*

5. Open the email, titled **Confirm your email address**, and select **Confirm Email Address**.

   ![The confirmation email greeting Sam, with the Confirm Email Address button outlined.](../images/learner-create-an-account-05.png)

   *As Learner: the email also carries the link as text, to copy into your browser.*

6. On the **Confirm Email Address** page, check that the email address shown is yours, and select
   **Confirm**.

   ![The Confirm Email Address page naming sam.taylor@yourbrand.test, with the Confirm button outlined.](../images/learner-create-an-account-06.png)

   *As Learner: the page names the address you are confirming.*

## Result

Your dashboard opens, and your initials show at the top right. You are signed in when you open the
confirmation link in the same browser you signed up in. Otherwise, select **Login** and sign in
with your email address and password.

![The dashboard welcoming Sam, with the user menu ST at the top right.](../images/learner-create-an-account-07.png)

*As Learner: the dashboard after confirming. It lists courses you can open.*

## Related pages

- [How to reset a password](reset-a-password.md)
- [How to open a course](open-a-course.md)
- [How to read a course's details page](read-a-course-details-page.md)
- [About sign-in and passwords](../reference/about-sign-in-and-passwords.md)
