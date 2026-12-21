# Freedom LS — Product Documentation

_Last updated: 2026-12-21_

High-level product documentation for evaluators, operators, and downstream integrators: what Freedom LS does and what can be configured. It is not developer or API reference. Step-by-step instructions for learners, educators, course authors and administrators are in the [user manual](../user_manual/index.md).

Each document labels its claims by actual state — built, operational (needs deployment configuration), or not yet built. Anything incomplete is collected in the [roadmap](./roadmap.md).

**Two things worth knowing up front:**

- **FLS is not certified** under ISO 27001 or any other framework. The target host (Vultr Johannesburg) is ISO/IEC 27001:2022 certified, which covers the physical and hypervisor layers only — the operator owns everything above. See [security and data handling](./security-and-data-handling.md).
- **FLS is never deployed standalone.** A production deployment is a downstream project that installs FLS as a submodule. See [deployment](./deployment.md).

## Product Features

| Doc | Description |
|---|---|
| [Content Editing Workflow](./content-editing-workflow.md) | Git-backed Markdown/YAML authoring of courses and articles, validated and loaded by a CLI command; a sanitising render pipeline; content widgets, including article and course cards; and version-tracked legal documents. No browser-based editor. |
| [Authentication](./authentication.md) | Email-only login with mandatory verification, per-site signup policy with optional extra registration forms, hardened password and lockout policy, and an append-only legal-consent audit trail. No MFA. |
| [Learner Experience](./learner-experience.md) | Public catalogue, course pages and article blog, personalised dashboard, self-enrolment or application, coming-soon and hidden course visibility with an express-interest waitlist, sequential unlock with resume, multi-page forms, quiz feedback, and deadlines. |
| [Learner Tracking](./learner-tracking.md) | Per-item completion, quiz attempts and scores, course progress percentage, and a resume pointer. Active time per topic only in courses that set a minimum learning time. No score export. |
| [Educator Interface](./educator-interface.md) | Single-page panel with a dashboard and cohort, learner, and course views, scoped to one organisation at a time. The dashboard and each cohort's Report tab show progress and the learners needing attention, and the Report tab generates a PDF to download. Cohorts can be created, edited, deactivated, reactivated, deleted when empty, and registered for courses; the Courses section is read-only and shows only what the organisation can see. Access follows four built-in roles — site admin, organisation admin, cohort admin and cohort viewer — and organisation admins add, deactivate and reactivate staff and assign and deactivate their roles from a Staff section; site admin is not assigned there. When messaging is turned on, educators message a learner from a Messages tab on the learner's page, where organisation and site admins can also read the learner's other educator conversations, with each read audited. Learners can be added to and removed from cohorts, registered for courses and deactivated, one at a time or in bulk across a selection of the list (including everything a filter matches), and imported from a CSV file. Site and organisation admins also see a History of who changed what on learner and cohort pages, and an organisation-wide Audit log; a cohort admin sees the History of the cohorts they administer. Staff with the permission change, extend and revoke deadlines and pause a course, for one learner, selected learners or a cohort (pauses are one learner at a time). |
| [Cohort Reports](./reports.md) | A per-cohort A4 PDF covering every course the cohort is registered for: a summary table per course, a detail section per learner, at-risk flags, and a cohort-wide analysis of which quiz questions caused the most trouble. Generated on demand from a cohort's Report tab in the educator interface and downloaded through a permission-checked link. No scheduling, no email, no retention policy. |
| [Admin Interface](./admin-interface.md) | Django admin enhanced with Unfold, a configurable admin path, read-only consent records, and a webhook test-send action. |
| [Webhooks](./webhooks.md) | Outbound events for registration, course registration, and course completion, with HMAC signing, encrypted per-site secrets, templated payloads, SSRF protection, retries, and a circuit breaker. |
| [Notifications](./notifications.md) | An in-app bell, badge and notification centre, off by default, telling a user when someone else registers them for a course; direct messages carry their own unread count instead. Projects can add their own notification categories. No email delivery, no preferences, no retention policy. |
| [Direct Messaging](./messaging.md) | One-to-one messages between users: a Messages button in the header with an unread count and recent conversations, and a messages page to read, reply and start conversations. A messaging policy decides who may message whom; learners may message their educators out of the box. Organisation and site admins can read learner-educator conversations, audited. Off by default. No group or broadcast messages, attachments, editing, reporting or email. |
| [Signup Attribution](./signup-attribution.md) | Where each signup came from: advert code, UTM parameters and ad-platform click identifiers frozen at first landing, a daily per-campaign tally of tracked arrivals for conversion rates, two read-only admin lists with CSV export, and the privacy questions an operator must settle before enabling it. No dashboard, no consent gate, no retention tooling. |
| [HR Attributes](./hr-attributes.md) | An optional app in which an administrator records each learner's job title, department, location and four start dates, chosen from per-organisation lists, plus an off-by-default per-organisation switch, set in the educator interface, that turns on [registration rules](./registration-rules.md). The lists are in the admin only: no educator-interface screens for them, no CSV import, no SSO/SCIM sync. |
| [Registration Rules](./registration-rules.md) | An optional app, requiring HR attributes, in which an administrator says "everyone in Finance in Cape Town is registered for Budgeting Basics": one rule per organisation and course, matching on job title, department, location and start-date windows, with a preview of who will be registered or retracted before any change applies, and a record on every registration a rule made. Admin only, and it needs the background worker running: no educator-interface screens, no rules that recommend instead of register, no CSV import. |
| [Referral Codes](./referral-codes.md) | Named short links an operator creates in the admin — one URL for a click, one for a printed QR symbol — redirecting to a page on the site, counting how often each is followed, and feeding the code into signup attribution as a first touch. No QR image generation, no dashboard, no automatic pruning of the visit log. |

## Security & Data

| Doc | Description |
|---|---|
| [Multi-Tenancy and Isolation](./multi-tenancy-and-isolation.md) | One installation, many sites. Every request's database queries are scoped automatically to the site matching its host; users, content, progress, cohorts, and webhooks are isolated between tenants. Organisations group cohorts and registrations within a site, without adding an isolation boundary. |
| [Security and Data Handling](./security-and-data-handling.md) | The reviewer document: development and runtime controls, personal data collected, encryption in transit and at rest, the gaps in incident response and data deletion, and the ISO 27001 shared-responsibility split. |

## Configuration and Deployment

| Doc | Description |
|---|---|
| [Configuration and Extension](./configuration-and-extension.md) | Branding, three-tier theming, two bundled themes and four icon sets, pluggable course-access backends, the host-project override model, and an opt-in conformance suite for verifying a downstream's wiring. |
| [Deployment](./deployment.md) | What FLS requires of any host: database-backed background tasks needing a worker process, object storage for media, health probes, stdout-only logging, and the system libraries cohort reports need to render. |

## Roadmap

| Doc | Description |
|---|---|
| [Roadmap](./roadmap.md) | Everything not yet complete: application review, notification delivery and events, MFA, RBAC wiring, per-request media access control, data-retention tooling, xAPI, and enforcing CSP. |
