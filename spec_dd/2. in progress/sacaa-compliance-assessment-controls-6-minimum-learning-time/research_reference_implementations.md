# Research: reference implementations of minimum learning time

Question: how do other systems record active learning time and gate progress or quiz access on a minimum? Findings come from web search snippets and a few fetched pages. Several vendor help pages returned 403, so some points rest on search summaries only (marked "unverified detail"). Systems keep their own terms.

## Summary table

| System | What is recorded | Gate | Idle handling |
|---|---|---|---|
| Moodle Lesson | `lesson_timer` rows per visit (start and end of each lesson view) | "Require time spent" completion condition (Moodle 2.9+, MDL-48715); shortfall shows an alert and the learner may repeat | Not documented; elapsed in-page time, so likely no idle detection |
| Moodle Lesson time limit | Same timer, as a maximum, not a minimum | Countdown block; after expiry answers are no longer scored | n/a |
| Moodle other activities | Nothing in core | None found for Page, Book, SCORM | n/a |
| SCORM 1.2 / 2004 | Content writes `cmi.core.session_time`; LMS adds to read-only `cmi.core.total_time` at LMSFinish | LMS-specific; the standard defines none | Content's own concern; a session that never ends cleanly loses its time |
| Canvas | No native minimum; page view tracking only | Module requirements are "view", "mark done", "score at least", "submit"; time is only an open Idea request citing FAA seat time | Known flaw: walking away still accrues time |
| Open edX | Completion API; HTML blocks complete after a view delay (`COMPLETION_BY_VIEWING_DELAY_MS`) | No built-in minimum time; needs a custom XBlock | n/a |
| TalentLMS | Per-unit time from open to Next click | Unit completion option: the complete button works only after N seconds; unit timer can be synced to video | Idle time on an uncompleted unit is not recorded; reported time can still exceed active time |
| Emtrain, CE seat timers (The Institutes), BlueVolt, traffic school LMSs | Seat timer that runs while the learner is "actively engaged" | Course not marked complete until the state minimum is met | Inactivity timeouts (e.g. California DDT: 60 minutes stops tracking and ends the session) |

## Moodle

- Lesson "Require time spent" is a completion condition: the learner "must stay within the lesson pages for the time specified by the teacher", from seconds to weeks. If they finish early they see an alert that they did not reach the minimum and may repeat the lesson. The docs do not say how time is measured or whether idle periods count. https://docs.moodle.org/401/en/Activity_completion_settings
- Tracker item for the feature (fixed in 2.9): https://tracker-old.moodle.org/browse/MDL-48715
- The Lesson time limit is a separate maximum timer. Expiry does not lock the learner out; later answers are not scored. A third-party block, Remaining Lesson Timer, shows elapsed against required time and runs only when `lesson/view.php` is called with the setting on. For previewing teachers there are no `{lesson_timer}` records, so actual time shows as 0. https://moodle.org/plugins/block_remaining_lesson_timer
- A forum thread notes `lesson_timer` should start a new record on re-entry (a record per visit, summed). https://moodle.org/mod/forum/discuss.php?d=310357
- Lesson (not generic) is the only core module with a time condition. I found no plugin adding it to Page or Book. VideoTime (video) gates on watch-time percentage. https://docs.moodle.org/401/en/VideoTime_pro_version_advanced_doc
- Takeaway: Moodle counts wall-clock in-page time per visit with no idle detection, enforces at completion (not at the next-item gate), and shows a shortfall message. FLS's design (active time, server-side refusal at completion, time left shown) is stricter than Moodle.

## SCORM

- Content reports `cmi.core.session_time` (CMITimespan, write-only). The LMS owns `cmi.core.total_time` (read-only): the sum of session times for the learner attempt. At LMSFinish or on navigating away the LMS takes the last `session_time` set and adds it to `total_time`. Repeated `session_time` writes within one session overwrite, not add. Sources: https://rippleops.atlassian.net/wiki/spaces/MLSPS/pages/5440510581/SCORM+1.2+Data+Model and https://documentation.skillsoft.com/en_us/ccps/custom_content_authoring_guidelines/scorm_1.2_authoring_guide/pub_scorm_1.2_data_model_support.htm
- Failure mode: time is committed only at session end. A Moodle admin reported sleeping laptops never send the end, so the time is lost, and proposed adding the difference between successive writes (non-standard). https://moodle.org/mod/forum/discuss.php?d=276873
- Many records carry no `total_time` when content never sends `session_time`. https://community.articulate.com/discussions/articulate-storyline/why-might-scorm-not-write-back-to-moodle-lms-everytime
- Takeaway for FLS: incremental server-side credit per heartbeat (what the idea plans) avoids the lost-session problem. The cap per report is the replacement for trusting a client's `session_time`; SCORM trusts the client entirely, so forging is trivial there.

## Canvas

- No native time requirement. A Canvas Ideas post asks for "Time as a module requirement for progression", citing FAA seat time. It also notes Canvas time tracking counts a student who walks away while still logged in. https://community.canvaslms.com/t5/Canvas-Ideas/Modules-Time-as-a-module-requirement-for-progression/m-p/292277
- Module requirements are view, mark done, submit, minimum score; sequential order and prerequisites lock items. https://miamioh.edu/regionals/news-events/e-learning-news/2019/07/how-to-add-requirements-to-modules-in-canvas.html
- Takeaway: Canvas is a negative reference. Sequential unlock is the gate; time is not part of it.

## Open edX

- No built-in minimum-time or seat-time setting found. Completion of HTML blocks happens after a view delay (`COMPLETION_BY_VIEWING_DELAY_MS`); blocks have `completion_mode` of completable, aggregator or excluded. A time-on-task requirement would need a custom XBlock. https://discuss.openedx.org/t/mark-html-or-video-block-as-excluded-from-completion/6660
- Unverified detail: I did not read current Open edX docs on the completion API.

## TalentLMS

- Unit completion option: the complete button works only after a set number of seconds (a per-unit minimum). The unit timer can be synced with a video so it stops when playback stops. https://help.talentlms.com/hc/en-us/articles/18249418434588-What-are-the-available-unit-completion-options-in-TalentLMS and https://help.talentlms.com/hc/en-us/articles/9651361117852-How-to-sync-the-unit-timer-with-your-video
- Time tracking runs from opening a unit to clicking Next; idle time on an uncompleted unit is not recorded, though reported time may exceed active time. https://help.talentlms.com/hc/en-us/articles/9652254933788-How-we-capture-the-training-time-displayed-in-TalentLMS (page returned 403; detail from search summary, unverified). Per-unit reporting: https://help.talentlms.com/hc/en-us/articles/360014573754-How-to-view-the-time-a-user-has-spent-on-each-course-unit
- No course-level total-time completion rule found in TalentLMS.
- Takeaway: closest match to the topic-level shape in the idea: a per-unit minimum that gates the complete / Next control, with per-unit time reporting for admins.

## Seat-time products (CPD, insurance CE, traffic and driver education)

- The Institutes CE: "The timer runs while you are actively engaged with course content." The learner must meet the state minimum seat time before the course is marked complete; progress and timer resume after closing the browser. Detailed time reports for employers are not provided. https://theinstitutes.freshdesk.com/support/solutions/articles/158000440764-ce-seat-timer-explained
- Emtrain "Minimum Time Requirement" and BlueVolt "Course Hours vs Required Seat Time" exist as course-level settings; pages gave 403 or were only seen as search titles (unverified detail). https://help.emtrain.com/hc/en-us/articles/39083242774925-Minimum-Time-Requirement and https://support.bluevolt.com/hc/en-us/articles/4763902729243-BlueVolt-Terms-Course-Hours-vs-Required-Seat-Time
- Traffic school (Florida BDI): state law sets minimum length, enforced by a mandatory platform timer. California Defensive Driver Training: after 60 minutes of inactivity the player stops tracking and ends the session. https://www.dgs.ca.gov/-/media/Divisions/AD/OTAS/DGSU/Defensive-Driver-Training/DDT-Skillsoft-FAQs.pdf
- Adult driver education rules state hours or minutes (Illinois 6 hours online, Texas 330 minutes), not how the LMS measures them. https://www.law.cornell.edu/regulations/texas/16-Tex-Admin-Code-SS-84-503
- I found no source showing an exam locked behind a total-time minimum in a driver-education LMS; the gate in these products is course completion, with the exam inside the course. The Ohio study-guide claims about timeouts and challenge prompts came from a non-authoritative site and are not relied on.

## Patterns relevant to the open questions in `idea.md`

1. Active, not elapsed, time: every compliance-style product (CE seat timers, TalentLMS, DDT) pairs the timer with an activity or inactivity rule. Canvas and plain Moodle do not and are criticised for it. This supports using the spec 4 signal.
2. Enforcement point: all gating systems enforce at completion (Moodle completion, TalentLMS complete button, CE course-complete), not at navigation. FLS's choice to refuse `complete_time` in the `mark_complete` POST matches. None gate a quiz on total time; the quiz gate is FLS-specific (it follows the regulation's wording).
3. Accumulation: incremental credit beats session-end commit (SCORM's lost-session failure). Capping credit per report has no direct precedent in the systems found; it is a defence against a forged client, which SCORM leaves open.
4. Resume: timers persist across sessions and browser close (CE seat timer, Moodle per-visit rows). Matches a stored counter on `TopicProgress`.
5. Learner feedback: Moodle shows an alert on shortfall; TalentLMS disables the button; Remaining Lesson Timer shows time left. Showing time left on the topic page and the blocked Next matches the common practice.
6. Educator view: TalentLMS offers per-unit time per user; Moodle does not by default; BlueVolt has a Course Seat Time Report. This matches "per item and per course".
7. Video: TalentLMS syncs the timer to video playback; video time is out of scope here until `learner-interface-features-5-protected-video`.

status: ok
