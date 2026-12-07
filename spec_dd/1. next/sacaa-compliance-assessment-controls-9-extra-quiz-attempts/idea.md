# Educators give a learner extra quiz attempts

Spec 9 in the SACAA assessment controls effort. Read the "SACAA assessment controls" section of
`spec_dd/1. next/roadmap.md` first.

## What

An educator gives one learner one or more extra attempts at an attempt-limited quiz, with a required
reason. The learner can then start the quiz again without a course restart. Every grant writes an
audit entry.

## Why

Today the only way past a used-up attempt cap is a course restart
(`sacaa-compliance-assessment-controls-7-course-restart`), which throws away the whole run. That is
too heavy when the learner lost an attempt to something outside their control: a power cut, a
dropped connection, a disturbance that completed the sitting, or a misconfigured question.
`sacaa-compliance-assessment-controls-8-educator-attempt-status` shows staff that a learner has no
attempts left, but gives them nothing to do about it short of a restart.

This reverses a line in `sacaa-compliance-assessment-controls-2-attempt-limits` ("Out of scope:
Educators granting an extra attempt. A course restart covers it") and in spec 8 ("The view is read
only"). The user has now asked for it.

## What is settled

- Grants apply to attempt-limited quizzes only (`Form.is_attempt_limited()`), and are per learner per
  quiz placement per course progress record. A course restart starts a new record, so grants from
  the earlier run do not carry over.
- The cap stays in front matter. A grant raises one learner's allowance; it never edits the `Form`.
- `decide_attempt` in `freedom_ls/learner_progress/attempts.py` stays the one rule. It takes the
  granted extra attempts into account, so the learner start gate, `start_attempt`, the learner pages
  and the educator attempt status all agree. No stored attempt counter.
- Grants are kept as records (who, when, how many, reason), never as an edited number, so the audit
  trail and the attempt status can both explain where an allowance came from.
- Every grant writes an audit entry, as restart and score moderation do.

## Open until the spec

- **Where the action sits.** Recommend: on the attempt status that spec 8 adds, in the Attempts cell
  of the Quiz results table on the learner course page, plus the Summary panel of the attempt review
  page. Check `fls-dev:educator-interface` for where learner actions belong.
- **Who may grant.** Recommend: whoever may restart a course for that learner. Check spec 7's
  permission check and reuse it.
- **One attempt or a number.** Recommend: a number, default 1.
- **Does a grant cut a running retry wait short?** Recommend: no by default; the grant dialog offers
  "let them start now", which ends the wait for the next sitting only.
- **Can a grant be revoked?** Recommend: no. Staff who grant by mistake restart the course. Revisit
  if the research finds a need.
- **Quizzes with waits but no cap.** A grant means nothing there except skipping a wait. Recommend:
  the action only shows when `max_attempts` is set, unless the wait override above is in scope.
- **SACAA tension.** The regulation allows "a maximum of two re-writes" before the learner redoes
  the course. A grant lets staff go past that. Recommend: allow it, require the reason and audit
  it, and leave the call to the training organisation. The spec may add an off-by-default site
  setting that turns grants off if the research shows auditors expect that.
- **Does the learner get a notification?** Check `fls-dev:notifications` before deciding.
- **What the learner sees.** Recommend: the start and results pages show the raised allowance in
  the same "attempts used / left" line, with no mention of the grant.
- **Name.** Check `fls-dev:domain-glossary` and coin a term ("extra attempt" or "attempt grant").

## Out of scope

- Granting to a whole cohort or a selection of learners at once.
- Resetting the attempt count or deleting sittings.
- Raising the cap for everyone at a quiz; that is a front matter change.
- Granting extra time on a timed quiz.
- Per-cohort overrides of the cap or waits.

## Depends on

- `sacaa-compliance-assessment-controls-2-attempt-limits` (done), for `max_attempts`,
  `retry_wait_minutes` and `decide_attempt`.
- `sacaa-compliance-assessment-controls-8-educator-attempt-status` (in progress), for the attempt
  status the action sits on. Collides with it on `QuizAttemptSummaryPanel`, the Quiz results table
  and `decide_attempt`; start after it finishes.

## Resources

- `spec_dd/3. done/2026-12-02_07:31_sacaa-compliance-assessment-controls-2-attempt-limits/`
- `spec_dd/3. done/2026-12-06_20:31_sacaa-compliance-assessment-controls-7-course-restart/`
- `spec_dd/2. in progress/sacaa-compliance-assessment-controls-8-educator-attempt-status/`,
  including `research_known_complaints.md` and `research_prior_art.md`, which cover how other LMSs
  handle per-learner attempt overrides.
