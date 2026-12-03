# Research: codebase touch points for inactivity auto exit

What this spec touches, reuses or conflicts with, read from the code at `6259c0804`. It builds on
`../../1. next/sacaa-compliance-assessment-controls/research_learning_time_and_inactivity.md` and
does not repeat it. Several things that research and `idea.md` call "in progress" have since
landed, and the player's line numbers have moved, so section 0 corrects them first.

## 0. Corrections to the idea and the earlier research

- **Force delete has landed** (`spec_dd/3. done/2026-11-26_10:19_sacaa-complianc-deletion-and-declaration-1-force-delete`).
  `User.last_active` exists (`freedom_ls/accounts/models.py:129`). `LastActiveMiddleware` writes it
  (`freedom_ls/accounts/middleware.py:77-101`, in `MIDDLEWARE` at `config/settings_base.py:196`),
  at most once per `config.LAST_ACTIVE_WRITE_SECONDS`, using `update()`. **Conflict with the idea's
  wording:** "This spec does not write that field" cannot hold as written. Every ping this spec
  adds is a signed-in session request, so the middleware moves `last_active` on its own schedule
  (throttled). The spec should say the ping moves it through the existing middleware, with no
  code of its own, and does not read it.
- **Retire removed content has landed** (`3. done/2026-11-26_09:02_...-2-retire-removed-content`).
  `retired_at` is already on `Topic`, `CoursePart` and `Form`, and `save_with_uuid` sets
  `fields["retired_at"] = None` (`freedom_ls/content_engine/management/commands/content_save.py:461-463`).
  There is no parallel-migration problem now. New columns just follow the latest migration in each app.
- **The test time limit has landed** (`3. done/2026-11-27_07:24_...-3-test-time-limit`). It adds
  `Form.time_limit_minutes`, `FormProgress.completion_reason` (`CompletionReason` in
  `freedom_ls/form_engine/enums.py:51-55`: `LEARNER_SUBMITTED`, `TIME_EXPIRED`), the sweep
  `freedom_ls/form_engine/sweeps.py`, the `examCountdown` Alpine component and an expired-sitting gate
  that runs ahead of every access gate. It is the closest precedent for this spec (sections 2, 4, 5).
- **Line numbers moved.** `views.py` is 3534 lines now. Current anchors: `PlayerRoute` 1201,
  `_course_access_decision` 1211, `_expired_sitting_redirect` 1254, `_course_access_redirect` 1317,
  `_blocked_item_redirect` 1440, `_player_course_index` 1503, `view_course_item` 1615, the resume
  write 1760-1774, `view_topic` 1960 (`mark_complete` 1990), `view_form` 2021, `_form_start_gate`
  2102, `form_start` 2180, `form_declaration` 2220, `_render_form_fill_page` 2321, `form_fill_page`
  2404, `course_form_complete` 2540, `course_reference_topic` 2784, `form_submit_and_exit` 3357.
- **Still in progress and close by:** `sacaa-compliance-assessment-controls-2-attempt-limits` (edits
  `_form_start_gate`, `start_attempt` and the `Form` schema), `sacaa-compliance-assessment-controls-7-course-restart`
  (makes `CourseProgress` per run, section 6), `sacaa-compliance-content-versions-and-access-3-question-versions`
  (away from the player) and `extract_panels_framework-5-package-and-install` (section 4).

## 1. Front matter, models and content_save

- **Schemas.** `Topic` is `BaseContentModel + MarkdownContentModel + DueDateFields`
  (`freedom_ls/content_engine/schema.py:105-111`). `CoursePart` is at `schema.py:584-596`.
  `Form` is at `freedom_ls/form_engine/schema.py`, and `time_limit_minutes` (`:133-137`) is the
  newest example of a plain front matter knob. `extra="forbid"` is set on `BaseBaseContentModel`
  (`freedom_ls/content_base/schema.py:25-26`). `Activity` (`schema.py:114`) is not placed in courses
  (glossary), so leave it out.
- **Removing a key does not clear it.** `save_with_uuid` dumps with `exclude_none=True`
  (`content_save.py:451-454`), so deleting a key from the file leaves the old column value. The
  test time limit had the same problem. `save_form` takes the field out of the dump and passes it
  explicitly so `None` is written (`content_save.py:877-888`, the comment at 879-880). Every new
  inactivity column on `Topic`, `Form` and `CoursePart` needs the same handling in `save_topic`
  (`:565`), `save_form` (`:877`) and `save_course_part` (`:866`). Otherwise an author who removes
  the rule keeps enforcing it.
- **A nested block becomes several columns.** If the front matter is a nested key (for example
  `inactivity: {interval: ..., warning: ..., exit: ...}`), the precedent is `price:` on `Course`.
  A pydantic sub-model is flattened into `price_*` columns by `price_columns`
  (`content_save.py:694-720`), with an "empty columns" shape so changing kind or removing the key
  clears every column. Flat keys (`inactivity_interval_seconds`, ...) follow `time_limit_minutes`
  instead. Either way the model columns must be named exactly as `save_with_uuid` writes them.
- **Tri-state is needed for the cascade.** "A child that sets its own" has to be able to say *off*
  when its part says *on*. An absent key (None) means inherit, so the child needs an explicit off
  value as well (for example `exit: none`, or an interval of `0` meaning off). The spec has to pick
  one. Nothing like this exists today: due dates cascade by values, not by an off switch.
- **Duration type.** Interval "any length, e.g. 2.5 minutes" rules out whole minutes. Options are
  whole seconds (`PositiveIntegerField`) or a `timedelta`/`DurationField`. `Course.estimated_duration`
  is a `timedelta` (`schema.py:485`, `models/courses.py:273`), which pydantic parses from seconds,
  `HH:MM:SS` or ISO 8601. Seconds are simplest to send to the client (the countdown takes
  `data-remaining-seconds` already). The validator should require warning < interval.
- **Where the keys are documented and checked offline:** `claude_plugins/fls-content/validate/schema.py`
  (header: "Bundled from ... re-sync via /update_claude_plugin_fls_content", bundling
  `content_base`, `content_engine` and `form_engine` schemas), `claude_plugins/fls-content/skills/content-types/resources/topic-files.md`,
  `course-files.md` (parts) and `form-files.md` (see the `time_limit_minutes` row at line 24), and
  `docs/product/content-editing-workflow.md` (the "Quiz time limit" paragraph at line 117 is the model).
  The `fls-dev:update_claude_plugin_fls_content` skill does the re-sync.
- **Educator preview.** `freedom_ls/educator_interface/panels/course/content_preview.py:571` and
  `freedom_ls/form_engine/templates/form_engine/partials/form_facts.html:15` show the time limit as
  a form fact. An inactivity fact there is optional and should be decided rather than left out by accident.

## 2. Resolving the rule per placement

- A placement is a `ContentCollectionItem` (`models/courses.py:649-688`). Its `collection` GFK is
  the `Course` or the `CoursePart` that holds it. Parts nest one level only: `collection_items_flat`
  (`courses.py:518-539`) expands parts placed in the course, and `create_child_dict_with_flattened_index`
  ignores a part inside a part (`learner_interface/utils.py:814-816`).
- **Do not reuse `get_item_part`** (`learner_interface/utils.py:439-456`) for this. It matches by
  child type and pk, not by placement, so a topic placed in two parts always resolves to the
  first part. Resolution must start from the `ContentCollectionItem` pk. The cheap way is to walk
  `live_collection_items(course)`, as `get_item_part` does, but match `part_item.pk == collection_item.pk`.
  It reads only memoized `collection_items()` (`courses.py:507-516`, `:622-631`), so it adds no queries.
  Reading `collection_item.collection` directly costs a GFK query per request.
- Every enforced route already has the placement in hand: `view_course_item` takes it from
  `viewable_collection_items[index - 1]` (`views.py:1623-1626`), and the form routes from
  `get_form_collection_item_for_index` (`utils.py:1115`). Recommend one pure resolver
  (`resolved rule = child's own, else parent part's, else None`) in `learner_interface` (or
  `content_engine`). It returns a small frozen dataclass that the gate, the template context and
  the ping endpoint all read.

## 3. The server gate: where it goes and in what order

- **Enforced routes** (recommendation): `view_course_item` (topic page and form start screen),
  `form_start`, `form_declaration` and `form_fill_page`. **Not enforced:** `course_form_complete`
  (results, which a learner is always entitled to, `views.py:2540-2546`), `form_submit_and_exit`
  (finalises an open attempt; blocking it would strand answers; `-5` decides what an exit does to
  the attempt), `course_finish`, revision routes, `course_reference*` (out of scope) and
  `course_item_closed` (closed).
- **Order inside each route.** Put the gate after `_course_access_redirect` and `_blocked_item_redirect`
  (pause, ended access and BLOCKED are decided first), and after the closed check. The idea's
  recommendation is that the rule does not apply while the course is paused or the item is closed.
  `paused = decision.paused_at is not None` is at `views.py:1631`, and `closed` is the entry status
  at `:1696-1697`. The gate also comes **after** `_expired_sitting_redirect` (`:1627-1632`, `:2416-2443`).
  A timed sitting that ran out completes as `TIME_EXPIRED` first, and its clock is the server's,
  not the learner's (docstring at `:1240-1245`). It must come **before** any write: the resume
  pointer (`:1760-1774`), `view_topic`'s `TopicProgress.get_or_create` / touch (`:1977-1988`),
  `finalise_stale_incomplete` (`:1702-1721`), `start_attempt` and `submit_page`. The rule is "a
  refused request writes nothing", which `_form_start_gate`'s docstring (`:2102-2104`) and the
  comment in `form_fill_page` (`:2453-2455`) already state.
- **POSTs are covered too.** A stale tab (JS off) that posts `mark_complete` (`views.py:1990`) or a
  runner page must get the exit, not the completion. `form_fill_page` has an in-grace POST branch
  for time-up saves that runs before every gate (`:2416-2436`). Leave it ahead of the inactivity gate,
  since it only finishes a sitting whose time has run out.
- **Shape.** One helper beside `_course_access_redirect` / `_blocked_item_redirect`, returning
  `HttpResponse | None`, called from each route. Not middleware, as the idea recommends. Its
  inputs are user, course, placement, resolved rule and request. It reads and writes the rolling
  record and, when stale, writes the exit record and returns the exit response.
- **HTMX requests need HX-Redirect, not 302.** Player Next/Previous and `mark_complete` are boosted
  (`learner_interface/templates/cotton/player-nav.html:26-31`: `hx-boost`, `hx-target="#interface-main"`,
  `hx-select="#interface-main"`). htmx follows a 302 inside its XHR. The dashboard has no
  `#interface-main` (`dashboard.html` extends `_base.html`), so `interface-swap-fallback.js` cancels
  the swap and reloads `responseURL`. But the XHR has already rendered the dashboard and **consumed
  the "exited for inactivity" message**, so the second load shows no message. Use the existing
  HX-Redirect pattern: `accounts/utils.py:140-166` (`redirect_to_auth`), `views.py:2855-2865`
  (`_revision_redirect`), and `comms/messaging_views.py:428-434`. A 204 with `HX-Redirect` makes
  the browser do a real navigation.
- **Server-side logout.** Use `get_adapter(request).logout(request)`, as `course_applications/views.py:1117-1122`
  does. No GET logout URL is needed. `MESSAGE_STORAGE` is unset, so Django's `FallbackStorage`
  (cookie first) keeps a message added after the session is flushed. Add the message after the logout
  call. `LOGIN_REDIRECT_URL = "/"` (`settings_base.py:527`). The login page extends `_base.html`
  through `base/templates/allauth/layouts/base.html`, so the toast region is there.
- **Message form.** `partials/messages.html` renders toasts (`toast` in `base/static/base/js/alpine-components.js:256+`,
  auto-dismiss by severity, errors persist). A `warning` toast auto-dismisses and could be missed.
  Use the `error` level (persists), or decide on a static notice. Check the copy with `brand-guidelines`.

## 4. Client side: detector, dialog and countdown

- **Where the script lives.** Topic, form start, declaration and closed pages extend
  `learner_interface/_course_base.html`, which loads `learner_interface/js/alpine-components.js`
  in `extra_alpine_components` (`_course_base.html:15-20`). The runner pages (`course_form_page.html`)
  extend `_exam_runner_base.html`, which loads the same file (`:19-31`) but **not** `_course_base`.
  The dialog markup therefore has to be included from both bases, or from one partial each page
  includes.
- **Register it in `learner_interface/static/learner_interface/js/alpine-components.js`, not a
  new file.** `examRunner` holds a `beforeunload` guard that fires when `runnerDirty && !runnerNavigating`
  (`alpine-components.js:9-20`, `:112-160`). Those are closure variables in that file. An auto exit
  from a runner page with an edited answer would raise the browser's "Leave site?" prompt and stall
  the exit. `examCountdown.submitTimeUp` sets `runnerNavigating = true` for exactly this reason
  (`:538-552`). The inactivity component must do the same, so it has to live in that closure (or
  the file must expose a setter).
- **Countdown precedent: `examCountdown`** (`alpine-components.js:455-560`), not only the toast.
  It reads `data-remaining-seconds`, takes the larger of the `performance.now()` and `Date.now()`
  deltas (so a suspended tab or a changed clock cannot hide lost time), re-ticks on
  `visibilitychange`, and **reloads on `pageshow` with `e.persisted`** so a back/forward-cache restore
  asks the server again. Inactivity needs the same bfcache reload: Back from the dashboard to a stale
  enforced page would otherwise show it with no request. It announces warnings once through
  polite/assertive live regions. Copy the structure, with the reset-on-interaction added.
- **Dialog.** No learner page uses a native `<dialog>` modal today apart from the sidebar
  (`sidePanel`, which lives in `panel_framework/static/panel_framework/js/shell-components.js` and is
  loaded globally from `_base.html`). The exam dialogs are `x-show` panels built on `makeConfirmDialog`
  (`alpine-components.js:162-251`), which gives the focus trap, Escape and focus return. A native
  `<dialog>` with `showModal()` gets the focus trap and inert background from the browser. Keep it
  apart from `appModal` / `modal_host.html` (panel framework, being extracted). Note too that
  `sidePanel` is panel_framework code the learner shell already depends on; do not add to that coupling.
  Escape on a modal `<dialog>` fires `cancel`. Treat it as "I'm still here" or prevent it, but
  decide which. Per `fls-dev:alpine-js`, a component that hosts a shared cotton component must
  declare every name the component binds.
- **CSRF for the ping and the exit POST.** `CSRF_COOKIE_HTTPONLY = True` in prod
  (`config/settings_prod.py:41`), so JS cannot read the cookie. The token is on
  `<body hx-headers='{"X-CSRFToken": ...}'>` (`base/templates/_base.html:122-123`). Use
  `htmx.ajax("POST", url, {source: el})`, which inherits `hx-headers`, or a hidden `<form>` with
  `{% csrf_token %}` submitted programmatically (the `examCountdown` approach for time-up). No JS in
  the repo does a CSRF `fetch` POST today.
- **The ping must not count as interaction and must not carry messages.** If the detector listens to
  `htmx:beforeRequest`, filter out its own ping. Return `204` with no body:
  `HtmxMessagesMiddleware` (`base/middleware.py:31-80`) appends queued toasts to any HTMX `text/html`
  response and would otherwise use up a message meant for the next page.
- **Boosted navigation.** Next/Previous swap only `#interface-main` plus `#course-toc-region` OOB.
  Put the component and its `data-*` config (interval, warning, exit, ping URL) **inside
  `#interface-main`**, so each boosted page swap brings the new placement's rule and restarts the clock.
  A component outside it would keep the previous page's rule.
- **Media inside iframes produces no events in the page.** `youtube.html` and `pdf-embed.html`
  (`content_engine/templates/cotton/`) are iframes. Pointer, key and scroll inside a cross-origin
  iframe do not reach the parent, so a learner watching a 5-minute video on a 2.5-minute rule gets
  the warning. The audio widgets (`audioFile`, `audioReveal`, `audioClip`) play in the page with no
  further input either. The spec should say whether playing media counts as presence. Reading the
  regulation narrowly, it does not: the "I'm still here" prompt is the control.
- **Two tabs.** The rolling record is one per learner. An idle background tab's client timer can
  fire while another tab is active. With exit = logout, that tab would sign the learner out of the
  active one. Recommend that the exit endpoint checks the server record before acting: if an
  interaction was recorded within the interval, send that tab to the dashboard (or reload it)
  without logging out.

## 5. Storage: rolling record and exit record

- **Placement in the app map.** Per-learner progress records live in `freedom_ls/learner_progress/models.py`
  (`TopicProgress` `:60-90`, `CourseProgress` `:107-153`, `CourseFormAttempt` `:254+`). All are
  `SiteAwareModel` (`fls-dev:multi-tenant`), and their admin uses `SiteAwareModelAdmin` (`fls-dev:admin-interface`).
- **Do not write the existing progress rows from the ping.** `TopicProgress.last_accessed_time` is
  `auto_now` (`:89`), so any `save()` moves it. `CourseProgress` carries `UpdatedAtInUpdateFieldsMixin`
  (`learner_management/models.py:130`), whose `updated_at` is the progress API's sync cursor, and
  `last_accessed_time` is the player-visit clock that `reports/at_risk.py:111` (`InactiveForDaysRule`)
  reads. A ping that saved either would move "last visited" and the API cursor every ~30 s. Use
  `update()` on the new row, as `LastActiveMiddleware` does, and touch nothing else.
- **What to key the rolling record on.** The settled answer is one row per learner. The choices are
  a FK to `User` (one row across every course) or to `CourseProgress` (one per run). Weigh:
  - Force delete collects by FK cascade from the user and from the learner's `CourseProgress` roots
    (`learner_progress/force_delete.py:131-195`). A **learner** force delete keeps the `User`, so a
    `User`-keyed row survives it. Only a `CourseProgress`-keyed row (or an explicit root) is erased.
  - Course restart (`-7`) makes `CourseProgress` per run and says "learning time ... start fresh for
    the new run". `-6` accumulates per `TopicProgress`. A `User`-keyed rolling row is fine for the
    clock either way. The exit record is evidence and belongs to the run it happened in, so key it
    on `CourseProgress` plus the placement.
  - Recommendation: rolling record keyed one-to-one on `User`, holding `course_progress` FK,
    `collection_item` FK and `last_interaction_at`. Exit record keyed on `CourseProgress` +
    `collection_item`, holding `occurred_at`, the exit kind (dashboard/logout), what triggered it
    (client countdown vs. server stale-check) and the rule in force (interval). Decide whether the
    rolling row cascades with `CourseProgress` (on delete, null or cascade).
- **Force delete must not be blocked.** `build_plan` blocks on any collected model whose admin
  refuses delete, unless the model is in `USER_ERASURE_CASCADE_MODELS` (`force_delete.py:163-170`,
  `accounts/admin.py:28`). A read-only audit-style admin for the exit record would block every force
  delete. Register both new models there, as `learner_progress/admin.py:34`, `form_engine/admin.py:336`,
  `deadlines/admin.py:505` and `revision/admin.py:42` do.
- **Not the audit log.** `audit_log` is "one append-only record of administrative changes"
  (`audit_log/README.md:1-7`). Its entries show on the educator learner History tab and in the
  organisation Audit log automatically, which contradicts "no educator UI in this spec". Volume could
  be high, and `-5` needs to query exits by placement and time. A dedicated model is the better fit.
  `AuditLogEntryQuerySet` (`audit_log/models.py:35+`), which refuses `update()` and `delete()`, is the
  pattern to copy if the exit record should be append-only.
- **Tension with the "rolling" answer for `-5` and `-6`.** `-5` detects leave-and-return as "an open
  attempt with no recorded interaction for longer than a threshold" (`1. next/...-5-test-disturbance/idea.md:35-36`).
  Once the learner moves to another page, a single rolling row no longer holds the quiz placement's
  last interaction. `-5` would then need the exit record, `FormProgress` timestamps, or its own column.
  `-6` credits seconds per `TopicProgress` (`-6 idea.md:22`). It can credit the placement the
  rolling row held at the moment of each ping, which works. The spec should say which of `-5`'s
  needs this record answers, so `-5` does not assume more.
- **Stale-return false positives.** "Moving between pages carries the clock over" also covers pages
  with no detector. A learner who leaves an enforced topic for the dashboard, a reference topic or an
  unenforced topic, stays there for 10 minutes, then opens an enforced page would be "auto exited"
  although they never idled on an enforced page. Options: every player page load writes the rolling
  row (cheap `update()`), the row stores whether its page was enforced and staleness counts only
  then, or the stale check only applies when the row's placement equals the requested one. Pick one
  explicitly.

## 6. The ping endpoint

- Add a new `learner_interface` URL, kebab-case path with a snake_case name, for example
  `courses/<slug>/<int:index>/interaction` with name `record_interaction` (CLAUDE.md conventions;
  `learner_interface/urls.py` index-based routes at `:51-85`). It is POST only, `@login_required`,
  and returns 204.
- **Keep it cheap.** `_player_course_index` builds the whole outline with deadlines (`views.py:1503-1541`).
  Running it on every ping is heavy. The ping needs only: the course is visible
  (`raise_404_if_unavailable`), the placement at that index, the resolved rule is on, and the
  learner has a current `CourseProgress` (`course_progress_for`, `learner_progress/queries.py:184`).
  A forged ping for an unenforced or locked placement only refreshes the learner's own clock, so it
  is harmless for auto exit. It matters for `-6`, which plans to cap credit per report (`-6 idea.md:44`).
- Throttle on the client (the idea suggests a quarter of the interval) **and** on the server (skip
  the write if `last_interaction_at` is within a few seconds), as `LastActiveMiddleware` throttles
  with a conditional `update()`.
- The ping passes through `RegistrationCompletionMiddleware` and `LastActiveMiddleware`
  (`settings_base.py:196-197`). See section 0 on `last_active`.

## 7. Seams other specs will use

- **`-5` test disturbance:** `CompletionReason` (`form_engine/enums.py:51`) is where it adds its
  reason. The sweep is `form_engine/sweeps.py`, run from `deployment/housekeeping.py`. This spec
  should leave the attempt untouched on exit (the idea says so) and make the exit queryable by
  `(course_progress, collection_item, occurred_at)`. An auto exit from a runner page loses the
  unposted page. `submitTimeUp`'s "post the open page first" pattern exists, but deciding to use it is
  `-5`'s call.
- **`-6` minimum learning time:** the detector and ping should be switchable on independently of the
  exit rule (a page with a minimum time but no inactivity rule still needs pings). Build only what
  this spec needs, but keep "detector on" a separate flag in the template context so `-6` can turn it
  on without restructuring.
- **`-2` attempt limits / `-5`:** both edit `_form_start_gate` and `start_attempt`. Put the inactivity
  gate call next to `_form_start_gate` in `form_start` / `form_declaration` rather than inside it, to
  keep merge conflicts small.

## 8. Naming (from `claude_plugins/fls-dev/skills/domain-glossary/SKILL.md`)

- Avoid "inactive" and "inactivity" for identifiers. **Inactive** is the house word for `is_active=False`
  (glossary line 250), and the reports already have an "inactivity rule" (`reports/at_risk.py:111`,
  `InactiveForDaysRule`, id `inactive`). "Last active" means `User.last_active` (line 256).
- `Activity` is a content model name, so avoid an "activity signal" or `ActivityPing` in code.
- Use **placement** for `ContentCollectionItem` and **course progress record** for `CourseProgress`.
  "Sitting" is a form attempt. Suggested coined terms: **interaction**, **last interaction**,
  **auto exit**. Check them against the glossary before the spec fixes them.

## 9. Tests and QA precedents

- Clock control in browser tests: `page.clock.install()` / `fast_forward` in
  `learner_interface/tests/playwright/test_course_browse_flow.py:627-687`, and the countdown flow
  `test_a_timed_quiz_submits_itself_when_the_countdown_reaches_zero` in `test_form_flow.py:763+`.
  Server-side: `learner_interface/tests/views/test_form_quiz_time_limit.py`, and
  `accounts/tests/test_middleware.py` for `last_active` throttling with `time_machine`.
- QA data: `qa_helpers/management/commands/qa_create_timed_quiz_sittings.py` is the model for a
  command that seeds an enforced topic, an enforced part and a stale rolling record.

status: ok
