# Research: how reference LMSs finalise an abandoned or interrupted attempt

Spec: `sacaa-compliance-assessment-controls-5-test-disturbance`. Scope: auto-submit vs zero, detection on next request vs scheduled task, what reason/state is recorded, and when the completion timestamp is set. Evidence grades: (v) verified on a fetched page, (s) from a search-result summary only, (?) from memory or inferred, not verified. Moodle source files and the edx-proctoring source could not be fetched (404s), so code-level claims are (?).

## Summary table

| System | Interrupted attempt outcome | Detection | State/reason recorded | Completion timestamp |
|---|---|---|---|---|
| Moodle | Timer-expired abandoned attempt: submitted with answers so far (default), submitted only within grace, or not counted (strict) | Cron plus on next access | Overdue, then Finished or Abandoned ("Never submitted" in reports) | Not documented; see below |
| Canvas Classic | Auto-submits when timer ends; leaving the page may leave it "outstanding" | Browser-side timer; server may only finalise on return or by instructor | None beyond in-progress vs complete | Unknown |
| Blackboard | Auto-Submit (timer) submits at limit; Force Completion locks the attempt on leave | On leave/return and timer | No distinct reason documented | Unknown |
| ILIAS | Timer expiry finishes pass; last answer authorised; cron "Finish Uncompleted Attempts" | Cron | "Finished by" participant vs by cron/timer | Not documented |
| Open edX | `timed_out` status when exam time runs out | Not found | Status enum | Not found |
| TAO | Documented statuses are proctor-driven; no automatic timeout/disturbance rule found | n/a | n/a | n/a |

## Moodle

- "When time expires" has three options (v, https://docs.moodle.org/en/Quiz_settings): "Open attempts are submitted automatically" (default); a grace period where open attempts can be submitted "but no more questions answered"; and strict, "Attempts must be submitted before time expires, or they are not counted." The page says the setting "only affects what happens if the student starts a timed attempt, then leaves the attempt". An actively-working student at zero is submitted at that moment regardless.
- State model (v, design proposal for Moodle 2.3, marked historical: https://docs.moodle.org/dev/Better_handling_of_overdue_quiz_attempts): states In progress, Overdue, Finished, Abandoned. Not submitted at time-out means Overdue; a submission inside `quiz.graceperiod` ("the time an attempt is allowed to remain in the Overdue state") becomes Finished and "is counted"; after the grace period it becomes Abandoned, which "doesn't block a new attempt". It says "We will need to add a cron script that detects attempts becoming overdue when no-one is looking at them", and the attempt state is also updated "on cron, or when the attempt is accessed" (v, https://docs.moodle.org/dev/States_of_a_quiz_attempt). So Moodle uses both detection paths, with cron as the safety net for people who never return. This matches the idea's "request path plus sweep" design.
- Score on abandonment (v, same older page): "Actually the attempt will be graded 0, but individual questions may be regraded if page was saved." Auto-submit (default) keeps saved answers (auto-mark analogue); the strict option is the zero/not-counted analogue.
- Display (s, https://docs.moodle.org/311/en/error/quiz/attempterror): after cron runs, an attempt that was Overdue is shown as "Never submitted". Abandoned attempts are listed but do not count.
- Historical model: an attempt was open while `timefinish` = 0 (v, States page). (?) In the shipped code the cron/on-access finaliser records `timefinish` as the attempt's deadline (timelimit or quiz close), not the cron run time, so a later cleanup does not shift the end. This is from memory of `quiz_attempt::process_finish`/`process_abandon` taking a timestamp argument; not verified. If true it matches the idea's requirement that `completed_time` be the disturbance moment.
- Moodle has no "disturbance" notion. Logout does not touch the attempt; only the clock does.

## Canvas

- Classic Quiz timer keeps running if the student navigates away and the quiz auto-submits at timer end, unless Available Until comes first (s, https://sites.usask.ca/gmcte/2020/10/06/understanding-canvas-classic-quizzes-timer-availability-and-accommodation-settings/).
- Reports conflict on whether a leaver is finalised on time: a Canvas community post quotes support saying a disconnected student "may not be auto-submitted until they return", and a commenter says the auto-submit is browser-side, not backend (s, https://community.canvaslms.com/t5/Canvas-Question-Forum/ISSUE-Classic-Quiz-and-auto-submit-when-student-leaves-a-test/m-p/626017). The Moderate Quiz page shows an "outstanding" submission warning, and instructors can manually submit it (s, https://it.umn.edu/services-technologies/how-tos/canvas-manually-submit-outstanding). With Respondus an attempt stayed "In Progress" and had to be force-submitted by logging in as the student (s, https://community.canvaslms.com/t5/Canvas-Question-Forum/Force-submit-a-Classic-Quiz-in-Canvas-when-using-Respondus/m-p/647771).
- Lesson: a client-side-only trigger leaves ghost open attempts. This is the failure the idea's server-side sweep avoids. Canvas offers no per-quiz disturbance rule; the quiz log (page left events) is an instructor-review aid only (unverified, see the earlier research file).

## Blackboard Learn

- Timer plus Auto-Submit: the clock keeps running while the student is away, and when it expires Blackboard "automatically saves and submits the test"; Auto-Submit needs a timer (s, https://sites.reading.ac.uk/tel-support/2020/03/24/blackboard-tests-timer-autosubmit-and-force-completion-settings/ and https://help.blackboard.com/node/42271 which now redirects).
- Force Completion is the closest prior art to a disturbance rule: if the student closes the browser, leaves the test page, or loses power/connection, they "can't continue" and must ask the instructor for a new attempt (s, same sources; https://its.gmu.edu/knowledge-base/best-practices-for-test-options-in-blackboard). It is a lock, not a configurable fail/mark choice. Release 3900.28 notes say that before it, the Force Completion flow ran only when the student re-accessed the attempt; from it, the timer and auto-submit progress without the student (s, https://help.blackboard.com/node/42271). That is the same move from lazy detection to server-timed detection.
- Many institutions advise against Force Completion because accidental disconnects cost an attempt (s, e.g. https://sites.ecu.edu/cahs-teach/?p=423). Relevant to why the idea defaults to nothing and why a per-form choice of fail vs mark matters.
- Whether a forced attempt is auto-scored or left for the instructor was not confirmed.

## ILIAS

- "Limit Duration of Test" ends the test on expiry; the server terminates at the end of the writing time and the last entry is saved as an authorised answer and scored (s, https://docu.ilias.de/go/wiki/wpage_8298_1357 and sibling Feature Wiki pages). Attempts the learner never finishes are finished by the cron job "Finish Uncompleted Attempts", if active; the job covers tests that have an ending time or processing time only (s, Feature Wiki results above). A participants-tab button lets a tutor finish passes manually.
- State naming distinguishes "Finished by Participant" from other finishes (s). A Feature Wiki note records that saving the last answer as authorised at expiry "has proven to be inappropriate (--> Ghost Attempts)". Ghost attempts are the same hazard the idea describes (open attempt forever).
- Interruptions do not stop the processing-time clock (s, https://wiki.uni-konstanz.de/e-learning/index.php/ILIAS/Instructions/Configuring_online_exams_on-campus_in_ILIAS).

## Open edX (edx-proctoring)

- Attempt statuses include `ready_to_start`, `started`, `ready_to_submit`, `submitted`, `timed_out`, `expired` (course end date passed before finishing), plus review statuses (s, https://docs.openedx.org/en/ulmo/educators/references/proctored_exams/rpnow_proctored_exam_report.html and https://edx-partner-course-staff.readthedocs.io/en/latest/proctored_exams/pt_results.html). `timed_out` is a distinct stored status, i.e. a recorded reason, not just "submitted". Changelog 3.11.6 added logging of status transitions caused by time-out or re-attempt (s, https://pypi.org/project/edx-proctoring).
- How and when an abandoned exam moves to `timed_out`, and when its end timestamp is set, was not found (source 404). (?) My recollection is the status is resolved on the learner's next exam-state request (lazy), with no scheduled sweep; unverified. edX's reason is a status value in one enum rather than a separate field.

## TAO

- Documented session statuses: initial, authorised, interacting/in progress, paused/suspended, closed/finished, terminated; proctors can pause, terminate, extend time or reopen a finished/terminated session (s, https://userguide.taotesting.com/user-documentation/latest/public/managing-test-takers-during-a-live-session, https://userguide.taotesting.com/user-documentation/latest/public/proctoring-acs-log). No automatic abandonment, timeout sweep or disturbance rule was found. TAO treats an interruption as a proctor decision (pause/terminate/resume) rather than an automatic fail. The `terminated` state is "closed due to being terminated by a proctor".

## Patterns relevant to this spec

1. Two detection paths is standard: Moodle (cron plus on access) and ILIAS (cron "Finish Uncompleted Attempts") both run a scheduled finaliser, and Blackboard moved from on-access to timer-driven. Canvas's browser-side trigger is the cautionary tale (outstanding/ghost attempts). Supports the idea's "request path handles most, sweep is the safety net".
2. Auto-submit (keep saved answers) is the default across Moodle, Blackboard, ILIAS and Canvas; "zero / not counted" exists as an explicit strict option in Moodle only, and as a lock in Blackboard Force Completion. Nobody else offers a per-assessment choice between fail and mark for a disturbance, which is this spec's own design.
3. Recorded reason: Moodle uses distinct states (Finished vs Abandoned, shown "Never submitted"); edX uses a status value (`timed_out`); ILIAS distinguishes who finished. None found a separate event kind plus time field. A reason plus event kind/time on the record is richer than the references, so the spec cannot copy a pattern here.
4. Completion timestamp: no source verified. The only grounded point is Moodle's historical `timefinish` = 0 while open. The idea's rule (set `completed_time` to the moment of disturbance, or the earlier of timer expiry and disturbance, not the cleanup time) is the safer design and matches the (?) Moodle behaviour of stamping the deadline.
5. Moodle's Abandoned state "doesn't block a new attempt" while Finished counts. The idea makes both outcomes count toward attempt caps; this is a deliberate divergence worth stating in the spec.

## Gaps

- Moodle `mod_quiz` cron task source and `timefinish` value on overdue handling: not verified.
- edx-proctoring timeout resolution code: not verified.
- Canvas quiz log and New Quizzes behaviour; Blackboard whether forced attempts are scored; TAO any timeout config: not verified.

status: ok
reason: Moodle, Canvas, Blackboard, ILIAS findings sourced from docs and search summaries; Open edX and TAO partial; completion-timestamp behaviour mostly unverified (flagged)
