---
kind: concept
audience:
  - learner
  - admin
source_files:
  - config/settings_base.py
  - freedom_ls/accounts/models.py
  - freedom_ls/accounts/forms.py
  - freedom_ls/accounts/allauth_account_adapter.py
  - freedom_ls/accounts/views.py
  - freedom_ls/accounts/templates/account/email_confirm.html
  - freedom_ls/accounts/templates/accounts/lockout.html
  - freedom_ls/accounts/templates/accounts/widgets/show_hide_password.html
  - freedom_ls/accounts/templates/account/email/unknown_account_message.txt
  - freedom_ls/accounts/templates/account/signup.html
  - freedom_ls/accounts/templates/account/login.html
  - freedom_ls/base/templates/partials/password_rules.html
captured: 66b3c1e3c
---

# About sign-in and passwords

Understand how people sign in, which passwords the learning system accepts, and what protects an
account from guessed passwords.

## Who this is for

- **Learner**: what to expect when you sign up, sign in or choose a password.
- **Administrator**: how accounts are protected, to answer a question about sign-in security.

## Your email address is your sign-in name

Everyone signs in with their own email address and password. There are no separate usernames.
Each email address belongs to one account only.

## Email confirmation comes first

A new account can't be used until its email address is confirmed. After signing up, the person
gets an email with a confirmation link. Signing in before confirming leads back to the **Verify Your
Email Address** page, and a new confirmation email is sent. See
[How to create an account](../learner/create-an-account.md).

A confirmation link that has expired opens a page saying so, with a **Send me a new link** button
that emails a fresh one. A link for an address that is already confirmed says so and offers
sign-in. A link that doesn't work, for example because it was copied incompletely, says so too;
signing in sends a fresh link if the address isn't confirmed yet.

## Password rules

A new password is checked when someone signs up, resets their password or changes it. Each rule
has its own message, shown in red above the password field:

| Rule | Message |
| --- | --- |
| At least 10 characters | **This password is too short. It must contain at least 10 characters.** |
| Not a commonly used password | **This password is too common.** |
| Not only numbers | **This password is entirely numeric.** |
| Not too like the account's own details, such as the email address | **The password is too similar to the email address.** |

The sign-up page and the **Change Password** page both list all four rules above the first password
field. The sign-up page shows one message at a time.

## Showing a password as you type

Every password field has an eye button at its right end: on the **Log in** and sign-up pages,
when resetting, setting or changing a password, when confirming your password before a sensitive
change, and on the administration login. Select it to see what you typed, and select it again to
hide it. A shown password is hidden again when the form is sent.

## Passwords are stored hashed

The learning system never stores a password as typed. It stores a one-way hash made with Argon2.
Nobody can read a password back, staff included. A person who forgets their password chooses a
new one: see [How to reset a password](../learner/reset-a-password.md).

## Sign-in messages give nothing away

When a sign-in fails, the message is the same whether the email address has no account or the
password is wrong: **The email address and/or password you specified are not correct.** The page
also offers **Create an account**, for anyone who is new.

![The Log in page with the message The email address and/or password you specified are not correct. outlined, above the New here? box.](../images/reference-about-sign-in-and-passwords-01.png)

*As Learner: a failed sign-in. An address with no account gets the same page.*

The **Password Reset** page also answers the same way for every address: **We have sent you an
email.** An address with an account gets a reset link. An address with no account gets an email
saying that no account exists for it on the site, and that the person can create one.

## Repeated failed sign-ins pause the account

Five failed sign-ins on one account within an hour pause sign-in to that account for about an
hour. The pause holds on every device and network, and the right password doesn't lift it. A
successful sign-in before the fifth failure sets the count back to zero. Other accounts are not
affected.

During the pause, every sign-in to the account shows **Too many sign-in attempts**. The page offers
**Back to sign in**, and a link to reset the password. The new password works once the pause
lifts.

![The Too many sign-in attempts page, saying sign-in for this account is paused for about 1 hour, with a Back to sign in button and a reset link.](../images/reference-about-sign-in-and-passwords-02.png)

*As Learner: the page shown during the pause.*

Failed sign-ins are also slowed down in the short term. After five failures for one email
address within five minutes, or ten failures from one network address within a minute, the
**Log in** page shows **Too many failed login attempts. Try again later.**

## Related pages

- [How to create an account](../learner/create-an-account.md)
- [How to reset a password](../learner/reset-a-password.md)
- [About record retention](about-record-retention.md)
