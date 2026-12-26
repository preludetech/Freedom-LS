# Deployment

FLS is a library and is never deployed standalone. A deployment is a host (concrete) project that installs `freedom_ls` as a git submodule and supplies settings, content and infrastructure. This doc is what the application requires of that host. Backups, hardening and the rest of the operator's side are in [shared responsibility](./security-and-data-handling.md#shared-responsibility); the [deployment security checklist](../deployment-security-checklist.md) has the pre-launch steps.

Put a production default that every host should get in `freedom_ls/deployment/settings_defaults.py`, which hosts import, so a fix reaches them on their next version update. `config/settings_prod.py` shows the wiring.

## Background tasks

Production uses Django's task framework with a database-backed backend in PostgreSQL, with no Celery, Redis or broker; queued tasks show in the admin. Dev and test run tasks inside the request, so neither needs a worker. A task can be delivered more than once, so make every task safe to repeat.

**`manage.py fls_run_worker` is a required long-running process.** Without it, work is accepted and never runs:

- [webhook delivery](./webhooks.md#delivery)
- cohort report generation (the report stays pending)
- registration rule evaluation
- deadline reminders and missed-deadline notifications
- large bulk actions and learner imports
- content repo saves started from the Django admin
- outgoing email, which is queued by default

A host with no worker sets `EMAIL_BACKEND` to Django's SMTP backend, which sends inside the request with no retries. Set `EMAIL_TIMEOUT` either way, or a stalled mail host can hang the sender. The queue retries temporary refusals and reports undeliverable mail to Sentry; see [queued email](./security-and-data-handling.md#queued-email).

The worker touches a heartbeat file that an external probe can poll, and exits if its loop stalls. A long task keeps the heartbeat alive up to `WORKER_MAX_TASK_SECONDS`, past which it counts as hung (`freedom_ls/deployment/worker.py`).

**A content repo save needs more from the worker's host**: direct HTTPS access to the git host (the clone ignores proxy environment variables) and temporary disk space for the repo's latest commit, but no `git` binary. A repo that does not commit its `_optimised/` images has them encoded again on every save, which slows each one. With a single worker, a long save holds up other background work, queued email included. Which hosts it may clone from: [content repo clones](./security-and-data-handling.md#request-and-content-protections).

**`manage.py fls_run_housekeeping` is a required scheduled process, and the host supplies the schedule.** Run it at least hourly: it resends overdue email, sends deadline reminders (late if run less than daily), and announces course resumes that have come due. It also completes quiz sittings whose time ran out or whose learner left, prunes old rows and expired sessions, and closes work a dead worker left behind. That last step matters for cohort reports: a cohort may have one report in flight, so a stranded one blocks the next request. A task orphaned this way is marked failed and is not rerun. Unpicked tasks are reported as the sign that no worker is running. It reports to Sentry and exits non-zero when something needs attention. The full list of sweeps is `run_housekeeping_sweeps` in `freedom_ls/deployment/housekeeping.py`.

## Storage

Media goes to S3-compatible object storage (Cloudflare R2) in three buckets by sensitivity:

- anonymously readable branding;
- course content, which is private, holds no personal data and can be rebuilt from the content repo;
- private user data (cohort reports, learner and applicant uploads, profile pictures), which a leaked credential should reach least.

Several storage aliases share these buckets, and each resolves on its own, optionally with its own credentials, so a token can be scoped to the private bucket alone. Aliases and variables: `freedom_ls/deployment/storage.py` and `.env.example`. An alias with no bucket falls back to local disk, a development convenience that `check --deploy` reports as an error. Media is private by default with time-limited signed links: see [media files](./security-and-data-handling.md#media-files).

Static files are served compressed and cache-busted by the application, so no static file server is needed.

## Host requirements

- **TLS proxy.** Production trusts the proxy's forwarded scheme for the HTTPS redirect and HSTS, and a named header for the client IP. Both have trust preconditions: see [production settings](./security-and-data-handling.md#production-settings-a-host-must-carry) and [client IP address](./security-and-data-handling.md#client-ip-address).
- **Request body size at the edge.** Allow comfortably more than the larger upload cap: `MAX_BYTES` in `freedom_ls/accounts/validators.py` (a 10 MB profile picture) or `MAX_UPLOAD_BYTES` in `freedom_ls/form_engine/uploads.py` (6 MB per file). No FLS setting or check can see this, and an edge set lower shows its own bare error before FLS's in-form message.
- **WeasyPrint libraries.** Cohort reports need Pango, cairo, gdk-pixbuf and HarfBuzz at runtime. Reports bundle their fonts. WeasyPrint loads lazily, so a host missing the libraries boots and fails when a report is generated.
- **Required secrets.** Secrets come from environment variables, and a missing `SECRET_KEY` or `WEBHOOK_ENCRYPTION_SALT` stops the application at startup.
- **PostgreSQL.** `DB_SSLMODE` defaults to `prefer`, which suits a database on the same host; use a stricter mode for an external one. Persistent connections are health-checked, so a database restart does not fail the next request.
- **Logs.** Production logs to stdout only. The container log driver caps and rotates them.
- **Health probes.** Gate traffic on `/health/readiness/`, which checks the database. `HEALTH_READINESS_CHECKS` replaces the list of checks, so keep `health_check.checks.Database` in it when adding one. The probe leaves out applied migrations, which belong in a deploy smoke test. `/health/liveness/` checks no dependency, so a database blip cannot cause a restart loop. Both are exempt from the HTTPS redirect.
- **Maintenance page.** `freedom_ls/base/templates/503.html` depends on nothing else running. FLS never serves it and has no maintenance mode: point the proxy at it.

Optional services are off while their ID or token is unset:

- Sentry: `freedom_ls/deployment/config.py`; a DSN without `SENTRY_RELEASE` raises a warning, and `/sentry-debug/` (staff only, `freedom_ls/deployment/urls.py`) confirms events arrive. See [error tracking](./security-and-data-handling.md#error-tracking).
- PostHog: `freedom_ls/deployment/config.py`.
- Google, Meta and TikTok tags: `config.py` in `freedom_ls/google_tag/`, `freedom_ls/meta_pixel/` and `freedom_ls/tiktok_pixel/`, with [analytics and advertising](./security-and-data-handling.md#analytics-and-advertising), [Google setup](../how%20tos/google-analytics-and-ads.md) and [pixel setup](../how%20tos/meta-and-tiktok-pixels.md). One GA4 property serves every site of a deployment, told apart by hostname.

## Deploy sequence

Before deploying, run the [conformance suite](./configuration-and-extension.md#conformance-suite) against the host's settings.

1. At image build, run `npm run tailwind_build` with `FLS_THEME` set. Cohort reports take their colours from the built stylesheet and fail to generate without it.
2. `manage.py collectstatic`.
3. `manage.py migrate`.
4. `manage.py load_cities`, on every deploy of a host with the optional `freedom_ls.public_profiles` app. It loads the city list bundled with FLS and is safe to repeat (`load_cities` in `freedom_ls/public_profiles/cities.py`). No system check reports a missed run, which leaves learners with no province or city to pick.
5. `manage.py createcachetable`. Production's cache is a database table that no migration creates; login and signup rate limits live in it, so they hold across restarts and processes.
6. `manage.py check --deploy`, which catches a missed cache table and misplaced storage aliases.
7. Restart the web process and `fls_run_worker`, with `fls_run_housekeeping` scheduled.

**First run only, by hand:** `manage.py setup_initial_prod_data <admin-email> --site-name "<Display Name>"` creates the site, the administrator and its verified email. It prints a generated password once and stores it nowhere, so run it from a terminal that keeps no log, never from the automated deploy. A rerun leaves an existing administrator's password alone. It refuses an address held by an ordinary account. `--site-name` names the installation in email subjects, reports and the navigation bar; `HEADER_TITLE` overrides it.
