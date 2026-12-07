# Research: prior art for minimum learning time / seat time

Tags: (a) read in this repo, (b) fetched or search-result sourced, (c) inference, (?) not verified.

## 1. In this repo

- No earlier spec built time on page. No done spec in `spec_dd/3. done/` implements a time counter. The only related done spec is `sacaa-compliance-assessment-controls-4-inactivity-auto-exit` (a). It owns the activity signal, the client detector and the auto exit. Its `research_prior_art.md` covers idle/heartbeat prior art (Home Office timeout pattern, Chrome 88 timer throttling, WordPress Heartbeat cost) and its done spec is the base this spec reads from. Read that spec's `1. spec.md` and `upgrade_notes.md` for the real interface before writing the plan; this report did not re-read them in full.
- `TopicProgress.start_time` is the first open only (a, `research_learning_time_and_inactivity.md` line 30). A learner who returns hours later would already "meet" a minimum. That is the known failure of the naive approach here, and it is why the idea requires a stored counter.
- `research_regulation_and_prior_art.md` section 3 (a): no SACAA/EASA/ICAO/FAA definition of "minimum tutorial time" found. Two readings: course-total hours (favoured by the wording) vs per-module dwell (client extension). SA-CATS 141 not read. The recommended design there (accumulate active seconds per module and course, gate the test on total hours plus module completion, per-module flag for "timed modules") is already what the idea settles on.
- `learner-interface-features-2-test-out` (a, `spec_dd/1. next/`) is not built. Its idea does not mention time. This spec's answers say test-out waives topic and part minimums while the quiz-level course minimum counts only time actually spent. The test-out spec must state it, or the two will collide (c).
- Paused (deadlines) learners write no progress (a), so pause handling is already settled in the idea (no accrual while paused).

## 2. Elsewhere

### Moodle Lesson "Require time spent" (b)
- Lesson has a completion condition "Require time spent": learner must stay within lesson pages for a teacher-set duration, seconds to weeks. A learner finishing too soon sees an alert that the minimum was not reached and may have to repeat the lesson. https://docs.moodle.org/500/en/Activity_completion_settings , https://moodle.org/mod/forum/discuss.php?d=310357
- Lesson-only: no evidence in the results that other activity types offer it. Moodle also tracked the idea as MDL-48715 (https://tracker-old.moodle.org/browse/MDL-48715, from the earlier research).
- Lesson for us (c): the learner-facing message ("not met, time left") and a hard gate at the completion point is the established shape. Moodle's time measure is wall clock within the lesson, so an open idle tab counts. Our active-time signal is stricter.

### SCORM `cmi.total_time` (b)
- SCORM relies on the package-reported `cmi.total_time`, unreliable on abnormal exits (https://moodle.org/mod/forum/discuss.php?d=310357). Lesson (c): client-reported time is only as good as the exit path. Our counter must tolerate a lost final report (credit only reported intervals, never reconstruct at exit).
- Commercial LMSs (Cornerstone, Docebo and similar) minimum-duration settings: a search found nothing. Unverified (?).

### US OSHA 10/30-hour online outreach courses (b, weakly sourced)
- Provider FAQs describe a regulator-mandated seat time model: a daily cap (reported as 7.5 hours per 24 hours), a completion window (180 days), a timer that resets at midnight Central, and no skipping ahead. Idle-timeout and periodic activity prompts are mentioned only on a practice-test site and are not confirmed. https://learning.ul.com/support/solutions/articles/201000106628 , https://www.360training.com/knowledge-base/environmental-health-safety-solutions/osha-online-outreach-training-solutions/how-long-is-the-course-valid-and-do-i-have-to-take-it-in-one-sitting , https://www.federalregister.gov/documents/2019/10/08/2019-21943/online-delivery-of-oshas-outreach-training-program-10--and-30-hour-courses
- No primary OSHA source was read for the numbers. Lesson (c): a regulator that sets seat time also sets a per-day credit cap. This matches the idea's cap on credit per report; a per-day cap is not in the idea and is a client question, not something to add unasked.

### US state real estate continuing education (b)
- Providers describe "seat time" as time reading materials and answering exam questions, on a 50-minute hour. Massachusetts requires online CE to be time-based and not run continuously. https://www.mass.gov/info-details/requirements-for-online-continuing-education-courses , https://www.empirelearning.com/frequently-asked-questions
- Colorado audits a random sample of licensees each quarter, with a defined "instructional time" for course approval (https://dre.colorado.gov/sites/dre/files/documents/Education%20Provider%20Bulletin%202026-02.pdf). Lesson (c): auditors ask for evidence per learner, so educators need to see learning time per item and per course (already in the idea), and the counter should be queryable.
- Time spent on exam questions counts as seat time in those definitions. The idea and answers deliberately do the opposite (quiz time never counts). That is correct for the SACAA wording ("tutorial time") but differs from US practice (c).

### Education policy critique of seat time (b)
- Credit hour and clock hour rules measure time not learning; competency-based education and "direct assessment" were created to decouple aid from seat time. US rulemaking in 2020 proposed more flexibility for distance education. https://www.ed.gov/laws-and-policy/higher-education-laws-and-policy/higher-education-policy/direct-assessment-competency-based-programs , https://www.govinfo.gov/content/pkg/FR-2020-04-02/pdf/2020-05700.pdf , https://www.edweek.org/policy-politics/states-loosening-seat-time-requirements/2012/03
- Lesson (c): this is the argument for the test-out waiver. A regulator that wants hours (SACAA) and an educational view that rewards mastery conflict. The answers resolve it: test-out waives topic and part minimums but the quiz-level course total still counts time actually spent.

## 3. Gaming and regulator pushback found

- No source found describing regulator pushback on a specific LMS timer, and none naming auto-clickers or open-tab gaming by state regulators (b, searched). Do not cite any as evidence.
- Known gaming modes by inference (c): leaving the tab open (defeated by active-only time), synthetic input (not defeated; same weakness as any client detector), replaying or forging report requests (defeated only by a server cap per report, a minimum gap between reports, and tying credit to an open session), backgrounded tabs (timer throttling in Chrome 88 means reports arrive late or in bursts; the done auto-exit spec's research covers this: https://developer.chrome.com/blog/timer-throttling-in-chrome-88).
- Server-side defence (c): credit = min(reported seconds, interval) and also at most the real elapsed time since the last accepted report for that `TopicProgress`. The second bound is what stops a forged burst; the idea only states the first. Flag for the spec.

## 4. Lessons to carry into the spec

1. Gate at the completion action on the server, not in the template (matches Moodle Lesson and the idea).
2. Show the learner time left; Moodle's repeat-the-lesson outcome is harsh and not worth copying. Here the learner just keeps reading.
3. Count only active, reported intervals; never use `start_time` or the exit-time total (SCORM lesson).
4. Time on assessment pages is excluded here by decision; US practice often includes it. Say so in the authoring docs so authors from other systems are not surprised.
5. Test-out and minimums: the education critique of seat time supports the waiver; the regulator-facing quiz total keeps a floor on real time.
6. Auditors sample per learner, so per item and per course time must be viewable and exportable from the educator views.
7. A daily credit cap (OSHA style) is a possible client requirement; not in the idea, ask rather than build.

## Sources

- https://docs.moodle.org/500/en/Activity_completion_settings
- https://moodle.org/mod/forum/discuss.php?d=310357
- https://tracker-old.moodle.org/browse/MDL-48715
- https://learning.ul.com/support/solutions/articles/201000106628
- https://www.federalregister.gov/documents/2019/10/08/2019-21943/online-delivery-of-oshas-outreach-training-program-10--and-30-hour-courses
- https://www.mass.gov/info-details/requirements-for-online-continuing-education-courses
- https://dre.colorado.gov/sites/dre/files/documents/Education%20Provider%20Bulletin%202026-02.pdf
- https://www.ed.gov/laws-and-policy/higher-education-laws-and-policy/higher-education-policy/direct-assessment-competency-based-programs
- https://developer.chrome.com/blog/timer-throttling-in-chrome-88

status: ok · reason: no earlier in-repo attempt exists; external seat-time sources are provider or secondary pages, no regulator pushback or gaming enforcement cases found
