# Roadmap

_Last updated: 2026-12-22_

## Summary

- This is the canonical home for features that are planned, partially built, or not started. The other product docs link here rather than restating half-built status.
- **Half-built:** course applications (apply flow, authored application form, and application states with withdraw and re-apply built; reviewer workflow not built), role-based access control (organisation and cohort roles are managed in the educator interface; site admin is still assigned by a developer), notifications (in-app bell and notification centre built, off by default; email and most events not built), direct messaging (one-to-one conversations built, off by default; moderation, email, real-time delivery, group messaging and help requests from the course player not built), xAPI (non-functional stub), site-aware user groups (drafted, disabled), registration rules (HR attributes and rules that register learners or recommend a course to them built; an edit screen for a learner's attributes, educator-interface screens for the lists and rules, and CSV import not built).
- **Not built:** 2FA/MFA, educator-interface management of the deadline policy, notify-on-launch for coming-soon courses, per-request access-controlled media downloads, automatic expiry of training records and accounts, subject-access and portability tooling, the deliberately deferred organisation capabilities, and the deliberately deferred cohort report capabilities.
- How shipped features are used is in the [user manual](../user_manual/index.md); this doc covers only what is incomplete.

## Organisation Deferrals

**Status: Not built — deliberate deferrals for this release.**

Organisations shipped as a grouping layer between a site and its cohorts and registrations; see [multi-tenancy and isolation](./multi-tenancy-and-isolation.md#organisations) for what an organisation is and where the isolation boundary actually sits. Several capabilities were deliberately left out rather than overlooked:

- **No delete or merge** — an organisation cannot be removed or combined with another once created, and a learner's association with one can only be deactivated, never deleted.
- **No nested organisations** — the structure is flat, with no parent/child relationship.
- **Bulk and CSV tools are learner-only** — learners can be added to an organisation by CSV import, and deactivated or reactivated in bulk, but an import cannot update existing learners' details, create cohorts or map columns, and there is no bulk delete or bulk cohort move.
- **No cross-organisation view** — nothing shows one person's associations across every organisation they study with, though a person can hold several.
- **No notification when a learner is deactivated** — neither the learner nor anyone else is told, even though courses held through that organisation stop opening for them.
- **No per-organisation domain, subdomain, colours, or theme**, and no organisation branding in emails or certificates.
- **The organisation switcher has no search, recents, or favourites** — it is a flat list.

## Course Applications

**Status: Access type, apply flow, authored application form, and application states built; reviewer workflow not built.**

A course can be configured as free or application-gated. A learner browsing an application-gated course sees an "Apply now" prompt; confirming creates an application. Where the course names an application form, the applicant works through it, including a file-upload question if the form has one, before reaching the status page; a gated course with no form goes straight to the status page. The status page shows the application's state: the applicant can withdraw an open application, reads the reviewer's message if it is rejected, and can apply again after a rejected or withdrawn one. Staff with view permission read submitted answers and download uploaded files in the Django admin. See [configuration and extension](./configuration-and-extension.md) for the access backend.

What remains missing:

- **Review and approval** — there are no reviewer roles or permissions, no inbox, and no admin or educator review screen, so nobody can approve or reject an application through the product yet. Also not built: requesting changes or reopening the form, registering the applicant on approval, email about decisions, webhooks for application events, and undoing a decision or a withdrawal.
- **Malware scanning of uploaded files** — an upload's real type and size are checked and images are re-encoded, but nothing inspects the contents for a malicious payload; a reviewer downloads what was submitted, unmodified in the case of a PDF. This is a deliberate, tracked deferral; see [security and data handling](./security-and-data-handling.md#applicant-uploads-built).
- **A retention or expiry policy for uploaded files** — see [data retention](#data-retention-deletion-and-subject-rights).
- **Some question-authoring options** — a page, question or content block can be shown only when an earlier choice answer matches, but only on a single condition: several conditions cannot be combined, and conditions on a non-choice answer or on a numeric or text comparison are not supported. There is no boolean question type and no per-question upload limit.

The review workflow attaches to seams already in place; it will not require rearchitecting the access backend, the apply flow, or the form.

## Registration Rules

**Status: HR attributes and rules that register learners or recommend courses built; educator-interface screens and CSV import not built.**

Registration rules let an organisation register learners automatically, for example "everyone with job title Driver is registered for Road Safety". Both parts are built, as optional apps: HR attributes record each learner's job title, department, location and start dates, and registration rules register matching learners and retract them when they stop matching, or recommend a course to them instead. A learner who has started the course is never retracted. The attribute lists and the rules are managed in the Django admin. Each organisation has a registration rules switch, off by default, that decides whether its rules act and is [set in the educator interface](../user_manual/educator/turn-registration-rules-on-or-off.md).

Not built:

- **An edit screen for a learner's attributes** — a learner's job title, department, location and start dates cannot be edited anywhere. A follow-up feature will add one to the educator interface.
- **Educator-interface screens** for the attribute lists and the rules; both are Django admin only. A registration's source is not shown in the educator interface, and no admin page shows which rule made a registration.
- **CSV import** of attributes.
- **A wider rule language**: only attribute matching exists; there are no other rule kinds, no rules that register cohorts, no exclusion conditions, and no "or" across attributes.
- **Rule administration extras**: no bulk enable or disable and no periodic reconcile job.

Not planned: syncing attributes from SSO or SCIM, line managers, relative due dates, recertification, and organisation-defined custom attributes.

## Course Visibility & Express Interest

**Status: Visibility and the express-interest waitlist are built; notify-on-launch and auto-enrolment are not.**

Courses can be published, coming soon, or hidden, enforced consistently across every access backend, with an express-interest waitlist for coming-soon courses and an educator-facing demand view.

Not built:

- **Notify-on-launch** — when a coming-soon course is published, interested learners receive no notification. Expressing interest only records the interest; FLS's [in-app notifications](#notification-system) have no course-launch event, and there is no email to send instead. The coming-soon copy sets a soft "we'll let you know" expectation that nothing currently fulfils — a deferred dependency, not something learners can rely on today.
- **Auto-enrolment on launch** — interested learners are not registered automatically when a course launches; they must return and enrol or apply as normal.

## Notification System

**Status: In-app notifications built; delivery and most events not built.**

FLS has an in-app bell and notification centre, off by default. Notifications are raised when a learner is registered for a course by someone else, when staff restart a learner's course, when a background bulk action finishes, when a deadline is approaching, due today or missed, when staff extend a deadline or revoke an extension, and when a course is paused or resumed. [Direct messages](../user_manual/reference/about-messaging-settings.md) do not; the Messages button's unread count is their signal. Still missing: email or any other delivery channel, notification preferences, digests, and notifications for course launch, removal from an organisation, and cohort events. Beyond the bell, FLS sends only the transactional emails for verification and password reset.

## Direct Messaging

**Status: One-to-one messaging built; moderation, email and real-time delivery not built.**

Educators and learners can exchange one-to-one messages where the site's messaging policy allows it; see [messaging](../user_manual/reference/about-messaging-settings.md) for what is built. Not built:

- **Reporting and blocking** — nobody can report a message or block a user, and there is no moderation queue for site admins. Planned.
- **Email about messages** — a new message shows only in the Messages button's unread count. Email delivery, preferences and digests are planned together with notification email.
- **Push delivery** — the inbox and open threads update by polling. Optional real-time push is planned, off by default.
- **Group, broadcast and cohort-wide messaging** — conversations are between two people only. Not planned in the current effort.
- **Help requests from the course player** — a learner cannot ask for help about specific content into a shared queue that educators pick up. Planned.
- **Attachments, editing and deleting messages, typing and presence indicators** — not built.

## Two-Factor Authentication (2FA / MFA)

**Status: Not built.**

No 2FA or MFA code exists in any form — no MFA app, no one-time-password integration, no related models, views, or settings. It should not be presented as available.

## Role-Based Access Control (RBAC)

**Status: Organisation and cohort roles are managed in the educator interface, and role changes are logged; site admin is not managed there.**

Role assignments decide who can use the educator interface and who can generate or download a cohort report; the roles and what each allows are in [educator interface](../user_manual/reference/about-educator-roles.md). An organisation admin adds, deactivates and reactivates the organisation's staff, and assigns and deactivates their roles, from the educator interface. Role definitions also exist for a system administrator, learner and observer, but grant nothing yet. What is missing:

- **Site admin is assigned by a developer.** Neither the educator interface nor the Django admin can grant or remove it.
- **No notification** tells a person that a role was granted or removed.
- **The audit log does not record logins or history before it started.** Role changes, including system administrator roles, are recorded, as are Django admin edits and registration-rule changes. Admins not built on FLS's site-aware bases, such as a third-party admin, are not covered, and there is no backfill of earlier history. See [educator interface](../user_manual/reference/about-audit-log-entries.md) for what is and is not recorded.

## Per-Request Media Access Control

**Status: Not built.**

When object storage is configured, course files are private and served through time-limited signed links, so they are not publicly discoverable. But FLS does not re-check a learner's authorisation at the moment a file is fetched — a signed link works for anyone holding it until it expires. Routing every download through the same access check that governs course pages is the stronger control and is not yet built. See [security and data handling](./security-and-data-handling.md).

## Data Retention, Deletion, and Subject Rights

**Status: Built in part.**

A superuser can erase a person with a force delete, and some operational records are deleted on a schedule. There is no automatic expiry of training records or accounts, no subject-access-request tooling and no portability export. There is also no incident-response runbook or automated alerting for data events. All of this is operator responsibility today — see [security and data handling](./security-and-data-handling.md).

Generated [cohort reports](../user_manual/educator/open-a-cohort-report.md) are a concrete instance of the same gap: the PDFs hold real learner names and quiz scores and are kept until their cohort is deleted, which removes the stored files too. What is missing is automatic expiry, and any way to delete a single report.

Files an applicant uploads to an application form are the same gap in miniature: they are kept until deleted by hand, and go only when an operator force deletes the applicant's account or erases an anonymous applicant. See [Course Applications](#course-applications).

## xAPI / Tin Can Tracking

**Status: Non-functional stub.**

An xAPI app directory exists but its model code is entirely commented out, and the app is not installed or connected to anything. xAPI is not a current capability. There is also no structured export of scores beyond the read-only [API](../api.md)'s course progress.

## Site-Aware User Groups

**Status: Drafted, disabled.**

A site-scoped equivalent of Django's groups is written but commented out, so group-based permissions across sites are unavailable. Permissions are granted per user via per-object grants. See [multi-tenancy and isolation](./multi-tenancy-and-isolation.md).

## Educator Interface Gaps

**Status: Several controls are one at a time or not in the educator interface.**

The [deadline policy](#deadlines) is still set by an administrator in the Django admin; see [admin interface](../user_manual/admin/set-a-deadline-policy.md). Also not built:

- **More bulk operations** — moving learners between cohorts, restarting courses, pausing courses, giving extra quiz attempts, and any bulk action on staff.
- **Undoing a course restart**, or letting a learner restart a course themselves.
- **Appeals and wider mark moderation** — a mark changes one question in one attempt at a time, and a learner cannot appeal a mark from FLS.
- **Screen reader testing** — names, announcements and keyboard flow are checked in a browser, but no screen reader has been run through the screens.
- **Dark mode** — neither theme has one.

## Signup Attribution

**Status: Capture, admin lists, CSV export and API built; the rest not built.**

Not built: a consent gate for the tracking cookie, a per-site switch, bot filtering of the daily tally, a dashboard or conversion-rate view, QR image generation for referral codes, and any partner-facing view or payout calculation. The privacy decisions an operator must make first are in [security and data handling](./security-and-data-handling.md#signup-attribution-and-referral-links).

## Deadlines

**Status: Due dates, course time limits, the overdue mark, an administrator-set consequence policy, deadline overrides, staff pausing and extending, learner self-pause and in-app deadline reminders are built; email reminders, extension requests and managing the policy in the educator interface are not available.**

Authors can give topics and forms a due date and courses a time limit. Educators can override them for a cohort or a learner, extend them, and pause a learner's course; see [educator interface](../user_manual/educator/change-a-learners-deadlines.md). Administrators set a deadline policy in the Django admin that can switch the Missed deadline mark off, close incomplete items after a grace window, and end course access once the time limit and a grace window have passed; see [admin interface](../user_manual/admin/set-a-deadline-policy.md). Closing and ending are off by default. Where the policy allows it, a learner can pause and resume their own course, within limits on how often and how long. Not built:

- **Reminder delivery beyond the bell** — reminders are in-app only. There is no email, digest, quiet hours or repeat reminder, and educators get no needs-attention list of overdue learners.
- **Extension requests** — learners cannot ask for an extension from FLS.
- **Policy in the educator interface** — the policy is managed in the Django admin only; see [Educator Interface Gaps](#educator-interface-gaps).
- **Overdue, closed and ended in educator views** — the "needs attention" lists and [cohort reports](../user_manual/educator/open-a-cohort-report.md) do not flag these learners.

## Enforcing Content Security Policy

**Status: Report-only.**

A Content Security Policy is configured but runs in report-only mode. Switching it to enforcing requires first removing the inline script and style usage the current templates depend on. See [security and data handling](./security-and-data-handling.md).

## Completion Certificates

**Status: Not built.**

Completing a course produces a finish page but no certificate or downloadable completion evidence.

## Cohort Report Deferrals

**Status: Not built — deliberate deferrals.**

The [cohort report](../user_manual/educator/open-a-cohort-report.md) itself is built and shipped. Several capabilities around it were deliberately left out of this release rather than overlooked.

**No scheduled or emailed delivery.** A report is only ever produced on demand, by a staff member with the right role generating it from a cohort's Report tab in the educator interface, and whoever wants it must return there to download it. There is no recurring generation and no notification when one finishes.

**No control over the platform's attribution mark.** A report carries a small "Powered by" mark naming the site on its cover and in every footer, alongside the organisation's own brand, and there is no setting to remove it. A deployment cannot produce a fully white-labelled report today.

**No organisation descriptor or strapline field.** An organisation's identity on the report is its name and logo only. There is no field for a second line such as an accreditation number or tagline, which a regulated training provider would want; a project needing one must fork.

**At-risk rules are not configurable.** The rules the report flags learners against are a fixed list in code, with no setting to add, remove, reorder, or retune a threshold. A project needing its own rule must fork. A future release moves rule selection and thresholds into the database, replacing the fixed list; until then this is the extension point to ask about. See [configuration and extension](./configuration-and-extension.md).
