# Webhooks

FLS sends outbound webhooks to endpoints configured per site in the Django admin, the only webhook UI. An endpoint receives only its own site's events. Code lives in `freedom_ls/webhooks/`.

## Events

The shipped types and sample payloads are `FLS_WEBHOOK_EVENT_TYPES` and `WEBHOOK_EVENT_TYPE_SAMPLES` in `freedom_ls/base/webhook_event_types.py`. A deployment adds its own types with the `WEBHOOK_EVENT_TYPES` setting (`freedom_ls/webhooks/config.py`). The setting replaces the list, so set it to `FLS_WEBHOOK_EVENT_TYPES + [...]`: firing a type that is not in it raises `ValueError`. The admin's test send offers only the shipped types. A code that is also an audit action uses the same code and label in both.

Raise events with `fire_webhook_event` or `fire_webhook_event_for_site` (`freedom_ls/webhooks/events.py`). The first **silently drops** the event when it has neither a request nor a `site` argument.

Where events do not follow from their names:

- `user.signed_up` fires when the signup form saves the account, before email verification, and when an anonymous applicant's claim link creates an account. The claim can happen before the account has a password, while signups are off, and before the application is submitted, so it does not imply an application. It does not fire when a claim attaches to an existing account or is never followed.
- Accounts staff create when adding a learner send `learner.added` (with `account_created`), not `user.signed_up`.
- `course.completed` fires when the learner opens the course finish page with every item done, not at the moment the last item is completed.
- `registration.*` events cover self, staff and registration-rule changes, including from background tasks. Creating an inactive registration sends nothing.
- `cohort_registration.*` events name the cohort and course, no learner.
- A move between cohorts sends `cohort_membership.removed` then `cohort_membership.added` with a shared `move_id`.
- A restart sends only `registration.restarted`: no deactivation and no `registration.added`.
- `course.paused` and `course.resumed` cover learners' own pauses too (the learner is the actor). `course.resumed` also fires for an admin resume and when housekeeping finds a pause past its resume date.
- An educator changing a due date sends no event.
- `deadline.missed` fires once per missed deadline per learner, from the housekeeping run, so some time after it passes, whatever the policy says about notifying educators.

A course is taken per organisation, and each restart starts a new run. Most course events carry `organisation_id` and `course_progress_id`, which names the run (not a learner and course pair), so a receiver pairs registration with completion by it. Two organisations give two independent pairs. `registration.deactivated` and `cohort_registration.*` carry no `course_progress_id`.

Each delivery is an envelope of event id, type, UTC timestamp and data (`build_event_envelope` in `rendering.py`). Receivers should deduplicate on the id.

## Authentication and templates

An endpoint signs deliveries by default, in the [Standard Webhooks](https://www.standardwebhooks.com/) format with a generated per-endpoint secret (`signing.py`). The other mode omits the signature and authenticates through the header template, and requires a body template.

Jinja2 body and header templates reshape the request and can read `event` and the site's `secrets`; without a body template the standard envelope is sent. The admin validates templates on save. Named secrets are per site and [encrypted at rest](./security-and-data-handling.md#encryption-at-rest). Production refuses to start without `WEBHOOK_ENCRYPTION_SALT`.

## SSRF protection

With `DEBUG` off, `WebhookEndpoint.clean` requires HTTPS and rejects hosts resolving to any address that is not public, such as a private, loopback, link-local or shared (`100.64.0.0/10`) one. It runs only in model validation: a direct ORM save skips it.

**The check runs when an endpoint is saved, not at delivery.** Delivery resolves the host again, so DNS rebinding is unguarded.

## Delivery

Dispatch runs on the [background worker](./deployment.md#background-tasks). Retry, breaker and timeout constants are in `delivery.py`.

- **At most once per event and endpoint.** A unique `(event, endpoint)` delivery row stops a repeated job sending again. The gap: a worker crash mid-send leaves the row `pending`, and nothing sends it again.
- **No automatic retry.** A 5xx, 429, timeout or transport error marks the delivery `failed` and records `next_retry_at` with back-off, but nothing reads that field. Any other 4xx is `permanent_failure`. Recover with the admin's retry action, which resends on the same row.
- **Circuit breaker.** Consecutive failures disable an endpoint for a cooldown, and a success clears the state. Events raised meanwhile get no delivery row and are lost to that endpoint. This is separate from the admin's enable/disable toggle.

Each delivery row records the last attempt's status, latency and truncated response. It keeps the target URL, so it survives deletion of its endpoint. A test send creates its own event and delivery.
