# Research: best practice for handling a disturbance during an online exam

Date: 2026-12-04. Complements `spec_dd/1. next/sacaa-compliance-assessment-controls/research_regulation_and_prior_art.md` (section 2 there found no SACAA/EASA/ICAO/FAA definition of "disturbance" and the focus-loss/proctor practice; not repeated here).

Labels: (a) stated in a cited source, (b) practice or guidance, (c) inference for this spec, (?) not verified. Web search summaries were secondary; items tagged (?) need a primary check.

## 1. Auto-fail versus auto-submit of saved answers

- (b) The mainstream LMS default is to finalise what was saved, not to fail. Moodle's overdue-attempt handling: an attempt left open past its limit is closed by cron and, with the "auto-submit" strategy, graded on the saved answers; with the strict strategy it ends as Abandoned/"Never submitted" and is not counted. https://docs.moodle.org/dev/States_of_a_quiz_attempt (dev page notes parts are outdated: https://docs.moodle.org/dev/Better_handling_of_overdue_quiz_attempts), https://docs.moodle.org/en/Quiz_settings
- (b) Institutions publish both outcomes and name the one they use. Waseda's Moodle guide: attempts left open are auto-submitted at time limit, but a logged-out attempt is not submitted and only answer history is kept (https://wnpspt.waseda.jp/teacher_en/wsdmoodle/wp-content/uploads/sites/4/2020/03/quiz_timing_en.pdf). Oxford (Inspera): only text saved by the end of the exam is marked (https://www.ox.ac.uk/students/academic/exams/problems-completing-your-assessment). Manchester: the timer keeps running after leaving and the quiz auto-submits at expiry (https://www.exams.manchester.ac.uk/conduct-and-regulations/online-exam-guidance/).
- (b) Proctored certification vendors treat disconnection as a termination that needs a human decision: the OnVUE secure browser shuts the exam down on connection loss and a proctor/case restarts it (https://www.nicet.org/nicetorg/assets/File/public/OnVUE-Reconnection-Guide-kim-8-27-20-reference.pdf); retake-wait waivers for connectivity faults are by request only (secondary forum evidence, https://learn.microsoft.com/en-us/answers/questions/5926448/exam-issue). Lesson: an automatic fail with no remedy generates disputes, so keep the record rich enough for a reviewer to reverse it. In this effort that is `sacaa-compliance-assessment-controls-1-score-moderation`'s job; this spec should only make sure the event is stored.
- (c) The idea's two-setting design (auto-fail, auto-mark, default nothing) matches practice: auto-mark is the "finalise saved work" norm, auto-fail is the strict regulated-exam variant. Both must write a completed, countable attempt, which the idea already requires.

## 2. Server-side detection

- (b) OWASP/NIST: idle and absolute timeouts are enforced on the server; a browser timer can be bypassed; ending a session means invalidating it server-side, not just clearing the cookie. NIST SP 800-63B: activity resets the inactivity timeout. https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html, https://owasp.org/www-project-web-security-testing-guide/stable/4-Web_Application_Security_Testing/06-Session_Management_Testing/07-Testing_Session_Timeout, https://pages.nist.gov/800-63-4/sp800-63b/session
- (b) Moodle uses a lazy-plus-cron split: attempts are closed on the next access or by a scheduled task; it was historically hourly, so closure can lag. The same split the idea chose (request path plus sweep). https://docs.moodle.org/dev/States_of_a_quiz_attempt
- (c) Consequences for design: (1) the request path and the sweep must call one shared "disturb this attempt" function so they cannot disagree; (2) the function must be idempotent and safe under races (a logout signal, a sweep and a returning request can all hit the same attempt), e.g. lock the attempt row and no-op if already completed; (3) never rely on a client unload beacon as the source of truth, only as a hint; (4) a `user_logged_out` signal fires only for explicit logout, so session expiry and closed tabs must come from the inactivity timestamp comparison, as the idea says.
- (c) Classify the trigger by what the server can prove: logout (signal), expiry/leave-and-return (stale activity signal on next request or sweep), inactivity auto-exit (controls-4 event). A sweep cannot distinguish "closed tab" from "expired session"; record the kind that was proven (e.g. "no activity past threshold") rather than guessing.

## 3. Recording the triggering event for audit

- (b) Canvas quiz logs store per-attempt events (session started, question viewed/answered, page left) with UTC timestamps; a forced logout shows as a second "Session Started". Community reports say page-left events are incomplete, so they are treated as weak evidence. https://canvas.wisc.edu/doc/api/quiz_submission_events.html, https://teaching.usask.ca/articles/2025-03-04-understanding-canvas-quiz-logs.php, https://community.canvaslms.com/t5/Canvas-Question-Forum/Can-quot-Stopped-viewing-the-Canvas-quiz-taking-page-quot-in-the/m-p/620332. (c) Lesson: record only what the server observed and label the kind; do not present inferred events as certain.
- (c) Minimum useful record, consistent with the owner's answer (two fields on `FormProgress`): event kind (small closed enum) and event time. Worth considering beside them without adding a log table: keep the time of the last recorded interaction (already held by controls-4) so a reviewer can see the gap. Detected-at versus happened-at are different facts; see section 4.
- (c) Keep the enum stable and machine-readable (logout, session_expired, inactivity_exit, left_and_returned) and map to display text in one place, so the attempt review, cohort report and results page cannot drift.

## 4. Timestamps

- (b) Moodle shipped a bug where cron-submitted attempts took the cron run time as their finish time (MDL-54907, with a later grace-period regression MDL-74543). https://tracker-old.moodle.org/browse/MDL-54907, https://tracker-old.moodle.org/browse/MDL-74543. This is the exact failure the idea warns about for the retry wait.
- (c) Practice to adopt: `completed_time` = the moment of the disturbance (logout time; for expiry or leave-and-return, the last-activity time plus the threshold, i.e. when the rule was breached, not when it was noticed). If an exact moment cannot be derived, document which value is used. Store event time, and keep the detection time if cheap (completed row's modified timestamp already shows it).
- (c) Never let `completed_time` precede the attempt start or follow "now"; clamp. Use timezone-aware UTC (Canvas events are UTC; a developer complaint was that they lacked a relative-to-start time, so an elapsed value is easy to derive at display).
- (c) Both-at-once rule from the answers (first in time wins, sets reason and `completed_time`) needs both candidate times computed from stored values, not from "now": time limit deadline versus breach time. Ties: choose a documented order.
- (c) Auto-mark scoring note: Waseda/Oxford show learners will be told "only saved answers count". The idea already says an unposted page is lost; say so to the learner in the same words.

## 5. Telling candidates the rule up front

- (b) Published exam guidance states consequences before the sitting and in plain terms: Manchester (what happens on navigating away), Waseda (what is and is not auto-submitted), Oxford (what is marked and what to do if offline), Uxcel (closing the exam ends the session), Linux Foundation (explicit list of terminating actions). https://www.exams.manchester.ac.uk/conduct-and-regulations/online-exam-guidance/, https://wnpspt.waseda.jp/teacher_en/wsdmoodle/wp-content/uploads/sites/4/2020/03/quiz_timing_en.pdf, https://www.ox.ac.uk/students/academic/exams/problems-completing-your-assessment, https://help.uxcel.com/articles/9374164-can-i-leave-the-exam-once-ive-started, https://docs.linuxfoundation.org/tc-docs/certification/lf-handbook2/policy-on-warnings-and-exam-terminations
- (c) Wording rules for the start page: state (1) what counts (logout, session end, inactivity exit, leaving and returning after N minutes, using the form's own presence timeout value), (2) what happens (fails with 0, or marked on answers saved so far), (3) that switching tabs alone does not count (avoids false anxiety, and matches the scope), (4) that it counts as an attempt toward the cap, (5) what to do if it happens (contact the educator). Render N from the same value the server enforces so the text cannot drift.
- (c) Reasons page: show the kind and time to the learner in plain words, and say the attempt was ended automatically, not by marking error. Auto-fail should show 0 of max with the reason, not just a bare score.
- (c) Accessibility: a hard auto-fail on inactivity runs into WCAG 2.2.1 Timing Adjustable (fits only the "essential" exception; see the earlier research). Controls-4's warning and "I am here" prompt carry that; this spec should rely on it and not add a second timer. https://www.w3.org/WAI/WCAG22/Understanding/timing-adjustable.html

## 6. Recommendations to carry into the spec

1. One shared, idempotent, row-locked "disturb attempt" service used by the logout receiver, request gate and sweep.
2. `completed_time` is the breach moment, not the detection time; clamp it; test it with the sweep running late.
3. Store kind as a closed enum plus the event time on `FormProgress`; display text from one mapping.
4. Auto-fail writes a real 0-of-max score pair; auto-mark scores saved `QuestionAnswer` rows only; both are countable attempts.
5. Start-page text generated from the form's real configuration (rule, threshold value, auto-mark versus auto-fail wording).
6. A reviewer must be able to see kind, time and the last-activity time on the attempt review and cohort report so a wrongful fail can be moderated (hand-off to score moderation).
7. Tests: logout, expiry via next request, expiry via sweep (never returns), both-at-once ordering, double delivery (race), already-completed attempt untouched, tab switch alone does nothing.

## Gaps

- Pearson VUE's own written interruption policy and Canvas's official quiz-log definitions were not retrieved; evidence is secondary.
- No source found that mandates auto-fail over auto-mark for aviation e-learning; the SACAA quote remains client-supplied (see the earlier research).

status: ok
