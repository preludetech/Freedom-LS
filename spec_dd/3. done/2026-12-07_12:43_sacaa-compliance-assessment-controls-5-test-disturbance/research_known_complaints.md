# Research: known complaints about auto-failed / auto-submitted attempts

Topic `known_complaints` for `sacaa-compliance-assessment-controls-5-test-disturbance`. Sources are web searches only. I read the search summaries, not the full threads. Treat the claims as indicative and not as statistics. No Reddit threads surfaced.

## Complaints found, with sources

1. **Unsaved answers are lost when the connection drops.**
   - Moodle saves on navigation clicks and autosave. Answers on the current page can be lost if the connection drops and the attempt is then auto-submitted. The usual advice is shorter pages. https://moodle.org/mod/forum/discuss.php?d=219960
   - Kent's student guidance says the same. https://student.kent.ac.uk/studies/online-exams-technical-guidance-for-students/moodle-quizzes-for-exams
   - Moodle added an "Autosave failed" warning. https://tracker-old.moodle.org/browse/MDL-42504 and https://it.ajman.ac.ae/docs/network-connection-lost-autosave-failed
   - Canvas only autosaves while connected, and an expired timer submits whatever was last saved. https://community.canvaslms.com/t5/Canvas-Question-Forum/internet-disconnect-before-submitting-quiz/m-p/470483
   - A dedicated Moodle plugin exists for fault-tolerant (offline) mode, which shows the gap is real. https://moodle.org/plugins/quizaccess_offlinemode

2. **A session expiry discards the data and the learner is sent to a login page.** https://docs.moodle.org/20/en/Quiz_FAQ. Server outages are experienced the same way as a learner's own disconnect. https://moodle.org/mod/forum/discuss.php?d=409807

3. **No way to reopen, resume or override.**
   - Canvas Legacy quizzes cannot reopen a submitted attempt. New Quizzes can, through moderation. The workaround is a fresh attempt, which can wipe the earlier work.
   - An attempt auto-submitted on timer expiry cannot be given extra time. https://community.canvaslms.com/t5/Canvas-Question-Forum/Reopen-a-quiz-without-erasing-answers/td-p/204402 and https://confluence.esg.wsu.edu/display/KB/Reopening+a+Submitted+Test+in+Canvas
   - Instructors fall back on quiz logs to judge whether to grant another attempt. https://community.canvaslms.com/t5/Archived-Questions/ARCHIVED-Quiz-log-mystery/m-p/91076

4. **False positives in proctored exams, with an opaque appeal.**
   - Candidates report auto-suspension that they blame on a stray secure-browser process, and Tier 1 support would not review logs. https://discuss.google.dev/t/google-cloud-s-professional-ml-engineer-pmle-exam-i-was-ready-to-pass-in-30-days-until-this-happened/319894
   - Short disconnects lose large amounts of exam time. https://forum.linuxfoundation.org/discussion/comment/38009/ and https://forum.linuxfoundation.org/discussion/861194/moved-connection-lost-during-my-cks-exam
   - Sessions are ended without a stated reason. https://trainingsupport.microsoft.com/en-us/mcp/forum/all/exam-session-ended-by-proctor-without-explanation/2cae9bbb-bdad-47d7-9298-de47bdde38f1
   - Appeals go through a separate security team, with no guarantee of restoring the exam or a free retake. https://learn.microsoft.com/en-us/answers/questions/5778199/unfairly-disqualified-for-azure-104-exam

5. **Wrong or misleading timestamps.** Moodle's cron auto-submit records the time cron ran, not the time the attempt ended. An abandoned attempt keeps its timer running until the learner logs back in. https://tracker-old.moodle.org/browse/MDL-54907. Overdue and abandoned states depend on cron to catch attempts nobody is viewing. https://docs.moodle.org/dev/Better_handling_of_overdue_quiz_attempts and https://docs.moodle.org/dev/States_of_a_quiz_attempt. Cron also failed to close old attempts at one point (https://tracker-old.moodle.org/browse/MDL-35717, fixed).

6. **Unclear rules and no stated reason.** Candidates report being cancelled or ended without a visible reason (see the Microsoft link in item 4). The Moodle and Canvas threads show learners finding out the rules only after the attempt ended.

## What the idea already addresses

- **Wrong timestamps (5):** the idea says a disturbed sitting's `completed_time` must be the moment of disturbance, not the cleanup time. Answers.md settles that whichever event is first sets the reason and `completed_time`. This avoids the MDL-54907 problem directly.
- **Unclear rules (6):** the rule is shown on the start page before starting.
- **No reason shown (6):** the results page shows why the attempt ended. Educators see the event kind and time on the attempt review and the cohort report.
- **Opt-in:** the default is nothing, and the validator requires a `presence_timeout_seconds` for any disturbance rule. This limits surprise on existing content.
- **Lost answers, in part (1):** auto-mark keeps the answers already saved. Auto-fail is explicit and declared up front.
- **Silent, unrecorded endings:** the sweep and the `user_logged_out` receiver mean a learner who never returns still gets a completed attempt with a reason, instead of an attempt open forever.

## What the idea leaves open

- **Lost unsaved answers (1):** the idea states "an unposted page is lost" and accepts it. Nothing here reduces the loss or tells the learner the page was not saved. Options for the spec: a per-answer autosave, or a note on the results page that the last page was not saved.
- **False positives from network drops (1, 4):** a dropped connection and a presence timeout are treated alike. A learner on a flaky network who is auto-failed has no grace period. Consider whether the presence timeout (answers.md) is long enough for reconnection. No heartbeat tolerance is specified.
- **Session expiry as a trigger (2):** session expiry counts as a disturbance. Learners will see this as unfair when the system, not the learner, ended the session. The idea does not say whether a server outage or deploy should be excluded.
- **No appeal or override (3, 4):** moderation is out of scope here and belongs to controls-1. The idea does not say whether an educator can reverse a disturbance verdict, restore the attempt, or give back the attempt count, even though the disturbed attempt counts toward the caps from controls-2. This is the most common complaint in the sources and is only deferred. The spec should at least state that an educator can see the evidence and point to the controls-1 flow, and decide whether a disturbed attempt can be excluded from the cap.
- **Evidence for disputes (3, 4):** only one event (kind and time) is stored. Educators in the Canvas threads rely on logs. A single event may not be enough to judge a dispute (for example, the last saved time, or the last interaction time).
- **Wording of the reason to the learner (6):** the idea says the reason is shown, but not whether the wording explains what the learner could have done, or whom to contact.
- **Auto-fail on deliberate close of the tab (leave-and-return):** the idea says leaving and returning later counts. It does not say what a learner sees on return, at the moment of detection, before they read the results page.
- **`submit_on_exit` alias:** content that used it now behaves the same lazily and also on logout and by the sweep. Learners on existing content get a changed behaviour (auto-mark on logout). The docs note covers this, but no notice to content authors is planned.

## Suggested additions to the spec

1. Say explicitly that an unposted page is lost, and show that on the results page.
2. State how an educator can handle a disputed disturbance (even if it points to controls-1), and whether it frees the attempt count.
3. Record the last-interaction time alongside the event, to support disputes.
4. Choose the presence timeout guidance in the authoring docs so authors allow for reconnection.

status: ok
