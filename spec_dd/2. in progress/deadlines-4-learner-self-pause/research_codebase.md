# Research: codebase (deadlines-4-learner-self-pause)

Paths are relative to the worktree root. Line numbers are as read on this branch.

## Headline findings (read these first)

1. **Spec 3 already built the learner's paused state.** Course detail callout, dashboard card, dashboard row, all-courses row, outline chips and the player gates all exist and are tested. Spec 4 adds the control, the limit checks and the self-pause wording. It does not build the paused state.
2. **The existing paused copy is wrong for a self-pause.** `learner_interface/templates/learner_interface/course_detail.html:74-84` says "Your educator paused this course..." unconditionally. Nothing on `CourseAccessDecision` says who paused. The banner must branch on `pause.started_by_id == record.learner.user_id`.
3. **`pause_course` does not refuse an ended-access record, and a pause beats ended access.** `_check()` (actions.py:60) only checks reason, current run, not complete. Spec 3 Decision 7 and `DeadlineEnforcingBackend._ended_decision` (course_access/backends.py:634-668) read the open pause before the policy, and pausing shifts the time limit forward by the days paused. A learner could pause to escape an ended time limit. Spec 4 must check `decision.access_ended_at is None` itself, before calling the service.
4. **Nothing enforces `max_pause_days` for an open-ended pause.** With `planned_resume_on=None` nothing ever ends the pause. The idea says it "lasts until resumed ... inside the maximum length". Decision needed (see Gaps).
5. **`resume_course` requires a non-blank reason** (`_check`, actions.py:60-76). The idea says a learner resumes at any time and only mentions a reason for pausing. A resume control needs a reason field or a fixed default string.
6. **The services already skip the learner's own notification.** `_notify` (actions.py:79-91) returns early when `actor.pk == record.learner.user_id`. No notification code is needed for the idea's "no notification" rule. The audit entry and webhook still fire.

## freedom_ls/deadlines/

### actions.py

- `class DeadlineActionError(ValueError)` (l.46). Message is shown to the user as is; strings are `gettext`.
- `_locked(record)` (l.50): `CourseProgress._base_manager.select_for_update(of=("self",))` with `select_related("learner__user","learner__organisation","course","site")`.
- `_check(record, reason) -> str` (l.60). Strips the reason, then raises:
  - blank: "Give a reason."
  - longer than `REASON_LENGTH` (`audit_log.models`): "Keep the reason to %(limit)d characters or fewer."
  - earlier run: "This course was restarted." (`require_current_run` -> `EarlierRunError`)
  - `completed_time` set: "This course is complete."
  - Returns the stored reason.
- `pause_course(record, *, actor: User | None, reason: str, planned_resume_on: date | None = None, now: datetime | None = None) -> CoursePause` (l.103).
  - Validates: `_check`; `planned_resume_on <= today in site tz` -> "Pick a resume date after today."; already open -> "This course is already paused."
  - A passed-but-unannounced planned pause is closed and announced first (`_announce_planned_resume`).
  - Reads NO policy: not `learners_may_pause`, `max_pauses`, `max_pause_days`.
  - Creates `CoursePause(site, course_progress, started_at=now, planned_resume_on, reason, started_by=actor)`.
  - Audit: `record_learner_entry(learner, "course.paused", actor, reason=reason, subjects=[course], details={"course", "planned_resume_on"})`.
  - Webhook (on commit, `fire_webhook_event_on_commit`): `course.paused`, payload `learner_webhook_payload` (user_id, user_email, organisation_id, learner_id) + `course_id`, `course_title`, `course_progress_id`, `pause_id`, `paused_at`, `planned_resume_at`, `actor_id` (`str(actor.pk)` or None). **No reason in the payload.**
  - Notification: `_notify(...)` category `course.paused`, skipped when actor is the learner.
- `resume_course(record, *, actor, reason, now=None) -> CoursePause | None` (l.178).
  - Returns None, writing nothing, when no open pause (repeat post is a no-op). It checks `open_pause` BEFORE `_check`, so a blank reason with no pause returns None, and a blank reason with an open pause raises "Give a reason."
  - Sets `ended_at`, `ended_by`, `ended_reason`, `resume_announced_at`.
  - Audit `course.resumed` details `{"course","shift_days"}`; webhook `course.resumed` with the pause_id, `paused_at`, `planned_resume_at`, `actor_id`, `resumed_at`, `shift_days`, `planned` (False); notification skipped for the learner actor.
  - Does NOT check who started the pause, so a learner actor could end a staff-made pause. Spec 4 must decide and enforce that in the view.
- `announce_planned_resume(pause, *, now=None) -> bool` (l.215): sweep-side, no actor.
- Actor is recorded as `actor: User | None` in `CoursePause.started_by` / `ended_by`, the audit entry's actor and the webhook `actor_id`. A learner actor is distinguishable from staff only by `actor.pk == record.learner.user_id`. There is no "self" flag or role field.
- Webhook payload carries `actor_id` but never the reason. `base/webhook_event_types.py` has the samples (`course.paused` at l.82-83 region, `actor_id` sample l.63).
- Audit: `audit_log/actions.py:118 _describe_paused`, `:125 _describe_resumed`, registered l.265-273; `audit_log/README.md:90-91`. The reason goes in the audit entry (`reason=`), which is how staff see it.

### models.py

- `CoursePause(SiteAwareModel, TimestampedModel)` l.435: `course_progress` FK (`related_name="pauses"`), `started_at`, `planned_resume_on` (date, null), `ended_at` (null), `reason` (text, required), `ended_reason` (blank ok), `started_by` / `ended_by` (FK `AUTH_USER_MODEL`, null, `SET_NULL`, `related_name="+"`), `resume_announced_at`. `objects = CoursePauseManager()` (`due_for_announcement(now, site)`).
  - Constraints: `one_unended_pause_per_course_progress` (unique where `ended_at` null); `course_pause_ends_after_it_starts`.
  - Methods: `planned_resume_instant(tz)` (midnight starting the planned day in the site zone), `end_instant(tz)` (min of `ended_at` and planned instant), `is_open(now, tz)`, `paused_days(now, tz)` (whole days, rounded up, via `shifts.paused_days`).
  - A pause is "open" while `end_instant` is None or in the future, so a past planned resume is closed without a write.
- Policy fields on abstract `DeadlineConfigFields` (l.269), on six layer tables: `learners_may_pause` (`_switch_field`: inherit/on/off), `max_pauses` and `max_pause_days` (`PositiveIntegerField(null=True, blank=True)`; null inherits, `0` = no limit). `SWITCH_FIELDS` l.244, `LIMIT_FIELDS` l.251, `CONFIG_FIELDS` l.252.
- `DeadlineExtension` l.518: not relevant to spec 4 except that extensions stack with pause shifts.
- Past-pause count for a record: no helper counts it. `queries.pauses_for(records) -> dict[UUID, list[CoursePause]]` (queries.py:101, all pauses open and ended, newest first, one query, base manager, site-scoped) gives it as `len(pauses_for([record]).get(record.pk, []))`. Or `CoursePause._base_manager.filter(course_progress=record).count()`. The count is per record, so an earlier run's pauses never count (a restart mints a new `CourseProgress`). Both include the open pause and pauses ended by the planned-resume instant. To count only learner-made pauses, filter `started_by_id == record.learner.user_id`. Whether staff pauses count toward `max_pauses` is unspecified in the idea and spec 3 ("staff are not held to them").
- Total days already paused (for a "days left" allowance): `sum(p.paused_days(now, tz) for p in pauses)`. `max_pause_days` in the idea is per pause ("how long each may last"), not a total.

### policy.py / resolver.py / config.py

- `ResolvedDeadlinePolicy` (policy.py:35): `learners_may_pause: bool = False`, `max_pauses: int = 0`, `max_pause_days: int = 0`, `sources: Mapping[str,str]` (field -> layer name, `"settings"` for the default).
- `LayeredDeadlinePolicy.LAYER_ORDER` (l.82): registration, cohort, organisation, course, site, settings. Most specific wins.
  - `switch()` l.190: first layer holding ON/OFF wins (inherit skipped); settings default `learners_may_pause: False` (config.py:23).
  - `limit()` l.217: first non-null layer wins; `0` is a value and stops the walk (it means no limit); settings defaults `max_pauses: 0`, `max_pause_days: 0` (config.py:26-27).
  - Entry points: `get_deadline_policy().resolve(record)` / `.resolve_for(records)` (`deadlines/loader.py:14`).
  - "Registration" layer = the row of whichever registration minted the record, so "one registration governs" holds via `course_progress_for`.
- `resolver.CourseDeadlines` (resolver.py:158): `items`, `time_limit`, `zone`, `pause: CoursePause | None` (open pause). Built by `course_deadlines(record, *, now, items=True, pauses=None, include_retired=False)` (l.339) and `course_deadlines_for(records, ...)` (l.356). `items=False` skips item reads.
- `consequences.has_access_ended(time_limit, policy, now) -> bool` (consequences.py:51), `access_end_instant(time_limit, policy) -> datetime | None` (l.19). The pre-check for "access ended" in the view is `decision.access_ended_at is not None` (no extra query).

### forms.py, factories, tests

- `forms.py` has only `ResumeCourseForm(forms.Form)` with `reason = CharField(max_length=REASON_LENGTH, widget=UnfoldAdminTextareaWidget)`, an admin-only (unfold) widget. Not reusable in the learner interface. `PauseCourseForm` named in spec 3 does not exist in forms.py (the admin view builds its form elsewhere, `admin_views.py`). Spec 4 needs its own plain Django form in `learner_interface` (or a shared one).
- `deadlines/factories.py:106` `CoursePauseFactory(SiteAwareFactory)`: `course_progress` SubFactory, `started_at` = now - 1h, `reason="Learner on leave."`. Pass `started_by=user`, `planned_resume_on=...`, `ended_at=...` as needed. Policy factories: `SiteDeadlineConfigFactory`, plus per-layer ones in the same file (`learners_may_pause` etc. are plain fields).
- `deadlines/tests/test_actions.py`: `TestPauseCourse` l.82, `TestResumeCourse` l.343, `TestAnnouncePlannedResume` l.471, `TestExtendDeadline` l.599, `TestEarlierRun` l.1094. Autouse `_webhook_dispatch` patches `freedom_ls.webhooks.events.fire_webhook_event`; `_events(event_type)`; `assert_entry` from `freedom_ls.tests.audit_assertions`; `NOW = datetime(2026,3,10,10,0,tzinfo=UTC)`. These already cover the notification being skipped when the actor is the learner.
- Other deadline tests: `test_policy.py` (limit resolution), `test_queries.py`, `test_resolver.py`, `test_admin_views.py`.
- No TODO / `@claude` comments in `freedom_ls/deadlines/`.

## Done specs: what they say about spec 4

- `spec_dd/3. done/2026-11-15_13:44_deadlines-3-extensions-and-pause/1. spec.md`
  - l.37: "Learner self-pause and enforcing the pause limits (spec 4). The limits are stored and resolved here and bind nobody yet; `pause_course` does not read them."
  - Decision 7 (l.69): "Paused beats access ended; a finished course is never paused or extended."
  - Decision 10 (l.75): "The reason is staff-only. No payload, notification or learner copy carries it."
  - Decision 11 (l.76): null inherits, `0` is no limit, `N` is a cap; `learners_may_pause` defaults off.
  - Decision 13 (l.80): the services are the only writers; "the admin, spec 4, spec 5's sweep and spec 6 call them."
  - l.181 and l.269-272: the notification is skipped when `actor` is the learner's own user; "From spec 4 the learner can be the actor".
  - l.250-253: learner copy table (card eyebrow "Paused until <date>" / "Paused"; detail callout "Your educator paused this course...").
  - Decision 14: planned resume is announced by spec 5's sweep (`announce_planned_resume`), and notifies the learner.
  - `research_codebase.md:219`: "`deadlines-4-learner-self-pause` also edits these gates (roadmap collision)" (player gates). Check what spec 3 left before editing.
  - `upgrade_notes.md` and `answers.md` mention the three settings only.
- `spec_dd/3. done/2026-11-01_23:53_deadlines-2-consequence-policy/1. spec.md:46`: "Extensions, pause and pause limits (spec 3); learner self-pause (spec 4)." `research_codebase.md:340`: spec 3 and spec 4 need a second "no access" reason beside ended.
- `spec_dd/3. done/2026-11-10_15:16_design_learner-interface-deadlines/`: no paused or self-pause design. `research_prior_art.md:41-42` records that spec 4 owns "pause control/banner on course detail; paused state on the dashboard card within `CourseListingEntry`". `design.md` has no paused artboard, so there is no design file for the control. The idea's open question on where the control sits is a fresh design decision (`brand-guidelines` plus `fls-dev:template`).
- `spec_dd/1. next/roadmap.md` Deadlines section (l.338-369):
  - l.346 spec 4 in progress; l.357 specs 4/5/6/7 run in parallel.
  - l.359: "Learners self-pause with no approval".
  - l.361: "staff pauses and extensions notify the learner; self-pauses don't."
  - l.363-365: `CoursePause` and `DeadlineExtension` shapes; "Pause limits ... enforced by nobody yet (`deadlines-4-learner-self-pause`)".
  - Collision list names only `reports/at_risk.py` (spec 7). Spec 6 (staff pause in the educator interface) and spec 5 (sweep) also read `CourseDeadlines.pause` and the same services.

## freedom_ls/learner_interface/

### Where paused / access-ended state is already rendered

- `views.py:977 course_detail(request, course_slug)` (no `@login_required`; anonymous-safe):
  - l.989 `is_registered = get_is_registered(...)`; l.993 `decision = get_course_access_backend().get_access_for_request(...)`; l.998 `course_progress = course_progress_for(request.user, course) if is_registered else None`.
  - l.1004 `paused = decision.paused_at is not None`; l.1037-1041 an ended or paused learner gets `start_url=None`, `cta_label=None`.
  - Context l.1099-1140 passes `access_ended_at`, `paused_at`, `planned_resume_on`, `is_registered`, `start_url`, `cta_label`, plus `_time_zone_context(request)`.
  - Not in context today: the pause row, `started_by`, the policy, remaining allowance. `course_progress` is available in the view for `get_deadline_policy().resolve(...)` (`_deadline_policy_or_none(record)` l.830 returns None unless the record is granted).
  - A paused learner has `can_access_content=False`, so `deadline_policy` stays None (l.1010-1014): the view must resolve the policy separately for the control and the allowance.
- `templates/learner_interface/course_detail.html:74-88`: `{% if paused_at %}` callout (`data-testid="course-paused-callout"`, `<c-callout tone="info">`, copy above) `{% elif access_ended_at %}` warning callout, `{% elif is_coming_soon ... %}` express-interest, `{% else %}` CTA button. The sign-up panel is `aside .signup-panel` l.52. The control belongs in this panel, in the paused branch (resume) and the CTA branch (pause).
- Dashboard / listing:
  - `views.py:379 _annotate_registered_courses(courses, user, backend)` stamps `access_ended_at`, `paused_at`, `planned_resume_on` on each course via `setattr` (l.415-420); `views.py:901 all_courses` stamps `access_ended_at`/`paused_at` at l.931-932.
  - `utils.py:160 CourseListingEntry` (frozen dataclass: `course`, `status: CourseListingStatus`, `progress_percentage`, `access_badge`, `course_progress`): no paused field. The paused state rides on the `Course` object via those setattrs, not on `CourseListingEntry`. `utils.py:1265 get_course_listing`.
  - Templates: `partials/course_card.html:38,61-62,74` and `partials/course_row.html:48,66-67,81` render the paused eyebrow via `partials/course_status_eyebrow.html` / `course_status_label.html` ("Paused until <date>" / "Paused", icon `paused`, `data-testid="course-status-paused"`); a paused card links to course_detail with no Continue, no next-up, no deadline line. Access ended: `partials/course_footer_line.html:15-17` (`data-testid="course-status-access_ended"`, `<c-deadline-label tier="ACCESS_ENDED">`). This copy is neutral ("Paused"), so it already fits a self-pause. A dashboard change is optional (the idea's open question about wording beside access-ended is already settled by spec 3's template).
  - `utils.py:93 PAUSED` outline status; `course_minimal_toc.html:10` "Paused" chip; `views.py:1575 _outline_mode`, `:1584 _shows_ended_outline`.
- Player gates: `views.py:1476 _course_access_redirect` (paused routes), `_paused_route_redirect`. No change needed for self-pause.
- `notification_urls.py:25 course_detail_url`.

### Resolving the current run

- `learner_management/queries.py:553 learner_for_course(user, course) -> ResolvedRegistration | None` (`.learner`, `.registration`). Restart registration wins, then cohort, then individual, with a tiebreak.
- `learner_progress/queries.py:233 course_progress_for(user, course) -> CourseProgress | None`: resolves via `learner_for_course`, returns the live record with `learner__user`, `course` joined. This is the one entry point for a record from a User (its docstring says filtering `CourseProgress` by hand is a defect). Bulk: `:271 course_progress_by_course_for(user, courses)`.
- Earlier-run helpers (`learner_progress/queries.py`): `earlier_run_expression() -> Q` (l.36), `is_earlier_run(record) -> bool` (l.50), `EarlierRunError` (l.56), `require_current_run(record)` (l.60), `update_current_run(record, **values)` (l.65). `pause_course`/`resume_course` already call `require_current_run` inside `_check`, and raise `DeadlineActionError("This course was restarted.")`. Because `course_progress_for` returns the current run, the view only meets this in a race. `pauses_for` and the limit count are keyed by record, so they are current-run-only for free.
- Learner views handle that race with `views.py:1267 refuse_earlier_run` (wraps a view; HTMX gets `HttpResponse(EARLIER_RUN_MESSAGE, status=422)`, others redirect to `course_home`); constant `EARLIER_RUN_MESSAGE` l.1264. It catches `EarlierRunError`, not `DeadlineActionError`, so a self-pause view must catch `DeadlineActionError` itself (or the service's "This course was restarted." text surfaces through the normal 422 path).
- `views.py:2192 _ensure_player_course_progress(user, course)` mints a record for the player's writes. A pause control must not mint one: pause only an existing record (`course_progress_for`), else 404/422.

### Existing learner-side HTMX POST patterns

- Course-detail-sized precedent: `course_interest/templates/course_interest/partials/express_interest_cta.html` (`<form hx-post=... hx-target="#express-interest-cta-<slug>" hx-swap="outerHTML">`), URL names `course_interest:express_interest` / `remove_interest`. Included from `course_detail.html:94`. Closest model for a pause/resume control that swaps itself.
- `learner_interface/urls.py` (app_name `learner_interface`, every path `courses/<slug:course_slug>/...`): there is no pause/resume route. New names would sit beside `course_detail` (l.10-14), e.g. `course_pause`, `course_resume`.
- POST view conventions in `views.py`: `@login_required` + `@require_POST` + `@refuse_earlier_run` (e.g. `form_submit_and_exit` l.3988-3991; `@require_http_methods(["GET","POST"])` for `form_save_and_exit` l.3926-3928). Validation failures return a re-rendered partial with `status=422` (`views.py:3782`, `:4181`, `:4185` `_render_revision_card(..., status=422)`; `:1285` bare `HttpResponse(msg, status=422)`). Success paths: partial re-render, or `HX-Redirect` (`_revision_redirect` ~l.3410: 204 + `HX-Redirect` under htmx, else `redirect`). Project rule: 422 for HTMX validation errors; CSRF comes from the global `<body hx-headers>`.
- Confirmation dialogs in the learner interface: Alpine `makeConfirmDialog(extraProps)` (`learner_interface/static/learner_interface/js/alpine-components.js:206`; focus trap, Escape, focus return) used by `examExitDialog` (l.283, `course_form_page.html:101`) and `examRunnerForm` (l.314). `course_detail.html` loads `learner_interface/js/alpine-components.js` (l.8). Educator-side modals (`educator_interface/templates/educator_interface/modal/*.html`) are panel-framework `appModal`, not for the learner interface. `claude_plugins/fls-dev/skills/alpine-js/SKILL.md:36-37` registers the dialogs; a new `x-data` component must be added there. `claude_plugins/fls-dev/resources/mockup_shells.md:93-98` describes the confirm dialog shape (512px, Cancel left, confirm right).
- Cotton components in `base/templates/cotton/`: `button.html`, `button-group.html`, `callout.html` (`tone="info|success|warning|error"`; hand-built admonition looks fail `test_app_templates_hand_build_no_admonition_look`). No cotton textarea / form-field / dialog component exists under `base` or `learner_interface/templates/cotton/` (those hold card, row, deadline-label, player-nav/footer, progress-bar shells). A reason textarea is plain HTML or a new component.
- Feedback for a user's own action: the notifications skill says show it in place or with a Django `messages` flash (`messages.info(request, ...)` is used in `views.py:3984`), never a notification.

## Webhooks

- `course.paused` / `course.resumed` events registered in `base/webhook_event_types.py` (l.7-8; samples l.82+). Payload fields above. `actor_id` identifies who acted; no reason. A consumer tells self-pause from staff-pause by comparing `actor_id` to `user_id` (the learner's user pk, an int in `learner_webhook_payload`, vs `str(actor.pk)`). If spec 4 wants a self-pause flag in the payload it must change `actions.py` and the samples. Not required by the idea ("A webhook fires ... through spec 3's events").

## Notification rules (`claude_plugins/fls-dev/skills/notifications/SKILL.md`)

- "The user is not the actor. Never notify someone about an action they just took." Own action: show the result in place or a `messages` flash, "Never a notification".
- "A notification and a webhook are different things": keep firing the webhook, drop only the notification. Matches what `_notify` already does.
- Categories `course.paused` / `course.resumed` in `base/notification_categories.py:59-69` carry staff-voiced copy ("Your educator paused...") and need no change.
- The idea's "No notification to the learner for their own action. Staff are not notified" is already satisfied. Staff notifications are out of scope (no `notify_educators` use here).
- A planned-resume announcement later notifies the learner (`announce_planned_resume`, actor None): after a self-pause with a planned date the learner gets "<course> has resumed. Your deadlines moved by N days." when the sweep or next pause announces it. That is spec 3's Decision 14, so it is not an own-action notification, but the learner will see it. Worth confirming as intended.

## Testing conventions (`claude_plugins/fls-dev/skills/testing/SKILL.md`)

- Tests mirror modules: `freedom_ls/<app>/tests/test_<module>.py`. Learner interface page tests are the named exception: `freedom_ls/learner_interface/tests/views/` has one module per page. New course-detail self-pause tests go in `learner_interface/tests/views/` (existing: `test_course_paused.py` for the paused page, `test_course_detail.py` l.1990 ended learner, `test_dashboard.py` l.2669-2754 paused card, `test_course_listing.py` l.2288-2369 paused row). Any new module needs the dir's existing `__init__.py`; a new test directory needs an empty `__init__.py`.
- Any test touching site-aware models takes `mock_site_context`, never sets `site` manually. Unmarked tests are portable; use `fls_internal` only when brand/demo coupled.
- Helpers in `learner_interface/tests/helpers.py` (`form_attempt`, `set_due_date`, `topic_completion`); `learner_progress/tests/helpers.py` (`course_progress_record(course, user)`, `earlier_run_record`). `test_course_paused.py` has `_paused_learner(course, **pause_fields)` (builds a user, a record and a `CoursePauseFactory` row, logs in). Reuse these patterns.
- Limit logic belongs in `deadlines/tests/` (a new module for a limit-check helper, next to `test_actions.py` / `test_policy.py`), and the HTMX view in `learner_interface/tests/views/`.
- Query-count ceilings exist for the dashboard and all-courses with a paused course among several (`test_dashboard.py:2740`, `test_course_listing.py:2354`) and for access backend calls (`course_access/tests/test_backends.py` caps: 20 for `get_access`, 27 for `get_access_many`). A detail-page policy read adds queries; check the course detail query caps if any.
- Playwright (`Skill(fls-dev:playwright-tests)`) for the dialog.

## TODO / @claude comments touching this area

- None mention self-pause, spec 4 or learner pause in code. Unrelated ones exist (`course_detail.html:122` certificate `@claude TODO`, `course_form_complete.html:213`, `revision_dashboard.html:4`, `utils.py:399`). Leave all in place.

## Conflicts and gaps with the idea's assumptions

1. **Wrong "who paused" copy** (headline 2). The detail callout and `course_paused` notification-style wording are staff-voiced. Needs a self variant, and a staff-pause banner must stay as is.
2. **Paused beats ended** (headline 3). The control must be hidden and the POST refused when `decision.access_ended_at` is set. The idea says this ("A learner with access ended cannot pause"), but the service will not enforce it, so it needs a server-side check, not only a hidden button. Also note `has_access_ended` is evaluated per request with `now`; read the decision once and use that same `now`.
3. **Open-ended pause and `max_pause_days`.** No scheduler closes it. Options for the spec: require a planned resume date whenever `max_pause_days > 0`; or default `planned_resume_on = today + max_pause_days` (site zone) when blank. With limit `0`, an undated pause is unbounded, as for staff. Cap check for a dated pause: `planned_resume_on <= local today + max_pause_days` (the planned instant is midnight starting that day, so `paused_days` rounds up to at most `max_pause_days`). `pause_course` already enforces planned date > today, so the shortest dated self-pause is one day.
4. **`max_pauses` counting**: all pauses of the record (staff and learner) vs learner-made only is undecided. The `max_pauses` helper text says only "0 means no limit". Per-record, current run only. The count includes the currently open pause, which cannot exist when the control shows.
5. **Allowance wording when limits are not set at the learner's layer**: `policy.sources["max_pauses"]` / `["max_pause_days"]` give the deciding layer (`"settings"` means no layer set it), and `0` means no limit. The helper to build "N of M pauses left, up to D days each" is new code; no such function exists.
6. **Concurrency**: the limit check (count + policy) happens outside `pause_course`'s lock. Two simultaneous posts: the unique constraint stops two open pauses, but two sequential pauses within a cap could race past it. A spec-4-owned check should run inside the same `transaction.atomic()` / lock, or the services need a hook. The service's `_locked` is private to `actions.py`.
7. **Resume reason**: the service requires one. Either the learner gives one, or the view passes a fixed string (the audit entry's `reason` then reads as the string). Resuming also moves deadlines forward by the paused days (`shift_days`), which the learner should be told before resuming.
8. **Resuming a staff-made pause**: `resume_course` allows any actor. The idea says "The learner can resume at any time". Whether that covers a staff pause is unstated. Use `course_deadlines(...).pause.started_by_id` / `open_pause(record, now)` to tell. `CourseAccessDecision` carries only `paused_at` and `planned_resume_on`, so the view must read the pause itself for `started_by`.
9. **Reason visibility**: staff-made reason is staff-only (Decision 10; callout shows no reason, covered by `test_the_detail_page_of_a_paused_learner_shows_the_callout_and_no_cta_or_reason`). Showing a learner their own reason is safe (they typed it). Showing staff-made reasons reverses Decision 10 and that test.
10. **Policy read without content access**: `_deadline_policy_or_none` returns None when `not decision.can_access_content`, which is the case while paused. The view needs `get_deadline_policy().resolve(course_progress)` directly (`deadlines/loader.py:14`).
11. **Completed course**: `_check` refuses a completed record, so the control must hide for completed courses. `get_access` is not paused/ended for completed (backends.py:654), and the detail page then shows the review CTA.
12. **Not-registered / anonymous**: `course_detail` is open to anonymous users; the control needs `is_registered` and a non-None record. Registered but no record yet (record minted by the player) means no pause control until a record exists, or mint through `_ensure_player_course_progress`; the idea does not say which.
13. **Spec 6 and spec 5 parallelism**: both call the same services; spec 4 should not change service signatures. If a self-pause flag is wanted in the audit/webhook, coordinate (spec 3 payloads are documented in `docs/product/webhooks.md`, `docs/product/notifications.md`, `audit_log/README.md`).
14. **Docs to update** (from spec 3's list): `docs/product/learner-experience.md`, `webhooks.md`, `configuration-and-extension.md`; `claude_plugins/fls-dev/skills/domain-glossary/SKILL.md` (a "self-pause" term; "pause" terms exist from spec 3); `fls-dev:alpine-js` skill if a new Alpine component is added; `claude_plugins/fls-dev/skills/icon-usage` (icon `paused` exists already).
15. **Query costs**: `course_detail` already runs access decision + `course_progress_for`; adding the policy resolve and `pauses_for` is a handful more queries on one page, not a listing, so no N+1 concern. Dashboard needs no change unless the card shows allowance (it does not).

status: ok
