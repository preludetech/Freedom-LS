# Security and Data Handling

## Educator interface authorisation

[Role assignments](../user_manual/reference/about-educator-roles.md) alone decide access, on the whole site, a whole organisation or a single cohort.

- Organisation and cohort roles count only while the person is an active staff member of that organisation (`freedom_ls/learner_management/capabilities.py`). Deactivating the staff member switches all of them off at once without deleting the roles. A superuser passes every capability check.
- Anything a role does not cover returns the same not-found response as a record that does not exist, so identifiers cannot be enumerated by guessing URLs. The one exception: someone whose role is switched off for want of a staff member record gets a 403 that says so (`refuse_role_without_staff_member` in `freedom_ls/educator_interface/scoping.py`).
- Every write action is checked against the role too.
- A new panel fails closed: `SectionConfigBase.authorise_instance` raises not-found and `has_capability` returns False until a config overrides them (`panel_framework/views.py`).
- The Content comments section lists and exports the comments on every course on the site, with their authors' names, so it opens only for content maintainers, site admins and superusers (`freedom_ls/educator_interface/panels/common/content_comment_access.py`).
- A learner's name and email live on their user account, which other organisations may share, so permission to change the learner is not enough in the educator interface. With that alone, a person changes the name only while the account is used nowhere outside the learner's organisation (a course application another organisation reviews counts, in any state), and the email only if the account also holds no staff role there. Otherwise it takes permission to change users on the whole site, and only a superuser changes the email of an account with system access. Check `may_edit_learner_name` or `may_change_learner_email` (`freedom_ls/learner_management/queries.py`) from any new surface. An email changes only until the account is set up, which the second function does not check; `change_learner_email` (`freedom_ls/learner_management/learner_actions.py`) enforces both.
- Which courses a viewer sees is under [organisations](./multi-tenancy-and-isolation.md#organisations).

Role changes are guarded. A person changes their own organisation or cohort role only where they could give that role to someone else, nobody changes their own site role, no role goes to an inactive user, an organisation admin assigns only within their own organisation, and the last organisation admin or site admin cannot be deactivated (`RefusalReason` in `freedom_ls/role_based_permissions/exceptions.py`). The Staff section applies these rules. It opens for organisation admins and site admins, read-only for the two staff viewer roles, and confirms any change that widens or removes access. Neither site admin nor the site-wide content maintainer role is assigned or deactivated there. Site admins and superusers grant and remove content maintainer in the Django admin (`freedom_ls/learner_management/admin.py`), which a site admin opens only with `is_staff`, set separately.

## Request and content protections

- **CSRF** covers every state-changing request, HTMX partials included. A refusal explains its cause, and an HTMX form retries once unless that could act as a different signed-in user or cannot help (`csrf_failure` in `freedom_ls/base/views.py`, `freedom_ls/base/static/base/js/alpine-components.js`).
- **Markdown sanitisation** is the control against stored XSS: all authored content passes a strict allowlist in a Rust-based sanitiser before rendering, and only permitted widget tags and their declared attributes survive (`MARKDOWN_ALLOWED_TAGS`).
- **Organisation logo uploads** are raster only, checked by decoded content, with SVG excluded and EXIF deliberately kept (`freedom_ls/organisations/validators.py`). That validator covers logos only. Course file assets come from the content repository and are not validated by it; re-encoding strips EXIF from the course images it applies to as a by-product of optimisation, and an image stored unchanged keeps its metadata.
- **Content repo clones**: anyone with change permission on a content repo can make the server fetch its clone URL, so `freedom_ls/content_engine/repo_clone.py` allows only HTTPS and, outside `DEBUG`, only public addresses, on every redirect. It connects to the address it checked, so DNS rebinding cannot get round it. The stored token goes only to the clone URL's own host, and changing that host without a new token removes it (`ContentRepoForm` in `freedom_ls/content_engine/admin.py`). Clone errors are replaced before they are raised, because the originals can hold the token and Sentry sends frame locals. A branch with links to files outside the repo is refused, so a committed link cannot publish a server file.
- **Content Security Policy is report-only**: `SECURE_CSP_REPORT_ONLY` in `config/settings_base.py` blocks nothing. It allows inline scripts and styles, which the HTMX and Alpine templates rely on, so enforcing it means refactoring those first.

## Passwords, lockout and signup

- Hashers (Argon2 first, older ones only to migrate on next login), password validators and lockout rules are `PASSWORD_HASHERS`, `AUTH_PASSWORD_VALIDATORS` and the `AXES_*` settings in `config/settings_base.py`. The lockout counts failures two ways, address and account together, and account alone from any address. The second is the only cap on the Django admin login, because `ACCOUNT_RATE_LIMITS` wraps the ordinary login form only.
- Email verification is mandatory before sign-in, signups are rate limited per address, a hidden honeypot field rejects bots, and login and password-reset responses do not reveal whether an address has an account.
- `config/settings_dev.py` switches off the signup and login rate limits, and empties the password validators under test runs only. The lockout is in the base settings, so development has it too.
- FLS has no two-factor authentication.

## Client IP address

`get_client_ip` in `freedom_ls/accounts/utils.py` is the only sanctioned way to derive a client IP (consent records, lockout, evidence trails). With `TRUSTED_PROXY_IP_HEADER` set, that one header is the source, taken whole and validated as an address, never a header a visitor can forge. Unset, it uses `REMOTE_ADDR`, which is right for a deployment with no proxy.

When the header is named but missing or malformed:

- sign-in, sign-up and password reset are refused with a page saying the site could not confirm its connection details;
- the emailed course-application claim link is refused the same way, before the application is attached to an account, and works once the header arrives;
- quiz declarations, course applications and referral visits are still recorded, with no IP (`get_client_ip_or_none`).

Production reads the header name from the `TRUSTED_CLIENT_IP_HEADER` environment variable, because it is a property of the edge; the default is the one a Cloudflare tunnel sets (`config/settings_prod.py`). Deployment checks report the `HTTP_`-prefixed form (`freedom_ls/accounts/checks.py`) and a disagreement with allauth's header setting (`freedom_ls/deployment/checks.py`). Trusting the header is safe only under the proxy preconditions in the [deployment security checklist](../deployment-security-checklist.md).

## Production settings a host must carry

FLS is never deployed standalone: the deployed artifact is a concrete project. `config/settings_prod.py` sets `X_FRAME_OPTIONS = "DENY"`, while `config/settings_base.py` sets `SAMEORIGIN` so development can frame local PDF previews (production serves those files from object storage on another origin). A concrete project that inherits only the base settings stays on `SAMEORIGIN`. The same applies to the other production-only headers and cookie flags in that file. Verify with `check --deploy` against the concrete project's own settings.

- Production sits behind a TLS-terminating proxy and trusts its forwarded scheme (`SECURE_PROXY_SSL_HEADER`). Without that the HTTPS redirect can loop and HSTS never takes effect.
- Start-up fails if `SECRET_KEY` is missing or empty, or `WEBHOOK_ENCRYPTION_SALT` is unset. Both check absence only; the deployment checks catch a weak key.
- HSTS duration, subdomains and preload come from environment variables and need a staged rollout, in [the checklist](../deployment-security-checklist.md) section 4.

## Encryption in transit

TLS terminates at the proxy or CDN edge. Database TLS defaults to *preferred* (plaintext if the server offers no TLS), which suits a PostgreSQL container on the same host. Use a mode that requires or verifies TLS for an external or managed database. On the same host the control that matters is not publishing the database port ([checklist](../deployment-security-checklist.md) section 5).

## Media files

With object storage, files are private and every link is a time-limited signed URL (see [storage](./deployment.md#storage)). **This is storage-layer privacy, not per-request access control**: FLS checks the learner before rendering a link to a course file, not when the file is fetched, so a signed link works for anyone holding it until it expires. Cohort reports, applicant uploads and form answer files are instead served through permission-checked views. Without object storage, media is served from local disk unsigned, which is for development only.

Profile pictures are re-encoded on upload, which drops location and other metadata (`freedom_ls/accounts/images.py`), live in private storage and load through signed links. Anyone on the site who sees the user's avatar sees the picture, and so does an anonymous visitor to their [public profile](#personal-data) while it is on. A signed link issued before switch-off works until it expires.

## Cohort reports

A [cohort progress report](../user_manual/educator/open-a-cohort-report.md) is a PDF holding real learner names, completion history and quiz scores, deliberately not anonymised because its audience is internal staff. It carries no quiz question detail.

- A report is never reachable by storage URL. Generating and downloading both require an educator role covering the cohort, checked on every request; staff status alone is refused.
- Downloads are attachments with caching suppressed, and each request and download is audited against the cohort.
- Reports go to the `REPORTS_STORAGE_ALIAS` storage with no fallback: an unconfigured alias fails at startup, and `check --deploy` fails one that lands in the wrong place or serves unsigned URLs (`freedom_ls/deployment/checks.py`).
- Deleting a cohort deletes its reports and stored PDFs. No screen deletes one report, and reports never expire.

## Quiz question detail

Questions, options and correct answers are what make an assessment valid. Only holders of the [Question bank viewer or Mark moderator](../user_manual/reference/about-educator-roles.md) role in the organisation, or of the content maintainer role on the whole site, see them; organisation admin, site admin and cohort educator do not open them. A superuser sees them and is logged like anyone else. Organisation admins and site admins grant and remove the first two, and [site admins the third](#educator-interface-authorisation); each change is audited.

- A view in a course quiz preview, the quiz confusions on a cohort's Report tab or an attempt review writes an audit entry in the viewer's organisation, or one with no organisation when the previewed course is not available to it. Call `record_question_view` in `freedom_ls/learner_management/capabilities.py` from any new surface.
- A comment on a quiz may quote question detail, so its text is withheld from a site admin who is not also a content maintainer. Reading it in the Content comments section or its CSV export is **not** recorded as a view of question detail.
- The Django admin shows no quiz answers to anyone, and cohort report PDFs carry no question detail, so neither is a way round the roles.
- Answers to surveys and other non-quiz forms need one of the same three roles in the educator interface, and each view is audited. Files uploaded with them download through a view that checks the learner permission and the role on every request and records each download. **The Django admin does show these answers and files** to staff with the view permissions, and records nothing.
- The trail covers the educator interface only, not shell, API or database access. Cohort report PDFs generated before question detail was restricted may still hold it, and reading them is not logged.

## Applicant uploads

An application form can ask for a document, typically an ID scan or certificate.

- The file is never reachable by storage URL. The applicant's download and a staff user's admin download are permission-checked on every request, served as an uncached attachment.
- Granting the admin view permissions on applications, answers or files grants access to applicants' personal data. Applications are read-only for everyone, superusers included.
- Answers never appear in a cohort report or an educator's view of a learner.
- Allowed types, size cap, content-based type detection and the pixel limit are in `freedom_ls/form_engine/uploads.py`. Accepted images are re-encoded, which strips EXIF including GPS. **A PDF is stored exactly as uploaded, and FLS does no malware or content scanning** of either kind, so a reviewer downloads exactly what was attached.
- Removing a file, force deleting the applicant's account and erasing an anonymous applicant all remove the stored object as well as the row.

## Anonymous course applications

A visitor can apply before having an account, so FLS holds their name, email, consent evidence, answers and files with no user owning them. The data is site-scoped and reachable only from the browser session that created it; once claimed by email, only the signed-in owner reaches it. It stays until an operator erases it. Deleting the course or application takes an unclaimed applicant's sitting, answers and uploads with it.

- The details step answers the same whether or not the email is registered.
- The claim link is signed, expires, works once and acts only on a confirming POST, so a mail scanner opening it changes nothing.
- Details submissions, claim emails and uploads are rate limited (`ACCOUNT_RATE_LIMITS`); there is no CAPTCHA.
- Claiming creates an account, or attaches to an existing one on the same site, even where self-registration is off. **If that account never verified the address, its password is revoked** and the claimant sets a new one, because whoever set it never proved they owned the mailbox (`freedom_ls/course_applications/claims.py`).
- The admin flags an application unverified until claimed. An applicant can correct their address before claiming, so match an erasure request against the current address.

## API access

The [API](../api.md) is read-only, for scripts: no write endpoints and no per-user sign-in. A key works only on its own site ([how isolation works](./multi-tenancy-and-isolation.md#how-isolation-works)).

- Only a hash of a key is stored and its full text is shown once. Scopes (`freedom_ls/api/scopes.py`) limit what it reads; it may expire and can be revoked for good. Revoked, expired, unknown and wrong-site keys get one identical refusal. Keys are accepted only in a header, never a URL.
- Responses are private and uncacheable. Rate limiting is per key and needs a cache shared across processes. **Failed authentication is not rate limited, and FLS does not refuse plain HTTP**, so treat a key sent over HTTP as compromised and revoke it.
- Each key's last-used time is recorded; keys are never deleted.
- The fields a key reads are the serializers in each app's `api.py`.

What is left out:

- Users: no password hashes, consent records or signup attribution (attribution is only under the referral data scope). Inactive users are included, deleted ones are not.
- Course applications, drafts included: no consent evidence or claim state, and an uploaded file is its filename only, never the file or a link.
- Signup attribution: never the IP address, user agent, or Google Analytics and Meta cookie identifiers, for any key or scope; they stay behind the admin's view permission and export. The raw query string, landing page and referrer are returned as the visitor sent them, so **they can carry personal data or tokens verbatim**. Touches and conversions hold none of IP, user agent, referrer, query string or click identifier. Codes, link visits and first-touch counts hold no personal data.
- Cohort registrations name the cohort and course, not its members. Registrations and course progress are returned for deactivated registrations too.

A key with the users, course applications or registrations and progress scope reads personal data: guard it like the admin's user or application export. Deleted records leave the API, but copies a key holder already took are theirs to delete.

## Personal data

The database holds:

- name, email, hashed password, last-active time (API requests do not count);
- consent records and signup attribution (below);
- progress, quiz answers and scores, plus active time per topic and automatic presence exits where a course sets those rules;
- quiz declarations (text shown, typed name, time, IP). The name is not compared with the account, so it is no identity check;
- application answers and uploads, which may include a government ID scan;
- audit entries, holding people's names (email where there is no name), both names on a rename and both addresses on a learner's email change;
- webhook delivery logs, whose payloads may contain user data;
- in-app notifications, visible only to their user and recorded even while the bell is off;
- course content comments, replies, and the notes written on resolving or reopening one, each with its author and date;
- direct messages and queued email (below);
- with the optional HR attributes app: job title, department, location and up to four related dates, entered by staff in the admin, neither collected from the learner nor synced from an HR system;
- public profiles: what a person chooses to publish about themselves (`freedom_ls/public_profiles/models.py`), kept when the page is switched off.

Outside the database: cohort report PDFs and profile pictures. FLS reads the browser's time zone from the `fls_time_zone` cookie and does not store it. It stores no payment or biometric data.

A public profile that is on is readable at `/p/<handle>/` without sign-in. `PublicProfileQuerySet.public()` (`freedom_ls/public_profiles/models.py`) alone decides who is public, so any surface that lists or shows profiles to others must use it. On the public page, every case that is not public gets the same uncached 404. Deactivating a `Learner` does not take the page down, but deactivating the user account does. The address holds a person's name, so the page sends only the site's origin as referrer, and a tracked visit to it is recorded with no landing page. Register any other page whose address names a person with `register_personal_address` (`freedom_ls/base/personal_addresses.py`) to leave its landing page out too.

## Encryption at rest

The only application-level encryption is Fernet on per-site webhook secrets and content repository access tokens, keyed from `SECRET_KEY` plus `WEBHOOK_ENCRYPTION_SALT`. Both share the salt, so losing it makes both unreadable. Webhook target rules are under [SSRF protection](./webhooks.md#ssrf-protection).

FLS implements no database encryption; encrypting the PostgreSQL volume and database dumps is the operator's job ([checklist](../deployment-security-checklist.md) section 6). No backup scripts ship.

## Queued email

Mail goes through a queue by default ([background tasks](./deployment.md#background-tasks)). **A queued body can hold a live credential**: the signup-verification or password-reset link, enough to take over the account within its window. Anyone with database read access or an unencrypted dump can use a link whose body has not been removed.

Each record holds recipients, subject and body. The body is removed on delivery. A failed email keeps it briefly so a superuser can resend; finished records are later deleted (periods in `freedom_ls/mail/config.py`). Only superusers see these records in the admin, which never shows the body.

## Error tracking

Sentry does nothing until an operator supplies a DSN. An error report can include learner personal data (the learner's email, the request contents), so attaching it needs the opt-in `SENTRY_SEND_DEFAULT_PII`, off by default. The `Authorization` header, which carries API keys, is redacted whatever that setting says (`freedom_ls/deployment/sentry.py`). Nothing else is scrubbed, so an opted-in Sentry is a place learner data lives.

## Analytics and advertising

Providers load only once configured. None loads on a page whose URL or browser title carries a token or a person's name, such as the public profile page and its preview, so add any such new page to `ANALYTICS_FREE_URL_NAMES` in `freedom_ls/deployment/context_processors.py`. Activity goes straight from the browser to the provider; Google, Meta and TikTok hold it outside South Africa.

- **Google Analytics 4 and Google Ads**: a signed-in visitor is identified only by numeric account ID. No email, name, phone number or other personal data goes in any event parameter.
- **Meta and TikTok pixels**: receive the course-funnel conversions and no visitor identifier; Meta's automatic event collection is off. Both also use the data for their own purposes. They load only for visitors known to be outside the EEA, UK and Switzerland, so not when the country is unknown, and never on educator pages (`ad_pixels_allowed` in `freedom_ls/base/analytics_events.py`). A new staff-facing URL namespace is pixel-free only once its app passes its `app_name` to `register_pixel_free_namespace` (same file) in `AppConfig.ready()`, as `educator_interface` does.
- **PostHog** (`freedom_ls/base/templates/partials/posthog.html`) has no country gate.
- **Consent**: FLS ships no consent banner. For EEA, UK and Swiss visitors the Google tag defaults Consent Mode to denied, and a deployment serving them adds its own banner to grant it. To gate loading itself, replace the `analytics_enabled` context processor.
- The default privacy policy (`legal_docs/_default/privacy.md`) names Google Analytics, Google Ads, Meta and TikTok.

## Signup attribution and referral links

A tracked link (advert or referral code, UTM or ad-click parameter) sets a signed, host-only cookie on an anonymous visitor's first landing (lifetime in `freedom_ls/referral_tracking/config.py`). The database holds nothing about that visitor until signup, when the cookie and the signup request become a permanent record on the account: campaign parameters, Google Ads and Meta click identifiers, landing and referring pages, query string, referral code (or "direct"), IP address, user agent and any Google Analytics and Meta cookie identifiers. Accounts created by an administrator, command or import get none. A signed-in user's tracked landing writes a touch instead. Touches and conversions form a timeline: codes, campaign parameters, landing page, time and the learner actions that followed, with no IP, user agent, referrer, query string or click identifier.

The operator is the data controller, and FLS has no consent gate and no per-site switch. **Decide these before running it in the EU or UK**: consent for the tracking cookie (almost certainly required under ePrivacy and PECR; FLS sets it regardless); copying the Google Analytics and Meta cookies into a permanent named record (regulated by ePrivacy Directive Article 5(3), and an analytics banner does not obviously cover it); a data protection impact assessment (likely required, given the identifiers, IP and timeline held against a person); and [the trusted header](#client-ip-address), without which the recorded IP is wrong behind a proxy.

The referral link visit log describes no visitor (no IP, browser, referrer or query string) and links to no account. To cap how much one visitor writes to it, the cache holds a self-expiring counter keyed on a keyed hash of the address, never the address (`freedom_ls/referral_tracking/hits.py`). The daily first-touch tally counts automated visits, so it is not a count of people. Referral codes are deactivated, never deleted or renamed; a deactivated code still redirects and logs.

## Consent records

Each acceptance of a legal document is one `LegalConsent` row (`freedom_ls/accounts/models.py`): user, document type and version, git blob hash of the exact text, time, client IP and method, which makes it tamper-evident. `save()` refuses updates and the admin is read-only, but a bulk queryset update bypasses `save()`.

Switching a public profile on writes a `PublicProfileConsent` (`freedom_ls/public_profiles/models.py`) holding the exact text shown. `save()` and queryset `update` and `bulk_update` refuse changes, it is deleted with its profile, and no Django admin page shows it.

## Audit log

Administrative changes are recorded; the actions are in `freedom_ls/audit_log/actions.py` and the behaviour in `freedom_ls/audit_log/README.md`. Admins read it in the [educator interface](../user_manual/reference/about-audit-log-entries.md), not the Django admin. Entries with no organisation (system and site roles, API keys, site-wide admin edits, comment resolves, reopens and exports, replies written from the Content comments section, and comments and replies on a course not available to the organisation in view) show only to site admins.

- A Django admin change records the field names, with values only for fields the admin allows, so personal and secret values stay out of the log.
- The text of a content comment or reply is never copied into the log. A resolve or reopen note is, except for a comment on a quiz.
- **Not recorded**: logins, changes in admins not built on FLS's site-aware bases, shell or code changes that bypass both the admin and FLS's actions, and anything before the first entry. There is no backfill.
- **Admin recording fails closed**: with no recorder registered, an add, change, delete or export in an admin on those bases raises (`admin_recorder` in `freedom_ls/site_aware_models/audited_admin.py`). `freedom_ls.audit_log` registers the recorder, so keep it installed.
- **Append-only against application code, not the database.**
- Deleted people stay named: entries are never rewritten, erasure included. The actor shows by current name while the account exists, then by the stored name (their email if they had none). An operator handles an erasure request covering the log by hand.
- Entries are kept forever unless an operator schedules `prune_audit_log` (`AUDIT_LOG_RETENTION_DAYS` or `--older-than`).

## Direct messages

Where [messaging](../user_manual/reference/about-messaging-settings.md) is on, message text is stored unencrypted, so database access or an unencrypted dump reads it. Only the two participants read a peer conversation. A learner-educator conversation can also be opened, read-only, by the learner's organisation admins and site admins; the composer says so and each open is audited. Message text is kept out of the Django admin.

`is_messaging_staff` on the messaging policy (`freedom_ls/comms/messaging_policy.py`) decides more than the "Staff" chip: a sender it returns `True` for also searches recipients by email and sees addresses. `email_condition` on the same policy says whose: by default the learners the sender's role lets them see and their colleagues, never someone they know only as a fellow learner. A custom policy that widens either shows more addresses. The typed search stays out of page addresses, and so out of analytics (`keptRecipientSearch` in `freedom_ls/comms/static/comms/js/alpine-components.js`).

Messages are kept indefinitely. Force deleting a user leaves their sent messages with the other participant, read-only, sender shown as a deleted user; an operator removes that text by hand if an erasure request covers it.

## Retention and erasure

Users and learners are never deleted by ordinary admin or educator actions. They are deactivated, which stops access and keeps progress, answers and audit entries, so an operator can meet record-keeping duties such as SACAA's five-year retention of training records. FLS does not itself enforce or time a retention period.

Erasure is a superuser-only force delete in the Django admin (no permission grants it), needs a reason, is audited and cannot be undone. The superuser first sees what will go, including progress, answers, files and unclaimed anonymous applications under the same email on that site. Force deleting a **user** also removes consent records, signup attribution, touches, conversions, notifications, HR attributes and profile picture. It also removes their public profile with everything under it, which frees its handles. Course content comments, replies and notes stay without their author's name; an operator removes the text by hand if an erasure request covers it. Force deleting a **learner** erases their records in that one organisation and keeps the user account. An unclaimed applicant is erased by deleting the anonymous applicant in the admin (application, answers and files go); a claimed one by force deleting the user.

Housekeeping deletes the referral visit log, attribution touches that no conversion names (periods in `freedom_ls/referral_tracking/config.py`) and finished [email records](#queued-email).

**Never aged out**: cohort report files, application answers and uploads, unclaimed applicants, notifications, direct messages, course content comments, conversions and audit entries. Accounts and training records have no automatic expiry. There is no self-service account deletion, no force delete from the educator interface, and no subject-access or portability export.

## Shared responsibility

FLS provides no backup scripts, no logging pipeline or failed-login alerting, no incident-response runbook or breach-notification templates, and no certification under ISO 27001 or any other framework. The operator owns everything above the host's infrastructure; see [host requirements](./deployment.md#host-requirements) and the [deployment security checklist](../deployment-security-checklist.md). The commit-time and CI security gates are `.pre-commit-config.yaml` and `.github/workflows/`; branch protection, Dependabot, secret scanning and CodeQL are GitHub settings in checklist section 11.
