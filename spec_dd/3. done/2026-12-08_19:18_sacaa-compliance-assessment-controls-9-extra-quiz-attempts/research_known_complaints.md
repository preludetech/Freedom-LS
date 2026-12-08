# Known complaints: per-learner extra quiz attempts (grants and overrides)

Builds on spec 8's `research_known_complaints.md` (`spec_dd/3. done/2026-12-07_17:13_sacaa-compliance-assessment-controls-8-educator-attempt-status/`). Not repeated here: visibility of lockout reasons, attempts used/left in lists, next-open time, count mismatches between staff and learner views. Spec 8's item 3 (override fails because the quiz is closed) is expanded below as it is the grant-side problem spec 8 left open.

Evidence caveat: this is from two search rounds and snippet-level reading of docs and help pages. No forum thread was read in full. Items marked (inferred) are judgement, not found evidence. Nothing was found on audit trails for grants or on revocation; those gaps are stated as gaps.

## Complaints, ranked

| # | Complaint | Evidence | Mitigation seen / lesson for FLS |
|---|-----------|----------|----------------------------------|
| 1 | Grant is made but the learner is still locked out because a second gate (close date, availability window, access code) blocks them | Canvas guides: instructor must also adjust availability for the student or the extra attempt is unusable; if the Until date passes, an in-progress extra attempt auto-submits and closes. Canvas forum: a New Quizzes user added an attempt and the student still could not enter (no resolution seen). Moodle: user override inactive with a warning when the quiz is not accessible under the override's conditions. | In FLS the only other gates are the retry wait and the cap, both in `decide_attempt`. Show the result of the grant at once ("now 3 left, waiting until 14:05") so a surviving wait is visible, not a surprise. |
| 2 | Retry wait still applies after the grant, learner sees "wait" and staff think the grant failed | Canvas has a separate "manually unlock the quiz for the next attempt" checkbox for locked quizzes, so grant and unlock are two actions staff must know about. Search found no doc saying whether a wait blocks after a grant in any LMS (gap). (inferred: same confusion would arise.) | Matches the settled design: optional "start now" box, off by default. Put wording on the dialog saying the wait still applies unless ticked, and state this in the success message. |
| 3 | Cap override vs additive grant confusion: "set attempts to 3" versus "add 1" | Moodle user overrides set an absolute attempts value; it replaces the group value entirely (user beats group; with several groups the most generous wins). Monash notes nothing tracks whether the override differs from the default, so staff must check each override by hand. Canvas "Extra Attempts" is additive. Staff moving between systems mix the two up. (inferred for the mixing.) | Additive grants, shown as "+N" with the resulting total beside it ("2 allowed + 1 extra = 3"). Never ask staff for an absolute number. |
| 4 | Overrides pile up with no summary of what was given, by whom, or why | Monash: must check individual user overrides one by one. Moodle overrides list shows values but no reason field. Search found no LMS with a required reason or a grant audit entry (gap). Canvas Moderate shows attempt logs, not grants (inferred). | FLS's required reason and audit entry fill a real gap. Show the grant list (who, when, how many, reason, used or unused) where the grant action sits, since the audit log is the wrong place for staff to look. |
| 5 | No way to undo a mistaken grant; staff fix by other means | Canvas: no reset of a quiz; only more attempts can be added. Search found no revocation feature in Canvas, D2L or Moodle other than deleting a Moodle override outright (which silently drops the learner's whole allowance). (inferred) wrong-number grants are the common mistake. | Answers say revoke while unused. Lessons: revoke the grant record, never edit a number; once a grant is partly or fully used, revoke only the unused part or refuse, and say which. Write a revoke audit entry. Decide whether a revoke of a grant the learner is already mid-way through is allowed. |
| 6 | Grants lost or invisible when the learner's run is reset | No LMS source found describing this. Canvas says reset is not possible, you add attempts instead. (inferred) With FLS a restart starts a new progress record, so earlier grants silently vanish; staff who granted and then restarted would not find the grant. | Settled as by design. Make the restart dialog or the grant list say that earlier grants do not carry over, and keep them readable in the audit log. |
| 7 | Staff grant to the wrong learner or quiz, esp. with many near-identical items | Canvas guides stress choosing students and quizzes from long lists; Canvas allows granting to several students at once, a source of mistakes. (inferred.) | Grant sits in the learner's row and names the learner and quiz in the dialog heading. Single-learner action only (bulk is out of scope, which helps). |
| 8 | Learners cannot tell why they have more attempts, or whether a grant was fair; auditors want the reason | Search found nothing on learner-facing wording. (inferred) Auditors reading a record would ask: who allowed a sitting beyond the cap, and why. The SACAA tension in the idea (two re-writes) makes this the most likely audit question. | Learner sees only the raised count (settled). The reason, grantor and time live in the audit entry and the staff-facing grant list. Include the cap in force at the time of the grant in the audit entry, so a later reader can see it went past the regulatory limit. |
| 9 | Grant on a quiz the learner has not met the cap on, or on an uncapped quiz, does nothing visible | Canvas: the Extra Attempts field only appears when an attempt limit is set, to avoid exactly this. | Settled in the idea: action only shows for attempt-limited quizzes. Also decide: allow granting before the cap is reached? Recommend allow but warn "N attempts still unused". |
| 10 | Timed-out or abandoned sittings eat attempts and the reason for the grant is a crash | Canvas guides: auto-submit when the window closes; spec 8 items 1 and 9 cover connection loss. Teaching KBs point staff to the attempt log to verify before granting. | Grant dialog should show the learner's recent sittings (start, finish, outcome) so the reason can be checked against what happened. |

## Implications for the spec

- Make the post-grant outcome explicit in the success message and the attempt status: new allowance, attempts left, and whether a wait still holds (items 1, 2).
- Additive only, with the total shown (item 3). Never an absolute "set attempts" field.
- Show a per-quiz grant history with reason, grantor, used or unused status (items 4, 8). It is the staff's version of the audit entry.
- Revocation needs rules for partly used grants, and a separate audit entry (item 5). Tests should cover: revoke unused, revoke after use, revoke after the learner starts a sitting that would use it.
- Grants reset with the restart. Say so in the UI and keep the record readable in the audit log (item 6).
- Audit entry should capture: grantor, learner, quiz placement, number, reason, the cap and allowance before and after, and whether the wait was ended (items 4, 8).
- `decide_attempt` stays the single rule so none of the "override silently doesn't apply" cases are possible via a second source of truth (items 1, 3).
- Show a recent-sittings summary on the grant dialog (item 10).

## Sources

- https://docs.moodle.org/503/en/Quiz_overrides (user vs group overrides, inactive overrides warning)
- https://docs.moodle.org/500/en/Quiz_settings (user override beats group; most generous across groups)
- https://www.monash.edu/learning-teaching/teachhq/moodle/quiz/how-to/allow-extensions-and-reattempts (nothing tracks override attempt counts; check each override)
- https://telsupport.brookes.ac.uk/articles/why-doesnt-the-user-overrides-setting-work-in-a-moodle-quiz/ (do not mix Restrict access with user overrides)
- https://moodle.org/mod/forum/discuss.php?d=420904 (adding user overrides before a quiz starts; community anecdote, snippet only)
- https://it.umn.edu/services-technologies/how-tos/canvas-give-students-extra-attempts-quiz (additive extra attempts; field only for attempt-limited quizzes; manual unlock checkbox; access code still needed)
- https://community.canvaslms.com/docs/DOC-2983 (extra attempts are additive; no quiz reset)
- https://www.uab.edu/ctl/learning-technologies/guides/adding-additional-time-and-attempts-to-canvas-quizzes-classic (availability must also be adjusted)
- https://community.canvaslms.com/t5/Canvas-Question-Forum/Why-is-unlocking-a-quiz-for-one-student-so-ridiculously/m-p/650588 (unlocking for one student is awkward; snippet only)
- https://community.canvaslms.com/t5/New-Quizzes-Discussion/How-to-reopen-a-New-Canvas-quiz-for-student-who-never-took-it/m-p/615736 (student still cannot enter after attempt added; snippet only)
- https://teachingkb.mcgill.ca/tlk/monitor-quiz-attempts-in-mycourses (attempt logs used to check what happened)

status: ok
