# Best practices: learner self-pause within policy limits

Effort research (pause limits, sentiment, integration slots) is in `spec_dd/1. next/deadlines/research_*.md` and is not repeated. Web-sourced items carry URLs. Items marked (docs) come from primary documentation I know but did not re-fetch this run; the rest is engineering judgement.

## Enforcement and races

- **Enforce on the server, never in the template.** The hidden or disabled control is a hint only. The view must re-check, in order: self-pause on, access not ended, no open pause, pauses used below `max_pauses`, planned date within `max_pause_days`. Implies: one `check_self_pause_allowed(record, *, planned_resume_on)` function, used both to render the control and to validate the POST, so the two never disagree.
- **Lock the row, then check, then act.** Wrap the check and `pause_course` in `transaction.atomic()` and `select_for_update()` the current-run `CourseDeadlines` row. Two concurrent pauses then serialise: the second sees the open pause and is refused. Ref (docs): https://docs.djangoproject.com/en/stable/ref/models/querysets/#select-for-update. Implies: the count and the open-pause check run inside the lock, not before it. Spec 3's `pause_course` may also guard against an open pause; this spec should not rely on that for the limit count.
- **Double-submit is idempotent by state.** A second POST after the first finds a pause open and returns the already-paused view (or a 422 "already paused"), never a second pause. Also set `hx-disabled-elt` on the submit button (https://htmx.org/attributes/hx-disabled-elt/ (docs)) to cut accidental repeats. Implies: no idempotency token needed, because the open-pause state is the guard.
- **Resume races the same way.** Resume locks the same row. Resume with no open pause is a no-op that re-renders the current state, not an error page.

## What counts toward a limit

- **Count pauses that took effect, whatever their end.** Count every closed or open pause on the current run, including ones resumed early or auto-resumed. Early resume must not refund the allowance, or a learner could cycle pauses indefinitely.
- **Count self-pauses and staff pauses separately in the question you ask.** Common practice in subscription products is that the learner's allowance covers the learner's own pauses; staff-made pauses are an exception granted by the organisation. Implies: the spec must state this choice. The idea's wording ("how many pauses") is ambiguous. Recommend counting self-made pauses only, filtered by actor, and scoping to the current run (`is_earlier_run`).
- **Limit on length per pause, not a total-days budget**, as the policy fields define. Show both the count left and the longest next pause.

## Planned resume date

- **Validate the date, not a duration.** Accept a date strictly after today (in the learner's or site's timezone, stated once) and no later than `today + max_pause_days`. Compute the bound server-side and also put it in the input's `min`/`max` attributes for the browser's help. Reject with a field error naming the latest allowed date, for example "Choose a date on or before 14 March." Implies: when `max_pause_days` is 0 (no limit), no `max` is set.
- **Use the same "today" as spec 3's clock.** A date in the past or today is a validation error, not a silent immediate resume.

## Auto-resume at the maximum

- **When there is a maximum, the pause always has an end**: the planned date or `started + max_pause_days`, whichever is earlier. Resume via a scheduled job or a lazy check on read, as spec 3 decides. Implies: this spec should show "resumes automatically on X" and never rely on the learner returning. Whichever mechanism spec 3 uses, the banner must compute the same date. Auto-resume is a system action, so it needs an actor value that is not the learner. Check what spec 3 records.

## Showing remaining allowance

- **Show it before the action, in the form itself**: "You have used 1 of 2 pauses. Each pause can last up to 30 days." Put it above the reason field so it is read first. Subscription products with pause (for example Stripe-based and gym freezes, already covered in the landscape research) state the limit at the control, which avoids the complaint of surprise refusals.
- **Wording when limits are unset**: say nothing about a limit that does not exist. "No limit on pauses" is noise; omit the line. When only one limit is set, show only that one. When the allowance is used up, replace the form with a plain sentence and no dead control.

## Confirmation for a consequential-but-reversible action

- **Prefer a one-step inline form over a modal confirm.** Reversible actions are best served by an informative summary, not an "Are you sure?" dialog, which users click through. The form with reason, optional date and a clearly labelled "Pause course" button is the confirmation. State the consequence in one sentence at the button ("Your deadlines stop and move later when you resume."). Provide an undo path: the banner has a prominent "Resume" button. The idea's "resume any time" makes undo cheap.
- Resume needs no confirmation but still takes a reason because `resume_course` requires one; pass a fixed system-worded reason or ask for none in the UI. Implies: decide this explicitly, since `resume_course(record, *, actor, reason)` requires a reason.

## Reason capture and privacy

- **Free text with a short optional picklist is the usual pattern** in cancel and pause flows: a picklist yields countable data, free text catches the rest. The sentiment research says the reason is more honest at pausing. Keep it required, trimmed, with a modest `max_length` (for example 500) and a visible counter or a `maxlength` attribute. Reject whitespace-only input.
- **Privacy:** a reason may contain health detail (medical leave). Store it on the pause, show it to staff only, never in webhooks, logs, emails or the learner banner. Add a hint on the field: "Staff can see this. Don't include medical details you don't want shared." This matches spec 3's staff-only rule. Escape on output (Django autoescape) and keep it out of the audit log's free-text message lines.

## Accessibility of banners and state changes

- **Focus management after an HTMX swap**: HTMX has no built-in focus command, keeps focus only on elements with a stable `id`, and needs an `htmx:afterSwap` listener for anything else. Refs: https://camoa.github.io/dev-guides/drupal/ajax-htmx-migration/accessibility-migration, https://v1.htmx.org/attributes/hx-swap, https://flaviocopes.com/courses/htmx/focus-after-a-swap/.
- **On validation failure (422)**: re-render the form with stable ids, and move focus to the first invalid field or to a focusable error summary (`tabindex="-1"`). A live region that is merely shown is not reliably announced. Ref: https://developer.chrome.com/docs/modern-web-guidance/guides/accessibility/accessible-error-announcement. Link each message to its field with `aria-describedby` and set `aria-invalid="true"` (https://smashingmagazine.com/2023/02/guide-accessible-form-validation/).
- **On success (pause or resume)**: the control the user pressed disappears, so focus would be lost. Swap in the banner and move focus to it (heading or the banner with `tabindex="-1"`), or to the new Resume button. Prefer focus over `aria-live` where the focused control is removed, as focus changes announce more reliably. Ref: https://design.va.gov/accessibility/focus-management. Where focus stays on a persistent control, use `role="status"` (polite, atomic) for the message.
- **The paused state must not rely on colour alone**: the banner carries text and an icon with a text alternative. The dashboard card chip needs text, such as "Paused until 12 Mar".

## HTMX 422 convention

- HTMX 2 does not swap 4xx and 5xx responses by default. Return 422 with the form partial and enable swapping for 422 through `htmx:beforeSwap` (`evt.detail.shouldSwap = true`, `isError = false`), or use the project's existing convention in `fls-dev:template` (check it already does this). Ref: https://htmx.org/docs/#modifying_swapping_behavior_with_events. Implies: policy refusals (over limit, already paused, self-pause off) are 422 with an explanation. Auth failures stay 403/404, and a non-HTMX POST gets a normal redirect or full-page error.
- Retargeting the error to the form with `HX-Retarget` and `HX-Reswap` keeps one endpoint for both success and failure.

## Auditability

- **Each pause and resume is a record with actor, timestamp, reason and planned date** (spec 3's pause record). Implies: this spec adds no new audit model, but tests should assert the actor is the learner on self actions and that refused attempts create nothing. Refused attempts need no log (project rule: no logging unless asked).
- Never edit or delete a closed pause; limit counting reads them, so they are the audit trail and the allowance ledger at once.

## Open points to carry into the spec

1. Count self-made pauses only, or all? (Recommend self-made only.)
2. Resume reason in the UI (fixed text vs. field).
3. Today's date timezone for the date bounds.
4. Actor recorded on auto-resume.

status: ok
