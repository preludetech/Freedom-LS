# Deployment Security Checklist

Run this before every production deployment. It covers security controls only. The deploy
sequence, the worker and housekeeping processes and the health probes are in
[deployment](./product/deployment.md). `.env.example` annotates the environment variables.

---

## 1. Server Hardening

- [ ] Operating system is fully patched and on a supported version
- [ ] Only minimal required services are running
- [ ] SSH access uses key-based authentication only (password auth disabled)
- [ ] Root SSH login is disabled
- [ ] Unattended security updates are enabled
- [ ] Non-essential packages have been removed

---

## 2. Database Security

- [ ] Application uses a dedicated database user (not the superuser). Topology-dependent: in a
      same-host containerised Postgres, the official image runs
      `initdb --username="$POSTGRES_USER"`, so the application role is the cluster superuser by
      construction. A backup that authenticates as that role over the container's local socket
      keeps the password off a command line `ps` would show, and a separate application role
      would break it. This item applies in full to an external or managed database
- [ ] Database user has only the minimum required privileges
- [ ] Database password is strong (32+ characters, randomly generated)
- [ ] Database is not publicly accessible (bound to private network only)
- [ ] Database connections use SSL/TLS encryption (external/managed databases only: set
      `DB_SSLMODE` to `require` or `verify-full`. For a same-host containerised Postgres the
      control that matters is not publishing port 5432 to the host, see section 5)
- [ ] Database backups are encrypted

---

## 3. TLS Configuration

- [ ] TLS 1.2 or higher is enforced (TLS 1.0 and 1.1 disabled)
- [ ] Strong cipher suites only (disable weak ciphers like RC4, 3DES)
- [ ] HTTP requests are redirected to HTTPS (301 redirect)
- [ ] SSL certificate is valid and not near expiration
- [ ] Certificate expiration monitoring is active, so a lapse is caught before it drops traffic
- [ ] Certificate chain is complete
- [ ] OCSP stapling is enabled
- [ ] Behind a reverse proxy (Nginx, Cloudflare, ALB), `SECURE_PROXY_SSL_HEADER` is set in Django settings, to avoid redirect loops. `config/settings_prod.py` sets it; the trust preconditions the proxy must meet are the comment above it in `freedom_ls/deployment/settings_defaults.py`
- [ ] The reverse proxy or web server allows a request body of at least 10 MB on the account page (`/accounts/profile/`), the profile picture limit (`MAX_BYTES` in `freedom_ls/accounts/validators.py`). Nginx's default `client_max_body_size` is 1 MB and rejects the upload with a 413
- [ ] SMTP submission uses TLS (`EMAIL_USE_TLS=True`), so mail credentials and message bodies do not cross the network in the clear

---

## 4. HSTS Rollout

Deploy HSTS in stages, so a TLS fault does not lock users out:

### Stage 1: Initial deployment
```
HSTS_SECONDS=3600
HSTS_INCLUDE_SUBDOMAINS=False
HSTS_PRELOAD=False
```
Monitor for 1 week. Verify no TLS errors in logs.

### Stage 2: Increase to 1 week
```
HSTS_SECONDS=604800
HSTS_INCLUDE_SUBDOMAINS=False
HSTS_PRELOAD=False
```
Monitor for 1 week. Verify all traffic is HTTPS with no issues.

### Stage 3: Increase to 1 year
```
HSTS_SECONDS=31536000
HSTS_INCLUDE_SUBDOMAINS=False
HSTS_PRELOAD=False
```
Monitor for 1 month. Verify all traffic is HTTPS.

### Stage 4: Enable subdomains and preload
```
HSTS_SECONDS=31536000
HSTS_INCLUDE_SUBDOMAINS=True
HSTS_PRELOAD=True
```
Submit domain to the [HSTS preload list](https://hstspreload.org/).

---

## 5. Firewall Rules

- [ ] Only ports 80 (HTTP) and 443 (HTTPS) are publicly accessible
- [ ] Database port (5432) is restricted to application servers only
- [ ] SSH port (22) is restricted to known admin IPs or VPN. Topology-dependent: a fleet whose
      operators have no fixed address instead relies on key-based authentication (already
      required above, with password auth disabled) plus `fail2ban` to block brute-force
      attempts. Answer with whichever control applies
- [ ] All other ports are blocked by default (deny-all policy)
- [ ] Outbound traffic is restricted to required destinations only

---

## 6. Backup Encryption

- [ ] Database backups are encrypted at rest
- [ ] Backup encryption keys are stored separately from backups
- [ ] Backup restore process has been tested and documented
- [ ] Backups are stored in a geographically separate location
- [ ] Backup retention policy is defined and enforced
- [ ] Regular restore drills are scheduled (at least quarterly)
- [ ] Where mail is queued (the production default), dumps are treated as carrying live
      credentials: a dump taken inside the prune window holds unexpired password-reset and
      signup-verification links. See [queued email](./product/security-and-data-handling.md#queued-email)

---

## 7. Log Management

- [ ] Centralized logging is configured (e.g., ELK, CloudWatch, Datadog). Topology-dependent:
      production logs to stdout only, capped at the container log driver, and errors also go to
      Sentry, so a two-box fleet with no aggregator satisfies this differently
- [ ] Security events are logged (failed logins, permission denials, admin actions)
- [ ] Logs do not contain sensitive data (passwords, tokens, PII)
- [ ] Log retention policy complies with regulatory requirements
- [ ] Alerts are configured for suspicious activity patterns

---

## 8. Django Deployment Check

Run the Django deployment check before every release, and review and resolve all warnings.
Common ones: `SECURE_HSTS_SECONDS` not set, `SECURE_SSL_REDIRECT` not enabled,
`SESSION_COOKIE_SECURE` or `CSRF_COOKIE_SECURE` not set, `DEBUG` set to True.

```bash
uv run manage.py check --deploy
```

FLS's own checks are split across the two runs, so run both:

- [ ] `uv run manage.py check`. It covers `freedom_ls_accounts.E003`: a
      `TRUSTED_PROXY_IP_HEADER` in the `request.META` spelling (`HTTP_`-prefixed) never matches,
      so the client IP silently falls back to the connecting address
      (`check_trusted_proxy_ip_header_is_not_a_meta_key` in `freedom_ls/accounts/checks.py`)
- [ ] `uv run manage.py check --deploy`, with production settings. A deploy pipeline has to run
      it: the errors in `freedom_ls/deployment/checks.py` (media buckets, cache table, client IP
      header agreement, housekeeping windows) appear under no other command. That module's
      docstring says what each id reports

`freedom_ls_deployment.W001` (`SENTRY_DSN` set but `SENTRY_RELEASE` blank) can be silenced through
`SILENCED_SYSTEM_CHECKS` where an environment leaves release tracking off on purpose.

---

## 9. Environment Variables

`.env.example` names the variables and describes each one. Never hardcode credentials.

For media storage, also:

- Set an access key and its secret together or not at all. A half-set per-bucket pair raises
  `ImproperlyConfigured` at startup, because a per-bucket key id paired with the shared secret
  would fail only on the first write.
- `AWS_S3_PROFILE_PICTURES_BUCKET_NAME` is required. It names the private user-data bucket that
  `USER_UPLOADS` and `GENERATED` use. Left unset, the alias falls back to
  `AWS_STORAGE_BUCKET_NAME`, which `check --deploy` reports as `freedom_ls_deployment.E003`.
- An unset per-bucket variable falls through to the shared one (the profile pictures custom
  domain is the exception). An unset bucket name in both falls through to local disk, which
  `check --deploy` reports as an error outside `DEBUG`.

Which alias each kind of file writes to is configurable, see
[configuration and extension](./product/configuration-and-extension.md).

`TRUSTED_CLIENT_IP_HEADER` names the header your edge sets to the visitor's own address. It must be
one the edge sets rather than appends, so it carries exactly one address. No check can tell
whether the edge sends it, and when it does not, logins, signups and password resets are refused
([client IP address](./product/security-and-data-handling.md#client-ip-address)).

- [ ] After deploying, sign in for real to prove the edge sends the named header

---

## 10. Legal Documents

The `accounts` app reads Terms and Privacy from the git blob at `HEAD`, so a tampered working tree
cannot change what users see at signup or what is recorded as consent evidence. This git-checkout
mode is more tamper-resistant than the manifest. Use the manifest only when `.git` is unavailable
at runtime (for example a slim Docker image), and then:

- [ ] At image build time, BEFORE the `.git` directory is dropped, run:
  ```bash
  uv run manage.py build_legal_docs_manifest -o /app/legal_docs.manifest.json
  ```
- [ ] Bake the resulting manifest into a **read-only** layer of the image
- [ ] Set `LEGAL_DOCS_MANIFEST_PATH` to the absolute path of that file in
      production settings, e.g.:
      ```python
      LEGAL_DOCS_MANIFEST_PATH = "/app/legal_docs.manifest.json"
      ```
      `LEGAL_DOCS_MANIFEST_PATH` is a Django setting, not an environment variable. If it is set
      and the file is missing, reading a legal doc raises `ImproperlyConfigured` rather than
      falling back to git.
- [ ] Never regenerate the manifest at runtime — once built, the manifest is
      the source of truth in this mode, and an attacker with write access to it controls both
      the displayed content and the recorded `git_hash`
- [ ] Rebuild the manifest as part of every build whenever a legal doc has
      been edited and committed
- [ ] Run `uv run manage.py check` and confirm no legal-doc system-check
      warnings before promoting the image

---

## 11. GitHub Security Features

- [ ] Dependabot is enabled for dependency vulnerability alerts
- [ ] Dependabot security updates are configured for automatic PRs
- [ ] GitHub secret scanning is enabled on the repository
- [ ] Branch protection is enabled on `main`:
  - [ ] Require pull request reviews before merging
  - [ ] Require status checks to pass before merging
  - [ ] Require branches to be up to date before merging
  - [ ] Do not allow force pushes
  - [ ] Do not allow deletions
- [ ] Code scanning (CodeQL or equivalent) is enabled
