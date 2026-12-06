# Known complaints: educators seeing lockout, attempts used/left and next-open time

Extends `spec_dd/3. done/2026-12-02_07:31_sacaa-compliance-assessment-controls-2-attempt-limits/research_known_complaints.md`. That file's item 3 ("instructors cannot see why a learner is locked or what was recorded") is the motivating complaint. The idea cites it at an old in-progress path; the file now lives under `3. done/`. Not repeated here: attempt burning, delay formula confusion, cache and double-click issues.

Evidence caveat: web search returned mostly docs and a few Canvas Ideas posts. The Canvas idea pages could not be fetched (the old URLs redirect to a host that returned 404), so those claims rest on search snippets only. Nothing was found for TalentLMS. Items marked (inferred) are judgement.

## Complaints, ranked

| # | Complaint | Evidence | Mitigation seen |
|---|-----------|----------|-----------------|
| 1 | Staff are not told when a learner is out of attempts, so the learner has to report it | Canvas Idea "Notification to Teacher(s) when Student uses all of their allotted Quiz Attempts": no notification reaches the teacher. Snippet only. | Nothing shipped that was found. A pull view (flag in a list) is the alternative to a push notification. |
| 2 | No per-learner "attempts used / left" in lists. Staff check the results report and compare it to the quiz's attempt setting by hand | Moodle docs: Overview/Grades reports list names and grades, no attempts-left column. Canvas Ideas: request to view, sort and export total attempts per student, as a workaround for the missing count. Moodle docs search found no built-in "out of attempts" flag. | Canvas Moderate Quiz page shows attempts taken per student. A university guide says to look at the student-facing Attempt Overview to see what the student sees (inferred: staff had no direct view). |
| 3 | Override does not work and staff cannot tell why | Moodle overrides: a closed quiz still blocks a learner even after the attempt count is raised, unless the override also moves the close date (Monash, Bryn Mawr, Waikato). Group overrides may not adjust attempts correctly; a user override beats any group override. | Staff must read several settings (attempts, close date, user vs group override) to explain one lockout. Lesson: show the single reason a learner is blocked, not raw settings. |
| 4 | Several different lockout causes look the same to staff | Moodle: cap reached, quiz closed, delay running and unfinished attempt on another device all stop the learner. Staff use a separate action for each (override, date change, "allow continue on a different device"). Canvas: a thread reports "no more attempts available" on a quiz set to unlimited, which staff could not explain (called a likely bug). | Show a named state: no attempts left versus waiting until a time. This spec's `attempt_decision` already separates them. |
| 5 | Waiting-period lockout has no visible end time for staff | LearnDash Retake Quiz add-on has a retake delay and an admin retake report. Its docs, as seen in search, do not say the report shows the remaining wait or next-open date. Articulate forum thread asks how to lock a quiz for 24 hours after a fail. (inferred: staff are left to compute it.) | Show the absolute next-open time in the educator's timezone. |
| 6 | Counts that staff see disagree with what the learner sees | Moodle tracker reports from the earlier file (count wrong after deletion). (inferred) any second count source invites this. | Derive from `attempt_decision` for both views (already settled). |
| 7 | Per-quiz drill-down only: staff must open each quiz or each attempt to find locked learners | Canvas Idea: New Quizzes SpeedGrader has no indicator beyond opening the moderator per student. Another idea: the "All Quiz Attempts" link only appears above 65 submissions. | Flag at the learner list and cohort level. Suggests a list flag is wanted, not just a learner page. |
| 8 | Staff cannot tell whether a lockout is the learner's fault or a system fault (crash, disconnect) | Earlier file items 1 and 9: Canvas quiz log is used to verify a connection problem. | Show attempt times and outcomes beside the count, so staff can see a short or abandoned attempt. |

## Implications for the spec

- Item 7 and item 1 argue for a flag in a list (cohort report or learner list), not only the learner's Courses tab. This answers the idea's second open question in favour of a flag, but it is a decision for the spec. The flag should be neutral wording ("no attempts left", "waiting until ..."), since it is not necessarily at-risk.
- Items 2 and 4: show the used, left and state together, one named reason per learner and quiz. Do not make staff combine settings.
- Item 5: show an absolute next-open time, with the educator's timezone.
- Item 3 is a warning for spec 7: restart should not be blocked by a hidden second cause.
- Read only is fine. The complaints are about visibility; override failures are a separate grant-side problem outside this spec.

## Sources

- https://docs.moodle.org/503/en/Quiz_overrides (user vs group overrides, close date)
- https://www.monash.edu/learning-teaching/teachhq/moodle/quiz/how-to/allow-extensions-and-reattempts (override fails if quiz is closed)
- https://askathena.brynmawr.edu/help/moodle-extensions-and-overrides
- https://waikato.ac.nz/students/eresources/moodle/quizzes/add-overrides-to-a-quiz
- https://docs.moodle.org/en/Quiz_reports (reports list grades; no attempts-left flag found)
- https://community.canvaslms.com/t5/Canvas-Ideas/New-Quizzes-Notification-to-Teacher-s-when-Student-uses-all-of/idi-p/563650 (no teacher notification; snippet only)
- https://community.canvaslms.com/t5/Canvas-Ideas/New-Quizzes-Ability-to-view-sort-and-export-total-number-of-quiz/idi-p/581585 (attempts per student view/export; snippet only)
- https://community.canvaslms.com/t5/Canvas-Ideas/SpeedGrader-Better-Management-of-Multiple-Attempts-for-Quiz/idi-p/625661 (SpeedGrader attempt management; snippet only)
- https://community.canvaslms.com/t5/Canvas-Question-Forum/Students-cannot-reattempt-a-quiz-set-to-unlimited-attempts/td-p/582605 (unexplained "no more attempts")
- https://it.umn.edu/services-technologies/how-tos/canvas-use-moderate-quiz-page (Moderate Quiz shows attempts taken)
- https://wooninjas.com/docs/learndash-addons/learndash-retake-quiz/ (retake delay and admin report)
- https://community.articulate.com/discussions/articulate-storyline/lock-a-quiz-for-24-hours-if-user-fails-before-2nd-attempt-is-allowed

status: ok
