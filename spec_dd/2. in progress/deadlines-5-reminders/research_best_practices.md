# Best practices: idempotent deadline-reminder sweep

Note: every URL in the References lists was fetched or surfaced by search in this run, and the claim it backs was checked against the page text. Claims with no verifiable source are marked "(unsourced: general practice)". Other systems' terms are attributed to them.

## 1. Sent record: unique-keyed, claim-then-send, at-least-once made effectively-once

**Recommendation.** One sent-record row per delivery, with a unique constraint on `(site, learner/registration, target, kind, anchor_date)`. The sweep claims the row first (`get_or_create`, or `INSERT ... ON CONFLICT DO NOTHING` and send only if the insert won), then raises the notification, both inside one `transaction.atomic()`. Both writes are in the same database, so they commit or roll back together. The notification row can itself serve as the outbox entry (unsourced: general practice, applied from the outbox pattern below).

- The transactional outbox pattern stores the message "in the database as part of the transaction that updates the business entities", so messages are sent "if and only if the database transaction commits". The relay "might publish a message more than once", so "a message consumer must be idempotent" (microservices.io). That gives the shape for both the in-app notification (same transaction) and the webhook (relay with retry).
- Brandur's idempotency-key design splits work into "atomic phases": local mutations in a transaction between foreign (external) mutations, with a recovery point committed as part of each phase's transaction. Apply it as: claim row (atomic phase), then external call, then mark delivered.
- A unique constraint turns a race into a clean conflict. Svix's dedupe-table guidance: "The insert acts as both a check and a claim. Whoever inserts first wins, and everyone else sees the constraint violation." Two overlapping runs therefore race on a check but not on a unique index.
- Postgres documents `ON CONFLICT DO NOTHING` as "simply avoids inserting a row"; with no conflict target it handles conflicts with all usable unique indexes. Only inserted rows are returned. The page states the atomic outcome guarantee for `DO UPDATE` and `DO SELECT`, not for `DO NOTHING`, so rely on the unique index for correctness and use `DO NOTHING` as the skip.
- Django `bulk_create(ignore_conflicts=True)` ignores rows that fail constraints such as duplicate unique values, but it "disables setting the primary key on each model instance". So a bulk claim cannot tell you which rows won. To send only for winners, claim with single inserts (or re-query by key), or write the notification and the sent record in the same bulk step.
- Keep Stripe's lesson on key scope: an idempotency key identifies one operation and Stripe compares incoming parameters with the original and errors if they differ. Here the key content is the operation identity: the target, kind and anchor date.
- A `notified_at` column on the target is simpler but cannot express several kinds or anchors per target (unsourced: general practice), so a keyed table is better here.

References:
- https://microservices.io/patterns/data/transactional-outbox.html
- https://brandur.org/idempotency-keys
- https://docs.stripe.com/api/idempotent_requests
- https://www.svix.com/resources/webhook-university/reliability/idempotency-and-deduplication/
- https://www.postgresql.org/docs/current/sql-insert.html
- https://docs.djangoproject.com/en/stable/ref/models/querysets/ (`bulk_create`, `ignore_conflicts`)

## 2. Catch-up semantics: windows, not exact times; send the most relevant one

**Recommendation.** Match on state ("is today at or past the trigger date, and has this key not been sent?"), never on "does the trigger equal today". A late run then still finds the work, and a missed run needs no special handling. Make each kind stale-aware:

- Compute the single applicable kind per learner and deadline at run time from the ladder `overdue > due today > approaching`. If the run is late and the date has passed, raise the overdue reminder and don't back-fill "approaching" or "due today" (unsourced: general practice).
- Offsets are windows. With offsets 7 and 1, a learner 5 days out who was never reminded gets the 7-day reminder once (the nearest offset already passed), not both. Pick the smallest offset at or past the current distance, with one sent record per offset (unsourced: general practice). Moodle's own wording points at the same behaviour: its "Assignment due soon" notification is sent 48 hours before the due date, and if the assignment is created less than 48 hours before, "the notification is sent as soon as possible". That is catch-up, not skip.
- Bound staleness. Set a cutoff (for example no "overdue" reminder more than N days past, none for completed or paused items) so the first run after an outage, or after the feature is enabled on existing data, doesn't flood the bell (unsourced: general practice). Schedulers name the same choice: Quartz calls a trigger that could not fire a "misfire" and offers misfire instructions, from fire-immediately to fire-all-missed-then-resume. A sweep that matches on state gets the "fire once, now" behaviour without needing a misfire policy.
- Re-check completion, pause and earlier-run status at send time in the claim transaction, since state may have changed since the scan (unsourced: general practice).
- Assume the scheduler is unreliable. Cron "can't even tell you if a job didn't run" and spawns overlapping copies unless locked (Cronitor). Celery beat's docs warn that "the tasks may overlap if the first task doesn't complete before the next" and that only one scheduler may run. Hence idempotent, overlap-safe, late-safe.

References:
- https://docs.moodle.org/500/en/Notifications
- https://dzone.com/articles/quartz-scheduler-misfire (misfire instructions)
- https://cronitor.io/guides/cron-jobs
- https://docs.celeryq.dev/en/stable/userguide/periodic-tasks.html

## 3. Re-arming when the anchor moves: key on the effective date, don't reset

**Recommendation.** Put the effective deadline date (the resolver's result) in the unique key as `anchor_date`. An extension or a pause end gives a new anchor, so new keys, so the reminders re-arm on their own. Old rows stay as history and audit trail. No reset job, no delete, no race with the extension action.

- Never reset or delete sent records on extension: it adds a check-then-act race and loses the "already told once for this date" fact if the extension is reverted. If the date goes back, the old key is already sent and stays quiet (unsourced: general practice).
- Compare resolved-equals-key, not "changed since". Store the anchor exactly as the resolver returns it.
- A new anchor closer than the next offset sends via the window rule in section 2, with no extra code.
- The idempotency-key principle supports this: a key names one operation, and the same key with different parameters is a different or misused operation (Stripe, Brandur).
- Docebo shows the failure to avoid. Its reminders hang off the "Course has expired" event with an end-of-validity date on the enrolment, and its support first said the notification "will not be triggered when the Soft Deadline is active", then corrected that "the correct behavior is for these notifications to be sent even when a soft deadline is active", calling the change a mistaken update with a fix. Correction to the earlier draft: Docebo does not deliberately silence reminders for soft deadlines; it did so by regression. The lesson stands: trigger on the resolved date and test soft-deadline and extended cases explicitly.

References:
- https://docs.stripe.com/api/idempotent_requests
- https://brandur.org/idempotency-keys
- https://community.docebo.com/product-q-a-7/notifications-for-courses-coming-due-soon-or-past-due-soft-deadline-on-and-learning-plan-course-validity-periods-14525
- https://community.docebo.com/product-q-a-7/due-today-user-notifications-2557 (surfaced by search; Docebo forum results)

## 4. Offsets, timezone and "due today"

**Recommendation.** A configurable list of offsets in whole days on the policy (one rule, several offsets), defaulting to 7 and 1 days before, plus the always-on "due today" and "overdue" kinds. Do not hard-code a ladder and do not make one rule per offset. Validate the list (distinct, positive, capped at 3 or 4 entries) so a bell can't be spammed (unsourced: general practice).

- Moodle core now ships two fixed reminders: "Assignments due in 7 days" (sent 7 days before) and "Assignment due soon" (sent 48 hours before). Correction to the earlier draft: it said 24h/48h. Warwick's institutional guide describes Moodle calendar reminders at 7 days, 3 days and 1 day before by default, which users can deselect. So 7 and 1 is a common default shape.
- Docebo needs one notification per reminder timing and, per its forum, cannot send "ON the due date" in the standard setup, which is the one-notification-per-offset design the idea wants to avoid.
- Canvas: no built-in pre-due reminder was found. The Due Date notification preference fires when an instructor changes a due date or creates or regrades an item, and university guides list the default as a weekly summary. Correction to the earlier draft: Canvas does not send a fixed "due soon" reminder per the sources found. The Canvas claim rests on university guides, not Canvas's own documentation.
- Django stores UTC, uses aware datetimes, and says "converting a datetime to a date isn't a deterministic operation": convert to the current zone first (`astimezone(tz).date()`). So compute `today` in the learner's, or failing that the site's, zone, and convert the deadline instant to a date in the same zone. "Due today" is `deadline_local_date == today_local`; "overdue" is the deadline instant has passed.
- DST: Python's `zoneinfo` datetimes "handle daylight saving time transitions with no further intervention", keeping wall-clock time across the change (adding one day to 12:00 gives 12:00 with a different offset). So do day arithmetic on aware local datetimes or dates, not 24h multiples of UTC instants. Celery notes the same trap: a `timedelta(days=1)` schedule is a 24-hour interval, and a crontab keeps the same local time.
- Cadence: with one sweep for many timezones, run at least hourly, or run daily per site and say so. A daily UTC run can raise "due today" after a 09:00-local deadline has passed (unsourced: general practice). Treat "due today" as valid until the deadline instant and "overdue" after it.

References:
- https://docs.moodle.org/500/en/Notifications
- https://warwick.ac.uk/services/digitallearning/support/guides/moodle-guides/reminders/
- https://community.docebo.com/product-q-a-7/notifications-for-courses-coming-due-soon-or-past-due-soft-deadline-on-and-learning-plan-course-validity-periods-14525
- https://support.canvas.fsu.edu/kb/article/923 (Due Date notification triggers)
- https://sjsu.edu/cfeti/teaching-resources/software/canvas/student-resources/canvas-notifications-default-settings.php (Canvas default notification settings; surfaced by search)
- https://docs.djangoproject.com/en/stable/topics/i18n/timezones/
- https://docs.python.org/3/library/zoneinfo.html
- https://docs.celeryq.dev/en/stable/userguide/periodic-tasks.html

## 5. Rollup / batching for educators

**Recommendation.** Coalesce on `(recipient, scope = cohort + course, day)`: one notification per educator per cohort and course per local day, holding a count and a bounded list of learner names (capped, "and N more"), updated in place while unread, with a new row only once it is read or the day rolls over (unsourced: general practice, built on the digest shapes below).

- Combine both rules: per day alone can fill the bell on consecutive days; "while unread" alone can hide a new day's problems behind a stale item. Reuse the open item if it is unread and from today, else create one.
- Rollup needs its own idempotence. Count each learner and deadline pair once, via the learner-level sent record, so a rerun doesn't double count.
- Recipients: the narrowest group that can act (educators of that cohort or course), respecting the policy's "notify educators" switch at resolve time.
- The industry shape: Novu's digest "collects events over time", grouped "per subscriber (and optional grouping key)", continuing once per window. Courier batches per user with category sub-keys and a count that can exceed the retained items. LMS products already roll up overdue for managers: Skillsoft Percipio sends managers a daily summary of direct reports with overdue assignments; Docebo has a manager digest that by default lists all not-yet-completed courses of the targeted learners in a single notification, with a split option. Treat the in-app rollup as the same shape on the bell.
- Several deadlines falling due together for one learner: learner digests exist too (Docebo's "learner has yet to complete" digest is per learner), which supports one notification per learner and kind listing the items (unsourced: general practice for the in-app grouping).

References:
- https://docs.novu.co/platform/workflow/digest
- https://www.courier.com/docs/platform/automations/digest/
- https://documentation.skillsoft.com/en_US/percipio/Content/A_Administrator/adm-emails-assigndigestmgr.htm
- https://community.docebo.com/product-q-a-7/course-has-expired-digest-notification-for-managers-11912

## 6. Keeping the scan cheap

**Recommendation.** A two-level sweep: a small coordinator loops over sites and enqueues one task per site (and per chunk within a large site). Each task is bounded in duration and idempotent, so a killed or retried task is harmless.

- Celery's docs: "Ideally task functions should be idempotent", and it is "better to split the problem up into many small tasks rather than have a few long running tasks". A task that blocks can stop the worker doing other work. This matches the `WORKER_MAX_TASK_SECONDS` constraint.
- Filter in SQL with an indexed range (`effective_deadline` between `now - cutoff` and `now + max_offset`, incomplete only), plus `NOT EXISTS` on the sent-record key. If the effective date is resolved in Python from several sources, persist or annotate it so the range filter runs in the database. A Python full scan is the main scaling risk (unsourced: general practice).
- Chunk with keyset pagination (`id > last_id ORDER BY id LIMIT N`), not OFFSET. Use The Index Luke: big offsets "impose a lot of work on the database" and inserts between pages cause drift, while keyset "is even faster than offset" and "solves the problem of drifting results". Use `.iterator(chunk_size=...)`: Django defaults to 2000 without prefetching, and `prefetch_related` works with `iterator()` only when `chunk_size` is given.
- Hand the next chunk to a new task when a time budget is used up, with margin below the worker limit. The next run picks up the rest because the work is idempotent.
- Overlap: `select_for_update(skip_locked=True)` ignores locked rows, so a concurrent run skips them (it needs a transaction, is supported on PostgreSQL, and has no effect on SQLite). Advisory locks: `pg_try_advisory_lock` returns true or false "without waiting"; session-level locks ignore transaction rollback and are held until released or the session ends, while `pg_try_advisory_xact_lock` is released at transaction end, which is safer with connection pooling. The unique key remains the real guarantee.
- Per-site fan-out isolates failures: one site's error is caught without stopping the rest (unsourced: general practice).

References:
- https://docs.celeryq.dev/en/stable/userguide/tasks.html
- https://use-the-index-luke.com/no-offset
- https://docs.djangoproject.com/en/stable/ref/models/querysets/ (`iterator`, `select_for_update`)
- https://www.postgresql.org/docs/current/functions-admin.html (advisory lock functions)
- https://www.postgresql.org/docs/current/explicit-locking.html (session vs transaction level advisory locks)

## 7. Once-only webhooks for time-driven events

**Recommendation.** Give every `deadline.missed` event a stable id derived from the sent-record key (a stored UUID, or `uuid5`, per `(registration, target, anchor_date, kind)`), sent in the payload and a header. The sender guarantees at-least-once; receivers dedupe on the id.

- The Standard Webhooks spec: `webhook-id` is "the unique webhook identifier" and "remains the same no matter how many times a webhook that has failed is retried", while the timestamp updates per retry. It is "often used as an idempotency key", and it is "up to the webhook producer to retry".
- Stripe: endpoints "might occasionally receive the same event more than once", so log processed event ids. Stripe also notes that sometimes two separate Event objects are generated, and a business key (object id plus event type) is needed. Because our id derives from the business key, this is covered.
- GitHub: the `X-GitHub-Delivery` header lets receivers check each delivery is unique, a redelivery keeps the original value, and the server should answer 2XX within 10 seconds, processing asynchronously.
- Svix: the id "stays the same across retries, which is what distinguishes a retry from a genuinely new event", and "exactly-once processing is a property of your handler, not of the pipeline".
- Claim the event row first (unique), then deliver with retry and backoff. A crash after the claim and before the HTTP call is recovered by the delivery retry, not by the sweep re-firing (outbox pattern, section 1).
- Because the id derives from the effective date, an extension that moves the date and is then missed again gives a distinct, legitimate second event, and a rerun for the same date gives none (unsourced: follows from the key design).
- Include the deadline date and the detection timestamp in the payload and document that "missed" is detected at the sweep, not at the instant (unsourced: general practice). Fire the missed webhook independent of the learner notification and the pause skip rules, as the idea settles.

References:
- https://github.com/standard-webhooks/standard-webhooks/blob/main/spec/standard-webhooks.md
- https://docs.stripe.com/webhooks (see "Handle duplicate events")
- https://docs.github.com/en/webhooks/using-webhooks/best-practices-for-using-webhooks
- https://www.svix.com/resources/webhook-university/reliability/idempotency-and-deduplication/

## Summary of choices for the spec

1. Unique sent-record keyed `(site, registration, target, kind, anchor_date)`, claimed in the same transaction as the notification; bulk claims cannot report which rows won.
2. State-based, windowed matching; collapse to the most relevant kind; a staleness cutoff; assume scheduler lateness and overlap.
3. Effective date in the key, so extensions re-arm with no reset.
4. Policy-held list of offsets (default 7 and 1 days), dates compared in the local zone, day arithmetic on dates.
5. Educator rollup keyed per educator, cohort and course, coalescing while unread and per day.
6. Per-site coordinator, keyset-chunked small tasks, SQL-side range filter, time budget below the worker limit, transaction-level locks or skip_locked for overlap.
7. Stable event id derived from the key, outbox claim, at-least-once delivery, receiver dedupe.

## References (all verified in this run)

- https://microservices.io/patterns/data/transactional-outbox.html
- https://brandur.org/idempotency-keys
- https://docs.stripe.com/api/idempotent_requests
- https://docs.stripe.com/webhooks
- https://www.svix.com/resources/webhook-university/reliability/idempotency-and-deduplication/
- https://github.com/standard-webhooks/standard-webhooks/blob/main/spec/standard-webhooks.md
- https://docs.github.com/en/webhooks/using-webhooks/best-practices-for-using-webhooks
- https://www.postgresql.org/docs/current/sql-insert.html
- https://www.postgresql.org/docs/current/explicit-locking.html
- https://www.postgresql.org/docs/current/functions-admin.html
- https://docs.djangoproject.com/en/stable/ref/models/querysets/
- https://docs.djangoproject.com/en/stable/topics/i18n/timezones/
- https://docs.python.org/3/library/zoneinfo.html
- https://docs.celeryq.dev/en/stable/userguide/periodic-tasks.html
- https://docs.celeryq.dev/en/stable/userguide/tasks.html
- https://cronitor.io/guides/cron-jobs
- https://use-the-index-luke.com/no-offset
- https://docs.moodle.org/500/en/Notifications
- https://warwick.ac.uk/services/digitallearning/support/guides/moodle-guides/reminders/
- https://support.canvas.fsu.edu/kb/article/923
- https://community.docebo.com/product-q-a-7/notifications-for-courses-coming-due-soon-or-past-due-soft-deadline-on-and-learning-plan-course-validity-periods-14525
- https://docs.novu.co/platform/workflow/digest
- https://www.courier.com/docs/platform/automations/digest/
- https://documentation.skillsoft.com/en_US/percipio/Content/A_Administrator/adm-emails-assigndigestmgr.htm

Dropped as unverifiable or dead: the old Svix best-practices URL (404), the Canvas community notification URL, the Moodle "Assignment settings" page, the GitHub changelog, Apple's `threadIdentifier` page (no body returned), standardwebhooks.com (homepage links only; the spec on GitHub replaces it), and the Django transactions and Martin Fowler idempotent-receiver citations as sources for specific claims here.

status: ok · reason: URLs fetched or found by search and claims corrected (Moodle offsets, Canvas, Docebo soft-deadline, bulk_create caveat); some points marked unsourced
