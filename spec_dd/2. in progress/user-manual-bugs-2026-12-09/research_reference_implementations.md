# Research: reference implementations

Evidence level: items marked (sourced) come from the pages searched. Items marked (recall) are from general knowledge of the products and were not confirmed on a page in this pass. Treat them as leads.

## 1. Learner opens a locked item by URL (bug 1)

- Moodle (sourced): a restricted activity is shown greyed out with the reason beside it (for example "Not available unless: ..."). The teacher's eye icon chooses whether students see the item with its reason or not at all. The learner stays in the course and sees why. (recall) Opening the activity URL directly gives a "This activity is not available" page that lists the same conditions. https://docs.moodle.org/500/en/restrict_access_settings
- Open edX (sourced): a gated subsection shows a lock in the outline. A learner who lands on a gated unit by URL sees a notice about completing the prerequisite, in place, with a link back to the prerequisite. https://docs.openedx.org/en/ulmo/educators/how-tos/configure_prerequisite_content.html and https://github.com/openedx/frontend-app-learning/issues/1546
- Pattern: nobody sends the learner to the marketing or details page. They stay in the course context and see a message naming the unmet requirement. Open edX links to the prerequisite. For FLS, redirect to the item the learner reached (or show the notice in place) with a message, not the details page. The item-reached target is the same one bug 2 needs.

## 2. Continue / Resume target (bug 2)

- (recall) Moodle's "Resume" / course index and Open edX's "Resume course" button both go to the last-accessed or first-incomplete unit, not unit 1. Open edX's course home "Resume Course" uses the learner's last visited block, and "Start Course" appears only with no history. Not verified on a page here.
- Pattern: no progress goes to the first item. In progress goes to the first incomplete or last-visited item. Finished goes to the start or the overview. This matches the dashboard behaviour FLS already has, so reusing that resolver is the consistent fix.

## 3. Enrolment and pricing copy for enrolled learners (bug 3)

- (recall) Open edX's course about page swaps the "Enroll Now" call to action for "View Course" once enrolled, and the price block is hidden. Moodle's enrolment page (enrolment options) is only reached by a user who is not enrolled. Canvas course catalog pages show an "Enroll" button only to non-enrolled users.
- Pattern: sign-up or price copy is a pre-enrolment element. Enrolled learners see only the action to go into the course. This supports treating bug 3 as a real bug: hide the acquisition heading and subtext when registered.

## 4. At-risk indicators and attempts closed by a reset (bug 4)

- Moodle (recall): quiz attempt states are In progress, Overdue, Finished and Abandoned. Reports and grading use Finished attempts only. An attempt a teacher deletes, or one abandoned, doesn't count as a graded fail. Moodle's course-reset tool deletes attempts outright.
- Open edX (recall): "Reset attempts" or learner state reset clears the problem state, so the old attempt does not appear as a failure. Student-state resets are logged apart from submissions.
- Pattern: system-ended attempts are a separate state from a graded fail, and they are excluded from performance indicators. Supports fixing this in the at-risk rule (ignore attempts ended by a restart) over changing how the earlier run page reads them. That keeps one rule for every consumer of the flag.

## 5. Educator view of minimum time requirements per section (bug 5)

- (recall) Moodle's Restrict access has no minimum-time condition in core. Time-based completion comes from plugins. Open edX has no time-in-course gate in core. Canvas shows "Module requirements" per module to teachers on the module (a "Complete all items" or "Score at least" line), as the nearest analogue. Moodle's Activity completion report lists each completion condition as a column per activity.
- Pattern: the requirement is shown beside the thing it applies to, at the same level, for every kind of requirement. The Learning time panel should list part minimums next to topic minimums. No page was found showing a per-part total.

## 6. Quiz review, "show correct answer" options (bug 7)

- Moodle (sourced): Review options are separate checkboxes, each set per time period (during the attempt, immediately after, later while open, after close): Whether correct, Marks, Specific feedback, General feedback, Right answer, Overall feedback. Right answer is its own switch, and it needs "attempt" shown first. https://www.open.edu/openlearncreate/mod/oucontent/view.php?id=52748&section=1.8 and https://moodlesupport.geneva.edu/portal/en/kb/articles/quizzes-review-options-and-overall-feedback
- Pattern: mature LMSs separate "was it correct" from "what was the right answer". FLS ties both to `quiz_show_incorrect`. For bug 7 the doc fix is to say the results page shows the correct answer for wrong questions under that one setting. A separate setting would be new scope, and `CLAUDE.md` says not to build what is not asked.

## Sources

- https://docs.moodle.org/500/en/restrict_access_settings
- https://docs.openedx.org/en/ulmo/educators/how-tos/configure_prerequisite_content.html
- https://github.com/openedx/frontend-app-learning/issues/1546
- https://www.open.edu/openlearncreate/mod/oucontent/view.php?id=52748&section=1.8
- https://moodlesupport.geneva.edu/portal/en/kb/articles/quizzes-review-options-and-overall-feedback

status: ok · reason: sections 1 and 6 sourced; 2 to 5 partly from recall, marked as such
