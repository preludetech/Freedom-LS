# Prior art: educators granting one learner extra quiz attempts

Scope: this repo's `spec_dd/` history first, then other LMSs. It builds on spec 8's `research_prior_art.md` (`spec_dd/3. done/2026-12-07_17:13_sacaa-compliance-assessment-controls-8-educator-attempt-status/`) and spec 2's research, and does not repeat their tables. Only one new web search ran; most external evidence is spec 2 and spec 8's, with their URLs. Caveat as before: mostly help pages, few first-hand forum threads.

## 1. In this repo: nobody has built a grant; it was deferred three times

| Where | What it said | What it means now |
| --- | --- | --- |
| Spec 2 `idea.md` line 50, `1. spec.md` line 45 (`spec_dd/3. done/2026-12-02_07:31_sacaa-compliance-assessment-controls-2-attempt-limits/`) | "Out of scope: Educators granting an extra attempt. A course restart covers it." Also out: resetting counts, per-cohort overrides. | This spec reverses the first line. The other two stay out (idea's "Out of scope" agrees). |
| Spec 2 `research_known_complaints.md` lines 10, 23 | "Cap reached with no path forward" is item 2: "Severe, and common in practice. Every system answers it with a staff action." Items 1 and 2 are "the main risk": with no grant, a learner who loses an attempt to a crash waits for a restart. | Spec 2 knowingly shipped the gap. The idea's motivation (power cut, dropped connection, disturbance, misconfigured question) is the same failure mode. |
| Spec 2 `research_prior_art.md` lines 131-139 | Expect support asks for "give one learner one more go". A Moodle per-student delay bypass was built so teachers need not delete attempts, because deletion is the workaround people reach for. Overrides stack leniently, which is why per-cohort overrides are a deliberate non-goal. | Supports a grant row over deletion, and keeps per-cohort out. |
| Spec 8 `1. spec.md` and `research_known_complaints.md` line 26 | The view is read only. "Override failures are a separate grant-side problem outside this spec." | Spec 8's "No attempts left" flag and `AttemptRefusal.NO_ATTEMPTS_LEFT` are the trigger for the grant action. The idea's "Where the action sits" builds on spec 8's Attempts cell. |
| Spec 7 `1. spec.md` (`.../2026-12-06_20:31_sacaa-compliance-assessment-controls-7-course-restart/`) | Restart is the only way past a cap today. Reason required. No undo ("a mistaken restart stands"). A restart closes open sittings. | The idea says "no revoke, staff restart". `answers.md` now overrides that: revocable while unused. This is the first reversible staff action in this effort, so there is no local precedent for the revoke UX. See 3.3. |

### 1.1 Patterns to reuse (all shipped)

- **Reason plus audit service, spec 7.** `restart_course(learner, course, *, actor, reason)`: one transaction, a `registration_restarted` signal, `record_learner_entry(..., reason=reason, details=...)`, an `AuditAction` row in `freedom_ls/audit_log/actions.py`, a README row, and a webhook with a matching code and label (`audit_log/tests/invariants/test_vocabulary.py` enforces this). The action is a `ConfirmAction` with `ReasonMixin`, `reason_required = True`, `capability = CHANGE_LEARNER_REGISTRATION`, and `EducatorReasonMixin` on the learner page. Reason length is the audit log's `REASON_LENGTH` (500).
- **Append-only rows, spec 1** (`.../2026-12-08_08:11_sacaa-compliance-assessment-controls-1-score-moderation/1. spec.md` lines 20, 53, 95-108, 144-158). `MarkModeration` is never updated. A new row supersedes the old. Reversal is a new row, not an edit. The audit entry's `details` carries every label needed to survive a force delete of the sitting. The service takes `expected_current` to refuse a stale write (a double click or two staff). A refusal writes nothing. A `MarkModerationError(ValueError)` becomes a 422 `refusal_response`. A dedicated permission `moderate_quiz_marks` and role `mark_moderator` were created, not a reused capability. The learner never sees the reason or the staff member's name.
- **Derived, not stored.** Spec 2 and spec 8: no attempt counter; `attempt_decision` / `decide_attempt` computes used and left each time. The idea keeps that: a grant is a row, and the allowance is `max_attempts + sum of live grants`.
- **Signal and webhook for each audited action.** Spec 7 sent one audit entry, one webhook and one notification per restart. Decide for a grant whether it gets a webhook and notification, or only the audit entry. The idea says audit only plus "check `fls-dev:notifications`".

### 1.2 Conflict to settle: reuse the restart capability, or add a dedicated one

The idea recommends "whoever may restart a course for that learner" (spec 7's `CHANGE_LEARNER_REGISTRATION`). Spec 1 went the other way for a sensitive mark change: a dedicated permission and a dedicated role. A grant lets staff past a regulatory cap ("a maximum of two re-writes"), nearer to a mark change than to a registration edit. The cost of a new permission is a role, a seed and docs. This is a spec decision with a precedent for each side. I would raise it as a question, not assume the idea's recommendation.

### 1.3 Collisions that touch design, not just merge order

- `decide_attempt` is the shared rule. Spec 8 (done) added `AttemptRefusal` and the at-risk rule that tests `refusal == NO_ATTEMPTS_LEFT`; the rule must stay correct once the allowance can rise. Spec 8's rule reads a cached gather (`reports/screen_cache.py`, `SCHEMA_VERSION`), so a grant must make the "No attempts left" flag clear when the cache refreshes, or invalidate the cache. Spec 8's research said "No attempts left" can only change when a sitting completes or a restart happens. A grant is a third event. This is a new thing the cache comment has to say.
- Per-run scope. Spec 7: counts are per `CourseProgress`, so a grant keyed to the progress record is naturally dropped on restart. This matches the idea. Spec 7's "readers that act on the current run must skip a superseded run" applies to the grant list too.
- Spec 8's batch rule: "the list view must be one batch, not `attempt_decision` per learner and quiz". A grant adds one more query to that batch, and it must stay bounded (the idea says the spec 8 table and `decide_attempt` change together).
- Roadmap line 166-167: `sacaa-compliance-content-versions-and-access-5-answered-version-review` and spec 1 also edit the attempt review page. `answers.md` already accepted starting anyway.

## 2. Other systems: what grants look like and what went wrong

Spec 2 and 8 gathered the links below. Their findings that apply to a grant:

| System | Mechanism | What went wrong or what to copy | Source |
| --- | --- | --- | --- |
| Moodle | A per-user quiz override replaces the attempts setting. The user override beats any group override. With several group overrides, the most lenient value applies per field. | The override needs the quiz to be open. A closed quiz still blocks a learner after the attempt count is raised, unless the override also moves the close date (Monash, Bryn Mawr, Waikato). Staff need several settings to explain one lockout. Overrides replace a number; no reason is held on the override row, and the log does not show why. Copy: grant is additive (raise by N), so staff do not do arithmetic. Avoid: the same-field override that hides what the original was. | https://docs.moodle.org/502/en/Quiz_overrides , https://www.monash.edu/learning-teaching/teachhq/moodle/quiz/how-to/allow-extensions-and-reattempts (403 to the fetch tool; snippet read only), https://askathena.brynmawr.edu/help/moodle-extensions-and-overrides , https://waikato.ac.nz/students/eresources/moodle/quizzes/add-overrides-to-a-quiz |
| Moodle (older workaround) | Staff delete an attempt so the learner can retry. | Irreversible, leaves the attempt count wrong in a tracker item, and loses the record. It is the reason a grant row exists. Spec 7's restart and this grant both avoid deletion. | https://docs.moodle.org/en/Capabilities/mod/quiz:deleteattempts (spec 8) |
| Canvas (Classic) | "Moderate Quiz" has an "Extra Attempts" field per student. It only shows when the quiz has a limited attempt count. There is no "reset": you grant another attempt. | Grants are additive to the cap. The field is shown only for an attempt-limited quiz. Both match the idea's "attempt-limited quizzes only". Default scoring is "keep highest", so an extra attempt can raise the grade; FLS's "latest sitting passed" rule (spec 2) is different, so the spec should say what a granted sitting counts as. | https://it.umn.edu/services-technologies/how-tos/canvas-use-moderate-quiz-page , https://tdx.umsystem.edu/TDClient/66/MOOnline/KB/ArticleDet?ID=240 , https://support.ewu.edu/support/solutions/articles/10000076403-add-extra-time-or-attempts-on-a-quiz |
| Canvas (New Quizzes) | Moderate per student. | If the Until date passes before an extra attempt is finished, the sitting auto-submits and the quiz closes. Bulk moderation is not supported. A grant is silently useless if a separate close rule bites. Applies here for a course deadline (spec 2 left that rule unchanged), so a grant to a learner past a deadline may do nothing. State that in the dialog or refuse it. Bulk grants staying out of scope is consistent. | https://community.canvaslms.com/docs/DOC-15038 , https://www.usu.edu/teach/help-topics/canvas/new-quizzes-giving-students-time-extensions.php |
| Canvas (forum) | Extra attempt vs reopen. Auto-submit cannot be extended. | Learners and staff confuse "another attempt" with "reopen the sitting I lost". The idea's cases (power cut, disturbance) lead staff to expect a reopen. The grant does not recover answers, only gives a new sitting. Say so in the help text. | https://community.canvaslms.com/t5/Archived-Questions/ARCHIVED-Giving-a-student-a-second-chance-on-their-original-quiz/m-p/450491 |
| Open edX | "Staff Debug Info" can reset a learner's attempt count for a problem. | A reset is the "resetting the attempt count" this spec puts out of scope. It loses the history of why. | https://docs.openedx.org/en/ulmo/educators/references/course_development/learner_problem_view.html |

Findings with no source found: no LMS surveyed was found to require a reason for an extra attempt, or to record who gave it in a user-visible audit trail, beyond a generic site log. That is where FLS's grant would be ahead of the field, and it is what an SACAA auditor would look for. This is an inference from absence, not a finding.

## 3. What this means for the spec

1. **Additive grants, as rows.** Both Canvas and the idea use "N extra", and Moodle's replace-the-number override is the source of its confusion. Keep `allowance = max_attempts + live grants`, derived. This is already settled; the research agrees.
2. **Extend the rule once.** Anything else that reads `max_attempts` for a count (the learner pages, start gate, `start_attempt`, the educator status, the at-risk rule, the PDF/report) must go through `decide_attempt`. Grep for `max_attempts` readers; a second reader is exactly Moodle's "counts disagree" complaint (spec 8 item 6).
3. **Revoke while unused.** No local or external precedent for a revoke. Needs a definition of "unused": a grant is a row that is not consumed by a sitting, since the count is derived. Suggest: the allowance cannot drop below the sittings already completed, so a revoke is refused when the learner has already used it, with a 422 and a message for staff. Follow spec 1's shape: a revoke is a new row or a status on the grant, not a delete, so the audit trail keeps the grant, and the audit entry names the revoke. Use `expected_current`-style stale-write protection, because a learner may start the sitting between the dialog opening and the confirm.
4. **Why a grant may do nothing.** Moodle (closed quiz) and Canvas (until date) both have the grant fail silently because a second rule closes the quiz. List every other refusal in `start_attempt` (passed, retry wait, course deadline, inactive registration, superseded run) and say, in the dialog or on the action, when a grant will not help. Spec 2's `AttemptRefusal` has `PASSED`, `NO_ATTEMPTS_LEFT` and `WAITING`; show the action only on `NO_ATTEMPTS_LEFT`, or on a learner who will hit it, and say what "start now" does for `WAITING`. A passed learner granted an attempt is refused anyway; the action should not offer it.
5. **Grant is not a reopen.** A grant gives a new sitting; the lost sitting stays completed and counted. Say so, as Canvas forum users confuse them.
6. **Permission.** Decide between spec 7's capability and a dedicated one with spec 1's precedent (1.2). Raise it as a question.
7. **Audit.** Follow spec 7 and spec 1: one action, `reason` required to `REASON_LENGTH`, `details` with the quiz title, the number, the "start now" flag, grants outstanding before and after; a grant and a revoke each get an `AuditAction` with README and vocabulary-test rows; a refusal writes nothing. Decide webhook and notification (the idea defers both to `fls-dev:notifications`).
8. **Cache.** The spec 8 at-risk flag is cached. Say how a grant refreshes it (1.3).
9. **Learner view.** The idea says no mention of a grant, which matches spec 1's rule that the learner never sees the reason or the staff member's name. The risk is that the learner sees "2 of 3 used" where it was "2 of 2" and is not told why; that is the answer chosen, so keep it.
10. **Out of scope holds.** Bulk grant (Canvas New Quizzes has none either), per-cohort override (Moodle's lenient stacking), reset or delete (Moodle and Open edX history) all stay out.

## Sources

- https://docs.moodle.org/502/en/Quiz_overrides
- https://docs.moodle.org/en/Capabilities/mod/quiz:deleteattempts
- https://www.monash.edu/learning-teaching/teachhq/moodle/quiz/how-to/allow-extensions-and-reattempts (403 to the fetch tool; relied on spec 8's snippet)
- https://askathena.brynmawr.edu/help/moodle-extensions-and-overrides
- https://waikato.ac.nz/students/eresources/moodle/quizzes/add-overrides-to-a-quiz
- https://it.umn.edu/services-technologies/how-tos/canvas-use-moderate-quiz-page
- https://tdx.umsystem.edu/TDClient/66/MOOnline/KB/ArticleDet?ID=240
- https://support.ewu.edu/support/solutions/articles/10000076403-add-extra-time-or-attempts-on-a-quiz
- https://community.canvaslms.com/docs/DOC-15038
- https://www.usu.edu/teach/help-topics/canvas/new-quizzes-giving-students-time-extensions.php
- https://community.canvaslms.com/t5/Archived-Questions/ARCHIVED-Giving-a-student-a-second-chance-on-their-original-quiz/m-p/450491
- https://docs.openedx.org/en/ulmo/educators/references/course_development/learner_problem_view.html

status: ok
