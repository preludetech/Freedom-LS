# Research: codebase (spec 9, extra quiz attempts)

Question: what in the existing codebase does this work touch, reuse or conflict with?
Answers already given (`answers.md`): a number, default 1; optional "start now" box (off by default)
ends a running retry wait before the next sitting only; revocable while unused; the learner sees only
the raised attempts used/left count.

Headline: **spec 8 is done** (`spec_dd/3. done/2026-12-07_17:13_...-8-educator-attempt-status`), not in
progress as `idea.md` says. Its attempt status, `decide_attempt`, `attempt_status_lines` and the
Quiz results Attempts cell already exist in this worktree. Spec 1 (score moderation) and spec 7
(restart) are done too. The only live collision is spec 5 of content-versions-and-access.

## 1. The rule: `freedom_ls/learner_progress/attempts.py`

- `decide_attempt(form, sittings, now) -> AttemptDecision` (line 280) is the query-free rule. It
  takes only `form`, the completed sittings (newest first) and `now`. Cap arithmetic is one line:
  `left = max(form.max_attempts - used, 0) if form.max_attempts else None`, and `refusal` is
  `PASSED` (checked first), `NO_ATTEMPTS_LEFT` (`left == 0`), `WAITING` (`_wait_ends` > now) or
  `None`. `AttemptDecision.max_attempts` is copied from `form.max_attempts` (0 when no cap).
- `attempt_decision(course_progress, collection_item, form, now)` (320) wraps it with
  `completed_attempts(...)`. `start_refusal(...)` (332) is what the learner start gate and
  `start_attempt` (353, under `select_for_update` on the `CourseProgress` row) both call. An open
  sitting is always resumed whatever the count says (`start_refusal` returns `None` while
  `get_latest_incomplete` is not None).
- Callers of the rule, all of which must agree after a grant:
  - `learner_interface/views.py`: `_page_attempt_decision` (2403), the start gate `start_refusal`
    (2558), `AttemptRefused` handlers (2646, 2716), results page context (3163).
  - `learner_interface/utils.py:951` `form_start_page_buttons(decision=...)` (retry button logic).
  - `learner_interface/templates/.../partials/attempt_decision.html`,
    `course_form.html`, `course_form_complete.html`: print `used`, `max_attempts`, `left`,
    `opens_at`, `remaining_seconds`, and test `refusal == "no_attempts_left"`. They read the
    decision only, so a raised `max_attempts`/`left` flows through with no template change
    ("You have used all N attempts" and "Attempts: used of max used, left left").
  - `reports/gather.py` `_attempt_status` (459) calls `decide_attempt(form, sittings, now)`
    per placement on rows already loaded, with no query, and `reports/at_risk.py`
    `NoAttemptsLeftRule` (reads `refusal is NO_ATTEMPTS_LEFT`, never `left == 0`).
  - `educator_interface/panels/learner/quiz_attempt.py:316` `attempt_decision(...)`.
- **Design consequence**: grants are not on `Form`, so the rule needs them passed in. The least
  invasive shape is a new keyword on `decide_attempt` (extra attempts granted, and a "wait waived"
  marker), threaded through `attempt_decision`. `decide_attempt` must stay query-free, so
  `gather._attempt_status` and the report index need the grants loaded in bulk with the rows they
  already fetch (one query for all learners, not one per learner; the learner-list tests assert the
  same query count for 5 and 50 learners). Spec 8's success criterion greps for any
  `left <=0` / `used vs max_attempts` comparison outside `attempts.py`; keep every allowance sum
  there too.
- `max_attempts` semantics: `AttemptDecision.max_attempts > 0` is read as "capped" by
  `educator_interface/panels/common/attempt_status.py` (`capped = decision.max_attempts > 0`).
  If the decision reports the raised allowance (form cap + grants) as `max_attempts`, every page
  shows "used of raised max" with no change, which matches the answer "learner sees only the raised
  count". The decision should still carry the form's own cap or the grant total separately if the
  educator page wants to explain where the allowance came from (idea: "so the audit trail and the
  attempt status can both explain where an allowance came from").
- `Form` (`form_engine/models.py`): `max_attempts` `PositiveSmallIntegerField` (line 179),
  `retry_wait_minutes` `JSONField` list (193), `is_attempt_limited()` (213) true when
  `max_attempts > 0 or bool(retry_wait_minutes)`. Both come from front matter
  (`form_engine/schema.py` 176, 186, validation 241-254). A grant never edits these.
- `_wait_ends` (267): entry N of `retry_wait_minutes` follows the Nth failure at this placement; the
  wait ends at the latest sitting's `completed_time + wait`. "Start now" has to end the wait for the
  next sitting only, which means the rule needs to know a waiver applies to the wait that follows
  the latest sitting and lapses once another sitting completes. Deriving it avoids a flag:
  record the waiver on the grant row with the count of completed sittings at the time
  (`waives_wait_after_sittings = used`); `_wait_ends` is skipped while the completed count still
  equals that. No stored counter and no mutation on use.

## 2. `CourseProgress` and where a grant row lives

- `freedom_ls/learner_progress/models.py`: `CourseProgress` (119) is one run's record, "granted by one
  registration", with `learner`, `course`, exactly one of `learner_registration` /
  `cohort_registration`. `CourseFormAttempt` (266) is the course side of a sitting: `course_progress`
  (CASCADE), `collection_item` (the placement, nullable `SET_NULL`), `form_progress` (one to one).
  Attempts are derived by counting completed `FormProgress` through `CourseFormAttempt`
  (`completed_attempts`, attempts.py 462); there is no counter.
- A grant fits as a new model in `learner_progress` keyed `(course_progress, collection_item)`,
  `SiteAwareModel` like its neighbours, holding who (`granted_by` FK `SET_NULL` plus a label so a
  deleted user still reads, as `MarkModeration.moderator_label` does), when, `extra_attempts`
  (positive), the reason, whether the wait was waived, and a revoked marker (`revoked_at`,
  `revoked_by`). Append-only with a revoked timestamp, never an edited number, as the idea requires
  and as `MarkModeration` (append-only, `form_engine/models.py` 1660) does.
  `collection_item` must be `SET_NULL` or `PROTECT` consistently with `CourseFormAttempt`; a removed
  placement leaves grants with no placement to apply to (the rule already ignores sittings at a
  removed placement: `_attempt_status` returns None when `collection_item_id is None`).
- **A grant per `CourseProgress` means a restart naturally drops it**: the new run has a new
  `CourseProgress`, so grants from the earlier run do not carry over (matches "What is settled").
  An earlier run is read-only: `is_earlier_run` / `require_current_run` / `EarlierRunError`
  (`learner_progress/queries.py` 50-60) must refuse a grant or a revoke on an earlier run, as
  `get_or_create_incomplete` and `mark_moderation.moderate_mark` (`is_earlier_run`) do.
- **Force delete**: `learner_progress/force_delete.py` collects `CourseProgress` / `CourseFormAttempt`
  and notes `PROTECT` edges. A new row FK'd to `CourseProgress` with `CASCADE` is collected with the
  record; a `PROTECT`/`RESTRICT` FK would need adding to its collection, and `test_force_delete.py`
  has to cover the new model. Cascade on the record is the simplest. A `granted_by` FK to
  `User`: check it is `SET_NULL` so deleting a staff member does not block.
- Locking: `start_attempt` locks `CourseProgress` with `select_for_update`. The grant and revoke
  services should take the same lock so a revoke cannot race a start.

### "Unused grant" against a derived attempt count

There is no stored counter, so "unused" is derived. The allowance is `form.max_attempts +
sum(active extra_attempts)`; `used` is the completed sittings. Grants are fungible quota, so a grant
is "used" only by the sittings beyond the cap that came before it:

- Order active grants by `created_at`. Grant k covers sittings numbered
  `cap + sum(earlier grants) + 1 .. cap + sum(earlier grants) + k`. It is unused when `used` is at or
  below `cap + sum(earlier grants)` (all of it) and partly used or used beyond that.
- A grant made while the learner still has attempts left is "unused" until `used` passes the cap, so
  it can be revoked right up until it is dipped into. Revoking one grant must leave the sums for later
  ones valid: revoke only when the learner's `used` (plus any open sitting) fits inside the
  allowance without it, i.e. `used + open <= allowance - grant`. Simplest rule: **a grant is
  revocable only if no sitting has been started beyond what the allowance without it covers**.
- **Open sitting trap**: `used` counts completed sittings only. A learner at the cap with one grant
  who has started the extra sitting still has `used == cap`, so the grant looks unused while a sitting
  that depends on it is open. The revoke check must count an open `CourseFormAttempt`
  (`get_latest_incomplete`, `sittings_at_placement.has_open`) as a used attempt. Otherwise revoke
  leaves a sitting that, once completed, makes `used > allowance`, which the rule only handles by
  clamping `left` at 0.
- Partial use: a grant of 3 with one extra sitting taken is partly used; the answer says revocable
  "while unused", so recommend it is not revocable once any of it is used (no partial revoke), or
  say so explicitly in the spec.
- The wait waiver ("start now") is consumed when another sitting completes (see section 1), so a
  grant that only waived a wait is "unused" until the learner sits again; a revoke of such a grant
  restores the wait.

## 3. Course restart (spec 7), the permission to reuse

- Service: `learner_management/learner_actions.py` `restart_course(learner, course, *, actor, reason,
  expected_registration_id=None)` (464): reason stripped and required (`CourseRestartError("Give a
  reason.")`), `transaction.atomic()` with `select_for_update` on the `Learner`, refusals as typed
  errors (`CourseRestartError`, `CourseAlreadyRestartedError`, `CourseNotOpenError`), a signal
  (`registration_restarted`), then `record_learner_entry(learner, "registration.restarted", actor,
  reason=reason, details=...)` (74). `details` carries ids and labels only.
- Permission: `CHANGE_LEARNER_REGISTRATION = "freedom_ls_learner_management.change_learnercourse
  registration"` (`educator_interface/panels/common/registration_actions.py` 81), set as `capability`
  on `LearnerRestart`. The check runs through the panel framework's `capability` plus
  `permission_object`; rows are scoped through `visible_registrations_with_progress(learner, request)`.
  So "whoever may restart" is exactly `capability = CHANGE_LEARNER_REGISTRATION`, no new permission.
  Contrast: mark moderation has its own capability (`MODERATE_QUIZ_MARKS`,
  `learner_management/capabilities.py` 52) and a dedicated role `mark_moderator` in
  `role_based_permissions/roles.py` 173 plus `assign_mark_moderator`. Do not add a role for grants
  unless asked.
- Educator action subclass pattern: `LearnerRestart(ReasonMixin, ConfirmAction)` in
  `registration_actions.py` (287) holds the shared logic with `row_param = "course"`,
  `reason_required = True`, `confirm_variant = "error"`, `template_name`, `handle_confirmed_submit`,
  `get_hidden_fields` carrying the registration the dialog opened on so a stale submit is refused
  with `self.refuse(ctx, ..., title=...)`. `RestartCourseAction(EducatorReasonMixin, LearnerRestart)`
  in `panels/learner/actions.py` (363) supplies `learner(ctx)` from the instance. Success returns
  `registration_changed_response(learner)`.
- A grant must refuse for: no current run / earlier run, deactivated registration or learner,
  not-attempt-limited quiz or `max_attempts == 0` (idea recommends no action on wait-only quizzes),
  blank or over-`REASON_LENGTH` reason, and a stale dialog (quiz state changed since it opened).
  Spec 7 also refuses for a course "no longer open to the organisation" (`require_course_open_to`) and
  a retired course; decide whether grants do the same.
- Is the grant a state change on the learner or the quiz? Audit target options: the learner
  (`record_learner_entry`, as restart does) or the `CourseProgress`/sitting (as `mark.moderated` uses
  the sitting as target and the learner as `subjects`). Using `record_entry` directly gives a
  target label like "Navigation quiz, extra attempts" with `subjects=[learner]`; recommend
  `subjects=[learner]` so it shows in the learner's History tab.

## 4. Score moderation (spec 1) as the pattern for reason + audit

- `learner_progress/mark_moderation.py` `moderate_mark(...)`: `transaction.atomic()`,
  `select_for_update` on the sitting, a `MarkModerationError(ValueError)` with staff-readable
  messages, reason stripped, required and bounded by `REASON_LENGTH` (`audit_log/models.py`), refusal
  of own-attempt moderation (`sitting.user_id == moderator.pk`), optimistic stale check via
  `expected_current_id`, the append-only row, `record_entry(action="mark.moderated", actor=...,
  target=sitting, target_label=..., organisation=learner.organisation, subjects=[learner],
  reason=reason, details={...})`, then `raise_notification` only when the verdict flipped, then
  `transaction.on_commit(signal)`. Learner-pass-fail effects are the only notification trigger.
  **Self-grant question**: moderation forbids moderating one's own attempt. A staff member who is
  also a learner could grant themselves attempts; decide whether grant forbids the actor being the
  learner (restart does not forbid it, it only skips the notification).
- Educator action: `panels/learner/mark_moderation_action.py` `ModerateMarkAction(EducatorReasonMixin,
  ConfirmAction)` with `capability`, `row_param`, `is_offered(ctx)` (hide the control where it does not
  apply), `render_fragment` (early `refusal_response`), `get_confirm_context`, `handle_confirmed_submit`
  mapping the service's error to `refusal_response(ctx, title=..., message=str(error))`, and on success
  `navigation_response(current_page_within(...))` plus an `HX-Trigger` custom event
  (`educator_interface/events.py` `MARK_MODERATED`) so the quick view drawer refetches. A grant on the
  Quiz results table will want an equivalent event so the open quick view and the row refresh.
  `EducatorReasonMixin` (`panels/common/actions.py` 45) is the shared reason field.
- Audit registry: `audit_log/actions.py` `FLS_AUDIT_ACTIONS` is a tuple of `AuditAction(code, label,
  describer, group=...)` (`registration.restarted` line 247, `mark.moderated` line 328, group
  "Other"). Add one action for a grant (and one for a revoke, or a single code with a flag in
  `details`): code and label, a `_describe_*` function, a group (candidates: "Course progress" or
  "Other"), a README row in `freedom_ls/audit_log/README.md` (action table, line 112 for
  `mark.moderated`), and the invariant `audit_log/tests/invariants/test_vocabulary.py`
  (same code and label for audit action and webhook, a sample per event) fails if a webhook event
  is added without the matching registry rows.
- Audit vocabulary: glossary verb table (`fls-dev:domain-glossary`): `restarted`, `moderated`,
  `added`, `assigned` etc. Add a verb row for the new action; candidate `granted` is explicitly
  listed as a rejected synonym for `added` and `assigned` there, so use "extra attempts granted" with
  a note, or pick `attempts.granted`. Flag this vocabulary clash in the spec.

## 5. Spec 8's educator attempt status, the places the control can sit

All exist now:

- Quiz results table, `educator_interface/panels/learner/learner_course.py`: `QuizResultRow`
  (207, `attempt_status_lines: AttemptStatusLines | None`), `_quiz_row` (251), `quiz_result_rows`
  (286), `LearnerCourseQuizTable` (330, Attempts column with
  `partials/learner_course_quiz_attempts.html`, which includes
  `partials/attempt_status_lines.html` only `{% if object.kind == "quiz" %}`, so the cell is on the
  quiz row, not on attempt child rows), `LearnerCourseQuizResultsPanel` (386, `model = CourseProgress`,
  `get_row_sequence`). Card: `partials/learner_course_quiz_card.html` ("Attempts" row).
- The row is built from `QuizResult` (`reports/report_data.py` 90), which has `form_id`, `attempts`,
  `attempt_status` but **no placement (`collection_item_id`)**. A grant is per placement, so the row
  needs the placement id of the latest sitting (same one `gather._attempt_status` judges, line 474)
  to be the action's row parameter. Adding it changes the shape of the cached `QuizResult`, so
  `reports/screen_cache.py` `SCHEMA_VERSION` (currently 9) must be bumped (spec 8 did the same).
  A form placed twice in one course has two placements but one Quiz results row (spec 8 open
  question); the control then needs to name which placement, or only offer it on the placement the
  row judges.
- The cached cohort report path: `NoAttemptsLeftRule` flags feed the cohort report, dashboard and
  learner list. After a grant the flag must clear. The screen cache is invalidated by receivers in
  `reports/signals.py` on content/progress change; a new model needs a receiver (or a
  `CourseProgress.updated_at`-style touch) so the cached Needs attention list does not keep the old
  flag. Check `reports/signals.py` and `reports/indexes.py` when planning.
- `educator_interface/panels/common/attempt_status.py`: `AttemptStatusLines(first_line, left_text,
  badge, opens_at)` and `attempt_status_lines`, `attempt_status_text`: the one wording source for
  the cell, card and review page. A grant adds nothing to the wording if `decision.max_attempts`
  carries the raised cap, but an educator-only hint ("includes 2 extra attempts") would be a new
  field here (the learner must not see it).
- Attempt review page, `panels/learner/quiz_attempt.py`: `QuizAttemptSummaryPanel` (255) with
  `_attempt_status_rows` (306): "Attempts (current standing)" and "Next attempt opens", already skipped
  for a removed placement and for an earlier run (`is_earlier_run`). It calls
  `attempt_decision(facts.course_progress, facts.collection_item, ...)`, so it picks the grants up
  with no change when `attempt_decision` loads them. A Grant action here needs the placement from
  `quiz_attempt_facts(sitting).collection_item` and the learner from `.learner`.
- Where to put the control: `fls-dev:educator-interface` Placement table says "A control sits
  beside the thing it changes". The Quiz results table is one of the table rows; "The Attempts cell
  is on the quiz row only; an attempt row leaves it empty." The existing placement rows say per-row
  actions on the learner page are in the Actions column (Courses tab: Restart course on current run's
  row, "never on an earlier run's row"). Adding one: Placement table row "A learner course page's
  Quiz results table, a quiz row: Give extra attempts", only on the current run (the whole page is
  read-only for an earlier run), only while `max_attempts > 0`. The Quiz results table has no Actions
  column today (Quiz, Attempts, Best, Latest, Pass mark, Result), so either add one or put the
  trigger in the Attempts cell beside the status; the table uses `cards_when_narrow` so the card
  template needs the trigger too. Both need an `aria_label` naming the quiz. The attempt review
  Summary panel is "beside" the standing row, so a second trigger there matches the idea. `educator-interface`
  skill, "Learner course page", lists the Attempts cell content and must be updated.
- Revoke sits with the grant: needs a list of grants for the quiz (a history, since grants are
  records). Candidate: a small "Extra attempts" disclosure in the attempt review Summary panel or a
  quick-view row, plus the audit log. No existing table of that shape on the learner course page, so
  this would be a new panel or the Attempts cell expanded. Keep it out of the Quiz results cell,
  which is narrow.

## 6. Panel framework: how educator actions and dialogs are built

- `panel_framework.actions.ConfirmAction` (`actions`, `context`, `events`, `views`), with
  `ReasonMixin` (reason field), `refusal_response`, `navigation_response`, `current_page_within`,
  `build_hx_trigger`. FLS wrappers/skills: `Skill(fls-dev:panel-framework)` and
  `Skill(panel-framework:panel-framework)`; this spec's dialog needs a number field and a checkbox on
  top of the reason, which means a `ConfirmAction` with extra form fields (restart and moderate-mark
  dialogs carry hidden fields only, so look at an existing action with a visible extra input, for
  example the deadline extension actions in `educator_interface/panels/` or the add-to-cohort
  pickers in `panels/learner/actions.py`, and at the panel-framework skill for field/validation rules).
  HTMX conventions: HTTP 422 for validation errors, per `CLAUDE.md` and `fls-dev:templates_and_cotton`.
- Confirm dialog templates live in `educator_interface/templates/educator_interface/modal/`
  (`restart_course_confirmation.html`, `moderate_mark_confirmation.html`); the number input and a
  "Let them start now" checkbox (only while a wait is running, using the decision's `opens_at`) would
  be a new modal template extending the same base.
- Panel-framework invariants run over every action and row trigger (spec 7 notes they apply to row
  triggers: an `aria_label` naming the object, small secondary variant, `render_action` inside
  `<c-data-table-actions>`). A new action must pass them.
- Tests to mirror: `educator_interface/tests/panels/staff/test_actions.py`,
  `tests/playwright/test_course_restart_flow.py`, `tests/playwright/test_mark_moderation_flow.py`,
  `learner_progress/tests/test_restart.py`, `test_mark_moderation.py`, `test_attempts.py`.
  `qa_helpers/management/commands/qa_create_mark_moderation_scenario.py` and
  `qa_create_course_restart_scenario.py` are the model for a QA scenario command (a learner at a
  spent attempt cap, and one waiting).

## 7. Notifications (`fls-dev:notifications` and `freedom_ls/comms`)

- Registry: `freedom_ls/base/notification_categories.py` `FLS_NOTIFICATION_CATEGORIES`
  (`course.restarted` at 49, `mark.moderated` at 85 with `rollup=True`, URL builder
  `learner_interface.notification_urls.quiz_result_url`). Raised through `comms.notify.raise_notification`
  (`user, category, target, site_id, data`); `mark_notifications_read` clears them on view.
- Skill test: raise only when someone else acted on the user, the user cannot already see it, and
  they would thank us. Default is **no**. Checklist per new category (actor, what the learner sees
  without it, what they will do, frequency, email urgency).
- Applied to this spec: the learner's attempt allowance changes without them being there (an educator
  acted) and the learner cannot otherwise see it until they open the quiz and see "Attempts: 3 of 4".
  The answer says "learner sees only the raised count", with no mention of a grant. That points to
  **no notification** (and a notification would reveal the grant), unless the spec decides a learner
  locked out would otherwise wait with no signal. A learner out of attempts has nothing to do until
  the educator tells them out of band; the skill says "Q2, without it: nothing until the learner next
  opens the quiz". Precedent for both outcomes: restart notifies (`course.restarted`) because the
  course resets to 0%; moderation notifies only when the verdict changes. Recommend: no
  notification category in this spec, say why in the spec's checklist, and revisit if QA shows
  learners cannot tell they may retry. If one is added, the "start now" wait waiver and a grant by
  the learner's own user must be excluded (actor is the recipient), and it must use a `rollup`
  category if grants can burst.
- Webhooks: restart added `registration.restarted` to `base/webhook_event_types.py`
  (`FLS_WEBHOOK_EVENT_TYPES`, `WEBHOOK_EVENT_TYPE_SAMPLES`) and mark moderation did not. The
  vocabulary invariant ties audit action codes to webhook events only for events that exist. A
  webhook for a grant is optional and not asked for.

## 8. Domain glossary (`fls-dev:domain-glossary`)

- Existing, relevant terms: `CourseFormAttempt` ("the course's side of one sitting"), **sitting**,
  **run**, `MarkModeration`, **attempt review**, and the rule that "attempt" alone is ambiguous:
  keep **form progress record** for the `form_engine` row and **course form attempt** for the course
  side. **attempt-limited quiz** and **attempt status** are coined by specs 2 and 8 (in spec text; the
  glossary's own grep for "attempt-limited" and "attempt status" found no hits, so they are
  documented only in the specs).
- **"grant" is a reserved word**: glossary line 273 says "grant" means a *role or object permission*
  (`granted_cohorts`, `assign_object_role`) and course access is "registration"; line 58 says
  "Registration" is the word, "not enrolment, not grant, not entitlement". Line 184 repeats it for
  course shares ("Not 'grant', which is a role assignment"). So the idea's "attempt grant" collides
  with the glossary. The verb row `added` also lists `granted` as an avoided synonym.
- Candidate terms, none taken: **extra attempt** (recommended: plain English, the roadmap and the
  idea title already use it), with the record named e.g. `ExtraAttemptAllowance` or
  `ExtraAttempt`, the audit label "Extra quiz attempts given" and "Extra quiz attempts revoked".
  Avoid: "attempt grant", "override", "retake", "reset" (a restart is the retake; `restarted` lists
  `reset`, `retaken` as wrong). Avoid "allowance" bare if used for the cap sum, or define it once.
  Spec must add the glossary rows and the verb-table row, plus an `Update` of the `CourseFormAttempt`
  / attempt entries.

## 9. Site settings patterns (the idea's possible off-by-default switch)

- No per-site settings model exists. Per-app settings are `AppSettings` subclasses in `config.py`
  (`audit_log/config.py`, `registration_rules/config.py`, `mail/config.py`, ...), built on
  `freedom_ls/base/app_settings.py` (`Setting` NamedTuple), read from Django settings
  (`config/settings_base.py`, `AUDIT_LOG_EXTRA_ACTIONS` is one). Organisation-scoped switches are
  models (`hr_attributes/models.py` `OrganisationHRSettings`). So a "turn grants off" switch is a
  project-wide `AppSettings` entry (`LEARNER_PROGRESS_...`), not a per-site admin toggle, unless the
  spec adds a model. The idea says add only if research shows auditors expect it; nothing in the
  codebase asks for one, so recommend leaving it out. This research did not check external SACAA
  sources.
- Front matter is the established place for assessment controls ("every control is off by default and
  set in content front matter", roadmap line 170), and the `Form` schema is in
  `form_engine/schema.py`. A grant is deliberately not front matter (runtime, per learner).

## 10. Collisions with in-progress work

`spec_dd/2. in progress/sacaa-compliance-content-versions-and-access-5-answered-version-review/`
holds only `idea.md` and `todo.md` (no spec yet), so the collision is predicted from its idea:

- It "adds to the attempt review page" the answered question version per question, in the
  Paper panel (gated by `can_view_course_questions`, `quiz_attempt.py`). It also makes the review read
  through `sitting_path()` as version-backed.
- **Shared file `educator_interface/panels/learner/quiz_attempt.py`**: this spec adds an action trigger
  and rows to `QuizAttemptSummaryPanel`; spec 5 changes the Paper panel and the question rows. Different
  classes in one file, so a rebase conflict rather than a logic one, mainly in the imports block and
  `get_rows`/panel registration order. Spec 5 states it "adds no access or audit code"; this spec
  adds its own audit action, so no overlap on `record_question_view` / `question.viewed`.
- Spec 5 and this spec both add rows to `educator-interface/SKILL.md` and the review page tests
  (`educator_interface/tests/panels/learner/test_quiz_attempt*.py`), and both may bump
  `reports/screen_cache.py` `SCHEMA_VERSION` (currently 9); take the value at merge, as spec 8 told.
- Spec 5 depends on `sacaa-compliance-content-versions-and-access-3-question-versions`; that is in a
  different effort from `decide_attempt`, so there is no collision on `attempts.py`. The roadmap
  (line 166-167) says the two follow spec 1 (now done) and "share code ... `QuizAttemptSummaryPanel`".
- The attempt review page already has the moderation action in the question quick view; a grant
  trigger in the Summary panel does not collide with it, but the `MARK_MODERATED` event pattern
  (`educator_interface/events.py`) is what to copy so the quick view refreshes.
- `idea.md` says spec 8 is "in progress" and the roadmap lists it so; it is under `spec_dd/3. done`.
  The idea's "Depends on" and "start after it finishes" are already satisfied. Update both when
  writing the spec.

## 11. Other touch points and risks

- `learner_progress/attempts.py` module docstring: "Nothing outside this module may resolve [an
  attempt] from (user, form)". A grant lookup must also be keyed `(course_progress, collection_item)`
  and live in this module or beside it (`learner_progress/queries.py`).
- Learner-visible: `learner_interface` pages render `attempt_decision`; no template change needed if
  `max_attempts` and `left` carry the raised numbers, but the "waiting" countdown block
  (`partials/attempt_decision.html` 24-32) reads `opens_at` / `remaining_seconds`, which a waiver
  makes `None` / 0. The retry button logic in `utils.py` 951-978 branches on `WAITING` vs
  `NO_ATTEMPTS_LEFT`; with a grant and no wait it falls through to the normal "Try again".
- `form_engine` must not import `learner_progress` (layering); the grant model and its service
  belong in `learner_progress`, and `form_engine` only gains nothing. The idea says the rule stays in
  `learner_progress/attempts.py`, which already imports `Form` one-way. Check
  `docs/app_structure.md` and `lint-imports`.
- Disturbance and timed-quiz paths (`_open_sitting_unless_expired`, `finalise_stale_incomplete`)
  complete sittings that count toward `used`; they do not interact with grants.
- Docs and downstream the spec will owe: `fls-dev:educator-interface` and `domain-glossary` skills,
  `freedom_ls/audit_log/README.md`, `docs/product/educator-interface.md`,
  `docs/product/learner-tracking.md`, upgrade notes (new model + migration, new audit action(s),
  `SCHEMA_VERSION` bump), and removing the two "Out of scope" lines this reverses (specs 2 and 8 are
  done, so edit only their reference text if at all; their done folders are history).
- Testing hooks: `test_attempts.py` decision table (extend with grants), `django_assert_num_queries(0)`
  for `decide_attempt`, the 5-vs-50-learners query-count tests for the learner lists, force delete,
  a restart dropping grants, a revoke racing a start, and Playwright at the three QA viewports.

status: ok
