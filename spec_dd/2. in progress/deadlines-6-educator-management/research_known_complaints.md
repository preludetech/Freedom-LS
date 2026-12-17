# Research: known complaints about staff-managed deadlines, extensions, revoking and pausing

Input to the spec `deadlines-6-educator-management`. Adds to `spec_dd/1. next/deadlines/research_deadlines_user_sentiment.md` (sections b, c, g); read that first. Terms in quotes belong to the named system, not to FLS. Audience tags: [L] learner, [E] educator, [A] admin.

## Method and evidence limits

- Web search (standard mode), five searches and three page fetches. Claims come from search summaries and fetched pages, each cited. One fetch (Bath blog) returned 403 and one (Oracle community) timed out, so their content is not used beyond the search snippet.
- No Reddit threads were reached. No dedicated complaint threads were found for "who extended this", "learner not told of extension" or "revoke extension"; those are marked as gaps and the implications are design judgement, not demand evidence.
- Strength key as in the earlier file: STRONG / MODERATE / WEAK.

## Complaints

### 1. Giving one learner an extension silently hits everyone else (bulk and single changes reaching the wrong people) [E]
- Canvas: removing the default "Everyone" entry in Assign To to add one student limits availability to that student alone; other students lose access and their recorded grades appear to disappear. Cause: the system reads it as a restriction on the whole item. https://support.csuchico.edu/TDClient/1984/Portal/KB/PrintArticle?ID=113756 (fetched). Already noted in the earlier file; the new point is the failure mode: a "per-person" action built on a shared edit surface.
- Canvas "Extend Student Access" tool: a second use for the same student creates a duplicate section with the same name that cannot be cleaned up. https://kb.uwm.edu/96365 (search summary).
- Implication for the spec: STRONG on the failure shape, MODERATE on count. An extension must be its own record per learner and course registration, never an edit of the cohort's shared dates. The bulk confirmation must name the count and the learners (or a list the educator can open), and the server must re-resolve targets and check permission per object. A bulk run must report skipped learners by name and reason, not only a count.

### 2. Precedence between group, cohort and personal dates is opaque [E, L]
- Moodle: a user override always beats group overrides, and with several group overrides the most lenient date wins. The docs state it; staff and students are left to discover it. https://docs.moodle.org/503/en/Assignment_overrides (search summary). The Moodle cut-off date can also block a learner whose extension runs past the cut-off, which Bath notes as the one exception to extensions applying (same search summary of https://teachinghub.bath.ac.uk/guide/add-student-extensions-for-assignments/).
- Bath (University of Bath) used "extension groups" as a bulk method; with anonymous marking students could see who was in the group, a "critical flaw" per their write-up. https://blogs.bath.ac.uk/clt/2025/09/11/new-moodle-functionality-improves-the-management-of-extensions/ (search summary only; page returned 403). A bulk grouping used as a stand-in for extensions leaks who has one.
- UCL recommends the multi-select "Grant extension" for a few learners and override groups for larger numbers, so two mechanisms with different outcomes coexist. https://ucldata.atlassian.net/wiki/spaces/MoodleResourceCentre/pages/31870911
- Implication for the spec: MODERATE. Each panel should show the effective deadline and where it came from (default, cohort override, learner override, extension) so staff can see why a learner's date is what it is. A cohort-wide extension and a later cohort-date edit must have a stated, visible interaction (does the extension follow the edit?); the settled "how an override made here is recorded" question should be answered in the spec with a visible label, not left implicit. Do not group learners in a way other learners can see.

### 3. Later group-level edits overwrite or fight personal extensions [E, A]
- LearnDash: "extend access" replaces the existing end date rather than adding to it, and group end dates cap the course extension. https://learndash.com/support/kb/add-ons/users/extend-access/ (cited in earlier file). A paid plugin exists so that days stack. https://ko.wordpress.org/plugins/course-access-extender-for-learndash/
- Earlier file: Moodle overrides lost on backup/restore; Monash base-date edits not tracked.
- No explicit forum thread of "my extension was wiped by a later group edit" was found. GAP.
- Implication for the spec: MODERATE, from adjacent evidence. State whether an extension is a delta (adds N days to the effective date) or an absolute date. A cohort-wide extension applied after a learner already has one should say which wins and show the result in the confirmation ("17 of 30 learners already have an extension; they will be moved to X / left alone"). Test: cohort extension after a learner extension, and cohort date edit after both.

### 4. No record of who extended, why, or what the date was before [A, E]
- No vendor complaint thread was found on audit gaps for extensions. WebAssign shows that an extension is just a changed per-student due date, with no actor mentioned in the summary. https://help.cengage.com/webassign/instructor_guide/webassign/t_i_responding_to_other_requests_for_extensions.htm (search summary). Institutional accommodation policies require a documented reason and approver (earlier file: TESU, Anaheim), so staff are expected to keep this somewhere outside the LMS. GAP as direct complaint.
- Implication for the spec: WEAK as demand evidence, STRONG as design fit with the settled audit decision. Each audit entry should store the previous and new effective dates, the actor, and the optional reason. Since reason is optional (answers.md), show the reason on the learner panel when present, and let staff see the extension history of a registration (granted, revoked) with actors, not only the current state.

### 5. Learners are not told, or are told through a channel they do not read [L]
- Students are told to check their own course page when they hear nothing: APU says extension dates appear in the student's ecampus after 72 hours without a reply. https://www.apu.apus.edu/student-handbook/academic-success/how-to-get-a-course-extension/submitting-work-during-an-extension/ (search summary). UNH suggests instructors contact students directly if they hear nothing. https://www.unh.edu/community-inclusion/student-accessibility-services/learn-about-accommodations/student-accommodation-guide/flexibility-accommodations/limited-extensions
- Earlier file: notification fatigue (Edinburgh, Sussex), so a notice can be ignored.
- Implication for the spec: MODERATE. The notice should state the new date with its time zone and the old date, and the learner's own course page must show the new date as well, so a missed email does not matter. A revoke notice must say the date went back and to what. In bulk, send one notice per learner but one audit summary, as settled; consider that a bulk run of 200 should not produce 200 failed-silently notices, so report notification failures in the bulk result.

### 6. Revoking an extension: no standard flow found; the pain is the consequence [E, L]
- No LMS complaint thread about revoking was found. GAP. The nearest evidence is the Canvas "Everyone"/Assign To accident (item 1), where undoing a per-student date was destructive, and Coursera's "reset deadlines" destroying submitted work (earlier file, implication 5).
- Docebo: suspending to stop a requirement leaves the certification showing as expired once its date passes, so reversing a state has a hidden downstream effect. https://community.docebo.com/product-q-a-7/suspend-courses-12632 (fetched).
- Implication for the spec: WEAK evidence, design judgement. Revoke must return the learner to the dates they would have had without the extension, shown in the confirmation. If the revoked date is already in the past, the confirmation must say the learner will become overdue or closed immediately. It must never remove submitted work or progress. Ask in the spec whether revoke is allowed once the extended date has passed or the learner has completed; the answer needs stating, with the learner notified.

### 7. Time zone confusion on staff-set dates [E, L]
- Canvas: dates are set in the course time zone, and a learner with a personal setting sees them converted; a 11:59pm Eastern due date shows as 8:59pm to a West Coast student. The mobile app uses the device time zone and can show a different date to the web. Instructors must reset due times after changing the course time zone. https://community.canvaslms.com/t5/Canvas-Question-Forum/Assignment-Due-Date-Different-in-Canvas-App-for-Student-than/m-p/559186 ; https://canvas.gse.harvard.edu/faq/how-do-time-zones-work-canvas ; https://smu.edu/oit/services/canvas/timezone (search summaries).
- Earlier file: Moodle shows times unlabelled; DST shifts; forced site time zone confuses learners.
- Implication for the spec: STRONG (adds to earlier implication 14). Name the time zone in every panel, field, confirmation and learner notice. When staff pick a date for a bulk extension across learners, say whose zone it is (site zone, per the settled default). Do not silently change stored times when the site zone changes. Show a staff-entered "extend to" date back as a full date and time with zone before confirming.

### 8. Pausing: suspension blocks access but does not stop the clock, or stops it with side effects [A, L]
- Axcelerate: setting a course to Suspended or Deferred does not change enrolment dates; users ask for suspension to pause the term and resume later. https://support.axcelerate.com.au/hc/en-gb/community/posts/10410733863695/comments/15150087335951 (search summary).
- Docebo: blocking enrolment locks a course but the certification still expires on its date; removing the expiry date is not available as a mass action. https://community.docebo.com/product-q-a-7/suspend-courses-12632 (fetched). Another Docebo thread: deactivating a user in the LMS does not update their enrolments. https://community.docebo.com/product-q-a-7/suspended-status-use-cases-2312 (search summary).
- Absorb: suspended status pauses access, the enrolment record stays, and enrolments return to active when access is regained. https://support.absorblms.com/hc/en-us/articles/54752132480787-The-Suspended-Status (search summary).
- Oracle Learning Cloud has a community question titled "pausing the courses and changing the due dates for the employee on long leave", showing admins do this by hand today. https://community.oracle.com/CustomerConnect/discussion/552744/pausing-the-courses-and-changing-the-due-dates-for-the-employee-on-long-leave (title only; page timed out).
- Implication for the spec: MODERATE. The pause panel must show what pausing does to the dates (clock stops, resume shifts dates by the paused time) and state the effect in the confirmation, since spec 3 defines it. Show current state (paused since X, planned resume Y) in the panel and in `LearnerQuickView`, so staff never have to infer pause from the dates. Say plainly whether pausing affects access to content; if it does not, the panel must not suggest it does. On resume, show the new effective dates and their time zone. A planned resume date reached by the system should be visible as a system action (settled: null actor) so educators are not surprised that a learner resumed without anyone acting.

### 9. Bulk tools: praised when multi-select, but edit date only, not time, and no preview [E]
- Earlier file covers Canvas bulk date changer (dates not times, since fixed) and the Moodle "Grant extension" praise.
- Moodle's multi-select works from the grading screen; for many learners staff fall back to groups (item 2). Nothing found on bulk previews.
- Implication for the spec: MODERATE. The bulk modal should take a date and time (with zone) or a number of days, show the resulting dates for a sample of learners, and list learners it cannot extend (learner has no registration for the course, earlier run only, several registrations, paused, already past a limit) before the educator confirms. This ties to the open question on multiple registrations: resolve through `learner_for_course` and report any skipped learner.

### 10. Extension limits and policy conflicts surprise staff [A]
- Earlier file: university caps (one 8-week extension, 16-week cap) and LearnDash group-date caps. UWM: Canvas access tool has no clean undo (item 1).
- Implication for the spec: MODERATE. The panels show the policy in force (settled); when an extension would exceed a limit, fail with a 422 explaining the limit and who can lift it, rather than clamping silently. State whether staff can override the limit (the idea does not say).

## Summary of what is new beyond the earlier research

1. The per-person action that edits a shared date (Canvas "Everyone" removal) is the best-documented way a single extension hurts other learners.
2. Precedence between levels (user over group, most lenient group) is a standing source of confusion; show effective date and its source.
3. Group-based stand-ins for bulk extension leak who has one (Bath).
4. Suspension that leaves the clock running or the certification expiring (Docebo, Axcelerate).
5. Time zone: Canvas course zone vs personal zone vs mobile device.
6. Gaps: revoke flows, extension audit trails and "learner not told" have no direct complaint evidence in what was reachable; treat those implications as design judgement.

status: ok · reason: web research done; Reddit not reached and no direct complaint threads found for revoke, audit gaps or learner-not-told (marked as gaps); two pages (Bath blog, Oracle community) could not be fetched
