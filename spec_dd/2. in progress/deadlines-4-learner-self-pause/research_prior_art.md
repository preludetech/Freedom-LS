# Prior art: learner self-pause

Paths below are relative to `spec_dd/`. `3. done/…deadlines-3` means `3. done/2026-11-15_13:44_deadlines-3-extensions-and-pause`.

## Here: nothing built for learners yet

No learner-initiated pause exists. Spec 3 built the staff side only. Spec 1, 2, 8 and the learner-interface design contain no pause text (the grep for "paus" over `design_learner-interface-deadlines` and `deadlines-8-review-fixes` text finds none), so nothing there binds or defers to spec 4. The only prior work is spec 3's service, models and learner UI.

## Decisions that bind spec 4

- Roadmap, `1. next/roadmap.md` L359: "Decided: pause stops the clock and nothing opens while paused. Learners self-pause with no approval. Once a time limit ends access, only staff can restore it. Policy lives in the Django admin." L361: "self-pauses don't [notify]". L365: pause limits "stored and resolved in the policy but enforced by nobody yet (`deadlines-4-learner-self-pause`)".
- Spec 3 `1. spec.md`:
  - L37: "Learner self-pause and enforcing the pause limits (spec 4). The limits are stored and resolved here and bind nobody yet; `pause_course` does not read them."
  - L76 (Decision 11): "Null inherits, `0` is no limit, `N` is a cap... `learners_may_pause` defaults off."
  - L75 (Decision 10): "The reason is staff-only. No payload, notification or learner copy carries it."
  - L80 (Decision 13): "The services are the only writers; the admin, spec 4, spec 5's sweep and spec 6 call them."
  - L69 (Decision 7): "Paused beats access ended; a finished course is never paused."
  - L61 (Decision 5): an open pause counts up to now, and an item already overdue when the pause began stays so after resume (margin of a day or more survives).
  - Whole-day round-up (Decision 2): a pause a minute past whole days costs a full extra day (QA note: "test 4 read 3 days, not 2").
- Service behaviour (`freedom_ls/deadlines/actions.py`):
  - `_check` requires a non-blank reason, at most `REASON_LENGTH` characters, the current run (`require_current_run`) and an incomplete course.
  - A planned resume must be after today in the site zone ("Pick a resume date after today.").
  - It raises "This course is already paused." only if the pause is still open. A passed planned pause is closed and announced first.
  - `_notify` (L83) already skips the learner when `actor.pk == record.learner.user_id`, as spec 3 L269 promised. Webhooks and the audit entry still fire with `actor_id`.
  - The service does not check access-ended or the policy limits. Spec 4 must refuse "access ended" itself (idea's settled rule), unless `CourseDeadlines` or the resolver covers it. Verify in the plan.
- Spec 3 `idea.md` L44-51: "A learner pausing themselves is not notified (spec 4)"; limits bind self-pause.

## Deferred to spec 4 (explicit)

- Enforcing `learners_may_pause`, `max_pauses`, `max_pause_days` (spec 3 L37).
- Learner-facing pause and resume controls (spec 3 `idea.md` L75).
- The learner is the actor, so no learner notification (spec 3 L269).

## Existing learner UI that spec 4 must change

- The paused callout, outline chips and card text are written for a staff pause. Spec 3 `3. frontend_qa.md` L221-230: the callout reads "Your educator paused this course. It resumes on <date>. Your progress is saved." / "...You can continue when they resume it." Both texts assume staff did it and have no resume control. A self-paused course needs different copy ("You paused...") and a Resume button.
- The same lines say the callout sits "where the Start/Continue button normally sits". That is the slot for Resume.
- The dashboard card eyebrow reads "Paused until <date>" or "Paused". There are no Continue, Next-up or deadline lines while paused.
- Outline items gated by sequence read "Locked", not "Paused" (QA general note).
- `CourseAccessDecision` carries `paused_at` and `planned_resume_at` (`3. done/…deadlines-3/upgrade_notes.md` L38).

## QA findings from spec 3 relevant to spec 4

`3. done/…deadlines-3/qa_report.md`:
- B3 (fixed 5ba2f8d75): the planned-resume date rendered as "18 Nov, 00:00" because a date was treated as its midnight instant. It is now `planned_resume_on`, a date. Reuse it. Not re-checked in a browser.
- B1 (UTC shown, fixed): use site-zone formatting.
- Open "General notes":
  - The pause form re-rendered after "This course is already paused." kept stale intro text. Beware stale state in a re-rendered HTMX fragment (double click or two tabs).
  - The audit log "Course paused" detail reads "Until 2026-11-16" in ISO form.
  - The seed leaves `CourseProgress.started_at` empty, so detail shows "Start course".
- Unresolved at spec 3 close: order-dependent `audit_log` test failures (Mock left in the audit registry). Expect flakiness under `-n 4`.
- Seed accounts exist for QA: `qa_deadline_paused`, `qa_deadline_paused_open`, `qa_deadline_resumed`, `qa_deadline_fresh` (`3. frontend_qa.md` L34-36).
- Admin test 5: a second tab shows "This course is already paused." and one pause row. Same race applies to the learner.

## Upgrade notes

`3. done/…deadlines-3/upgrade_notes.md`: migrations 0004 to 0006 already add the limit fields to six policy tables (`DEADLINE_POLICY_DEFAULTS` gains the three keys). Spec 4 needs no model change for limits. The reason field is `TextField` and the services cap it at `REASON_LENGTH`.

## What specs 5 and 6 expect

- Spec 5 (`2. in progress/deadlines-5-reminders/idea.md` L13-20, 48, 56, 70): its sweep calls `announce_planned_resume(pause)` for passed planned resumes (`CoursePause.objects.due_for_announcement(now, site)`), fires `course.resumed` and notifies the learner once. That happens even for a learner's own planned pause (spec 3 Decision 14: "they were not there and their dates moved"). The sweep also skips any registration paused when it runs. L70: "A learner pausing themselves is not notified, but [the webhook still fires]". Spec 5 lists "the learner's own pause (spec 4)" as out of scope.
  - Consequence: a self-pause with a planned date ends silently in the pause view but notifies at the sweep. This is consistent with the idea ("no notification for their own action"), but the planned-resume announcement is the one learner notification a self-pause can produce. Do not suppress it.
- Spec 6 (`1. next/deadlines-6-educator-management/idea.md` L86): the learner's own pause is out of scope. It lets staff pause and resume any learner, shows pause state with no controls for view-only staff, and notifies the learner of staff actions. Staff see the self-pause reason. The idea says "visible to staff"; spec 6 L76 leaves open whether staff must give a reason. Self-pause reasons are required, so that is consistent.
- Spec 7 (`deadlines-7-educator-at-risk/idea.md` L47): a paused learner is not overdue, and `CourseDeadlines.pause` shows paused state in lists.

## Contradictions and gaps

- The idea says "spec 3 ... raise `DeadlineActionError` for invalid input" and that `pause_course` does not read limits. Confirmed in code. The idea says the access-ended check is spec 4's. The code's `_check` does not read it. Confirm that the resolver or `learner_for_course` surfaces ended access.
- Sentiment file implication 7 (L170) recommends "a reason and an approval option". The idea and roadmap choose no approval. The roadmap and idea win, so this is not a conflict.
- Spec 3's notifications text says "Your educator paused...", so reusing the callout for a self-pause would attribute the action to the wrong person.
- The idea's "Open until the spec" item on whether a learner sees a staff pause's reason conflicts with spec 3 Decision 10 (staff-only) if answered yes. Defaulting to no avoids reopening spec 3.
- The idea's webhook line ("through spec 3's events") matches the services. `actor_id` will equal the learner's user id.

## Elsewhere (web)

- Vendor-reported retention evidence is thin and conflicts of interest are everywhere. Recurly says about two thirds of pausers resume within 90 days and warns an unpause rate under 50% may mean the pause is too long or re-engagement is weak. https://docs.recurly.com/recurly-subscriptions/docs/navigate-retain-subscription-pause-why-it-matters
- Rework claims 70-85% reactivate after a pause, with shorter pauses doing better and open-ended ones riskier. The figures are unsourced. The mitigation is a reminder before resume and a cap on length. https://resources.rework.com/libraries/ecommerce-growth/subscription-pause-skip
- Earlier research in this repo: 55% named pause the most wanted feature and 25% paused instead of cancelling (https://recurly.com/blog/the-pause-button-your-best-retention-tool, vendor). Many with the option never use it. Gyms made freezes hard to get, which drew regulators (`1. next/deadlines/research_deadlines_user_sentiment.md` L66-73).
- No independent data on pause abuse was found. The closest practice is count and length caps, which the policy already has. No LMS source documents self-serve pause outcomes. Moodle, TalentLMS and LearnDash use extend-access (`research_lms_deadlines_landscape.md` L31).
- Takeaway: cap length (so no never-ending pause, as the idea says), prefer a planned resume date, and remind before resume (spec 5).

status: ok
