# Best practices: staff grant a learner extra attempts at an attempt-limited quiz

Topic `best_practices` for `sacaa-compliance-assessment-controls-9-extra-quiz-attempts`. Builds on spec 8's `research_best_practices.md` (read-only display, "a later override is a recorded, attributed event, own spec, reason field, attributed log entry", current rule not historical rule) and on spec 2's research. Not repeated here.

Settled in `answers.md`: grant is a number (default 1); optional "start now" box ends a running retry wait for the next sitting only; a grant can be revoked while unused; the learner sees only the raised count.

Evidence note: web searches this run found the following, and nothing more.
- Moodle has a per-user quiz override with a "Reason for override" note, and logs override create and delete events (old tracker source).
- Canvas Classic Quizzes' Moderate page lets staff add attempts. The sources did not describe a reason field or an audit log.
- I did not find the SACAA text for "a maximum of two re-writes". The SACAA examinations page lists a Procedure Manual for Accredited or Designated Examination Centres and Invigilation Rules and Technical Guidance Material. I did not read them. Everything below about auditor expectations is established practice (judgement), not a quoted SACAA or SETA requirement. Do not cite a regulation number.

## 1. Audit trail: what a grant record must hold

- Treat a grant as an attributed, append-only fact: who granted (the staff user, not a role), when (UTC timestamp, set by the server), which learner, which quiz placement and course progress record, how many, the reason, and whether "start now" was ticked. Spec 9's idea already keeps grants as records, not an edited number. This is the right shape. (Judgement; consistent with the Moodle override log events below.)
- Immutability: never update or delete a grant row after it is made. Revocation is a second fact, a new row or a separate revoked-by, revoked-at, revoke-reason set once on the grant, not a delete. An inspector must be able to reconstruct "the learner was allowed 3, then 4, then 3 again" in order. If revocation is stored on the grant row itself, make those fields write-once (set only while unrevoked) and give the audit log its own entry for the revoke, so the log alone tells the story. Use soft state, never `delete()`.
- Two layers: the grant table is the source for `decide_attempt`; the audit log entry is the human-readable evidence, as restart and score moderation do. Both should be written in one transaction, so there is never a grant without an entry or the reverse.
- Snapshot what matters in the entry: the quiz name, the cap at the time (`max_attempts`), the allowance before and after. Spec 8's note applies: the live rule can change later, so a log line that only says "granted 1" cannot be audited if the cap is later edited. Cheap to store, valuable on review. (Judgement.)
- Record the state that prompted the grant where known: attempts used, last attempt id or completed time. This helps a reviewer judge whether the reason fits. Optional.
- Record "start now" in the entry as its own fact, because it overrides a wait, and say how long was left.
- Retention: keep grant records and entries as long as the learner's assessment record is kept. A course restart starts a new progress record, so earlier grants stay on the old record and remain visible in the audit log; do not cascade-delete them with anything the restart replaces. (Judgement.)
- Do not log the free-text reason into places that learners can read (the learner sees only the count, per `answers.md`). Staff-only surfaces and the audit log only.

## 2. Reason requirements

- Required, free text, not an empty or whitespace string. The idea already says required. Moodle's override form has a reason field but marks it optional (Moodle docs); the compliance stance here is stricter than Moodle, which is right for a regulated context where the grant goes past a stated limit.
- Minimum length is a judgement call: a short minimum (for example 10 characters) stops "ok" and "." without trapping staff; but length rules breed filler. Prefer a required field with a clear prompt and examples, plus staff training, over a long minimum. A fixed list of categories (power cut, connectivity, disturbance, question error, other) alongside the free text makes later reporting possible ("how many grants were for question errors?") and tells an auditor at a glance. Optional for spec 9: the idea asks only for a reason, and the project rule is to build only what is requested. Flag it as a follow-up, do not build it.
- Cap the length sensibly and escape on display (it is staff-typed text shown to other staff).
- Revocation also takes a reason, since it reverses an earlier decision. The answers do not say so; the spec should decide. Recommendation: required, same rule, short. (Judgement.)
- The reason is a record of the decision, not evidence. For a dropped connection or a power cut, the audit trail is only as good as the staff member's statement. Some organisations attach a supporting reference (an incident number). A free text field can carry it; no separate field needed.

## 3. Separation of duties

- The general principle (OWASP, NIST-style controls): the person who can approve an exception should not be the only person who can see or alter the evidence of it. For grants this means: staff can make grants but cannot edit or delete the audit entry or the grant rows. The audit log is read-only from every UI, including the Django admin (make grant and log admin models read-only, no delete). This is the achievable form of the principle inside this spec. Sources: https://owasp.org/index.php/Separation_of_duties and the Dynamics 365 example, where an override of a conflict needs a reason and all overrides are listed: https://learn.microsoft.com/en-us/dynamics365/fin-ops-core/fin-ops/sysadmin/identify-resolve-conflicts-segregation-duties
- A full two-person rule (one requests, another approves) is the strict form. It is heavy for a "power cut" case, delays the learner, and is out of scope here (the idea does not ask). The usual middle path is: the granter is any staff member with restart permission (the idea recommends reusing spec 7's check), every grant is visible to supervisors, and the organisation reviews grants periodically. Make grants easy to list for review. Note a two-person approval as a possible later setting; do not build it. (Judgement.)
- Do not let a staff member grant to themselves. If a staff user can also be a learner on the same site, block a grant where the grantee is the granter. Cheap and a standard conflict-of-interest rule. (Judgement; no source found.)
- Scope: staff may only grant to learners they can already see (same cohort and site scoping as restart). The grant action must run the same server-side check as restart, not only hide the button. The learner cannot reach the endpoint.
- Canvas gives extra attempts via a moderate page open to anyone with grading rights in the course, and the sources did not mention a reason or log. That is the weak baseline this spec should beat, not copy. Source: https://www.liverpool.ac.uk/media/livacuk/centre-for-innovation-in-education/digiguides/guidance-on-setting-up-online-exams/exam-moderation-rule-exceptions-with-canvas-quizzes.pdf (result list only, not read in full).

## 4. Org-level switch to disable overrides

- Finding: I found no source saying auditors require a switch to disable overrides. What auditors ask for, in general practice, is that the exception path is controlled, attributed and reviewable. A switch is a policy tool for the training organisation, not an audit requirement. (Judgement; absence of evidence, not evidence of absence.)
- Why one may still be wanted: SACAA allows "a maximum of two re-writes" before the learner redoes the course, as the idea quotes. An organisation that reads that as strict may not want staff to be able to go past it at all. A site setting that turns grants off, with the course restart as the only route, lets that organisation enforce its reading. Many compliance products offer exactly this: a control the organisation tightens, with the default left loose. (Judgement.)
- Recommendation: it is cheap and well within the idea's own allowance ("may add an off-by-default site setting that turns grants off if the research shows auditors expect that"). The research does not show auditors expect it, so by the project rule (build only what is requested) leave it out of the first cut, and record it as a follow-up with a TODO. If the spec writer wants it anyway, it must be: off by default meaning "grants on", site-level, changes recorded in the audit log, and when off, the action is absent and the server refuses the request, not only hidden. Unused grants made before it was switched off should stop counting, or the switch has no force. State which. This is a design question for the user.
- A softer control that does fit the evidence: put a visible note at grant time when the grant takes the learner past the SACAA two-rewrite line, and say so in the audit entry ("allowance now exceeds 3 sittings"). It needs no setting and helps a reviewer find the exceptions. Caution: "two re-writes" is a SACAA concept and FLS stores only `max_attempts`; the cap is whatever the course author set. Do not hardcode 3 anywhere. A neutral wording "above the quiz's limit" is safe.

## 5. Revocation practice

- Moodle logs both creating and deleting an override as events (old tracker item, may not reflect current behaviour): https://tracker-old.moodle.org/browse/MDL-40063 . The practice it shows: reversing an override is itself logged, not silent.
- Revoke only while unused, as `answers.md` says. Define "unused" so it is exact and testable: the learner has not started a sitting that consumed the granted allowance. With a numeric grant and no stored counter, "unused" is derived. A grant of N is unused for the last k if used attempts <= allowance_without_those_k. Decide: revoke the whole grant, or only the unused part of it. Recommendation: revoke the whole grant only when none of it has been used, and refuse otherwise; partial revoke is a source of arithmetic bugs and audit confusion. If that is too tight (grant of 3, 1 used, want to withdraw 2), the spec can allow revoke of "the unused remainder" and record a note on the grant that N was reduced, never an edited count. State the choice.
- Race: the learner may start the sitting between the staff member opening the dialog and confirming. Revoke must re-check on the server inside a transaction with a lock on the progress record (or the grant), so "unused" is true at commit time. Show the refusal plainly ("The learner has already used this attempt"). (Judgement; standard concurrency practice.)
- Revoke never touches sittings already made, never deletes anything. The idea's out-of-scope list already rules out resetting the count or deleting sittings.
- A revoke should not silently also cancel a "start now". The wait end was applied for the next sitting only, so once that sitting started it is spent. If the sitting has not started, say what revoke does to the wait. Recommendation: revoking the grant restores the wait too, because the wait override was part of the grant; state it in the spec.
- Idempotent: double-click or retry on revoke must not write two entries. Same for the grant action: a duplicate POST should not grant twice. Use a form token or disable on submit plus a server check. HTMX note: the dialog should disable the submit button during the request.

## 6. Assessment integrity

- A grant must be additive to the cap and bounded. A number field with an upper limit stops a typo of "100" turning a capped quiz into an unlimited one, which would defeat the control. Validate positive integer, a small maximum (the spec picks; suggest the cap itself or about 5, or a site-wide value), and show the resulting allowance in the dialog before confirmation: "Allowance now 3, becomes 4." (Judgement.)
- Do not alter the quiz or the learner's earlier attempts, so past results stay as scored. The idea's "never edits the `Form`" and "no stored counter" cover this.
- Question-error case (misconfigured question): a grant fixes one learner, but the real fault is the question. If a question is faulty, all affected learners are affected. Granting one by one is the out-of-scope path (no bulk). The spec could mention that the audit trail lets staff see a cluster of grants with the reason "question error" and correct the quiz at source. Judgement; an argument for the reason categories in section 2.
- Retry wait override: the wait exists so a learner reflects and does not brute-force. "Start now" ends the wait for the next sitting only (settled). Integrity consequence: a learner could get a fresh sitting at once with the same questions. If the quiz shuffles questions or draws from a pool, that is limited; if not, the learner has seen the answers. Recommendation: show "start now" with a one-line caution only where it matters, leave it off by default (settled), and write it into the audit entry.
- The learner cannot influence a grant: no learner-side request, no hint of the grant (settled: the learner sees the raised count only). Be careful: the raised count itself is the only signal, so the results page must not show a count that exceeds what the learner could see before without the grant looking like a bug. That is fine, it just reads as "attempts left: 2".
- Count what the rule counts (spec 8): the allowance used by `decide_attempt` is `max_attempts` plus the sum of unrevoked grants. Make that a single function with the grant query inside the same fetch, so the educator status, the start gate and `start_attempt` cannot disagree. A test for each of grant, partial use, revoke and a restart (new record, no carry-over) should assert equal outputs from all callers.
- Time-of-check: `start_attempt` must re-run the rule at the moment of creating the sitting, inside the transaction, so a revoke landing at the same time cannot let an extra sitting through.
- Course restart interplay: grants belong to one progress record. After a restart the grants of the old run no longer apply (settled). The old grants should still show in the audit and, if shown at all, be labelled as belonging to the earlier run. Make sure "revoke" is not offered for a closed run.

## 7. Learner notification and visibility (compliance angle)

- The settled answer shows the learner only the raised count. From a compliance view the audit entry, not the learner message, is the evidence. A learner told "you were given an extra attempt" is a courtesy, not a control. No requirement found for notice to the learner. Leave the notification question to `fls-dev:notifications` and the user, as the idea says.
- Privacy: the reason may refer to health or personal circumstances (a disturbance, a medical event). Keep it staff-only, keep it out of exports and learner pages, and say in the spec that it is personal data covered by POPIA (South African data protection law) as a general statement about learner data, not a claim about SACAA. (Judgement; POPIA not fetched this run.)

## 8. Points for the spec writer

1. Grant record: staff user, UTC time, learner progress record and quiz placement, number, reason, "start now" flag; never edited; revoke recorded as its own attributed, reasoned fact; audit entry written in the same transaction.
2. Audit entry carries a snapshot (cap, allowance before and after, quiz name) so it reads correctly after the cap is edited.
3. Reason: required non-blank text, staff-only. Reason on revoke too (decide). Reason categories are a follow-up.
4. Permission: reuse spec 7's restart check on the server, block self-grant, make grant and log admin models read-only and undeletable.
5. Org switch: no evidence auditors require one; leave out of the first cut and record as a follow-up, or ask the user. If built, it must be enforced on the server and its changes logged.
6. Number bounded with a visible "allowance becomes N" confirmation; do not hardcode SACAA's "two re-writes".
7. Revoke: only while none is used; server re-check under lock; refuse otherwise; decide whole-grant versus unused remainder; define what happens to a "start now" wait end.
8. `decide_attempt` reads grants inside the same fetch; `start_attempt` re-checks inside the transaction; one test that all callers agree.
9. Idempotent grant and revoke actions.

## Sources

- Moodle quiz overrides (override form, "Reason for override" note): https://docs.moodle.org/en/Quiz_overrides
- Moodle tracker, override create and delete log events (old, 2.x era): https://tracker-old.moodle.org/browse/MDL-40063
- Canvas Classic Quizzes, extra attempts via Moderate (university guide): https://cdil.bc.edu/resources/canvas/canvas-management/quizzes-extra-time-attempts/
- Canvas exam moderation exceptions guide (result list only): https://www.liverpool.ac.uk/media/livacuk/centre-for-innovation-in-education/digiguides/guidance-on-setting-up-online-exams/exam-moderation-rule-exceptions-with-canvas-quizzes.pdf
- OWASP, separation of duties: https://owasp.org/index.php/Separation_of_duties
- Microsoft Dynamics 365, segregation of duties conflicts and reason for override: https://learn.microsoft.com/en-us/dynamics365/fin-ops-core/fin-ops/sysadmin/identify-resolve-conflicts-segregation-duties
- SACAA examinations page (lists the Procedure Manual and invigilation rules; not read in full): https://www.caa.co.za/industry-information/personnel-licensing/examinations/
- Prior research: `spec_dd/3. done/2026-12-07_17:13_sacaa-compliance-assessment-controls-8-educator-attempt-status/research_best_practices.md`

status: ok
