# Research: prior art for deadlines-5-reminders

Topic `prior_art`. Question: what has already been tried for this, here or elsewhere, and what
happened? Paths are relative to the repo root. Terms follow
`claude_plugins/fls-dev/skills/domain-glossary/SKILL.md` (`Learner`, `Cohort`, `Organisation`,
`CourseProgress`, `LearnerCourseRegistration`, `CohortCourseRegistration`, `ContentCollectionItem`).
Format: what was tried -> what happened -> what it means for this spec.

## 1. Here: the Deadlines effort so far

### 1.1 The original deadlines (Feb 2026) and the deactivation

- **Tried.** `spec_dd/3. done/2026-02-19_19:25_deadlines/` built `CohortDeadline`,
  `StudentDeadline` and override models in `learner_management`, with a read-time lock on hard
  deadlines and soft/hard badges in the table of contents. Nothing was sent to anyone: no
  reminder, no notification, no webhook, no sweep.
- **What happened.** `spec_dd/3. done/2026-02-21_16:30_deadlines_deactivate/1. spec.md` added
  `DEADLINES_ACTIVE` because the deadline queries cost a lot on every course page and most
  deployments did not use deadlines. It gated reads only: no deadline queries, badges or locking when
  off. The decision recorded was "check config at query sites, not in utility functions". The old
  models were later replaced by `freedom_ls/deadlines` (spec 1 onward;
  `spec_dd/1. next/deadlines/research_deadline_integration_points.md` section 8 lists the removal
  touch points).
- **Means for this spec.** Cost on the read path was a real problem, so a sweep that resolves every
  learner's effective deadline must be cheap and must not run per request. The idea's "keeps the
  sweep cheap" open question is a repeat of a lesson already learned. There is no existing reminder
  code to reuse or avoid.

### 1.2 Spec 1: dates and overdue (`2026-10-25_17:46_deadlines-1-dates-and-overdue`)

- **Tried.** One resolver for effective due instants. `is_overdue(resolved, completed, now)` in
  `freedom_ls/deadlines`. Overdue is derived on read and nothing is stored: "Overdue means
  `now > due_at`", due at the end of the local day (23:59:59.999999 in the site time zone) unless a
  `due_time` is set. A passed time limit end makes an incomplete course overdue. A fixed date earlier
  than registration still applies, so a late registrant is overdue at once.
  Learner copy is "Deadline" and "Missed deadline", never "Due" or "Overdue"
  (`1. spec.md` lines 21 to 60, 215 to 217).
- **What happened.** QA found 0 bugs (noted in
  `2026-11-15_13:44_deadlines-3-extensions-and-pause/research_prior_art.md` line 30). It explicitly
  left reminders to spec 5 (`idea.md` line 83, `1. spec.md` line 38).
- **Means for this spec.**
  - "Overdue" has no stored state, so the sweep has to decide "newly overdue" itself and keep its own
    sent record. There is no `overdue_at` to select on.
  - A learner registered after a fixed due date is overdue the moment they register. A naive
    "overdue" sweep would fire an overdue reminder and a `deadline.missed` webhook for every such
    learner on first run. The spec has to say whether that is wanted.
  - Learner-facing copy for the new categories must use "Deadline" and "Missed deadline", not
    "overdue" or "due". The idea's "Learner categories: approaching, due today, overdue" are internal
    names only.
  - The due boundary is end of the site's local day, so "due today" and "overdue" depend on the site
    time zone, not `TIME_ZONE` (see 1.5).

### 1.3 Spec 2: consequence policy (`2026-11-01_23:53_deadlines-2-consequence-policy`)

- **Tried.** A layered policy (registration, cohort, organisation, course, site, settings) with
  three-state switches: `mark_overdue`, `close_items`, `end_course_access`, `notify_educators`, plus
  a grace window. Defaults: only `mark_overdue` on (`1. spec.md` lines 54 to 98, 160). The loader is
  `get_deadline_policy()` with `resolve(record)` and a bulk `resolve_for(records)`.
- **What spec 2 said `notify_educators` does.** Nothing. "`notify_educators` is stored and resolved
  only." Raising it is spec 5 (`1. spec.md` line 47, `2. plan.md` line 45, `idea.md` lines 16 and
  86). The plan says no `raise_notification` and no webhook. `research_codebase.md` section 8 says
  the same.
- **Its own research warned of the hazard.** `research_prior_art.md` lines 169 to 171: the Docebo
  failure (overdue reminders silently suppressed on a flag) "moves to spec 5; the policy needs the
  switch to be an ...". `research_known_complaints.md` line 56 says the setting "needs a clear scope
  (overdue only, not after completion) when spec 5 raises it".
  `research_reference_implementations.md` line 69: Moodle treats educator notification as its own
  setting, not a consequence of the late flag.
- **Also decided.** The overdue mark shows at the due instant, not after the grace window (decision
  8). Closing and access end apply after the grace window (decision 6). `mark_overdue` off hides the
  mark but keeps the date; whether it hides a learner from overdue lists is left to spec 7.
- **Means for this spec.**
  - Educators are told only when the resolved `notify_educators` is on. The sweep resolves per
    `CourseProgress` (the registration layer is the row of whichever registration minted it, decision
    4), so the sweep must use the bulk `resolve_for`, not one resolve per learner.
  - The grace window moves close and end, not overdue. The overdue reminder and `deadline.missed`
    follow the due instant (decision 8) unless this spec decides otherwise. That is a decision this
    spec has to state, because Docebo-style "soft" semantics are where silent suppression came from.
  - The learner reminders are not gated by any policy switch today (the idea says nothing switches
    them off). `mark_overdue` off means the learner sees no overdue mark, yet the idea would still
    send an "overdue" reminder. Decide whether `mark_overdue` off suppresses the learner's overdue
    reminder. Silent suppression is the documented failure, but a reminder naming an overdue state
    the learner cannot see is the opposite inconsistency.

### 1.4 Spec 3: extensions and pause (`2026-11-15_13:44_deadlines-3-extensions-and-pause`)

- **Tried and built.** `CoursePause`, `DeadlineExtension`, the shift inside the resolver, and
  `pause_course`, `resume_course`, `announce_planned_resume`, `extend_deadline` in
  `freedom_ls/deadlines/actions.py`. Decisions that bind this spec (`1. spec.md`):
  - **Decision 1:** the shift is computed when read, never stored. Reminders that read the resolver
    move with extensions and pauses for free. Its research (`research_known_complaints.md` L2, L7;
    `research_prior_art.md` C34) cites Moodle MDL-85113 (extension does not change the due date, so
    notifications keep following the original date) and Docebo (reminders anchored to enrolment date
    do not follow extended deadlines).
  - **Decision 3:** a shift applies to an item only if the item was unmet when the shift began.
  - **Decision 5:** an open pause counts up to `now`, so nothing becomes overdue during a pause.
  - **Decision 6:** a pause ends at the earlier of `ended_at` and the planned resume instant. Read
    paths never write. `pause_course` and `announce_planned_resume` are the two writers that close a
    passed planned pause; whichever closes it announces it, once.
  - **Decision 13:** the services are the only writers; spec 5's sweep calls them.
  - **Decision 14:** the sweep announces a planned resume through `announce_planned_resume`, with
    no actor, and it notifies the learner too (listed as an assumed default under "Open questions";
    the idea only assigned the webhook to spec 5). Staff pauses and extensions notify the learner;
    self-pauses do not (`research_deadline_integration_points.md` section 2).
  - **Scope:** "A paused record gets no reminder; spec 5 reads `CourseDeadlines.pause` to skip it"
    (`1. spec.md` lines 39 to 40). Educator notifications on pause or extension are not raised
    (research C22).
- **The announce contract as built** (`freedom_ls/deadlines/actions.py` lines 215 to 247,
  `freedom_ls/deadlines/models.py` lines 418 to 432):
  - `CoursePause.objects.due_for_announcement(now, site)` takes a `Site` object, not an id. It
    filters `site=site` itself, `resume_announced_at` null, `planned_resume_on` not null and `<=` the
    site-zone date of `now`.
  - `announce_planned_resume(pause, *, now=None) -> bool` locks the `CourseProgress`, checks the
    planned instant has passed, then claims `resume_announced_at` with a conditional update
    (`filter(resume_announced_at__isnull=True).update(...)`, a row count of 1 means "claimed"). It
    sets `ended_at` to the planned instant if null, then `_record_resumed` writes the audit entry,
    fires `course.resumed` with `planned: true` through `fire_webhook_event_on_commit(..., site)` and
    notifies. It returns False when not yet due or already announced.
  - A staff `resume_course` sets the same `resume_announced_at`, so the sweep never fires a second
    resume webhook after a staff resume.
- **What QA found** (`qa_report.md`, 27 tests, 4 bugs):
  - B1 "Paused since" rendered in UTC, not the site zone. Fixed.
  - B3 the planned resume day shown as its midnight instant ("18 Nov, 00:00"). The fix was to carry
    the date (`planned_resume_on`), not the instant. Fixed.
  - B4 "(+1 days)": pluralisation. Fixed with the shared `days_text` helper.
  - B2 unstyled admin inputs. Fixed.
  - The QA data-helper note (line 122): "TIME_ZONE is UTC so `timezone.localdate()` gave yesterday".
    The planned resume date is a site-zone date, and a UTC `localdate()` is a day behind it. The
    sweep must compare in the site's time zone. `due_for_announcement` does; any new date arithmetic
    in the reminder sweep must go through `site_time_zone(site)` too.
  - Unresolved: an order-dependent test isolation failure
    (`audit_log/tests/test_actions.py::test_course_progress_actions_describe_their_details`, a Mock
    left in the audit action registry under `-n 4`). New sweep tests that patch registries risk
    adding to it.
  - Time-limit item: the resume shift rounds a pause "a minute past whole days" up a day (QA note,
    line 139). Reminder anchor dates therefore move by whole days, never by hours.
- **Means for this spec.**
  - The announce path is already idempotent, and the sweep adds no sent record for resumes. The
    sweep is a loop: for each site, for each pause in `due_for_announcement(now, site)`, call
    `announce_planned_resume(pause)`. Count only True results. A second run finds nothing, and a
    staff resume that raced it returns False.
  - The idea says the sweep "fires spec 3's resume webhook". Per the built code it does not fire
    the webhook itself: `announce_planned_resume` does, plus the audit entry and the learner
    notification. The sweep must not also fire `course.resumed`, or a pause would announce twice.
    Treat the idea's wording as "calls `announce_planned_resume`".
  - Ordering inside a run: announce planned resumes before the reminder scan reads the pause state, or
    both reads must agree. Pause is evaluated at read time (planned resume instant passed counts as
    ended without a write), so a pause whose planned resume has passed but is not yet announced is
    already "not paused" for the reminder scan. A learner could then get "approaching" reminders on
    the same run as the "course resumed, deadlines moved by N days" notification. Both are correct
    individually; decide the order (announce first) so the resume notice reads first.
  - Because the resume shift only applies to items unmet at pause start, a learner who
    completed an item before the pause gets no reminder for it even after resume. The
    "incomplete only" rule in the idea already covers this.

### 1.5 Spec 8: per-placement dates and its review fixes

- `2026-11-03_05:13_deadlines-8-per-placement-dates` moved a deadline's attachment to the
  placement (`ContentCollectionItem`). `2026-11-17_11:42_deadlines-8-review-fixes` fixed bugs in how
  placement due dates move on a partial reload (3 QA bugs: content reset left `CoursePart` rows, a
  validator header counted errors as files, an override picker could not tell two placements of one
  topic apart; plus a signal test failure that was fixed by changing the test).
- **Means for this spec.** A topic can be placed twice, so the unit of a reminder is the placement
  (`collection_item_id`), not the content item. The picker bug (B3) is the same error class: keying
  by title or content file merges two placements. The sent record must key on the placement and the
  `CourseProgress`, not the topic.

### 1.6 Learner-interface design (`2026-11-10_15:16_design_learner-interface-deadlines`)

- Established where a learner sees dates (dashboard card, course detail, outline) and the "Missed
  deadline" chip. Its research (`research_prior_art.md` line 43) records that `deadlines-5-reminders`
  is the argument for better in-page display, because learners otherwise learn of a date only by
  opening the course or dashboard. The notification's `url_builder` is the existing
  `course_home_url`.
- **Means for this spec.** The notification target is the `CourseProgress` or the course;
  the link lands where the "Deadline" row is already shown.

## 2. Here: sweeps and housekeeping before this spec

### 2.1 What exists in `freedom_ls/deployment/housekeeping.py` today

- `run_housekeeping_sweeps()` (line 294 to the end) is a flat sequence of independent steps, each in
  its own `try/except DatabaseError` (or `SWEEP_FAILURES = (CommandError, DatabaseError)` for the
  call_command ones). Each failure calls `sentry_sdk.capture_exception` and appends to
  `sweep_failures`; findings and notes are separate lists. Current steps: `prune_db_task_results`,
  `clearsessions`, late-unpicked-task check, orphaned running task reap, orphaned report reap, stale
  import previews, three bulk-record sweeps, mail sweeps (`requeue_due_outbound_email`,
  `recover_stuck_outbound_email`, `prune_outbound_email`), referral touch/hit prunes, then the
  sitting sweeps `complete_expired_sittings` (`form_engine/sweeps.py`) and
  `complete_disturbed_sittings` (`learner_interface/disturbance.py`).
- The two sitting sweeps are the closest precedent for a reminder sweep:
  `form_engine/sweeps.py` uses `_base_manager` ("every site's sittings are in scope"), returns a
  `NamedTuple(completed, failed)`, wraps each item in `try/except Exception` that reports to Sentry
  and counts a failure so one bad row cannot strand the rest, takes no lock of its own (the called
  method locks and re-checks), and the caller turns `failed` into a `sweep_failures` entry.
- `housekeeping.py` already imports from `form_engine`, `learner_interface`, `learner_management`,
  `mail`, `referral_tracking` and `reports`. The idea's open question about the layering check
  ("whether `deployment` may import `learner_management` and `comms`") is already largely answered
  by the file; the remaining check is the new edge to `deadlines` and `comms` against
  `test_organisation/import_contracts.toml` (the `retry-sent-emails` QA lists that file as changed
  when it added its sweeps). `research_deadline_integration_points.md` section 1 noted "`deployment`
  does not depend on `deadlines`; spec 5 adds that edge".

### 2.2 `prepare-to-deploy` (`2026-08-30_16:11_prepare-to-deploy`)

- **Tried.** `fls_run_housekeeping` as an FLS-owned command, independent sweeps, non-zero exit on a
  sweep failure, a heartbeat file withheld on failure, `findings` that exit non-zero without
  withholding, `notes` that do neither (`research_housekeeping_command.md`, `qa_report.md` section 8).
- **What happened / settled.** `call_command` does not catch `CommandError`, so each sweep has its
  own try. A sweep that raises is reported to Sentry explicitly because Sentry's Django integration
  never sees a caught exception. A sweep must be safe to run twice and at any time. `qa_report.md`
  8.1 to 8.4: a worker problem is a `finding`, not a housekeeping-container failure.
- **Means for this spec.** The reminder sweep returns counts, adds a `notes` line ("Raised N
  deadline reminders"), and a `sweep_failures` line on error. Report a failure in one site or one
  learner without stopping the rest.

### 2.3 `retry-sent-emails` (`2026-11-12_23:16_retry-sent-emails`)

- **Tried.** A due-row requeue sweep, a stuck-sending recovery sweep and a prune, in
  `run_housekeeping_sweeps`, stating "at least hourly".
- **QA findings** (`qa_report.md`): B4 `fls_run_housekeeping` always exited non-zero in dev because
  `prune_db_task_results` refuses the immediate backend (fixed: skipped with a note when the default
  backend is not a `DatabaseBackend`); the spec contradicted itself on a retention anchor
  (`created_at` versus `last_attempt_at`), and the QA seed missed it. Memory pressure stopped the full
  test run before it finished.
- **Means for this spec.**
  - Under the `ImmediateBackend` (dev and tests) a task enqueued from the sweep runs inline,
    in the same process. Under `DatabaseBackend` in production it is deferred to a worker. Tests
    must cover both.
  - A spec that describes a time anchor in two places can contradict itself; pick one anchor for
    "sent once per learner and effective deadline" and state it once.
  - Cadence: the deployment provides it. State the cadence this spec needs in
    `docs/product/deployment.md` (as `retry-sent-emails` did with "at least hourly"). A reminder
    keyed on "due today" needs at most daily; the planned-resume announcement benefits from hourly.

### 2.4 Notifications: `user-communication-1-notifications-core` and siblings

- **Tried.** `raise_notification(*, user, category, target, site_id, data)` in `freedom_ls/comms/notify.py`.
  Registry `FLS_NOTIFICATION_CATEGORIES` with `rollup=True` support: while a user's notification for
  the same target is unread, a new event updates that row (bumps `created_at`, clears `seen_at`) and
  enqueues no delivery. `mark_notifications_read(user, target, site_id, condition)` clears on open.
  Categories shipped: `course.registered`, `course.completed`, `message.received` (rollup); spec 3
  added `course.paused`, `course.resumed`, `deadline.extended` (notification plus audit plus webhook).
- **QA** (`2026-09-27_00:24_user-communication-1-notifications-core/qa_report.md`): 0 bugs, 5.5
  confirms two reloads of the finish page raise exactly one completion notification (idempotent at
  the source), 5.7 shows a webhook and a notification are separate. Noted: a transient "Couldn't load
  your notifications" and the bell polls (18 to 30 s), so a burst does not need push.
- **Skill rule** (`research_deadline_integration_points.md` section 2): a burst of events about
  one target is one notification (`rollup=True`); a notification and a webhook are separate; a new
  category needs the five-question checklist; the user's own action never notifies them.
- **`user-communication-2-notification-email` idea** (`spec_dd/1. next/user-communication-2-notification-email/idea.md`):
  - Line 127 to 128 excludes "New notification events or categories, including deadline-approaching
    reminders or any other event produced by a periodic scan". The deadlines effort owns them.
  - Open there (line 88): a "time-sensitive" attribute on a category that keeps it from being turned
    off or digested. Reminders are the candidate. Open (line 101 to 104): what email does with a
    rolled-up notification that is updated after being emailed.
  - Line 113 to 114: "send the overdue digest once on the next run, never two for the same period"
    is the same idempotency requirement as this spec.
  - `user-communication-2` depends on `retry-sent-emails`, so email is not a delivery path yet.
    Every category this spec adds is in-app only. The idea's "settles nothing there" is consistent.
- **Means for this spec.**
  - The educator overdue category is a rollup. The rollup key is the target. Choosing the target
    decides the granularity: target the cohort registration (or course) and "while unread" gives one
    row per educator per cohort and course. The notification's `data` carries the count, which
    rollup has to update rather than keep (the rolled-up row shows the latest message text, so the
    message must be generic or recomputed, not "3 learners" fixed at first raise).
  - A rollup bumps `created_at` and clears `seen_at`, so an educator who has read the row is notified
    again on the next overdue wave. That is the right behaviour for "busy week of many learners" but
    needs a test.
  - A learner's reminder is not a rollup in the idea. If several deadlines fall due together, either
    key the target by `CourseProgress` (rollup merges them: the idea's open "how several deadlines
    read") or accept one row each.
  - The recipient of a notification may be reached by two paths (cohort and individual registration).
    The skill's "one event, one notification" rule applies. `CourseProgress` is bound to exactly one
    registration (check constraint `course_progress_has_exactly_one_grant`), so keying on the
    `CourseProgress` avoids the double path.

### 2.5 Webhooks: `outward-webhooks`, `webhook-translation-layer`

- **Tried.** `fire_webhook_event(event_type, payload, site=None)` resolves the site from the
  argument, then the request thread-local, otherwise returns silently. `fire_webhook_event_on_commit`
  in `learner_management/utils.py` passes `site`. Events are delivered by `_dispatch_event_task(event_id,
  site_id)` with a unique `(event, endpoint)` row for at-least-once idempotency
  (`research_deadline_integration_points.md` section 7). Spec 3 added `course.paused`, `course.resumed`,
  `deadline.extended` to `FLS_WEBHOOK_EVENT_TYPES` with sample payloads (research C-notes: names are
  `resource.verb` past tense; cause goes in the payload not the name).
- **Hazard.** With no request and no `site=`, `fire_webhook_event` does nothing, silently. The
  registration-rules effort has the same open question about background-made `course.registered`.
- **Means for this spec.** `deadline.missed` must pass `site` on every call, and a test must assert
  that it fires from a sweep with no request thread-local set. The unique `(event, endpoint)` row
  guards duplicate delivery of one event, but not duplicate events, so the once-only sent record
  must live before the fire, not rely on dispatch.

### 2.6 `sacaa-compliance-assessment-controls-7-course-restart`

- **Tried.** A learner can hold several runs of a course; an earlier run is closed by a superseded
  `LearnerCourseRegistration` (`superseded_at` set) or by a restart registration that closes a
  cohort registration for that learner alone. `learner_progress/queries.py`: `earlier_run_expression()`
  (a `Q` using `OuterRef("learner_id")` and `OuterRef("cohort_registration_id")`, so it must be used
  where those outer refs resolve) and `is_earlier_run(record)`; `require_current_run` raises
  `EarlierRunError`.
- **Means for this spec.** `is_earlier_run` uses `CourseProgress._base_manager`, so it is
  sweep-safe, but it is a query per record. The scan should filter earlier runs in the queryset with
  `~earlier_run_expression()` (as the idea says), not call `is_earlier_run` in a loop, to keep the sweep
  cheap. A learner who restarts a course must not get reminders for the closed run, and a restart
  should not leave "approaching" sent records that suppress the new run's reminders. The sent record
  must key on the `CourseProgress` (a new run is a new record), which also answers the re-arm question
  across runs.

## 3. Here: what the sibling ideas expect from this spec

- **`deadlines-4-learner-self-pause`** (`spec_dd/2. in progress/deadlines-4-learner-self-pause/idea.md`
  lines 50 to 52, 78 to 79): a learner's own pause and resume do not notify the learner, staff are not
  notified, a webhook fires through spec 3's events, "Reminders (spec 5). A paused learner gets none."
  A self-pause can have a planned resume date, so it also reaches `due_for_announcement`.
  `announce_planned_resume` notifies the learner on a planned resume. Whether a planned resume of a
  pause the learner started should notify (it is the system acting, with no actor, and dates moved)
  is Decision 14 and holds; spec 4's "no notification for their own action" covers the learner's own
  clicks, not the system's planned end. This spec should state that explicitly.
- **`deadlines-6-educator-management`** (`spec_dd/1. next/deadlines-6-educator-management/idea.md`
  line 58, 86): staff extend and pause through the spec 3 services, which already notify; "reminders
  and the educator overdue notification (spec 5)" are out of its scope. A staff extension moves the
  effective date, so the next sweep re-arms: the sent record has to treat a moved date as a new
  deadline.
- **`deadlines-7-educator-at-risk`** (`spec_dd/1. next/deadlines-7-educator-at-risk/idea.md` lines
  31, 56 to 57, 64, 75): Needs attention lists read the dates, not the policy's `notify_educators`,
  and define their own due-soon window. The educator overdue notification points to "the cohort's
  Needs attention list, which spec 7 builds" (idea item 3). Specs 5 and 7 run in parallel, so spec 5's
  notification link cannot assume that panel exists; it must degrade to the cohort page (the
  `CohortNeedsAttentionPanel` is still an empty stub per the integration research section 5). The
  due-soon window and this spec's "approaching" offset are two numbers for the same idea; keep them
  separate (the roadmap lists them as separate open questions) but name them so they do not drift.
- **Roadmap** (`spec_dd/1. next/roadmap.md` lines 338 to 369): specs 4 to 7 run in parallel. Decided:
  "Assumed notifications: staff pauses and extensions notify the learner; self-pauses don't. Reminders
  stay in-app until `user-communication-2-notification-email` lands." Open: "reminder offsets and the
  educator rollup (`deadlines-5-reminders`)". The collision listed is spec 7 on `reports/at_risk.py`;
  none is listed for `deployment/housekeeping.py` even though the sweep list there is merge-hot
  (`research_deadline_integration_points.md` section 8: four contenders). Rebase on whatever sweep
  landed second.

## 4. Elsewhere: documented failures of deadline reminders in other LMSs

| System | What was tried | What happened | Means for this spec |
| --- | --- | --- | --- |
| Docebo | "Course has expired" and "Learner has yet to complete" notifications, with a Soft Deadline option on mandatory courses | After an update around 12 Aug 2025 those notifications stopped including courses with Soft Deadline on. Support first said this was intended, then the product analyst reversed it ("the correct behavior is for these notifications to be sent even when a soft deadline is active"). A fix was estimated for 3 Sep 2025 and reported deployed 5 Sep. ([thread](https://community.docebo.com/product-q-a-7/notifications-for-courses-coming-due-soon-or-past-due-soft-deadline-on-and-learning-plan-course-validity-periods-14525)) | The idea already says no soft deadline, extension or grace window silently switches reminders off. Make it a test: a soft (non-hard) deadline, an extended one and one inside a grace window each still raise reminders. In FLS terms: `close_items`, `end_course_access` and `grace_window` must not gate the learner reminder. |
| Docebo | One notification has one schedule and one primary recipient role, so a 30/20/7-day ladder with a manager copy needs several notifications ([thread](https://community.docebo.com/product-q-a-7/setting-up-course-completion-reminders-16422)). A reminder tied to the enrolment date does not move when the deadline is extended | Duplicates, surprise recipients and reminders that "do not follow" extensions; users report reminders failing silently with no log (`research_lms_deadlines_landscape.md` lines 54, 69 to 70) | Anchor on the effective deadline (the idea does). One rule with several offsets, not one notification per offset. Keep a record of what was sent, so a missing reminder can be explained (the spec's sent record doubles as the log). |
| Canvas | No automatic due-date reminder; the idea has been open for years ([idea thread](https://community.canvaslms.com/t5/Canvas-Ideas/Notifications-Automatic-due-date-reminder-notifications/idc-p/400618), status as recorded in `research_deadlines_user_sentiment.md` lines 116 to 120) | Commenters want a default of 24 hours before, only to students who have not submitted. One calls 24 hours useless and wants 30/10/5 minutes. Others want adjustable, opt-out and per-course control, reminders after the due date while late work is accepted, and repeats for long assignments | Offsets must be configurable, not a hard-coded ladder (the sentiment file's implication 11 and the idea's open question). Evidence on a best schedule is weak (no controlled study found). Reminders only to people who have not completed. |
| Moodle | Core Moodle has no confirmed expiry warning; a third-party Enrolment Timer block notifies before enrolment ends (`research_lms_deadlines_landscape.md` line 55). A "Grant extension" in the assignment only adds a status note and leaves the Due date column, so notifications keep following the original date (MDL-85113, in spec 3's research) | Notifications use the stale date after an extension | Same lesson as Docebo's anchor: read the effective date at send time, not a stored copy. |
| Moodle (cron) | Scheduled tasks drive its notifications. A search for a reminder-specific "duplicate after cron backlog" report found none confirmed. The closest documented mechanism is MDL-51707 (long-running tasks can run twice because the task manager walks the due list and runs the first task it can lock) ([MDL-51707](https://tracker-old.moodle.org/browse/MDL-51707)), and MDL-81691 (failed adhoc tasks run twice, ignoring their next run time) ([MDL-81691](https://tracker-old.moodle.org/browse/MDL-81691)). Outside Moodle, WHMCS traces duplicated reminder emails to cron.php run twice at once ([WHMCS](https://help.whmcs.com/m/troubleshooting/l/1675239-troubleshooting-empty-invoices-and-duplicated-reminder-emails)) | The failure is overlapping or repeated runs of the same job, not a feature bug | No confirmed Moodle reminder duplicate was found, so this row is inference. The mechanism still applies: the deployment's cron can overlap or run late. The sent record must be claimed atomically (a unique constraint or a conditional update, as `announce_planned_resume` does with `resume_announced_at`), so two overlapping runs cannot both send. |
| SAP SuccessFactors | "Learning Expiration" automatic process: a threshold window for upcoming and overdue items and a "Reminder Period" (days between repeats); a separate overdue notice to the learner; manager notification is a per-item checkbox; no native way to notify managers only after the due date ([SAP KB 2460640](https://userapps.support.sap.com/sap/support/knowledge/en/2460640), [SAP community](https://groups.community.sap.com:443/t5/human-capital-management-q-a/escalate-notify-manager-when-learning-item-compliance-training-is-over-due/qaq-p/12480740)) | Reminders modelled as offsets with a repeat interval and per-role toggles; managers asked for overdue-only escalation | The idea's educator category after overdue, not before, matches the requested capability. Repeat intervals are out of the idea; once per category per effective deadline is stricter than SuccessFactors. |
| Learner fatigue | Many notifications per deadline | Students feel overwhelmed, ignore important ones and never change settings ([Edinburgh](https://blogs.ed.ac.uk/learning-design/2021/06/25/notification-fatigue/)); "announcement fatigue" and muting ([Sussex](https://blogs.sussex.ac.uk/tel/wp-json/wp/v2/posts/9461)). Zoom charged a customer when a paused term expired with no notice ([Zoom thread](https://community.zoom.com:443/t5/Billing-Account-Management/No-notification-for-resumption-of-billing-for-paused-account/td-p/129960), from spec 3's research L8) | Three learner categories at most, each once. The planned-resume notice is the opposite failure (no notice at auto-resume), which spec 3 settled by notifying. |

Source gaps. No controlled study of reminder frequency versus completion was found. Docebo findings
are community-forum evidence, not official documentation. Canvas findings come from the sentiment
file's earlier research; the Canvas page redirected to community.instructure.com and was not
re-fetched. Moodle's reminder-specific duplicate was not confirmed.

## 5. What it means for this spec, in one place

1. **Resumes: reuse, do not rebuild.** The sweep calls `due_for_announcement(now, site)` then
   `announce_planned_resume(pause)` per row. Do not fire `course.resumed` from the sweep. Do not add
   a second sent record for resumes (`resume_announced_at` is it). Per-site loop because the manager
   method takes a `Site`.
2. **There is no stored overdue state,** so "once per learner, category and effective deadline"
   needs a new sent record keyed on at least (`CourseProgress`, placement or `time_limit`, category,
   effective due instant). The due instant in the key is what re-arms it when an extension moves the
   date (the earlier specs never store the shift, so a changed instant is the only signal). Claim it
   atomically before raising; follow the conditional-update pattern in `actions.py`.
3. **Read the resolver and the policy in bulk.** The prior specs paid for per-request deadline
   queries (the deactivation spec). Use `resolve_for` and `~earlier_run_expression()`. Keep a per
   site, per small batch task design (worker killed over `WORKER_MAX_TASK_SECONDS`), but the
   sitting sweeps show the simplest working shape is an inline loop with per-row `try/except` and a
   returned count. Choose deliberately.
4. **Site and time zone.** Pass `site_id` to every `raise_notification` and task, `site=` to every
   `fire_webhook_event`, compare dates in the site's zone. The QA of spec 3 hit a UTC date one day
   behind the site's date.
5. **Policy semantics to state.** Reminders must not be gated by `close_items`, `end_course_access`,
   `grace_window` or hard/soft (the Docebo failure). Decide `mark_overdue` off versus the learner's
   overdue reminder. Decide the late-registrant case (overdue on registration). Decide whether the
   first sweep after deploy floods learners who are already overdue (a backfill rule: mark existing
   overdue as sent without raising, or raise once).
6. **Educator rollup.** One rollup row per educator per cohort and course while unread, with the
   count recomputed, linking to the cohort page until spec 7's list exists. Default policy sends
   nothing (mark overdue only).
7. **Learner copy** uses "Deadline" and "Missed deadline" (spec 1), no staff reason (spec 3
   decision 10).
8. **Tests to inherit.** Idempotent on a second run; a late run; two overlapping runs; staff resume
   racing the sweep; a soft, extended and grace-window deadline still reminded; a paused learner
   silent; an earlier run skipped; an extension re-arms; no-request site context; ImmediateBackend
   and DatabaseBackend. Mind the order-dependent audit registry failure (spec 3's unresolved item).
9. **Docs and layering.** State the cadence in `docs/product/deployment.md`, update
   `test_organisation/import_contracts.toml` for new `deployment -> deadlines` (and `comms`) edges,
   and rebase on any sweep that landed in `housekeeping.py` first.

status: ok · reason: read the Deadlines roadmap, specs 1 to 3 and 8, sweep and notification precedents and sibling ideas; web checks done for Docebo (fetched) and Moodle (search; no reminder-specific duplicate confirmed); Canvas taken from earlier repo research
