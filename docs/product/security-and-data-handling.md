# Security and Data Handling

_Last updated: 2026-12-22_

This is the cross-cutting reviewer document. Every claim is labelled by its actual state: **built** (in code and active), **operational** (requires correct deployment configuration), or **not yet built**.

## Summary

- **Built:** CSRF protection on all requests including HTMX partials; strict allowlist sanitisation of all authored content; clickjacking prevention; Argon2 password hashing; brute-force lockout; automatic multi-site data isolation; SSRF-checked outbound webhooks with encrypted per-site secrets; content repo access tokens are encrypted the same way.
- **Built:** Security gates run on every commit — secret and private-key detection, a Python security linter, linting, formatting, type checking, and shell linting. CI additionally runs dependency and static-analysis scans plus Django's own deployment checks.
- **Built:** Production trusts a TLS-terminating reverse proxy's forwarded scheme, so the HTTPS redirect and HSTS behave correctly behind it — and refuses to start at all if `SECRET_KEY` or `WEBHOOK_ENCRYPTION_SALT` is missing.
- **Built:** Media in object storage is private by default, served via time-limited signed links rather than permanently public URLs. Error tracking is wired but inactive until an operator supplies credentials, and omits learner personal data by default.
- **Built:** Google Analytics 4 and, optionally, Google Ads and the Meta and TikTok pixels run in the visitor's browser once configured. GA4 identifies signed-in visitors by account ID only, and the Google tag defaults to consent-denied for EEA, UK and Swiss visitors. The Meta and TikTok pixels receive nothing that identifies the visitor and do not load at all for those visitors, or for any visitor whose country is unknown. No consent banner ships. See [analytics and advertising](#analytics-and-advertising).
- **Built:** Cohort progress reports are downloaded only through a permission-checked view, never a public media URL. Generating and downloading one both require an educator role covering that cohort; staff status alone is not enough.
- **Built:** A document an applicant uploads with a course application is downloaded only through a permission-checked view, never a storage URL, whether by the applicant or by a staff user in the admin. In the admin, application answers and files are visible only to staff holding the relevant view permissions, so granting those permissions grants access to applicants' personal data.
- **Built:** A visitor can apply for a course before having an account. Their data is reachable only from the browser session that created it until they claim it by email, and is kept until an operator erases it; nothing purges it automatically. See [anonymous course applications](#anonymous-course-applications-built).
- **Not yet built:** FLS runs no malware or content scanning on documents applicants upload; a reviewer downloads exactly what was attached, PDF contents included. See [applicant uploads](#applicant-uploads-built).
- **Operational:** Report PDFs are written to a private storage location, separate from the buckets that hold course media and public branding. There is no fallback: an unconfigured location fails at startup, and a deploy pipeline running Django's deployment check catches a location that resolves to the wrong bucket before anything is written to it.
- **Report-only:** Content Security Policy runs in report-only mode — violations are reported, not blocked. HSTS is configurable but needs a staged rollout at deployment time; it is not meaningfully on by default.
- **Built:** every section of the educator interface — Cohorts, Learners, Courses and Staff — is permission-checked and denies by default. Staff, where roles are assigned and deactivated, opens only for organisation admins and site admins. The Courses list shows published courses plus those registered to a cohort or learner the viewer can see in the current organisation; any other course page is refused as though it did not exist. See [educator interface authorisation](#educator-interface-authorisation-built).
- **Built:** administrative changes are recorded in an audit log: role and membership changes, learner state, cohort lifecycle, course registrations (including those a registration rule makes), changes and exports in the Django admin, cohort report requests and downloads, organisation renames and settings changes, and an organisation or site admin opening a learner's conversation with an educator. Entries are append-only against application code and kept until an operator chooses to prune them. Admin change entries copy a field's value only where that admin allows it, so personal and secret values stay out of the log. See [audit log](#audit-log-built).
- **Built:** quiz question detail (questions, options and correct answers) is visible only to people holding the Question bank viewer or Mark moderator role in the organisation, and every view of it is recorded in the audit log. In the educator interface one of the same two roles is needed to read a learner's answers to a course's other forms. The Django admin shows no quiz answers and cohort report PDFs carry no question detail. See [quiz question detail](#quiz-question-detail-built).
- **Built:** a read-only API serves a site's user and course-application data, under a registrations and progress scope its course registrations, course interest and learners' course progress, and under a separate referral data scope its referral codes, link visits, signup attributions, first-touch counts, attribution touches and conversions, to scripts holding a per-site API key. A key is shown once and stored only as a hash, is limited to the data its scopes name, and can be revoked at once. See [API access](#api-access-built).
- **Built:** FLS keeps a person's records by default. Users and learners are deactivated, not deleted, so training records survive record-keeping obligations such as SACAA's five-year retention. Erasure, such as a right-to-erasure request, is a deliberate superuser-only force delete that requires a reason and is recorded in the audit log. See [retention, deletion, and data-subject rights](#retention-deletion-and-data-subject-rights-built-in-part).
- **Not yet built:** 2FA/MFA, automatic expiry of training records and accounts (only operational records such as sent email, referral link visits and attribution touches are deleted on a schedule), subject-access and portability tooling, a formal incident-response runbook, centralised logging and alerting, per-request access-controlled media downloads, a retention or expiry policy for generated report files, applicant-uploaded documents, anonymous applicant data and direct messages. All are covered honestly below and tracked in the [roadmap](./roadmap.md).
- **Infrastructure:** The target deployment uses Vultr Johannesburg (ISO 27001:2022 certified). Vultr's certification covers physical and hypervisor layers; the operator owns everything above. See [shared responsibility](#infrastructure-and-shared-responsibility).

---

## Development-time Controls

**Pre-commit gates (built).** Every commit runs secret detection against a maintained baseline, private-key detection, a Python security linter at medium-and-above severity, linting and formatting, project-wide static type checking, shell linting, and file-hygiene checks including a 1 MB limit on added files. The authoritative list is `.pre-commit-config.yaml`.

**CI (built).** The full test suite runs on every push to main and on demand for any branch, not automatically on pull requests. Pull requests run a security workflow covering static security analysis, dependency vulnerability auditing, and pattern-based scanning — and a job that runs Django's own `check --deploy` against the production settings, failing on warnings. This catches a weak or misconfigured production setting before it ships.

**GitHub platform features (operational).** Branch protection, Dependabot alerts, secret scanning, and CodeQL are configuration, not code. See [`../deployment-security-checklist.md`](../deployment-security-checklist.md) §11 — not duplicated here.

---

## Runtime Application Security

### Educator Interface Authorisation (built)

Access to the educator interface is decided by [role assignments](../user_manual/reference/about-educator-roles.md) alone, on a whole organisation or on a single cohort. A person's roles in an organisation count only while they are an active member of it, so deactivating that membership switches off everything they hold there at once without deleting the roles. Assigning roles is guarded: a person changes their own organisation or cohort role only where they could give that role to someone else, nobody changes their own site role, no role goes to an inactive user, an organisation admin assigns only within their own organisation, and the last organisation admin or last site admin cannot be deactivated. The educator interface's [Staff section](../user_manual/reference/about-educator-roles.md) applies those rules. It opens for organisation admins and site admins, and read-only for the two staff viewer roles; any change that widens or removes someone's access is confirmed first. Site admin is not assigned or deactivated there. Role changes are recorded in the [audit log](#audit-log-built).

The Cohorts, Learners and Courses listings and their detail pages are permission-checked and **deny by default**: a visitor without the right role gets the same not-found response as a record that does not exist, so cohort, learner, course and organisation identifiers cannot be enumerated by guessing URLs. Every write action is checked against the user's role as well.

A section of the educator panel that has not been given a real permission check cannot serve detail pages at all, and no section currently opts out of that rule. Which courses a viewer sees is described in [multi-tenancy and isolation](./multi-tenancy-and-isolation.md#organisations).

**CSRF protection (built).** Active on all state-changing requests. HTMX requests carry the CSRF token via a global attribute on the page body, so every HTMX partial request is covered without per-view work. A refused form tells the person which of three things went wrong: the page was open too long, their browser is blocking cookies, or something in the site's set-up stopped it. It says nothing was sent. An HTMX form first tries once more by itself with a fresh token, so an out-of-date page usually just saves. It does not retry when someone else has signed in since the page loaded, or when the site's set-up is the cause. When it cannot retry, it shows the message beside the form and keeps what the person typed.

**Content sanitisation (built).** All authored Markdown is sanitised against a strict allowlist before rendering, using a Rust-based, memory-safe sanitiser. Only explicitly permitted content-widget tags and their declared attributes survive; all other HTML is stripped. This is the control that prevents stored XSS from authored content.

**Organisation logo upload validation (built).** Administrator-uploaded organisation logos are restricted to an allowlist of raster formats — PNG, JPEG, and WebP. The uploaded bytes are decoded and the real format asserted rather than the file extension trusted, so a disguised file is caught. SVG is deliberately excluded: it is XML rather than image data and can carry a script, a risk raster formats do not share. File-size and pixel-dimension limits apply, along with decompression-bomb protection, and the uploaded filename is never used to build the storage path. EXIF metadata is deliberately not stripped — the uploader is always an administrator and the asset is a corporate logo, not a personal photo, so the usual location-metadata concern does not apply. Note the scope: this validation covers organisation logos only. Course file assets, loaded from the content repository by an operator rather than uploaded through a browser, are not covered by it, and documents applicants upload have their own validation; see [applicant uploads](#applicant-uploads-built). Re-encoding at ingest does strip EXIF — including any GPS coordinates a phone attached to an author's photo — from the course images it applies to, but that is a byproduct of image optimisation rather than a control: nothing is rejected, no format allowlist applies, and an image stored unchanged keeps whatever metadata it carries.

**Content Security Policy (report-only — not enforcing).** A policy is configured and violations are reported, but nothing is blocked. The policy permits same-origin sources for most directives, allows inline scripts and styles (currently required by the HTMX and Alpine.js usage in templates), and restricts framing to same-origin, YouTube, and the tag-manager and advertising hosts the analytics tags frame. Enforcing mode has not been enabled — doing so requires refactoring the inline script and style usage first. Tracked in the [roadmap](./roadmap.md).

**Clickjacking (built in FLS's reference production settings).** FLS's own production settings send `X-Frame-Options: DENY`, so pages cannot be framed by any site, including themselves. The shared base default is `SAMEORIGIN`, so that locally-served PDF previews can be framed in development; in production those files are served from object storage on a separate origin.

Note the seam: `DENY` lives in FLS's production settings module, not in the defaults a downstream project imports. Because FLS is [never deployed standalone](./deployment.md), the deployed artifact is a concrete project, and that project must carry the production value forward — inheriting the base settings alone leaves it on `SAMEORIGIN`. The same applies to the other production-only headers and cookie flags. Verify with Django's `check --deploy` against the concrete project's own settings.

**Password hashing and strength (built).** Argon2 is the primary hasher, with older algorithms retained only so existing passwords can be migrated on next login. Passwords must be at least 10 characters and are rejected if they are numeric-only, on the common-password list, or too similar to the user's own details.

**Brute-force lockout (built).** A lockout requires the address and the account to fail together, with a shorter-lived failure rate limit above it on the login form catching what a combined lockout alone would miss. The lockout is configured in the shared base settings, so it is active in every environment, development included. Five failures trigger a one-hour lockout, counted two ways: per address and account together, and per account from any address. The second rule is the only cap on the Django admin login, because the rate limit covers the ordinary login form only.

**Signup and enumeration controls (built).** Email verification is mandatory before anyone can sign in. Signups are rate limited per address, and a hidden honeypot field rejects bots. Login and password-reset responses do not reveal whether an address has an account.

**What development does relax.** Two things, and only these two: the password validators are emptied, and the signup/login rate limits are switched off. Both are active in production. The brute-force lockout above is not among them.

**Static file serving (built).** Compressed, cache-busted static files are served directly from the application, removing a class of misconfigured-file-server vulnerabilities.

**HTTPS behind a proxy (built).** Production runs behind a TLS-terminating reverse proxy and is configured to trust its forwarded scheme, so the application correctly recognises proxied requests as secure. Without this the HTTPS redirect could loop and HSTS would never take effect, because every request would look like plain HTTP. The client IP address attributed to a failed login attempt or a legal-consent record is likewise taken from a single trusted header, named by the `TRUSTED_PROXY_IP_HEADER` setting and validated as a real address before use, rather than from a header a visitor can forge. If that header is missing from a request, sign-in, sign-up and password reset are refused with a page explaining that the site could not confirm its connection details. Quiz declarations, course applications and referral visits are still recorded, with no IP address. Claiming a course application signs the person in, so the emailed claim link is refused the same way, before the application is attached to an account, and works once the header arrives. In production that header is set by environment variable, because which header carries the visitor's address is a property of the edge in front of the deployment rather than of the application; it defaults to the one a Cloudflare tunnel sets. A deployment check reports it when the setting still holds the older `HTTP_`-prefixed form, which would silently fall back to the connecting address, and another reports it when the two settings that name the header disagree. Without the setting at all the application uses the connecting address, which is what keeps a deployment with no proxy in front correct. This is safe only under the proxy-hardening preconditions in [`../deployment-security-checklist.md`](../deployment-security-checklist.md).

**HSTS (operational — staged rollout required).** HSTS duration, subdomain inclusion, and preloading are configurable by environment variable, but are not set to meaningful values by default. A staged rollout must be followed at deployment time to avoid locking users out during certificate changes; the procedure is in [`../deployment-security-checklist.md`](../deployment-security-checklist.md) §4.

**Required configuration fails fast (built).** Production refuses to start — a visible crash-loop rather than a silent misconfiguration — if `SECRET_KEY` is missing or empty, or if `WEBHOOK_ENCRYPTION_SALT` is unset. The latter previously fell back to a hardcoded development value, silently weakening webhook secret encryption; that fallback still applies in development and test but can no longer reach production. Both checks catch absence only; a present-but-weak key is caught separately by the deployment checks that run in CI.

**Multi-site data isolation (built).** A single installation can serve multiple sites with fully isolated users, content, and settings. Isolation is automatic — every database query made while serving a request is scoped to the site matching that request's host. See [multi-tenancy and isolation](./multi-tenancy-and-isolation.md) for the canonical guarantee.

**Webhook controls (built).** Outbound webhooks are HMAC-signed or authenticated via templated headers, with per-site secrets encrypted at rest. In production, target URLs must be HTTPS and must not resolve to private, loopback, or link-local addresses. See [webhooks](./webhooks.md) for the full control set and the known DNS-rebinding limitation.

### Media File Access Control (built, with a stated limitation)

Course pages are access-controlled: a learner must be authorised before FLS renders a link to a course's files. Historically the files themselves — PDFs, videos, images — were not, because links pointed straight at storage.

When object storage is configured, this is closed at the storage layer: files are private by default and every link is a time-limited signed URL, so files are neither publicly discoverable nor permanently reachable from a leaked link.

**Limitation:** this is storage-layer privacy, not per-request access control. FLS does not re-check whether a specific learner is still authorised at the moment a file is fetched — a signed link works for anyone holding it until it expires. Routing downloads through the same access check used for course pages is **not yet built**; see the [roadmap](./roadmap.md). Cohort reports and the documents applicants upload with a course application are already served that way; see [applicant uploads](#applicant-uploads-built). Without object storage, media is served from local disk with no signing at all — that mode is for development only. See [deployment](./deployment.md) for configuration.

### Cohort Report Access Control (built)

A [cohort progress report](../user_manual/educator/open-a-cohort-report.md) holds real learner names and completion history, and is treated accordingly. It carries no quiz question detail; see [quiz question detail](#quiz-question-detail-built).

Unlike ordinary media, a report is never reachable through a storage URL. Both generating a report and downloading one require the requesting user to hold an [educator role](../user_manual/reference/about-educator-roles.md) covering that cohort. Being staff is not sufficient on its own: a staff user without such a role is denied on both the generate action and the download. Unlike media, that check runs on every request, not only at the storage layer.

Downloads are served as an attachment with caching suppressed, so a PII-bearing PDF is not left sitting in a shared proxy cache or a browser's disk cache.

Each report request and each download is recorded in the [audit log](#audit-log-built) against the cohort, with who made it.

### Quiz Question Detail (built)

A quiz's questions, options and correct answers are what make an assessment valid, so they are limited to two roles. Only people holding the [Question bank viewer or Mark moderator](../user_manual/reference/about-educator-roles.md) role in an organisation see them there; being an organisation admin, a site admin or a cohort educator does not open them. A superuser sees them and is logged like everyone else. Organisation admins and site admins grant and remove both roles, and each grant and removal is recorded in the [audit log](#audit-log-built).

Every view of question detail writes an audit entry in the viewer's organisation, whether it is a course quiz preview, the quiz confusions on a cohort's Report tab, or a learner's attempt review. Quiz answers are not shown in the Django admin to anyone, superusers included, and [cohort report PDFs](../user_manual/educator/open-a-cohort-report.md) carry no question detail, so neither is a way round the roles.

**Answers to other course forms.** A learner's answers to a course's surveys and other non-quiz forms are shown in the educator interface only to a Question bank viewer or Mark moderator, and each view is recorded the same way. Files uploaded with those answers are downloaded through a view that checks on every request that the person may see that learner and holds one of those roles, and each download is recorded. The Django admin also shows these answers and files to staff with the view permissions, and does not record those views.

**Limits of the trail.** It records views through the educator interface only. It does not cover shell, API or direct database access, and it does not cover cohort report PDFs generated before this limit existed, which may still hold question detail and whose reads are not logged.

### Applicant Uploads (built)

An application-gated course's application form can ask the applicant to upload a document, typically an ID scan or a certificate. As with a [cohort progress report](#cohort-report-access-control-built), that file is never reachable through a storage URL. The applicant's own download and a staff user's download from the admin both go through a permission-checked view on every request, served as an attachment with caching suppressed, which is a stronger guarantee than ordinary [course media](#media-file-access-control-built-with-a-stated-limitation) has. In the admin, standard view permissions decide who can read an applicant's answers and file, and the download is re-checked against them on every request. Applications are read-only in the admin for everyone, superusers included. Application answers never appear in a cohort report or an educator's view of a learner.

Uploads are restricted to JPEG, PNG and PDF, capped at 6 MB per file, with the real type detected from the content rather than the extension or the browser's declared type. An accepted image is re-encoded, which strips its EXIF metadata, including any GPS location a phone attached to the photo. A PDF is stored exactly as uploaded. FLS runs **no malware or content scanning** on either, so a reviewer downloads exactly what the applicant attached and the inside of a PDF is never inspected; an operator carries that risk knowingly until scanning is built. See the [roadmap](./roadmap.md).

Removing an uploaded file, force deleting the applicant's account, and erasing an anonymous applicant all remove the stored object as well as its database row.

### Anonymous Course Applications (built)

An application-gated course can be applied for before the visitor has an account, so FLS holds their name, email, consent evidence, answers and uploaded files with no user to own them. That data is site-scoped and reachable only from the browser session that created it; once the visitor claims the application by email, only the signed-in owner can reach it. Uploaded files follow the same rules as [applicant uploads](#applicant-uploads-built). Deleting the course or the application takes an unclaimed applicant's form sitting, answers and uploads with it, so nothing is left behind that no address or account names.

The details step gives the same response whether or not the email is already registered, so it cannot be used to find out who has an account. The emailed claim link is signed, expires, works once, and takes effect only after the recipient confirms on the page, so a mail scanner opening the link does not trigger it. Details submissions, claim emails and file uploads are rate limited; there is no CAPTCHA. An image whose header declares more than 25 million pixels is refused before it is decoded, so a small file cannot ask the server for gigabytes of memory. Claiming creates an account, or attaches the application to an existing one on the same site, even where self-registration is off. If that account had never verified the address, its password is revoked and the claimant sets a new one, because whoever chose the old one never proved they owned the mailbox. The admin flags an application as unverified until it is claimed. An applicant can correct their address before claiming, so match an erasure request against the application's current address.

### API Access (built)

The [API](../api.md) is read-only and is used by scripts, not people: there are no write endpoints and no per-user sign-in. A key works only on the site it was issued for (see [multi-tenancy and isolation](./multi-tenancy-and-isolation.md#what-is-isolated)).

**How keys are held.** A key's full text is shown once, when it is issued, and FLS stores only a hash of it, so neither the admin nor anyone with database access can recover it. A key reads only the data its scopes name, may carry an expiry date, and can be revoked, which ends it for good. A revoked, expired, unknown or wrong-site key all get the same refusal. A key is accepted only in a request header, never in the URL.

**What it exposes.** The users endpoint returns, for every user on the key's site, active or not: email address, first and last name, whether the account is active, staff and email-verified, and when it was created, last logged in, last active and last updated. It returns no password hashes, consent records or signup attribution, and deleted users do not appear. A key with access to users should be guarded like the admin's user export.

The course applications endpoint returns every application on the key's site, drafts included: the applicant's name and email address and whether that email is verified, the course, whether and when the application was submitted, and the applicant's answers. An uploaded file appears as its filename only, never the file or a link to it. It returns no consent evidence or claim state, and deleted applications do not appear. A key with access to course applications reads applicants' personal data and should be guarded like the admin's application export.

**Referral data.** A key holding the referral data scope can read referral codes, referral link visits, signup attributions, first-touch counts, attribution touches and conversions. Codes, visits and counts hold no personal data. Signup attributions return the user's id and email, the campaign parameters, click identifiers, landing page, referring page and the raw query string. The query string and the pages are stored as the visitor sent them, so they can carry personal data or tokens verbatim. The IP address, browser user agent and the Google Analytics and Meta cookie identifiers are never returned, by any key or scope; they stay behind the admin's view permission and export. Attribution touches and conversions return the user's id and email, the advert and referral codes and campaign parameters, and the landing page; they hold no IP address, user agent, referring page, query string or click identifier to return. Signup attribution is available only through this scope, never from the users endpoint. A deleted user's attribution, touches and conversions leave the API, but any copy a key holder has already taken is theirs to delete. See [signup attribution and referral links](#signup-attribution-and-referral-links) for what is recorded.

**Registrations, course interest and course progress.** A key holding the registrations and progress scope can read every course registration on its site, of individual learners and of cohorts, active or not, and every expression of course interest. Each learner registration and each interest returns the user's id, email address and first and last name; a learner registration also returns the learner's organisation and whether they registered themselves. Cohort registrations name the cohort and course only, not the cohort's members. The same scope reads each learner's course progress (percentage, and when they started, last visited and completed the course) alongside their user id, email address, first and last name and organisation, including progress under deactivated registrations. See the [API reference](../api.md) for the fields. Removed interest and deleted registrations leave the API, but any copy a key holder has already taken is theirs to delete. A key with this scope reads learners' personal data and should be guarded like the admin's user export.

**Last use.** FLS records when each key was last used, so an unused key can be found and revoked. That time is kept for as long as the key exists, and keys are never deleted.

**Transport and limits.** Responses are marked private and not cacheable. Requests are rate limited per key, which needs a cache shared across server processes, as the production database cache is. Failed authentication attempts are not rate limited. FLS does not refuse plain-http requests itself, so the API must be reached over HTTPS, and a key sent over plain http should be treated as compromised and revoked.

---

## Data Handling

### Personal Data Collected

FLS stores, in its PostgreSQL database:

- Email address, first name, and last name.
- Hashed password (Argon2).
- Legal consent records — which document and version was accepted, when, from what IP address, and by what method.
- Signup attribution — for every account created through the signup form, where that person came from: the advert and campaign parameters, Google Ads and Meta click identifiers, landing page, referring page, query string and any referral code from the tracked link they first arrived on (or "direct" if there was none), plus the IP address, browser user agent, and any Google Analytics and Meta cookie identifiers present at signup. See [signup attribution](#signup-attribution-and-referral-links) for the full list and the privacy obligations it raises. A key with the referral data scope can read most of it, but never the IP address, browser user agent or cookie identifiers; see [API access](#api-access-built).
- Attribution touches and conversions — for an account, a timeline of its tracked landings (the advert or referral code, campaign parameters, landing page and when it happened) and the learner actions that followed, each naming the first and last referral code in play. Neither holds an IP address, user agent, referring page, query string or click identifier. A key with the referral data scope can read both; see [API access](#api-access-built). See [signup attribution](#signup-attribution-and-referral-links), which also covers their retention.
- Learning activity — course progress, quiz answers, and scores. Where a course sets a minimum learning time, also the active time spent on each topic, and where it sets a presence rule, each automatic exit.
- Quiz declarations, where a quiz requires one — the text shown, the name the learner typed, the time and their IP address. It is evidence of attestation, not identity verification: the typed name is not compared with the account.
- Last active — when each person last used the site while signed in. API key requests do not count.
- Audit log entries — who made each administrative change, to whom or what, and when. They hold people's names, or their email address where they have no name, and a rename records both the old and the new name. A change made in the Django admin keeps a field's old and new values only for fields that admin allows; for the rest it records that the field changed. See [audit log](#audit-log-built).
- Answers to a course's application form, and any document the applicant uploaded with it, which may be a government ID scan. For an applicant with no account yet, also their name, email and consent evidence (time and IP address). See [applicant uploads](#applicant-uploads-built) and [anonymous course applications](#anonymous-course-applications-built).
- Webhook delivery logs, which may contain user data inside the delivered payload.
- In-app notifications: a per-user record of things that happened to that user, such as being registered for a course, with a little context such as the course title. Only that user can see them. They are recorded even while the bell is switched off.
- Direct messages: the text of private one-to-one messages between two users, with who sent each and when. Only the two participants can read a peer conversation; a learner-educator conversation can also be read by organisation admins and site admins, and each such read is audited. See [direct messages](#direct-messages).
- Employment details, only where the optional HR attributes app is installed: a learner's job title, department and location, chosen from lists the organisation maintains, and up to four dates (when they joined the organisation, and when they started in their current job title, department and location). Staff enter these in the admin; nothing is collected from the learner, and there is no sync with an HR system.
- Outgoing email — recipients, subject and, until it is delivered, the full message body, which includes the single-use links in signup-verification and password-reset messages. See [queued email](#queued-email).

The browser also keeps a cookie, `fls_time_zone`, that names its time zone so pages can show times in the reader's zone. FLS reads it with each request and does not store it.

Outside the database, FLS stores generated [cohort progress reports](../user_manual/educator/open-a-cohort-report.md) as PDF files. Each holds real learner names, completion history and quiz scores, and is not anonymised — the audience is internal staff, by design. See [generated cohort reports](#generated-cohort-reports).

It also stores a user's profile picture, if they upload one, in private storage. The picture is re-encoded on upload, so location and other metadata in the original photo is not kept, and it is reachable only through time-limited signed links. Anyone on the site who sees that user's avatar, such as in messaging or the educator views, sees the picture.

Every visit to a [referral link](#signup-attribution-and-referral-links) is logged separately, but that log holds nothing describing the visitor — no IP address, browser identifier, referring page or query string — and is tied to no account. Outside the log, the cap on how much one visitor can write to it does need to tell visitors apart: it holds a counter per address in the cache for the length of its window, an hour by default. The address is not stored there either — the counter is keyed on a hash of it, computed with the deployment's own secret key, so the address cannot be read back out of the cache. Each counter expires on its own once its window passes, so nothing needs to prune it.

No payment data or biometric data is stored by FLS. Whether a government ID is stored depends on what a course's application form asks the applicant to upload.

### Encryption in Transit

TLS terminates at the reverse proxy (or the CDN edge), with the certificate supplied by the deployment, and the application can enforce an HTTPS redirect. Database connection encryption is configurable and defaults to *preferred* — encrypted if the server offers it, plaintext otherwise — which suits the shipped same-host containerised PostgreSQL, since it does not run TLS. Strict modes that require or verify TLS are intended for external or managed databases and should be used there. For the shipped topology the control that actually matters is not publishing the database port to the host; see [`../deployment-security-checklist.md`](../deployment-security-checklist.md) §3.

### Encryption at Rest

**Webhook secrets and content repo tokens only.** Per-site webhook secrets and content repo access tokens are encrypted with Fernet symmetric encryption, keyed from `SECRET_KEY` plus the required production salt, `WEBHOOK_ENCRYPTION_SALT`. These are the only application-level encryption at rest in FLS. Both share that salt, so losing it makes stored tokens unreadable as well as webhook secrets.

**Database-level.** FLS implements no transparent database encryption. Encryption of the PostgreSQL data volume is provider- or host-dependent. Do not overstate this.

**Backups.** Encrypting database dumps before offsite sync is an operational requirement covered in [`../deployment-security-checklist.md`](../deployment-security-checklist.md) §6. No backup scripts ship with FLS.

### Queued Email

This section applies to mail sent through the queue, which is the default; see [deployment](./deployment.md). Each queued email is stored as a record holding its recipients, subject and, until it is delivered, the full message body.

**What this means for the data.** For the two transactional emails that matter, the stored body holds a live credential — the signup-verification link and the password-reset link. Both are single-use and expire on their own schedule, but within that window they are enough to take over an account, and the body carries no application-level encryption beyond whatever the database itself provides. Anyone with database read access, or a copy of an unencrypted dump, can use a link in a body that has not yet been removed. See [`../deployment-security-checklist.md`](../deployment-security-checklist.md) §6 for dump handling.

**Retention.** The body is removed as soon as the email is delivered. An email that fails permanently or runs out of retries keeps its body for 3 days after its last attempt, so a superuser can still resend it. A record that has been delivered or has failed for good, with its recipients, subject and error, is deleted 30 days after its last attempt. Both periods are settings; see [configuration and extension](./configuration-and-extension.md). Only superusers can see these records in the admin, and the admin never shows the body.

### Error Tracking and Personal Data

FLS can report application errors to Sentry once an operator supplies credentials; until then it does nothing. Because FLS holds learner personal data, an error report can incidentally include it — the email of the learner who triggered the error, or the contents of the offending request.

This is **off by default**: attaching personal data to error reports requires a deliberate opt-in. Left at its default, reports omit it. The one value redacted whatever the setting is the header that carries an API key: it is replaced before any event leaves the application, so a live key never reaches Sentry. Nothing else is redacted, so a deployment that opts in should treat Sentry as a place that learner data now lives, with no scrubbing safety net beyond the key. See [deployment](./deployment.md) for configuration.

### Analytics and Advertising

When configured, FLS sends browsing and course-funnel activity to Google Analytics 4, and optionally Google Ads, directly from the visitor's browser, so that data is held by Google outside South Africa. A signed-in visitor is identified only by their numeric account ID. No email address, name or phone number reaches Google, and no event parameter carries personal data. None of the tags load on the email-confirmation or password-reset pages, whose URLs carry a one-time token. Nothing is sent until a measurement ID is configured.

**Meta and TikTok pixels.** When configured, the same course-funnel conversions also go to Meta (Facebook and Instagram) and TikTok. Neither pixel receives an account ID or any other identifier for the visitor, and Meta's automatic event collection is switched off. Both platforms also use the data for their own purposes and process it outside South Africa. The pixels load only for visitors known to be outside the EEA, the UK and Switzerland. A visitor whose country is unknown gets no pixel, and neither do educator pages. The default privacy policy names all four providers.

**Consent.** FLS ships no consent banner. For visitors in the EEA, the UK and Switzerland, where Google's own consent policy applies, the tag defaults Google Consent Mode to denied. A deployment serving those visitors adds its own banner to grant consent. See [deployment](./deployment.md) for configuration.

### Signup Attribution and Referral Links

A tracked link, one carrying an advert code, a referral code, a UTM parameter or an ad-click identifier, sets a signed, host-only cookie on first landing, for 90 days by default. Nothing about the visitor is written to the database until they sign up, when the cookie's contents and the signup request's details become a permanent record against the account. An account created by an administrator, a command or an import gets no record.

**Privacy obligations (operational).** The operator is the data controller for what this records. FLS ships no consent gate and no per-site switch. Before running it in the EU or UK, four things need a decision:

- **The tracking cookie almost certainly needs consent.** It is very unlikely to count as "strictly necessary" under ePrivacy and PECR, and FLS sets it whatever the visitor has agreed to.
- **Reading the Google Analytics and Meta cookies is itself regulated**, under Article 5(3) of the ePrivacy Directive. A banner that covers analytics does not obviously extend to copying those identifiers into a permanent record held against a name.
- **A data protection impact assessment is likely required.** The record combines cookie values, ad-network identifiers, an IP address and a user agent against an identified person, and the timeline of touches and conversions adds to it.
- **The recorded IP address is only right once `TRUSTED_PROXY_IP_HEADER` is configured** behind a reverse proxy.

**Retention.** The signup record, touches and conversions go when the account is force deleted. Touches and the referral visit log are also pruned on a schedule; see [retention, deletion, and data-subject rights](#retention-deletion-and-data-subject-rights-built-in-part).

**Limits.** The daily first-touch tally counts automated visits, so it is not a count of people. Referral codes are deactivated, never deleted or renamed, and a deactivated code still redirects and still logs.

### Consent Audit Trail

Every acceptance of a legal document is recorded as an append-only record tied to the exact committed version of the document accepted, which makes it tamper-evident. This is the closest thing FLS has to a personal-data processing record. Each record names the user, the document type and version, the git blob hash of the exact text, the time, the client IP address and how consent was given. FLS code refuses to update a record and the admin shows them read-only; a direct bulk database update bypasses the first of those.

### Audit Log (built)

FLS keeps a record of administrative changes: role assignments and deactivations, including system administrator roles, and roles removed with a deleted cohort; member deactivation and reactivation; learners added, renamed, deactivated and reactivated, and setup emails resent; learners added to, removed from and moved between cohorts; cohorts created, renamed, deactivated, reactivated and deleted; organisations renamed and their settings changed; users and learners force deleted, with the reason given; learner and cohort course registrations added, deactivated and reactivated, including those a registration rule adds, deactivates or reactivates, recorded as the system and naming the rule; API keys issued and revoked, with the key's name, scopes and expiry but never the key itself; records added, changed, deleted and exported in the Django admin, including bulk admin actions; cohort reports requested and downloaded; organisation admins or site admins opening a learner's conversation with an educator to read it; and every view of [quiz question detail](#quiz-question-detail-built) or of a learner's answers to another course form, with each file downloaded from them. Admins read it in the [educator interface](../user_manual/reference/about-audit-log-entries.md), where these opens also show on the learner's history; the Django admin has no page for it. It is separate from the [consent audit trail](#consent-audit-trail).

**Admin changes record names, not values, by default.** For a change made in the Django admin, the entry always names the fields that changed. It keeps their old and new values only for fields the admin has explicitly allowed, such as an account's active and staff flags. A password change, a key, a secret or any other field not allowed is recorded as changed, with no value, so the log does not become a second copy of personal or secret data. A change that is rolled back leaves no entry.

**Site-level entries.** Entries that belong to no organisation, such as system and site role changes, API keys, and admin changes to site-wide records, are shown only to site admins, in each organisation's Audit log. Organisation admins and cohort admins never see them. See [educator interface](../user_manual/educator/read-the-audit-log.md).

**Not recorded.** Logins, changes made in admins not built on FLS's site-aware bases, changes made in a shell or by code that bypasses both the admin and FLS's own actions, and anything before the log's first entry; there is no backfill.

**Append-only against application code, not against the database.** FLS code cannot edit or delete an entry, but anyone with direct database access can.

**Deleted people stay named.** A force delete writes its own entry, with the reason and the counts of records erased, and that entry stays after the person is gone, as do all other entries that name them. Entries are never rewritten, and erasure does not change them. The person who made a change is shown by their current name while their account exists, and by the name stored at the time once it is gone, which is their email address where they had no name. An operator handles an erasure request that covers the audit log by hand.

**Retention (operational).** Entries are kept forever unless an operator schedules the `prune_audit_log` command, which deletes entries older than a number of days, set by the `AUDIT_LOG_RETENTION_DAYS` setting or on the command line.

### Generated Cohort Reports

A [cohort progress report](../user_manual/educator/open-a-cohort-report.md) is a generated PDF, one per cohort, holding real learner names, completion status and quiz scores. It is not anonymised — the audience is internal educators and staff, and that is a deliberate product decision. Who can reach one is covered under [cohort report access control](#cohort-report-access-control-built).

**Storage (operational).** Report files are written to a storage location configured separately from ordinary media, through the `REPORTS_STORAGE_ALIAS` setting. This used to fall back to default media storage when unconfigured, which could mean publicly served, with only a startup warning naming the gap. That fallback is gone. An unconfigured location now fails at startup instead of writing anywhere, and deployment checks fail a deploy pipeline whose reports location is not a private bucket of its own. Four cases are caught: the location collides with the general-purpose default bucket; it reached no bucket at all and fell back to the server's local disk; it silently inherited the shared bucket name because its own was never set, which drops report PDFs into whatever that name points at; or it serves unsigned URLs, which never expire and leave a report readable by anyone handed a link. See [deployment](./deployment.md).

**Deletion (built).** Deleting a cohort deletes its reports and their stored PDFs, so no orphaned PII-bearing file is left behind. No screen deletes a single report.

**Gap — no retention or expiry (not yet built).** A generated report is kept for as long as its cohort exists. This is a deferred decision, not a statement that reports should be kept forever. See [retention, deletion, and data-subject rights](#retention-deletion-and-data-subject-rights-built-in-part) and the [roadmap](./roadmap.md).

### Direct Messages

Where a deployment has turned [messaging](../user_manual/reference/about-messaging-settings.md) on, FLS stores the text of private messages between two users. Only the two participants can read a peer conversation. A conversation between a learner and an educator can also be opened, read only, by the learner's organisation admins and site admins; no other role can, and the composer tells participants this. Each open is recorded in the [audit log](#audit-log-built). Message text is kept out of the Django admin, so granting admin access does not grant access to it. Anyone with database read access, or a copy of an unencrypted dump, can read it; the text carries no application-level encryption (see [encryption at rest](#encryption-at-rest)).

Messages are kept indefinitely. Force deleting a user does not delete the messages they sent: the other participant keeps the conversation, read only, with the sender shown as a deleted user. When an erasure request covers that text, an operator removes it by hand.

### Incident Response (not yet built)

No incident-response runbook, breach-notification templates, or automated alerting for data events exist in the codebase. POPIA requires prompt notification to the Information Regulator following a breach. A written plan is an operator responsibility, not something FLS ships. See the [roadmap](./roadmap.md).

### Retention, Deletion, and Data-Subject Rights (built in part)

**Keeping records (built).** Users and learners are never deleted through ordinary admin or educator actions. They are deactivated, which stops access and keeps their course progress, answers and audit entries. This is what lets an operator meet record-keeping obligations, such as SACAA's five-year retention of training records. FLS does not itself enforce or time a retention period.

**Erasing a person (built).** Erasure is a separate, deliberate act: a superuser force deletes a user or a learner in the Django admin. No other role can, whatever their permissions. The superuser sees what will be erased, including course progress, form answers and uploaded files, and any unclaimed anonymous applications made under the same email address on that site, and must give a reason. Deleting a user also removes their consent records, signup attribution, attribution touches and conversions, notifications, HR attributes and profile picture. Deleting a learner erases that person's records in that one organisation and leaves the user account. Each force delete is recorded in the [audit log](#audit-log-built) with the reason, and that entry is kept after the person is gone. A user's sent direct messages stay with the other participant; see [direct messages](#direct-messages). A force delete cannot be undone.

**Not yet built.** There is no automatic retention, expiry or deactivation, no self-service account deletion, no force delete from the educator interface, no subject-access-request tooling and no portability export. Erasing audit log entries and direct message text that name a person remains an operator task. The following are never aged out automatically: generated cohort report files (see [generated cohort reports](#generated-cohort-reports)), application answers and uploaded documents, anonymous applicants who never claim an account (an operator erases one by deleting the anonymous applicant in the admin, which removes the application, its answers and its files; a claimed applicant is erased by force deleting the user), notifications, direct messages and audit log entries. The referral link visit log is deleted automatically by housekeeping after `REFERRAL_TRACKING_HIT_RETENTION_DAYS` (365 by default). Attribution touches are deleted automatically after `REFERRAL_TRACKING_TOUCH_RETENTION_DAYS` (365 by default), except those a conversion names; conversions are never pruned. See [signup attribution](#signup-attribution-and-referral-links). Outgoing email records are deleted automatically; see [queued email](#queued-email). See the [roadmap](./roadmap.md).

---

## Infrastructure and Shared Responsibility

The target deployment runs on **Vultr Johannesburg** (ISO/IEC 27001:2022 certified). ISO 27001 operates on a shared-responsibility model. **Freedom LS itself is not certified under ISO 27001 or any other framework.**

**Vultr's certification covers** the physical data centre (access control, CCTV, environmental), hardware maintenance and disposal, the network backbone and hypervisor layer, and Vultr's own staff and operational procedures.

**The operator owns everything above that.** Current state of each area:

| Responsibility area | Status |
|---|---|
| OS hardening (SSH key-only, fail2ban, firewall, unattended updates, no root login) | Operational — documented in the checklist; not automated |
| TLS encryption and HTTPS redirect | Built — reverse proxy in the deployment architecture; requires correct configuration |
| Encrypted backups before offsite sync | Planned — strategy defined; no automation ships with FLS |
| Database SSL connections | Operational — connection configuration required; see above |
| Access control (MFA on infrastructure, least privilege) | Operational — checklist item; not automated |
| Centralised logging and failed-login alerting | Not yet built — no logging pipeline is configured by FLS |
| Backup and disaster recovery (schedule, tested restores, RTO/RPO) | Planned — restore testing and formal RTO/RPO not yet documented |
| Incident response plan | Not yet built — no runbook ships with FLS |
| Change management | Operational — the Git/PR workflow provides an audit trail of code and config changes |
| Vulnerability management | Operational — dependency scanning and static analysis run in CI; container image scanning and periodic penetration testing are not automated |
| ISMS documentation (policy, risk assessment, statement of applicability) | Not yet built — operator responsibility |

See [deployment](./deployment.md) for what FLS requires of any host.

## POPIA Data Residency

South Africa's Protection of Personal Information Act does not impose a blanket data-residency requirement; cross-border transfers are permitted where adequate protection exists. Hosting on Vultr Johannesburg keeps personal data in South Africa, which simplifies compliance argumentation and aligns with the June 2024 National Policy on Data and Cloud. This is a **practical advantage, not a legal mandate** — unless FLS is deployed by a financial institution or government entity with sector-specific local-hosting obligations.

---

## References

- [`../deployment-security-checklist.md`](../deployment-security-checklist.md) — pre-deployment checklist covering server hardening, database and TLS configuration, HSTS rollout, firewall rules, backup encryption, log management, the Django deployment checks, security-relevant environment variables, legal-document integrity, and GitHub security features. Referenced throughout; not duplicated here.
- [Deployment](./deployment.md) — what FLS requires of any host.
