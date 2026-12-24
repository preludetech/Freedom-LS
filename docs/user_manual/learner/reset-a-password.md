---
flow: reset-a-password
audience: learner
url_paths:
  - /
  - /accounts/login/
  - /accounts/password/reset/
  - /accounts/password/reset/done/
  - /accounts/password/reset/key/<id>/
source_files:
  - config/settings_base.py
  - freedom_ls/accounts/templates/account/login.html
  - freedom_ls/accounts/templates/account/password_reset_from_key.html
  - freedom_ls/base/templates/partials/password_rules.html
  - freedom_ls/base/templates/allauth/layouts/base.html
  - freedom_ls/accounts/templates/account/email/unknown_account_message.txt
  - freedom_ls/accounts/allauth_account_adapter.py
  - freedom_ls/learner_interface/templates/learner_interface/dashboard.html
captured: 4a6d767e7
---

# How to reset a password

Choose a new password when you have forgotten yours, through a link sent to your email address.
At the end you are signed in with the new password, and the old one no longer works. This
example resets the password of Rory Flynn.

## Who this is for

Learner.

## Steps

1. At the top of any page, select **Login**.

   ![The home page with the Login link outlined at the top right, beside Sign up.](../images/learner-reset-a-password-01.png)

   *As Learner: Login is at the top right when you are not signed in.*

2. On the **Log in** page, select **Forgot your password?** under the password field.

   ![The Log in form with the Forgot your password? link outlined.](../images/learner-reset-a-password-02.png)

   *As Learner: the link sits between the password and Remember Me.*

3. On the **Password Reset** page, type the email address you sign in with, and select **Reset My
   Password**.

   ![The Password Reset form with rory.flynn@yourbrand.test typed in and the Reset My Password button outlined.](../images/learner-reset-a-password-03.png)

   *As Learner: the page asks only for your email address.*

4. The page says an email has been sent. It says the same whatever address you typed, so nobody
   can use this page to find out who has an account.

   ![The Password Reset page saying We have sent you an email, and to check your spam folder.](../images/learner-reset-a-password-04.png)

   *As Learner: the page after the request.*

5. Open the email, titled **Reset your password**, and select **Reset Password**. If you didn't
   ask for a reset, ignore the email: your password stays the same.

   ![The reset email greeting Rory, with the Reset Password button outlined.](../images/learner-reset-a-password-05.png)

   *As Learner: the email also carries the link as text, to copy into your browser.*

6. On the **Change Password** page, type your new password twice, and select **Change Password**.
   The page lists the rules a new password must keep: it can't be too like your other personal
   information, it needs at least 10 characters, it can't be a commonly used password, and it
   can't be only numbers.

   ![The Change Password form listing the four password rules, with both fields filled in and the Change Password button outlined.](../images/learner-reset-a-password-06.png)

   *As Learner: the rules are listed above the first field.*

## Result

Your dashboard opens and you are signed in. Two messages confirm it: **Password successfully
changed.** and **Successfully signed in as** your email address. Your old password no longer
works. Your organisation's logo and name show on your course's card, here **Your Brand**.

![The dashboard with the messages Password successfully changed. and Successfully signed in as rory.flynn@yourbrand.test at the bottom right.](../images/learner-reset-a-password-07.png)

*As Learner: the dashboard straight after the reset.*

## Related pages

- [How to create an account](create-an-account.md)
- [How to open a course](open-a-course.md)
- [About sign-in and passwords](../reference/about-sign-in-and-passwords.md)
