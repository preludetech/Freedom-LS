# Research: best practices for score moderation / mark override

Labels: (a) stated in a source, (b) practice/guidance, (c) inference for this spec, (?) not verified.
Does not repeat `research_regulation_and_prior_art.md` (CAR 141.07.1, SA-CATS 141 risk matrix, Moodle regrade, "system mark and moderated mark side by side").

## 1. Regulatory and awarding-body expectations

- (a) Ofqual (UK) allows centre-marked work to be moderated, and since 2016 mark changes after results only where there was a marking error. Moderation corrections are limited to errors in the moderator's judgement or in the adjustments applied. https://www.gov.uk/guidance/regulating-gcses-as-and-a-levels-guide-for-schools-and-colleges-2022/marking-and-moderation and https://www.gov.uk/government/news/distinguishing-between-marking-errors-and-differences-of-opinion
- (a) Ofqual technical-qualification conditions: marks and results must be updated promptly to reflect any change from moderation. https://www.gov.uk/guidance/ofqual-handbook-technical-qualifications/reviews-and-appeals-conditions-tq11-to-tq22 . Ofqual's rules on changes outside review/appeal require the awarding body to submit and justify each mark change: https://gov.uk/government/publications/mark-or-grade-changes-outside-of-reviews-of-marking-and-moderation-romm-and-appeals-guide-to-the-data-submission-process/markgrade-changes-outside-of-reviews-of-marking-and-moderation-romm-and-appeals
- (b) Ofqual's older Code of Practice (2010) required an audit trail per assessment process holding the key evidence for each decision (superseded; check current Handbook). https://dera.ioe.ac.uk//11161/1/code-of-practice-2010.pdf . Current Handbook Section H covers marking to results: https://gov.uk/guidance/ofqual-handbook/section-h-from-marking-to-issuing-results
- (c) Transferable principle: a change is justified by an error (here, a defective or unclear question), is attributable to a named person, is evidenced with a reason, and results are updated promptly everywhere. This matches the idea's required reason, moderator identity and "wins in every reader".
- (a) EASA Part-147: secure storage of examination and training records for the retention period in 147.A.125 (147.A.100(h)); examiners must act with the highest integrity; EASA's RMT.0201 (consultation January 2026, may not be in force) targets exam fraud and conflict of interest in Part-147 organisations. https://www.easa.europa.eu/en/document-library/easy-access-rules/online-publications/easy-access-rules-continuing-airworthiness?page=36 and https://consultations.caa.co.uk/policy-development/update-to-uk-regulation-eu-no-1321-2014-continuing/user_uploads/rmt_0201_consultation_continuing_airworthiness_part-147.pdf . An EASA presentation on RMT.0544 reports training-record retention moving from unlimited to 10 years (slide deck, verify). (?) No EASA text found that prescribes moderation or mark-change procedure.
- (?) No public SACAA text on moderation found (see the prior research file). Treat the client's quoted line as the requirement: both marks retained, moderator record kept with results, system marks not manipulable.

## 2. Data-model patterns

- (b) Append-only: correct by adding a new row recording the correction, never editing the old row; derive current state from the latest row (a projection or a "current" pointer). https://dev.to/kingsleyonoh/the-compliance-problem-that-disappears-when-you-stop-updating-rows-4o1i , https://dev.to/akkaraponph/comprehensive-research-audit-log-paradigms-gopostgresqlgorm-design-patterns-1jmm
- (b) Temporal rows (valid_from / valid_to or a "superseded_by"/"superseded_at" marker) answer "what was the mark on date X" and keep history. https://alivedise.github.io/backend-engineering-essentials/data-modeling/designing-for-time-series-and-audit-data
- (b) Enforce immutability below the application: revoke UPDATE/DELETE on the table, or add a trigger that rejects them; index the log by entity and timestamp. https://dev.to/oluwatosinolamilekan/designing-audit-proof-financial-workflows-with-immutable-logs-1ba
- (c) Fit to this spec's settled answers:
  1. Override log: one append-only row per change keyed (FormProgress, FormQuestion), holding moderator, mark awarded (0/1), system mark at time of override, reason, created_at, and the row it supersedes (or a monotonically increasing sequence per key). The current override is the latest row. Reversal is a new row with the system mark, not a delete (matches answers.md Q1).
  2. Use a DB-level guard (model `save`/`delete` raising once persisted, plus a trigger or constraint if the project accepts it) so history cannot be edited; a plain Django convention is not tamper-resistant. A unique constraint on (FormProgress, FormQuestion, sequence) or a partial unique constraint "one current row per key" prevents two concurrent "current" rows.
  3. Denormalised moderated-scores pair on `FormProgress` (answers.md Q4) is a cache of the log. Recompute it from the log inside the same transaction as the insert, under `select_for_update` on the `FormProgress` row, so concurrent moderators cannot interleave. It must be derivable from the log alone, so a repair/verify command can rebuild it and compare.
  4. Snapshot, do not only reference: store the system mark as it was when overridden. The idea says `scores` never changes; snapshotting still protects the record if question content or option rows later change (question-versions spec).
  5. The audit entry (`record_entry`) is the cross-cutting trail; the override table is the domain record. Keep both, written in one transaction; the audit entry carries old/new marks and reason as per the idea.
  6. Store "system verdict" and "moderated verdict" explicitly or compute both from the two pairs through one function, so the verdict-flip check for notification (answers.md Q2/Q3) compares before/after of the same function that readers use.

## 3. Integrity controls

- Separation of duties (b): the person who changes a mark should not be the person whose mark it is, and ideally not the sole marker/assessor. (?) No specific source found for gradebook SoD; this is common audit practice (maker/checker). Concrete controls to consider:
  - Refuse a moderator moderating their own attempt (the moderator is the learner), enforced server side. Cheap and defensible.
  - Dedicated moderator role with only the moderate and question-view permissions (already settled), so assessors do not hold it by default.
  - Optional later: second-person approval (maker/checker). Out of this spec's scope; record as a candidate.
- Reason required and bounded (settled, 500 chars). Best practice is a structured reason category plus free text; (c) not required by the idea, mention only as an option.
- Only completed attempts (settled): prevents altering marks during an attempt and keeps the system mark final.
- Concurrency: lock the attempt row when writing an override; idempotency for double-submits (same mark and reason as current should be a no-op or refused, so the log is not padded).
- No-op/clutter rule: refuse an override whose awarded mark equals the current effective mark.
- Permissions checked on the POST, not just by hiding the control (settled: "action is refused").
- Retention: the override log and audit entries follow the same retention as results (5 years per the prior research); deletion of a learner or attempt must not cascade-delete override rows (PROTECT, as settled for the question link; also consider `FormProgress` and moderator FKs, using PROTECT or SET_NULL with a stored moderator name snapshot so identity survives user deletion).
- Verification: provide a way to prove the moderated aggregate equals the log (management check or test), and a report listing all overrides by moderator and date for SACAA/internal audits (moderation record "kept with the results").
- Export: the cohort PDF and report show both marks side by side and who/when/why per overridden question, so the auditor sees the record without database access.

## 4. Consistent application to pass/fail and progression

- (b) Ofqual: results updated promptly after a moderation outcome. (c) One reader function (effective score) used by every consumer; no consumer reads `scores` directly once the override exists. The idea lists the readers; a test that greps/enumerates readers of `scores` and asserts they use the effective value guards against a missed one.
- (c) Recalculate dependent state (CourseProgress, unlocking) in the same transaction or via the existing completion signal after commit (`transaction.on_commit`) so a failure rolls back the override rather than leaving a moderated mark with a stale verdict.
- (c) A verdict change can also reverse earlier progression (pass to fail): decide whether unlocked content stays unlocked. State this explicitly in the spec; the usual regulated practice is that a reversal is allowed but flagged, and nothing already achieved is deleted.
- Re-attempt interplay (c): "latest completed attempt" logic uses the moderated verdict; attempt-limit specs (sibling spec 2) must count attempts independently of moderation.

## 5. Learner notification on verdict change

- (b) Ofqual guidance requires results to be updated promptly and communicated; (c) notifying only when the pass/fail verdict changes (answers.md Q2/Q3) is proportionate. Practices: send once per override transaction (after commit, compare verdict before and after, not per-question); include the new result and the fact that it was moderated, not the moderator's reason unless policy says so; do not include other learners' data; make it idempotent so a retry does not double-send. If a moderator changes several questions one after another, each verdict flip sends one message; a reversal back to the original verdict is itself a flip and sends one.

## 6. Recommendations for the spec

1. Append-only `QuestionMarkOverride`-style model (name from the glossary) with supersede chain or per-key sequence, system-mark snapshot, moderator FK (PROTECT) and name snapshot, reason, timestamp; no update/delete.
2. Effective-mark function as the single reader, plus cached moderated pair on `FormProgress` refreshed under row lock in the same transaction as the log insert and the `record_entry` call.
3. Server-side rules: completed QUIZ only, permission pair, not own attempt, no no-op overrides, reason required.
4. Verdict-before/after comparison drives the notification after commit.
5. A rebuild/verify check for the cached pair, and a moderation report (who, when, why) for audits.
6. Record maker/checker approval as a future option.

## References
- https://www.gov.uk/guidance/regulating-gcses-as-and-a-levels-guide-for-schools-and-colleges-2022/marking-and-moderation
- https://www.gov.uk/government/news/distinguishing-between-marking-errors-and-differences-of-opinion
- https://www.gov.uk/guidance/ofqual-handbook-technical-qualifications/reviews-and-appeals-conditions-tq11-to-tq22
- https://gov.uk/government/publications/mark-or-grade-changes-outside-of-reviews-of-marking-and-moderation-romm-and-appeals-guide-to-the-data-submission-process/markgrade-changes-outside-of-reviews-of-marking-and-moderation-romm-and-appeals
- https://gov.uk/guidance/ofqual-handbook/section-h-from-marking-to-issuing-results
- https://dera.ioe.ac.uk//11161/1/code-of-practice-2010.pdf
- https://www.easa.europa.eu/en/document-library/easy-access-rules/online-publications/easy-access-rules-continuing-airworthiness?page=36
- https://consultations.caa.co.uk/policy-development/update-to-uk-regulation-eu-no-1321-2014-continuing/user_uploads/rmt_0201_consultation_continuing_airworthiness_part-147.pdf
- https://dev.to/kingsleyonoh/the-compliance-problem-that-disappears-when-you-stop-updating-rows-4o1i
- https://dev.to/akkaraponph/comprehensive-research-audit-log-paradigms-gopostgresqlgorm-design-patterns-1jmm
- https://dev.to/oluwatosinolamilekan/designing-audit-proof-financial-workflows-with-immutable-logs-1ba
- https://alivedise.github.io/backend-engineering-essentials/data-modeling/designing-for-time-series-and-audit-data

status: ok
reason: regulation sources are search-snippet level (Ofqual, EASA); no public SACAA or EASA moderation text found; separation-of-duties points are practice and inference
