# Research: codebase (deadlines-5-reminders)

What the reminders sweep touches, reuses or conflicts with in the code as it stands on this branch.
Paths are relative to the repo root. Line numbers are given where an implementer edits that exact
spot. "Not found" means I searched and the thing the idea names does not exist.

## Summary: the things most likely to change the spec

1. **The planned-resume webhook is already fired by `announce_planned_resume`.** The idea says the
   sweep "also fires spec 3's resume webhook". `freedom_ls/deadlines/actions.py::_record_resumed`
   already fires `course.resumed` (payload `planned: True`, `actor_id: None`), writes the audit entry
   and raises the learner notification, all inside `announce_planned_resume`. The sweep only calls
   it. Nothing else in the repo calls it yet (tests only).
2. **No sweep today enqueues per-site or per-chunk tasks.** Every existing sweep runs synchronously
   inside the `fls_run_housekeeping` process. The only `enqueue` calls in sweeps are
   `mail.tasks.enqueue_send` (one email per row) and the per-notification/per-webhook tasks that
   `raise_notification` and `fire_webhook_event` enqueue themselves. "Small tasks" would be a new
   pattern. `WORKER_MAX_TASK_SECONDS` bounds a worker task, not the housekeeping command.
3. **`deadline.missed` is a new word for the vocabulary test.** `missed` is not in `VERBS` in
   `freedom_ls/audit_log/tests/invariants/test_vocabulary.py` and not in the glossary verb table, and
   `deadline.missed` is not an audit action, so it must also join `WEBHOOK_ONLY` (line 70) unless an
   `AuditAction` is added. See section 4.
4. **Learner-facing copy may not say "Due" or "Overdue".** The glossary
   (`claude_plugins/fls-dev/skills/domain-glossary/SKILL.md` line 89) says learner copy says
   "Deadline" and "Missed deadline".
5. **No sent-record or dedupe key exists to reuse.** `Notification` has no dedupe column; its only
   uniqueness is the unread rollup. `WebhookEvent` has no dedupe either. A new site-aware model in
   `freedom_ls/deadlines/` is needed (latest migration is `0007_deadlineextension_granted_at.py`).
6. **The runtime layering check is a document, not a linter.** `deployment` has no edge to
   `deadlines`, `comms` or `webhooks` today (section 7). Adding one needs `docs/app_structure.md` and
   `test_organisation/import_contracts.toml` regenerated with `/ds:app_map`.
7. **Several older research statements are stale** (section 11).

## 1. `freedom_ls/deployment/housekeeping.py`

- `run_housekeeping_sweeps() -> HousekeepingOutcome` is at line 294 to 535. `HousekeepingOutcome` is
  a `NamedTuple(sweep_failures: list[str], findings: list[str], notes: list[str])` (line 65). The
  management command `freedom_ls/deployment/management/commands/fls_run_housekeeping.py` runs it once,
  writes each note, touches the heartbeat only when `sweep_failures` is empty, and raises
  `CommandError` for sweep failures or findings. Its `help` string (lines 13 to 21) lists every sweep
  by hand, so a new sweep should add itself there.
- **Registration is by hand**, inline in the one function: an import at the top (lines 32 to 46), a
  `try: result = sweep(); except DatabaseError as exc: sentry_sdk.capture_exception(exc);
  sweep_failures.append("<name> failed: {exc}"); else: if result: notes.append(...)` block. The last
  block is `disturbed sitting sweep` (lines 516 to 531); `return HousekeepingOutcome(...)` is at
  line 533. A new block goes between 531 and 533, and the docstring (lines 295 to 306) lists the
  sweeps and must be extended.
- **Failure handling:** `SWEEP_FAILURES = (CommandError, DatabaseError)` (line 291) is declared but
  only the two delegated commands use it. Every in-process sweep catches `DatabaseError` alone. Any
  other exception propagates and aborts the later sweeps (`test_unanticipated_exception_from_a_sweep_propagates`
  pins this). Sweeps that loop over rows catch per row and return a `failed` count, so one bad row
  does not strand the rest: `form_engine/sweeps.py::complete_expired_sittings` catches bare
  `Exception`, sends it to `sentry_sdk.capture_exception`, counts `failed`, and the caller turns
  `failed` into a `sweep_failures` entry (lines 510 to 514, 527 to 531).
  `learner_interface/disturbance.py::_complete_each` catches `(DatabaseError, ObjectDoesNotExist,
  ValueError)`.
- **Where bodies live:** only the orphan and preview sweeps live in `housekeeping.py`. The others are
  in their own app and imported: `freedom_ls/form_engine/sweeps.py` (`complete_expired_sittings`,
  returns `ExpiredSittingSweep(completed, failed)`), `freedom_ls/learner_interface/disturbance.py`
  (`complete_disturbed_sittings`, returns `DisturbedSittingSweep`), `freedom_ls/mail/sweeps.py`,
  `freedom_ls/referral_tracking/sweeps.py`. The precedent for a deadline sweep is therefore
  `freedom_ls/deadlines/sweeps.py` with a thin call in `housekeeping.py`.
- **Site iteration:** no sweep loops over `Site`. They read `Model._base_manager.filter(...)` across
  every site at once (`find_orphaned_running_reports`, `delete_stale_previews`,
  `_expired_sittings`), or `.objects` with no request, which `SiteAwareManager.get_queryset`
  (`freedom_ls/site_aware_models/models.py` lines 118 to 129) leaves unfiltered because there is no
  request thread-local. `CoursePause.objects.due_for_announcement(now, site)` is the one API that
  takes a `Site` and filters by it, so the deadlines sweep has to loop `Site` itself.
- **Task backend:** `django.tasks` plus `django_tasks_db` (`@task()` from `django.tasks`; enqueue with
  `default_task_backend.enqueue(task, args=[...], kwargs={})`). `TASKS` is `ImmediateBackend` in base,
  dev and tests (`config/settings_base.py:662`), `fls_defaults.DATABASE_TASKS` in production
  (`config/settings_prod.py:87`). Task args are primitives (`site_id` an int, ids as `str`). Existing
  tasks: `comms/tasks.py::deliver_notification(backend_path, notification_id, site_id)`,
  `webhooks/events.py::_dispatch_event_task(event_id, site_id)`, `mail/tasks.py`,
  `reports/tasks.py`, `educator_interface/tasks.py`, `registration_rules/tasks.py`. Under the
  immediate backend an enqueued task runs inline.
- **`WORKER_MAX_TASK_SECONDS`:** `freedom_ls/deployment/config.py` line 17 and 48, default 1800. It is
  how long `fls_run_worker` holds its heartbeat up for one task; past it the watchdog kills the
  worker (`freedom_ls/deployment/worker.py` lines 43 to 47, 296). The housekeeping command has no such
  limit; it has its own heartbeat, touched once at the end. The other windows
  (`HOUSEKEEPING_ORPHANED_TASK_MAX_AGE_SECONDS`, default 3600) must stay at or above the true task
  ceiling, so a long reminder task is also bounded by that reaper (it would be marked failed).
- **Cadence:** `docs/product/deployment.md` line 17 says housekeeping is a required scheduled process
  and "at least hourly" for email retries. Reminders need a cadence statement added there (a
  once-daily run delivers "due today" late; "approaching" offsets are in days).
- **Tests:** `freedom_ls/deployment/tests/test_housekeeping.py`. Pattern: a test class per sweep,
  `@pytest.mark.django_db`; success path asserts `outcome.notes == [...]`; failure path patches
  `freedom_ls.deployment.housekeeping.<name>` with `side_effect=DatabaseError("down")` and asserts
  `outcome.sweep_failures == ["<label> failed: down"]` (see `TestDueOutboundEmailSweep` lines 1247 to
  1268, `TestExpiredSittingSweep` from line 1395 which patches the imported name with
  `return_value=ExpiredSittingSweep(...)`). Patch `freedom_ls.deployment.housekeeping.sentry_sdk` too.
  The `database_task_backend` fixture (`freedom_ls/conftest.py:454`) switches TASKS to the DB backend
  and `time_machine.travel(FIXED_NOW, tick=False)` fixes the clock. Because the new sweep runs inside
  every un-mocked `run_housekeeping_sweeps()` test, it must be a no-op on an empty database and add no
  note then, or tests that assert `outcome.notes == [...]` break. The import-contract file lists one
  allowance for this test module (`test_organisation/import_contracts.toml` line 170).
  Deadline-side tests: `freedom_ls/deadlines/tests/test_actions.py` patches
  `freedom_ls.webhooks.events.fire_webhook_event` (autouse fixture `_webhook_dispatch`, line 59 to 64),
  uses `django_capture_on_commit_callbacks(execute=True)` for on-commit work, `mock_site_context`,
  `CourseProgressFactory`, `CoursePauseFactory`, `time_machine` and a fixed `NOW`.

## 2. `freedom_ls/deadlines/`

Files: `models.py`, `resolver.py`, `shifts.py`, `queries.py`, `policy.py`, `consequences.py`,
`actions.py`, `config.py`, `checks.py`, `loader.py`, `signals.py`, `factories.py`, `forms.py`, admin
modules, `templatetags/deadline_tags.py`, migrations `0001` to `0007`.

### Models (`models.py`)
- `DeadlineKind` (`fixed`, `relative`, `none`). Overrides: `CohortDeadlineOverride`
  (FK `cohort_registration`) and `LearnerDeadlineOverride` (FK `course_progress`), each keyed with a
  nullable `collection_item` (null = course time limit), both `SiteAwareModel`.
- Policy layers, all `DeadlineConfigFields` (abstract, line 269) tables: `SiteDeadlineConfig`,
  `OrganisationDeadlineConfig`, `CourseDeadlineConfig`, `CohortDeadlineConfig`,
  `CohortCourseRegistrationDeadlineConfig`, `LearnerCourseRegistrationDeadlineConfig`. Fields
  (`SWITCH_FIELDS`, line 244): `mark_overdue`, `close_items`, `end_course_access`, `notify_educators`,
  `learners_may_pause`, each `inherit`/`on`/`off`; plus `grace_window`, `after_access_ended`,
  `max_pauses`, `max_pause_days`. **There is no reminder-offset field anywhere.** Adding offsets
  means a column on `DeadlineConfigFields` (a migration across six tables) and the same key in
  `CONFIG_FIELDS`, `DEADLINE_POLICY_DEFAULTS` (`config.py`), `checks.py::_default_errors` (E001 is an
  exact-keys rule, so the new key must be added in both places or the system check fails),
  `ResolvedDeadlinePolicy` (`policy.py` line 35) and `LayeredDeadlinePolicy._resolve_one` (line 186).
  The admin's policy display (`admin.py`, `_policy_value_text`) also reads them.
- `notify_educators` help text (models.py line 281 to 283): "Record that educators should be told
  about missed deadlines." It is stored and resolved, and read by nothing yet (spec 2 left it to
  spec 5).
- `CoursePause` (line 435): `course_progress` FK (`related_name="pauses"`), `started_at`,
  `planned_resume_on` (date), `ended_at`, `reason`, `ended_reason`, `started_by`, `ended_by`,
  `resume_announced_at`. Partial unique constraint: one unended pause per record. Methods
  `planned_resume_instant(tz)`, `end_instant(tz)`, `is_open(now, tz)`, `paused_days(now, tz)`.
  **No index on `planned_resume_on` or `resume_announced_at`.**
- `CoursePauseManager(SiteAwareManager).due_for_announcement(now: datetime, site: Site) ->
  QuerySet[CoursePause]` (line 419): `filter(site=site, resume_announced_at__isnull=True,
  planned_resume_on__isnull=False, planned_resume_on__lte=<today in site zone>)`. It does not
  `select_related`; `announce_planned_resume` reads `pause.course_progress` (one query per pause) and
  then locks the record, so a sweep should add `select_related("course_progress__learner__user", ...)`
  on its own queryset call. Note it matches a pause whose `ended_at` is already set by `resume_course`
  too, except that `resume_course` sets `resume_announced_at = now`, so those are excluded.
- `DeadlineExtension` (line 518): `course_progress`, `target_kind` (`collection_item`, `time_limit`,
  `course`), `collection_item`, `days`, `requested_date`, `granted_at`, `reason`, `set_by`. Rows
  stack by addition. `MAX_EXTENSION_DAYS = 3650`.
- **Where the default policy is defined:** `freedom_ls/deadlines/config.py` line 17 to 29,
  `DEADLINE_POLICY_DEFAULTS`: `mark_overdue True`, `close_items False`, `end_course_access False`,
  `notify_educators False`, `learners_may_pause False`, `grace_window timedelta(0)`,
  `after_access_ended "outline_and_results"`, `max_pauses 0`, `max_pause_days 0`. This is the last
  layer ("settings"). The idea's "default policy sends no educator notification" holds. Policy class is
  swappable via `DEADLINE_POLICY` (default `freedom_ls.deadlines.policy.LayeredDeadlinePolicy`),
  loaded by `loader.py::get_deadline_policy() -> DeadlinePolicy` (line 14). `DeadlinePolicy.resolve(
  record)` and `.resolve_for(records) -> dict[UUID, ResolvedDeadlinePolicy]` (bulk; reads every layer
  table once through `_rows_by_owner(model, owner_field, owner_ids, site_id)` with `_base_manager`
  and an explicit `site_id`; takes `records[0].site_id`, so one call per site).
  `LayeredDeadlinePolicy.LAYER_ORDER` = registration, cohort, organisation, course, site, settings.
- `checks.py`: E001 (defaults keys/types) and E002 (`DEADLINE_POLICY` imports and subclasses
  `DeadlinePolicy`). `consequences.py`: pure helpers `shows_overdue`, `access_end_instant`,
  `close_instant`, `is_closed`, `has_access_ended`; nothing about notification.

### Effective-deadline resolver (`resolver.py`)
- `course_deadlines(course_progress, *, now=None, items=True, pauses=None, include_retired=False) ->
  CourseDeadlines` and the bulk `course_deadlines_for(records: Iterable[CourseProgress], *, now=None,
  items=True, pauses=None, include_retired=False) -> dict[UUID, CourseDeadlines]` (line 356).
  **Bulk form exists**, with a fixed number of queries whatever the number of records or items, but it
  takes one site: `tz = site_time_zone(records[0].site)` (line 381) and `extension` and `pause` reads
  use `site_id__in={record.site_id ...}`. Group records by site before calling, and `select_related
  ("site")` so `records[0].site` costs nothing. It also reads `record.course_id`,
  `record.cohort_registration_id`, `record.pk`, `record.created_at`.
- `CourseDeadlines` (frozen dataclass, line 158): `items: dict[UUID, ResolvedDeadline]` keyed by
  **`ContentCollectionItem` pk** (a per-placement id; a part's rows carry the placement's value from
  `CoursePartChildDueDate`, resolved in `_item_defaults_by_course`), `time_limit: ResolvedDeadline`,
  `zone: ZoneInfo`, `pause: CoursePause | None` (the pause open at `now`; this is what the sweep
  reads to skip a paused record).
- `ResolvedDeadline(due_at: datetime | None, source: DeadlineSource | None, shift_days: int = 0)`.
  `due_at` is `datetime.combine(local day + shift, due_time or time.max, tzinfo=tz)`: end of the local
  day (23:59:59.999999) unless a `due_time` is set. `source` is `content`, `cohort_registration` or
  `learner`; **an extension changes `due_at` and `shift_days`, not `source`**.
- `is_overdue(resolved, completed: bool, now) -> bool`: `due_at is not None and not completed and now >
  due_at`. **Nothing is stored for overdue.** It is computed on read in `resolver.py` and
  `consequences.shows_overdue` (adds `policy.mark_overdue`). The policy's `grace_window` moves only
  `close_instant` and `access_end_instant`, not overdue. So "missed" and "overdue" are the same
  instant and `mark_overdue` off does not stop `is_overdue`; the sweep must decide whether
  `mark_overdue` gates `deadline.missed` and learner notifications (the idea is silent).
- `CourseDeadlines.zone` is documented as there so a reader can ask "is that today?" without a second
  zone lookup: "due today" is `due_at.astimezone(zone).date() == now.astimezone(zone).date()`.
- Retired items are left out unless `include_retired=True` (default False), so a retired item never
  reminds.
- The time limit exists as `time_limit` with `due_at` None when `Course.time_limit_days` is null and
  no override. A "course" reminder is therefore a time-limit reminder; per-item reminders use `items`.
- A pause or whole-course extension shifts only unmet items: completion instants come from
  `learner_progress.queries.completion_instants(ids)` inside the resolver (only for records with a
  pause or a `course` extension).
- Site-awareness inside the resolver: it reads `Course.objects`, `ContentCollectionItem.objects`,
  `CoursePartChildDueDate.objects`, `CohortDeadlineOverride.objects`, `LearnerDeadlineOverride.objects`
  through the site-aware manager (unfiltered with no request, which is fine because every lookup is
  by primary key) and `DeadlineExtension._base_manager`, `CoursePause._base_manager` with site ids.
  `queries.py::pauses_for(records)` and `open_pauses_for(records, now, pauses)` are bulk and read
  through `_base_manager`; their docstring says the sweep is a caller.

### Actions (`actions.py`)
- `announce_planned_resume(pause: CoursePause, *, now: datetime | None = None) -> bool` (line 215): in
  one transaction locks `CourseProgress._base_manager.select_for_update(of=("self",))` with
  `select_related("learner__user", "learner__organisation", "course", "site")`, then
  `_announce_planned_resume` (line 224): returns False if `planned_resume_instant(site tz) > now`;
  otherwise a conditional `update(resume_announced_at=now)` is the claim, a second update sets
  `ended_at = planned` when null, False if the claim row count is 0, else `_record_resumed(pause,
  locked, actor=None, resumed_at=planned, now=now, planned=True)`.
  `_record_resumed` (line 250): `record_learner_entry(... "course.resumed" ...)`,
  `fire_webhook_event_on_commit("course.resumed", {...}, locked.site)` and `_notify(locked, None,
  "course.resumed", {"summary": ...})`.
- `_notify(record, actor, category, data)` (line 79) calls `raise_notification(user=record.learner.user,
  category=category, target=record.course, site_id=record.site_id, data=data)` and skips when `actor`
  is the learner. This is the model for a reminder notification call.
- `_course_payload(record)` (line 94, private) builds `{**learner_webhook_payload(record.learner),
  "course_id": str(record.course_id), "course_title": record.course.title, "course_progress_id":
  str(record.pk)}`. A `deadline.missed` payload can reuse it or the public
  `learner_management.utils.learner_webhook_payload`.
- `_check(record, reason)` and `_locked(record)` guard writes with `require_current_run` /
  `EarlierRunError`, and refuse a completed record (`completed_time is not None`). The sweep only
  reads and calls `announce_planned_resume`, which does not call `_check`, so it **does announce for a
  pause on an earlier run or a completed record**. That is harmless (closing and announcing) but
  notifies a learner about a run they restarted; decide whether the sweep filters pauses to current
  runs first.
- A learner or staff `resume_course` sets `resume_announced_at = now` (line 201), so the sweep never
  double-announces a manually ended pause. `pause_course` closes and announces a passed planned pause
  before starting a new one (line 126 to 129), so the sweep and an action can race; the conditional
  update makes that safe.

## 3. Notifications

- `freedom_ls/comms/notify.py::raise_notification(*, user: User, category: str, target: Model,
  site_id: int, data: dict[str, str]) -> None`. Synchronous validation: an FLS category absent from
  `settings.NOTIFICATION_CATEGORIES` returns silently (opt-out); an unknown key raises `ValueError`
  from `get_notification_category`; a `%(placeholder)s` in the category message missing from `data`
  raises `ValueError`. The row is written inside `transaction.on_commit(write, robust=True)`; outside
  a transaction (autocommit, as a sweep) it runs at once. In tests it only runs under
  `django_capture_on_commit_callbacks(execute=True)`. `data` values must be strings.
- **Registering a category:** append a `NotificationCategory(key, label, icon, message, url_builder,
  colour=None, rollup=False)` to `FLS_NOTIFICATION_CATEGORIES` in
  `freedom_ls/base/notification_categories.py` (line 40 to 100; `config/settings_base.py:555` assigns
  it to `NOTIFICATION_CATEGORIES`). Existing keys: `course.registered`, `course.restarted`,
  `course.paused`, `course.resumed`, `deadline.extended` (icon `deadline`, colour `INFO`),
  `mark.moderated` (rollup), `bulk_action.finished`. `message` is lazy-translated with
  `%(name)s` placeholders; `url_builder` is a dotted path called with the notification's `target`.
  A test pins `rollup` for the three course-progress categories
  (`freedom_ls/base/tests/test_notification_categories.py`). `icon` must be a semantic icon name
  (check `fls-dev:icon-usage`).
- **URL builders:** `freedom_ls/learner_interface/notification_urls.py::course_home_url(course:
  Course) -> str` (line 21; `learner_interface:course_home`, which redirects a paused learner to
  `course_detail`) and `course_detail_url(course)` (line 25). Target must be a `Course`. For
  educators there is only `educator_interface/notification_urls.py::bulk_run_table_url`; **no cohort
  URL builder exists.** A cohort page is
  `reverse("educator_interface:interface", kwargs={"organisation_slug": ..., "path_string":
  f"cohorts/{cohort.pk}"})` (the tab form `cohorts/{pk}/__tabs/learners` is in
  `educator_interface/panels/learner/import_views.py:262`). `CohortNeedsAttentionPanel` is the
  `"attention"` child of `CohortOverviewStack` (`educator_interface/panels/cohort/instance_view.py:63`),
  not a tab, so there is no deep link to it; the cohort detail page is the landing.
- **Rollups:** `rollup=True` keeps at most one *unread* row per `(user, site, target)`. The key is
  `f"{ContentType.pk}:{target.pk}"` (`notify.py` line 87); a partial unique constraint
  `comms_notification_one_unread_rollup` on `(user, site, rollup_key)` where `read_at IS NULL AND
  rollup_key IS NOT NULL` backs it (`comms/models.py` line 121 to 127). A second event updates `data`,
  bumps `created_at`, clears `seen_at`, enqueues no delivery. Once read, the next event creates a
  fresh row and delivers it. **It is "while unread" only. There is no per-day mode, and the key cannot
  carry anything beyond the target**, so a per-cohort-and-course rollup needs a single target model
  (`CohortCourseRegistration` is the natural one: one row per cohort and course; `Cohort` would fold
  every course of the cohort into one row). A rollup row's `data` is replaced, not merged, so the
  rolled-up text ("N learners overdue") must be recomputed by the sweep from all currently overdue
  learners, not incremented. Reading the target does not clear it unless something calls
  `mark_notifications_read(user, target, site_id, condition)` (`notify.py` line 107).
  The `fls-dev:notifications` skill (line 76 to 82) says "No FLS category does today"; that is stale,
  `mark.moderated` is `rollup=True`.
- **Dedupe keys:** none. `Notification` has `user`, `category`, `content_type`, `object_id`, `data`
  (JSON), `created_at`, `seen_at`, `read_at`, `rollup_key`. Two identical `raise_notification` calls
  make two rows for a non-rollup category. Once-per-effective-deadline therefore needs a separate
  sent-record (section 9).
- **`site_id` outside a request:** pass `site_id=record.site_id` (the `actions.py` pattern). The
  `Notification.objects.create(...)` inside it is site-aware only through the explicit `site_id`
  argument, so no request is needed. `NOTIFICATIONS_ENABLED` defaults False
  (`config/settings_base.py:558`), which hides the bell but still records rows.
  `NotificationManager.get_queryset` excludes categories not in `NOTIFICATION_CATEGORIES`, so a
  project that drops the new category sees nothing, and `raise_notification` writes nothing for it.
- **`educators_of`:** `freedom_ls/learner_management/queries.py::educators_of(learner: Learner, *,
  roles: frozenset[str] | None = None, through_cohorts: QuerySet | None = None,
  through_organisation_and_site: bool = True) -> QuerySet[User]` (line 1126). It is per learner, not
  per cohort. It returns active users on the learner's site holding a role granting `VIEW_LEARNER` at
  site, organisation or (through the learner's cohorts) cohort level; empty for an inactive learner;
  does not exclude the learner's own user (`test_queries.py:1218` pins that). Used today by
  `educator_interface/messaging.py:68` and `messaging_policy/policy.py`. A rolled-up notification
  per cohort needs the union over the overdue learners, with `through_cohorts` narrowing a cohort
  rollup to that cohort's own cohort-scoped staff (otherwise every organisation-wide admin also
  receives it, which is probably intended for "educators"). Cost is one grant query per learner;
  prefer grouping by registration and doing it per cohort, not per learner. A learner on an
  individual registration has no cohort, so only organisation and site-level staff are educators.
- **Skill checklist** (`claude_plugins/fls-dev/skills/notifications/SKILL.md` lines 84 to 92): the
  five questions are answered in the idea. The skill's table already lists "Deadline approaching on a
  course not yet complete: Yes, if built". "A notification and a webhook are different things" and
  "one event, one notification" (a learner reached by two registrations hears once) both bind. The
  second matters: a learner with both a cohort and an individual registration for one course has two
  `CourseProgress` records, and `earlier_run_expression()` does not exclude the loser of that
  pairing (see section 5), so a naive scan would remind twice.
- Email: `user-communication-2-notification-email` is still `1. next`. Its idea (lines 127 to 128)
  excludes "deadline-approaching reminders or any other event produced by a periodic scan", and the
  roadmap says a backend re-reads the notification at send time and skips it if read.

## 4. Webhooks

- `freedom_ls/base/webhook_event_types.py`: `FLS_WEBHOOK_EVENT_TYPES` is a list of `(code, label)`
  (lines 4 to 22; `course.paused`, `course.resumed`, `deadline.extended` are at 7 to 9) and
  `WEBHOOK_EVENT_TYPE_SAMPLES: dict[str, dict[str, str | int | bool | None]]` (line 66) holds one
  sample per type; samples are built from `_LEARNER_SAMPLE` (`user_id`, `user_email`,
  `organisation_id`, `learner_id`) and `_COURSE_PAUSE_SAMPLE`. A new type adds one tuple and one
  sample. It is imported by `config/settings_base.py:27, 551` (so it is available before apps load),
  `webhooks/config.py`, `webhooks/forms.py:152` (the endpoint picker),
  `webhooks/models.py:289` and `webhooks/views.py:61` (test sends read the sample).
- **Tests that enumerate event types** (all must still pass):
  `freedom_ls/webhooks/tests/test_events.py` lines 317 to 331 (every type has a sample, and the
  reverse; plus a parametrised check over the samples) and
  `freedom_ls/audit_log/tests/invariants/test_vocabulary.py`: line 112 (`noun` in `NOUNS`, `verb` in
  `VERBS`), line 119 (a type shared with the audit log has the same string and label),
  line 133 (`WEBHOOK_ONLY` equals the set of webhook types with no audit action), line 140 (samples
  match types), line 146 (no retired word). For `deadline.missed`: `deadline` is already a noun,
  **`missed` is not a verb** (`VERBS`, lines 36 to 64) and `WEBHOOK_ONLY` (line 70) is
  `{"user.signed_up", "course.completed"}`. Consequences: add `missed` to `VERBS`, add
  `deadline.missed` to `WEBHOOK_ONLY` (unless an audit action is added in
  `freedom_ls/audit_log/actions.py` with the same label), and agree the verb in the glossary table
  (`claude_plugins/fls-dev/skills/domain-glossary/SKILL.md` lines 238 to 256) and list the code in
  `freedom_ls/audit_log/README.md`. The test file's own docstring says the glossary is where a new
  word is agreed first.
- `fire_webhook_event(event_type: str, payload: dict[str, object], site: Site | None = None) -> None`
  (`freedom_ls/webhooks/events.py` line 10). With no `site` and no request it **returns silently**.
  `fire_webhook_event_for_site(event_type, payload, site_id: int)` (line 30) validates the type,
  creates a `WebhookEvent` and enqueues `_dispatch_event_task(event_id, site_id)`; delivery is
  deduplicated per `(event, endpoint)` by `WebhookDelivery.get_or_create`, but the **event itself has
  no dedupe**, so two `fire_webhook_event` calls make two events.
  `freedom_ls/learner_management/utils.py::fire_webhook_event_on_commit(event_type, payload, site)`
  (line 145) wraps it in `transaction.on_commit` and is what the deadlines actions use.
  `learner_webhook_payload(learner)` (line 134) returns `user_id` (the user pk, not stringified),
  `user_email`, `organisation_id` (str), `learner_id` (str).
- Existing deadlines events: `course.paused`, `course.resumed`, `deadline.extended` (all in
  `actions.py`), payload convention above plus `course_id`, `course_title`, `course_progress_id`,
  `actor_id`. A `deadline.missed` payload following the same convention would add
  `course_progress_id`, `collection_item_id` (None for the time limit), `due_at` (iso) and perhaps
  `target` (`collection_item` or `time_limit`); `actor_id` does not apply.
- `docs/product/webhooks.md` line 24 still says "Nothing in the product can pause, resume or extend
  today, so these events are not sent". That is stale since spec 3 and the new event needs a bullet
  there as well. `docs/product/notifications.md` line 27 is stale in the same way.

## 5. `freedom_ls/learner_progress`

- `freedom_ls/learner_progress/queries.py`:
  - `earlier_run_expression() -> Q` (line 36): `Q(learner_registration__superseded_at__isnull=False) |
    Q(closed_for_learner_expression(OuterRef("learner_id"), OuterRef("cohort_registration_id")))`.
    Use as `CourseProgress._base_manager.exclude(earlier_run_expression())` (exactly how
    `update_current_run` does it, line 71). `is_earlier_run(record) -> bool` is a per-record query;
    do not call it in a loop. `require_current_run` raises `EarlierRunError`.
  - **It excludes only restarted/superseded runs.** It does not look at `is_active` on the
    registration, `Learner.is_active`, `User.is_active` or `Cohort.is_active`. Access reads use
    `LEARNER_REGISTRATION_GRANTS_ACCESS` and `COHORT_REGISTRATION_GRANTS_ACCESS`
    (`learner_management/queries.py` lines 145 to 151); the docstring of
    `access_granting_cohort_registrations` says the progress fan-out deliberately keeps records for an
    inactive cohort. The idea does not say whether a deactivated learner or registration is reminded;
    a reminder to someone who cannot open the course is the failure the notifications skill warns about.
  - A learner holding a cohort and an individual registration for one course has two live records and
    two `CourseProgress` rows; `learner_for_course` / `course_progress_for` pick one. The earlier-run
    expression does not pick between them, so a sweep that scans all records would remind and fire
    `deadline.missed` for both. Reuse `course_progress_for`'s rule or de-dupe on `(learner, course)`.
  - `completed_collection_item_ids(record) -> set[UUID]` (line 210) is documented as "the single
    definition of done" for a placement (topics with `complete_time` plus form placements via
    `completed_form_item_ids`). It is per record (3 queries). Bulk siblings:
    `completed_form_item_ids_by_course_progress(ids)` (line 143, forms only) and
    `completion_instants(ids) -> dict[(progress_id, item_id), datetime]` (line 174, topics and forms).
    The two use slightly different rules for forms (latest deciding sitting vs earliest passing
    sitting), so `completion_instants` is the cheap bulk form but is not literally the "done"
    definition; prefer a bulk call built on `completed_form_item_ids` plus the topic query.
- `freedom_ls/learner_progress/models.py::CourseProgress` (line 119): `learner`, `course`,
  `learner_registration` xor `cohort_registration` (check constraint), `created_at` (the registration
  date the relative deadlines count from), `started_at`, `last_accessed_time`, **`completed_time`**
  (null until complete; the completion flag), `progress_percentage`, `updated_at`. Indexes:
  `(learner, course)`, `(site, updated_at, id)` named `lp_progress_site_upd_idx`, and
  `progress_percentage` (`db_index`). **No index on `completed_time` or `created_at`.**
  Collection-item completion lives in `TopicProgress` (`complete_time`, `collection_item`) and
  `CourseFormAttempt`/`FormProgress.completed_time` (a failed attempt does not complete a form:
  `attempt_completes_form`).

## 6. Site-awareness outside a request

- `SiteAwareManager.get_queryset` filters only when `_thread_locals.request` is set
  (`site_aware_models/models.py` line 119 to 129); with no request it returns the unfiltered
  queryset, so `objects` silently reads every site. `_set_site_from_request` only fills `site` on save
  when it is unset and a request exists. Hence every write in a sweep passes `site=`/`site_id=`
  (`CoursePause._base_manager.create(site=locked.site, ...)`, `Notification.objects.create(site_id=...)`
  in `raise_notification`) and every read in services uses `_base_manager` plus an explicit site.
- `get_cached_site(None)` raises `SiteResolutionError` unless `FORCE_SITE_NAME` is set. Do not call
  anything that needs the current site (`site_time_zone(site)` takes a `Site`, fine; templates and
  email links do not).
- `site_time_zone(site: Site) -> ZoneInfo` (`site_aware_models/time_zones.py` line 41) reads
  `SiteTimeZoneConfig._base_manager` (one query per call outside a request; no cache) and falls back
  to `settings.TIME_ZONE`. A sweep looping sites calls it once per site.
- Pattern to copy: `form_engine/sweeps.py` and `referral_tracking/sweeps.py` ("uses _base_manager,
  not the site-aware `objects`: housekeeping has no request to derive a site from, and every site's
  rows are in scope"); `comms/tasks.py::deliver_notification` and
  `webhooks/events.py::dispatch_event` filter explicitly by `site_id` and take it as a task argument.
  `claude_plugins/fls-dev/skills/multi-tenant/SKILL.md` is short (managers filter automatically; use
  `mock_site_context` in tests) and defers to `${CLAUDE_PLUGIN_ROOT}/resources/multi_tenant.md`.
- Tests: the `mock_site_context` fixture (`freedom_ls/conftest.py:312`) makes a site ambient; tests of
  a sweep that must prove "every site" should create a second `Site` (`SiteFactory`,
  `freedom_ls/tests/factories.py`) and assert the other site's rows are processed, not hidden.

## 7. Layering

- **There is no runtime import-layering linter.** `lint-imports --config
  test_organisation/import_contracts.toml` runs in pre-commit and CI
  (`.pre-commit-config.yaml` line 70 to 75, `.github/workflows/tests.yml:43`) but the contracts are
  all of one kind: "<app> tests import only <app>'s runtime deps" (`type = "forbidden"`,
  `allow_indirect_imports = true`, sources are an app's `factories` and `tests`). The file is generated
  by `/ds:app_map`. Runtime imports are governed by `docs/app_structure.md` ("authoritative picture of
  inter-app dependencies ... any implementation plan that introduces a new cross-app edge should be
  called out and approved before code is written"), regenerated by `/ds:app_map`, which
  `docs/app_conventions.md` lines 105 to 109 says runs only on demand.
- **Current edges** (`docs/app_structure.md` lines 114 to 132, 335 to 336): `deployment -->` base,
  content_engine, form_engine, learner_interface, learner_management, mail, organisations,
  referral_tracking, reports. `deadlines -->` accounts, audit_log, base, comms, content_base,
  content_engine, learner_management, learner_progress, organisations, site_aware_models. Neither
  has `webhooks`: `learner_management.utils.fire_webhook_event_on_commit` imports it lazily, and
  `learner_interface --> webhooks` exists. `deployment --> deadlines`, `deployment --> comms`,
  `deployment --> webhooks` and `deployment --> learner_progress` **do not exist**;
  `deployment --> learner_management` does.
- Allowed shape if the body lives in `freedom_ls/deadlines/sweeps.py`: one new edge
  `deployment --> deadlines` (as `deployment --> form_engine` / `learner_interface` exist for their
  sweeps). If instead the body lives in `housekeeping.py`, it adds edges to `deadlines`, `comms`,
  `learner_progress` and likely `webhooks`. The first is the precedent (section 1). The deadlines
  sweep itself needs `deadlines --> webhooks` if it calls `fire_webhook_event` directly (spec 3's
  doc note named that edge, `1. spec.md` line 391 to 392, but the table has none today because the
  call is routed through `learner_management.utils`); calling
  `learner_management.utils.fire_webhook_event_on_commit` avoids it.
- Test-contract knock-on: `deployment`'s test contract forbids `deployment.tests` importing
  `accounts`, `comms`, `deadlines`, `learner_progress` and `webhooks` except for the listed
  allowance. Once `deployment` imports `deadlines` at runtime, `/ds:app_map` removes `deadlines` from
  that forbidden list; any sweep test in `deployment/tests` that needs deadlines factories is only
  legal after that regeneration. Tests in `freedom_ls/deadlines/tests` may not import `deployment`
  (it is in the deadlines contract's forbidden list, line 159); a sweep test in the deadlines app
  should call the sweep function directly, and the thin wiring test goes in
  `deployment/tests/test_housekeeping.py` using `mocker.patch("freedom_ls.deployment.housekeeping.<name>")`.

## 8. Cost

- **Is the effective deadline computable in SQL?** No. It is layered in Python: content default
  (course item row, or part row, or the course's placement of a part), cohort-registration override,
  learner override, a relative offset counted from `CourseProgress.created_at` in the site zone, then
  a shift from pauses and extensions that depends on each item's completion instant. There is no
  stored or annotated form and no SQL twin (contrast `messaging_policy` which has
  `resolved_flag_expression`). Computation is Python per record, in bulk through `course_deadlines_for`.
- **Per call cost** (fixed in records and items): defaults (4 queries plus one per child content
  type), cohort overrides (1), learner overrides (1), pauses (1), extensions (1), completion instants
  (2, only for records with a pause or a `course` extension), site time zone (1). Policy
  `resolve_for`: about 8 queries. Completion of items for a reminder (`completed_collection_item_ids`):
  3 per record, so bulk it.
- **What the scan reads:** candidate `CourseProgress` rows that are current runs
  (`.exclude(earlier_run_expression())`), incomplete (`completed_time__isnull=True`), on a course that
  can have a deadline at all. A cheap SQL pre-filter on "does this course have any deadline" is not
  available as one column: it would be `Course.time_limit_days` not null, or any `ContentCollectionItem`
  / `CoursePartChildDueDate` with `due_date` or `due_days_after_registration`, or any learner or
  cohort override row, and the resolver treats `no_due_date` as a value. A per-course precompute
  (set of course ids with any deadline source, from the same tables `_item_defaults_by_course` reads,
  computed once per site per run) avoids resolving courses with none.
- **Indexes on the date fields:** none relevant. `CourseProgress`: no index on `created_at` or
  `completed_time` (only the FK indexes, `(learner, course)`, `(site, updated_at, id)` and
  `progress_percentage`). `CoursePause`: only the FK, the partial unique on `course_progress` where
  `ended_at IS NULL`, nothing on `planned_resume_on` or `resume_announced_at`; the table is small
  (one row per pause) so `due_for_announcement` is acceptable without one. `ContentCollectionItem`
  and `Course` due and time-limit columns carry no index and are read by collection, not by date.
  Since the due instant is computed, an index on a date field would not help the main scan anyway.
- The scan is therefore O(incomplete current-run records with a deadline source) per run, regardless
  of whether anything is due. To stay cheap: chunk by site then by record batches, resolve with
  `course_deadlines_for(batch, now=now)` and `get_deadline_policy().resolve_for(batch)` (both need
  `select_related("site", "learner", "course")` to avoid per-row queries), skip a record with
  `course_deadlines.pause is not None`, and compute completion once per batch.
- The idea splits work into tasks because of `WORKER_MAX_TASK_SECONDS`. Under the immediate backend
  (dev, test) tasks run inline; under `DatabaseBackend` they run on the worker. A per-site-and-chunk
  task taking `(site_id, record_id_chunk)` is the shape the existing task argument convention allows.

## 9. Sent-record and idempotency patterns in the repo

None is a fit as-is; these are the patterns to copy.
- **Conditional update as a claim** (`CoursePause.resume_announced_at`,
  `actions.py::_announce_planned_resume`): `filter(pk=..., resume_announced_at__isnull=True).update(
  resume_announced_at=now)` and test the row count. The nearest "once-only marker" and the one the
  sweep already depends on. `mail/sweeps.py::requeue_due_outbound_email` claims by moving
  `next_attempt_at` to now in the same `update`.
- **Partial unique constraint as a once-only guard:** `Notification`
  `comms_notification_one_unread_rollup`; `CoursePause` `one_unended_pause_per_course_progress`;
  `GeneratedReport` one in-flight per cohort.
- **Delivery idempotency:** `WebhookDelivery` is `get_or_create(event, endpoint)` so a redelivered
  dispatch task does not resend; that protects delivery, not event creation.
- **A sent timestamp column:** `AnonymousApplicant.claim_email_sent_at` (set after sending, cleared on
  re-issue). No reminder or "notified at" model exists. A `grep` for `notified_at`, `reminded_at`,
  `dedupe_key` and `idempotency_key` finds nothing.
- **Consequence for the design:** a new site-aware model in `freedom_ls/deadlines/` (migration `0008`)
  keyed on `(course_progress, collection_item or null for the time limit, category, due_at)` with a
  unique constraint, written with `get_or_create`/`bulk_create(ignore_conflicts=True)` or claimed by a
  conditional insert before `raise_notification`, gives "once per learner, category and effective
  deadline" and re-arms itself when an extension changes `due_at` (a new `due_at` is a new key). The
  same model can carry the `deadline.missed` once-marker (category `missed`). `due_at` is stable
  between runs for the same inputs (`due_instant` is deterministic), but a pause makes it recede
  daily while paused; the sweep skips paused records so it never writes a key for a receding date,
  but a resumed record whose date moved gets fresh keys, which is the intended re-arm. `CourseProgress`
  and `ContentCollectionItem` deletes: use `CASCADE` on both so a content move or record delete does
  not leave orphans (compare `DeadlineExtension`). Note `signals.py::_CARRIED_PARENTS` carries rows on
  a content move; a sent-record keyed on `collection_item` should be added there or it re-fires after
  a content re-sync (`collection_items_synced`).
- The research file's "reminder state needs a per-recipient, per-deadline 'already sent' record"
  (`research_deadline_integration_points.md` line 66 to 67) is correct and is the only line of
  prior art for it.

## 10. Sibling specs and done specs

- **`deadlines-4-learner-self-pause`** (in progress): its idea says "Reminders (spec 5). A paused
  learner gets none." and "No notification to the learner for their own action." No conflict.
  `resume_course` by the learner sets `resume_announced_at`, so the sweep will not re-announce it.
  It reads `CourseDeadlines.pause` the same way. Both specs edit `deadlines/` but different files
  (spec 4: learner interface views, templates; spec 5: new `sweeps.py`, model, categories). The
  shared files are `freedom_ls/base/notification_categories.py`,
  `freedom_ls/base/webhook_event_types.py`, `docs/product/*.md`, and the migrations directory (two
  specs each adding a `0008` would collide; spec 4 adds no model on its face).
- **`deadlines-6-educator-management`** (next): calls `extend_deadline`, which creates
  `DeadlineExtension` rows; "revoking an extension" is also its work. A revoked extension moves
  `due_at` back, which re-arms or re-fires reminders keyed on `due_at`; this should be a conscious
  statement in the spec. Its out-of-scope line assigns reminders and the educator overdue
  notification to spec 5. No file overlap beyond docs.
- **`deadlines-7-educator-at-risk`** (next): the lists "do not depend on the policy's 'notify
  educators' consequence. That consequence raises a notification (spec 5)". It edits
  `reports/at_risk.py` (roadmap collision note: only with itself). It defines overdue and due-soon
  for educators from dates; spec 5's educator rollup points at the cohort's Needs attention list
  (spec 7 builds the content), so until spec 7 lands that panel is an empty stub with a TODO
  (`CohortNeedsAttentionPanel`, `educator_interface/panels/cohort/report_panels.py:175`). The
  notification's link target is therefore a page that does not yet list the learners. Spec 7 also
  owns the "due-soon window" (open there); spec 5's "approaching" offsets are an independent number
  and the two should not drift (consider one settings home).
- **`user-communication-2-notification-email`** (next, not started): explicitly excludes new events
  and deadline reminders; its delivery contract is a backend that re-reads the notification and skips
  it if read; the deadline reminder is a named candidate for an "always emailed" category. Nothing
  here blocks spec 5; new categories need only be registered.
- **Done: `deadlines-1-dates-and-overdue`** spec (`1. spec.md`): overdue is "an incomplete collection
  item whose effective due instant has passed, or an incomplete course whose time limit end has
  passed"; `is_overdue(resolved, completed, now)` with `now` taken once; learner copy "Deadline" and
  "Missed deadline", never "Due" or "Overdue".
- **Done: `deadlines-2-consequence-policy`** (`1. spec.md` line 47): "Raising any notification,
  reminders and the `deadline.missed` webhook (spec 5). `notify_educators` ..." is left to spec 5;
  the setting's help text says "Record that educators should be told about missed deadlines."
- **Done: `deadlines-3-extensions-and-pause`** (`1. spec.md`): decisions that bind this spec:
  Decision 1 (the shift is computed on read, never stored), Decision 5 (an open pause counts up to
  now so nothing becomes overdue during a pause), Decision 6 (a pause ends at the earlier of
  `ended_at` and the planned instant; read paths never write; `pause_course` and
  `announce_planned_resume` are the only writers that close a passed planned pause), Decision 13
  (the services are the only writers; the sweep calls them), Decision 14 (a planned resume is
  announced by spec 5's sweep through `announce_planned_resume`, with no actor, and notifies the
  learner too; recorded as an assumed default in its open question). "Out" list line 38 to 40 gives
  spec 5 "Reminders, the housekeeping sweep itself, educator notifications, `deadline.missed`" and
  says a paused record gets no reminder and spec 5 reads `CourseDeadlines.pause` to skip it.
  `announce_planned_resume` is documented there as "for spec 5's sweep" with
  `due_for_announcement(now, site)` as "the sweep's query". Its upgrade/doc note asks for
  `docs/app_structure.md` and the contracts to be regenerated for `deadlines -> webhooks, comms,
  audit_log`; the table today has `comms` and `audit_log` but not `webhooks`.
- **Done: `deadlines-8-per-placement-dates`**: per-placement values (`CoursePartChildDueDate`), already
  in the resolver; items key by the placement `ContentCollectionItem` pk, so a topic placed twice in
  a course has two deadlines and two reminders.
- **Roadmap** (`spec_dd/1. next/roadmap.md` lines 338 to 369): specs 4 to 7 run in parallel; "Assumed
  notifications: staff pauses and extensions notify the learner; self-pauses don't. Reminders stay
  in-app until `user-communication-2-notification-email` lands."; open: "reminder offsets and the
  educator rollup (`deadlines-5-reminders`)". `deadlines-5-reminders` has no `1. spec.md` or plan
  yet; `research_best_practices.md` and `research_known_complaints.md` are in the spec directory.

## 11. Older research that is stale (`spec_dd/1. next/deadlines/research_deadline_integration_points.md`)

- Section 1 lists the sweeps as five; there are now many more (mail, referral prune, expired sittings,
  disturbed sittings, bulk records, stale previews). Its reference to `django-tasks-db` pinned
  `==0.12.0` was not re-verified here.
- Section 2 says there are two FLS categories (`course.registered`, `message.received`); there are
  seven (list in section 3), and `message.received` is gone (the notifications skill says a message
  raises none). `rollup=True` is used by `mark.moderated` now.
- It mentions `learner_management/config.py` declaring `DEADLINES_ACTIVE`; **not found** anywhere in
  `freedom_ls`, `config` or `docs`.
- "the layering check from test-organisation spec 3" is the test-only import-linter contract plus
  `docs/app_structure.md`; there is no linter that blocks a runtime edge (section 7).
- "`fire_webhook_event` ... silently does nothing with no request and no `site`" is still true
  (`webhooks/events.py` lines 19 to 26).
- The note that lock evaluation lives in `learner_interface/utils.py::_apply_deadline_locking` and
  `learner_management/deadline_utils.py::is_item_locked_by_deadline` predates specs 1 to 3; the
  resolver (`deadlines/resolver.py`) and `consequences.py` are the current home.

## 12. Concrete edit points for an implementer

| Where | Edit |
| --- | --- |
| `freedom_ls/deployment/housekeeping.py` lines 32 to 46 | import the sweep function(s) from `freedom_ls.deadlines.sweeps` (new) |
| `freedom_ls/deployment/housekeeping.py` after line 531, before `return` at 533 | new `try/except DatabaseError` block with its own note, finding and failure text; extend the docstring at 295 to 306 |
| `freedom_ls/deployment/management/commands/fls_run_housekeeping.py` lines 13 to 21 | add the sweep to `help` |
| `freedom_ls/deadlines/sweeps.py` (new) | the scan; per site, `course_deadlines_for`, `get_deadline_policy().resolve_for`, `CoursePause.objects.due_for_announcement(now, site)` then `announce_planned_resume(pause, now=now)` |
| `freedom_ls/deadlines/models.py` + `migrations/0008_*` | sent-record model (site-aware, unique key on record, item or null, category, due_at); reminder offsets column(s) on `DeadlineConfigFields` if offsets are policy-level, with `CONFIG_FIELDS`, `config.py` defaults, `checks.py::_default_errors`, `policy.py::ResolvedDeadlinePolicy` and `_resolve_one`, admin display |
| `freedom_ls/deadlines/signals.py` `_CARRIED_PARENTS` (line 71) | carry the sent-record on a content move if it keys on `collection_item` |
| `freedom_ls/base/notification_categories.py` line 40 to 100 | learner categories (approaching, due today, missed deadline) with `course_home_url`, and the educator rollup category (`rollup=True`); update `freedom_ls/base/tests/test_notification_categories.py` |
| `freedom_ls/educator_interface/notification_urls.py` | a cohort URL builder for the educator rollup (none exists) |
| `freedom_ls/base/webhook_event_types.py` lines 4 to 22 and 66 to 130 | `("deadline.missed", "Deadline missed")` and a sample built on `_LEARNER_SAMPLE` |
| `freedom_ls/audit_log/tests/invariants/test_vocabulary.py` lines 36 to 70 | add `missed` to `VERBS`; add `deadline.missed` to `WEBHOOK_ONLY` unless an audit action is added |
| `claude_plugins/fls-dev/skills/domain-glossary/SKILL.md` lines 238 to 256 | agree `missed` in the verb table; add the new sent-record model to the terminology table |
| `freedom_ls/audit_log/README.md` | list `deadline.missed` if it is audited |
| `docs/product/webhooks.md` line 24, `docs/product/notifications.md` line 27, `docs/product/deployment.md` line 17, `docs/product/learner-experience.md` | replace the stale "nothing can pause" text, add the event, the categories and the housekeeping cadence |
| `docs/app_structure.md`, `test_organisation/import_contracts.toml` | regenerate with `/ds:app_map` for `deployment --> deadlines` (and `deadlines --> webhooks` if a direct import is used) |
| `freedom_ls/deployment/tests/test_housekeeping.py` | wiring tests (patched sweep, `DatabaseError` is a sweep failure, note on success), and a no-op on empty database |

## Open questions the code does not settle (for the spec)

- Whether `mark_overdue` off suppresses the learner overdue notification and `deadline.missed`
  (`is_overdue` ignores it; only `shows_overdue` reads it).
- Whether a deactivated learner, registration or cohort is reminded (the earlier-run helper does not
  say), and how the cohort-plus-individual double record is collapsed to one.
- Whether the sweep should call `announce_planned_resume` for a pause on an earlier run or completed
  record (the action does not guard).
- The educator rollup target: `CohortCourseRegistration` (one row per cohort and course, matching
  the idea's "per cohort and course") versus `Cohort`; "while unread" is the only mechanism, so "per
  day" would need a new rollup mode; and `educators_of` is per learner, so the recipient set must be
  assembled per cohort.
- Where reminder offsets live. There is no offsets field; a policy column touches six tables, the
  defaults dict, the E001 check and the admin; a settings-only default touches none of those.
- The approaching offsets and spec 7's "due-soon window" are separate numbers today.

status: ok · reason: all ten questions answered from code; stale older-research items and three spec-binding findings flagged
