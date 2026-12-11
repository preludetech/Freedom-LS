# Authentication

_Last updated: 2026-12-12_

## Summary

- Email is the sole login identifier — there are no usernames. Email verification is mandatory before login is permitted.
- Accounts are hardened with Argon2 hashing, brute-force lockout, login and signup rate limiting, email-enumeration prevention, and a 10-character minimum password.
- Each site has its own signup policy controlling whether self-registration is open and what is collected, including additional registration forms shown after verification. An anonymous course applicant who follows their emailed claim link also gets an account, even when self-registration is off.
- Every consent to a legal document is recorded in an append-only audit trail tied to the exact document version accepted.
- Scripts and other systems read a site's data through a read-only API, authenticated by per-site API keys rather than a login session.
- Multi-factor authentication is **not implemented**; see [roadmap](./roadmap.md).

## User Accounts

Users are scoped to a site, but an email address is unique across the whole installation: one address belongs to one account, on one site. See [multi-tenancy and isolation](./multi-tenancy-and-isolation.md).

Email is the login identifier; there are no username fields, and addresses are stored normalised. Every signed-in user, learner, educator or admin, has an account area that gathers their own settings on one Personal details page. First and last name are editable on Personal details and can be left blank there; the site's signup policy decides only whether signup asks for a name. Users can also upload, replace and remove a profile picture there. It shows wherever their avatar appears, in the header, in messaging and in the educator interface, and a user without one shows their initials. See [security and data handling](./security-and-data-handling.md) for how pictures are stored. The same page lists the user's email addresses, each with its own actions: make it primary, resend its verification email, or remove it (never the primary one). Adding an address sends a verification email, and the address stays unverified until its link is followed. The page also changes the password, asking for the current one, or sets one for a user who has none. The old email and change-password page addresses redirect there.

## Registration

**Email verification is mandatory.** A user cannot log in until they follow the verification link sent to their address. Following it logs them in immediately when they open it in the browser they signed up in; otherwise they log in as usual afterwards. An expired link offers to send a fresh one. A link for an address that is already verified, or a broken link, says so and points the person to sign in.

**Accounts created by claiming an application.** An anonymous visitor can [apply to a course](./learner-experience.md#applying-to-a-course) before having an account. The claim link is emailed as soon as they give their details, before they submit, so an account can come into being for someone who has not yet submitted anything. Following the link, whether the application is still a draft or already submitted, creates an account with a verified email and no password, signs them in, returns them to their application, and sends them on to set a password. This works even when the site's signup policy has self-registration turned off, since the link proves they own the address, and the terms and privacy versions they accepted when applying are recorded as consent. If an account with that email already exists on the same site, the link attaches the application to it and signs that person in. An account that has already verified the address keeps its profile and password. An account that never verified it, whether a signup nobody confirmed or an account an operator created by hand, has the address verified by the claim and its password revoked, and the claimant chooses a new one: whoever set that password never proved they owned the mailbox, and the claimant has just done so. A verified account with no usable password, because an earlier claim never reached the set-password page, is also sent to choose one. An account on a different site is never attached.

**Per-site signup policy.** Each site can define its own policy controlling whether self-registration is open at all, whether a name is required at signup, whether terms must be accepted before registration completes, and which additional registration forms to present after email verification. A site without its own policy falls back to the installation-wide defaults `ALLOW_SIGN_UPS`, `REQUIRE_NAME`, and `REQUIRE_TERMS_ACCEPTANCE`.

**Additional registration forms.** A deployment can insert its own form steps into the registration flow — for example to collect information specific to its programme. Until a user has completed every required form, they are redirected to the completion step before they can reach any other page.

**Intended destination is preserved.** A destination requested before login survives the whole signup flow, including the additional-form steps, so the user lands where they meant to go. Every such destination is validated as a same-host path before use, and off-host values are discarded in favour of the default post-login redirect. This is what makes the browse-first, log-in-at-commitment flow in [learner experience](./learner-experience.md) work.

## Legal Consent Audit Trail

Consent to a legal document is recorded as an **append-only** record. Each record ties a user to a specific document type (terms or privacy), the version string from the document, and the exact git blob hash of the committed document version they accepted — plus the timestamp, the client IP address at the time, and how consent was given. Recording the git hash is what makes the trail tamper-evident: the record points at one immutable version of the text, not at "the terms" in general.

Append-only is enforced in two layers: updating an existing record raises an error, and the admin registers these records as fully read-only — no add, change, or delete. Direct bulk database updates bypass the first layer, which is why the read-only admin is the second.

This is the canonical description of the consent trail; other docs link here. How legal documents are authored and versioned is covered in [content editing workflow](./content-editing-workflow.md).

## Security Hardening

**Password hashing.** Argon2 is the primary hasher; older algorithms are retained only so existing passwords can be migrated on next login.

**Password strength.** At registration and password change, passwords must be at least 10 characters and are rejected if numeric-only, on the common-password list, or too similar to the user's own details.

**Showing a typed password.** Every password field, on sign-in, signup, password reset, setting or changing a password, confirming a sensitive action and the admin login, has a button that shows what was typed and hides it again. The field is always hidden again when its form is submitted.

**Brute-force lockout.** Five failed login attempts trigger a one-hour lockout, which resets on a successful login. Two rules apply independently. The first counts failures from one address against one account together, so it catches an ordinary guessing attempt quickly while leaving a shared office address or NAT gateway unaffected by one person's mistakes. The second counts failures against one account from anywhere, which is what stops an attacker who rotates addresses to stay under the first rule. Someone who hits the lockout sees a branded page explaining the pause and pointing them to password reset, rather than a bare error.

**Login failure rate limiting.** A shorter-lived limit sits above the lockout on the login form, capping failed attempts to about ten a minute from one address and about five within a few minutes against one account — enough to blunt both password spraying and a distributed attack on a single account, without shutting anyone out for the hour the lockout does. Unlike the lockout, it guards the ordinary login form only; the Django admin login has the lockout and nothing above it, which is why the lockout's second rule matters — it is the only cap that applies there.

**Signup rate limiting.** Signups are capped per minute, per IP address. Anonymous course applications are limited per IP address and per email, claim emails per email, and application form uploads per form sitting.

**Signup honeypot.** The signup form carries a text field that people never see and bots fill in. A filled field rejects the signup with a message asking the person to type their details by hand, and logs a warning with the site and client IP. The field is hidden with `display:none` and given a name no browser or password manager autofills, so autofill doesn't trip it for real people.

**Email-enumeration prevention.** Responses do not distinguish "email not registered" from "password incorrect", so the login and reset flows cannot be used to discover which addresses have accounts. A failed login also prompts the visitor to [create an account](./learner-experience.md#deferred-login-intent-completion), and that prompt is the same whatever email was typed, so it gives nothing away. The anonymous application step responds the same way whether or not the email is registered.

Development settings deliberately relax exactly two of these: the password validators are emptied (the sign-up form then falls back to a six-character minimum) and the signup/login rate limits are switched off. Both are active in production. The brute-force lockout is not relaxed — it applies in development too. See [security and data handling](./security-and-data-handling.md).

## Sessions

Users authenticate with standard session cookies. A successful password reset logs the user in immediately.

## Registration Webhook

A successful new registration, including an account created by claiming an application, fires a `user.signed_up` webhook carrying the user's id, email, and name. See [webhooks](./webhooks.md).

## API Client Authentication

Scripts and other systems authenticate to the read-only API under `/api/v1/` with an API key sent as a bearer token, rather than an email and password session. Staff issue and revoke keys in the [admin](./admin-interface.md#api-keys). A key works only on its own [site](./multi-tenancy-and-isolation.md#what-is-isolated), its API scopes limit which data it can read, and revoking it stops it working at once. The API lists a site's users, course applications with the applicants' answers, course registrations, course interest, and referral tracking data. How keys are stored and how their use is recorded is in [security and data handling](./security-and-data-handling.md).

## Multi-Factor Authentication

**Not implemented.** There is no TOTP, OTP, or hardware-key support in the codebase in any form, and it should not be presented as available. See [roadmap](./roadmap.md).
