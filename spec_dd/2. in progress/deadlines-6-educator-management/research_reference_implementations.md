# Research: reference implementations of educator deadline management

Scope: how other systems let staff set per-group and per-learner deadlines, extend singly and in bulk, revoke, and pause. Focus on screen placement, bulk flows, confirmation wording, revoke semantics and display of the effective date. Effort-level landscape is in `spec_dd/1. next/deadlines/research_lms_deadlines_landscape.md` and is not repeated. Other systems keep their own terms.

Coverage gaps (not verified): Open edX reset/revoke, Canvas extension removal and Blackboard/D2L removal steps did not surface in docs I could fetch. TalentLMS and Schoox help pages returned 403, so those points come from search summaries. Docebo is a forum thread only. No platform documents a first-class "pause" with clock-stop semantics.

## 1. Moodle (the closest match to what this spec builds)

Two separate mechanisms, deliberately:

- **Overrides** (More > Overrides on the assignment): "Add user override" and "Add group override" are managed as separate lists. Fields: allow submissions from, due date, cut-off date, plus an optional "Reason for override" that teachers see in the override list. Blank field means "inherit the default". User override beats group override. A learner in several groups gets the most lenient dates (earliest open, latest due and cut-off). https://docs.moodle.org/en/Assignment_overrides
- **Grant extension** (Submissions table): single via the row's status menu, or bulk by ticking learners and choosing "Grant extension" in the "With selected..." menu below the list. "Select all" then untick exceptions. Only offered when the item has a due date. Bulk by group works by filtering the table to a group, then selecting. https://www.waikato.ac.nz/students/eresources/moodle/assignments/moodle-granting-assignment-extension , https://teachinghub.bath.ac.uk/guide/add-student-extensions-for-assignments/
- **Effective date**: the submissions table shows the extended due date per learner; an extended learner who submits after it is still accepted and marked late; a cut-off already passed before the extended date still blocks. Bath warns against overrides because they "may disrupt reporting and student notifications"; extensions are the preferred route. https://teachinghub.bath.ac.uk/guide/add-student-extensions-for-assignments/
- **Pitfalls**: overrides do not follow a later change to the base date (Monash). Grant extension does not work with anonymous submissions (UCL). https://www.monash.edu/learning-teaching/teachhq/moodle/assignment/how-to/extensions-and-resubmissions , https://ucldata.atlassian.net/wiki/spaces/MoodleResourceCentre/pages/31870911
- **Revoke**: Bath's guide does not cover it. In Moodle the extension dialog accepts clearing the date, but I did not confirm that from docs.

Implications for FLS: the "override" (set a date) versus "extension" (move by a step) split matches spec 3. The "With selected..." bulk menu matches spec 8's framework. Record an optional reason on both. Show the reason in the list of overrides.

## 2. Canvas

- **Assign To** on the assignment edit page: add a card per student or section with its own due, available-from and until dates beneath "Everyone". A card is removed with the "X" at its top-left corner. https://infocanvas.upenn.edu/guides/canvas-for-facultystafftas/assignments-for-faculty-staff-tas/assigning-different-due-dates-and-availability-dates-for-students/ , https://www.usu.edu/teach/help-topics/canvas/variable-due-dates.php
- **Revoke semantics**: removing the card reverts the student to "Everyone" dates. This is the only revoke; there is no separate "revoke extension" action.
- **Danger**: Cal State Chico documents that adjusting one student's date in the wrong card can delete that student's grades; advice is to keep individual entries on their own line. Lesson: an edit to the per-learner date must never touch other learner data, and the action should state exactly what changes. https://support.csuchico.edu/TDClient/1984/Portal/KB/ArticleDet?ID=113756
- **Effective date display**: a "Due" column in the assignments list shows "Multiple Due Dates" when overrides exist, with the per-audience dates on hover or in a list view. https://it.umn.edu/node/151521 (search summary, not read in full)
- Extending "Until" alone does not stop the late flag (already in the landscape file).
- External tools may not see per-student dates (Ohio, proctoring). https://help.ohio.edu/TDClient/30/Portal/KB/ArticleDet?ID=1251

## 3. Open edX

Instructor Dashboard > Extensions section. Form: student email or username, graded subsection, new due date and time (typed as MM/DD/YYYY HH:MM, interpreted in UTC, so a user in another zone gets a surprise). The page asks the instructor to check the student, task and date before saving. Two views: all extensions for one student, and "List all students with due date extensions" for one subsection. https://help.edtech.ektu.kz/en/prepodavanie-v-open-edx/tekushee-upravlenie-kursom/grant-extensions

Implication: a UTC-only date input is the cautionary tale behind the idea's rule that dates name their time zone. A per-learner and per-item list of granted extensions is the audit view educators expect. Reset step not documented in what I fetched.

## 4. Blackboard

"Due date exceptions" are granted per student on a test or assignment. Students with an exception get a clock icon in the submission list. Edit or remove through the student's row menu ("Add or Edit Exceptions"). A separate course-wide accommodation exists beside per-item exceptions. https://help.blackboard.com/it/node/43736 , https://humber.ca/facultyblackboard/?p=22411 , https://humber.ca/facultyblackboard/knowledgebase/granting-exceptions-for-tests-and-assignments

Implication: an inline icon or badge on the row marks "this learner has a deadline that is not the default"; maps to the courses tab and `LearnerQuickView` summary. The edit-or-remove dialog is the same one used to add.

## 5. D2L Brightspace

"Special Access" lives under Course Admin > Availability Dates & Conditions > Manage Special Access > Add Users to Special Access. It is a per-user, per-item set of dates. Removal not confirmed. https://helpcenter.csp.edu/kb/article/24-accommodations-and-special-access-to-course-content-assignments/

Implication: screen placement is a course-level admin page rather than the learner's page, which is the very pattern the Canvas sentiment research says users dislike.

## 6. TalentLMS, Docebo, Schoox, Sakai-style systems

- **TalentLMS**: instructor opens the course, the user's row, edits the user's expiration date and saves. A "soft" time limit lets one user be extended without changing the course-wide limit. No bulk found. https://help.talentlms.com/hc/en-us/articles/9651407990172-How-to-change-the-expiration-date-of-a-course-for-specific-users (403, from search summary)
- **Docebo**: block or suspend an enrolment, but a certification expiry date still passes. Suspending is access control, not clock-stop. https://community.docebo.com/product-q-a-7/suspend-courses-12632
- **Schoox**: bulk due-date extension is a spreadsheet template (Courses_Mass_Assignments_Completions), with a "Send Notifications (Y/N)" column. Separate single-learner "Extend Due Date" where you enter an out-of-office period and all issued due dates shift by it. Only already-assigned items, not self-enrolled. https://support.schoox.com/hc/en-us/articles/40063684211223-Extending-Due-Dates-in-Bulk , https://sigmasupport.schoox.com/hc/en-us/articles/16663762658967
- **Moodle enrolment**: suspended enrolment is reactivated with a new "Enrolment ends" date, i.e. pause is emulated by moving the date (landscape file).

Implication: the Schoox "enter a period away" form is the nearest existing UX to pause with a planned resume date. FLS's pause stops the clock, which is genuinely ahead of these systems. The notification toggle on bulk is unusual; FLS's answers fix notification as always on, so do not copy it.

## 7. Patterns to take, by theme

Screen placement
- Per-item admin page (Canvas, D2L, Open edX) is the cited pain. Moodle's row-level menu on the learner list and Blackboard's row menu are the praised forms. FLS's plan (cohort panel, learner registrations panel, bulk action on learner table) matches the praised forms.
- Show state inline: a badge or icon on a row (Blackboard clock icon, Canvas "Multiple Due Dates") so staff see exceptions without opening anything.

Bulk flows
- "Select rows, With selected > Grant extension" (Moodle). Group filter then select-all for group-wide changes.
- Offered only when a due date exists; FLS equivalent is to hide or disable for registrations with no deadline and report them as skipped, not silently drop.
- Spreadsheet upload (Schoox) is out of scope.

Confirmation wording
- Documented references give little. The only explicit check is Open edX's "check that the student's name, task name, and date are correct before saving". Recommendation consistent with the idea: state the action, the count, and the resulting date, for example "Extend the deadline for 12 learners in <course> by 7 days. New due date 24 Dec 2026 17:00 SAST." Name the time zone.

Revoke semantics
- Canvas and Blackboard revoke by deleting the exception, which returns the learner to the default or cohort date. Neither keeps a revoked-record. Moodle overrides likewise are deleted.
- Revoking by deletion loses history, which is why FLS's answer (audit entry plus learner notice) is stronger than the references. An extension revoke should return the effective date to what it would have been without that extension, and the confirmation should show both dates.
- Learners already past the restored date become overdue on revoke: no reference warns of this. A confirmation line saying so is a gap worth filling.

Effective date display
- Moodle shows the extended due date in the submissions table; Canvas shows the label "Multiple Due Dates". Neither shows where the date came from. Moodle's override list shows the reason. For FLS, show effective date plus source (default, cohort, learner override, extension) and the reason.
- Late status after extension: Moodle accepts and marks late after the extended date; Canvas flags late unless the due date moves. FLS moves due and close together (settled).

Overrides versus extensions
- Moodle precedence (user beats group; several groups give the most lenient) is precedent for cohort-versus-learner overrides, but a FLS learner has one governing registration, so lenient-merge is not needed.
- Overrides not following base-date edits is a documented pain (Monash). Whether FLS follows is spec 1's call; the screen should show whether an override is "fixed" to avoid surprise.

Pause
- No reference has clock-stop pause on the educator side. Closest: Schoox "out of office period" shifting due dates, Moodle suspend plus new end date, Docebo suspend that does not stop expiry (a warning that "paused" must visibly stop the date).

## Sources

- https://docs.moodle.org/en/Assignment_overrides
- https://www.waikato.ac.nz/students/eresources/moodle/assignments/moodle-granting-assignment-extension
- https://teachinghub.bath.ac.uk/guide/add-student-extensions-for-assignments/
- https://www.monash.edu/learning-teaching/teachhq/moodle/assignment/how-to/extensions-and-resubmissions
- https://ucldata.atlassian.net/wiki/spaces/MoodleResourceCentre/pages/31870911
- https://infocanvas.upenn.edu/guides/canvas-for-facultystafftas/assignments-for-faculty-staff-tas/assigning-different-due-dates-and-availability-dates-for-students/
- https://www.usu.edu/teach/help-topics/canvas/variable-due-dates.php
- https://support.csuchico.edu/TDClient/1984/Portal/KB/ArticleDet?ID=113756
- https://it.umn.edu/node/151521
- https://help.ohio.edu/TDClient/30/Portal/KB/ArticleDet?ID=1251
- https://help.edtech.ektu.kz/en/prepodavanie-v-open-edx/tekushee-upravlenie-kursom/grant-extensions
- https://help.blackboard.com/it/node/43736
- https://humber.ca/facultyblackboard/?p=22411
- https://humber.ca/facultyblackboard/knowledgebase/granting-exceptions-for-tests-and-assignments
- https://helpcenter.csp.edu/kb/article/24-accommodations-and-special-access-to-course-content-assignments/
- https://help.talentlms.com/hc/en-us/articles/9651407990172-How-to-change-the-expiration-date-of-a-course-for-specific-users
- https://community.docebo.com/product-q-a-7/suspend-courses-12632
- https://support.schoox.com/hc/en-us/articles/40063684211223-Extending-Due-Dates-in-Bulk
- https://sigmasupport.schoox.com/hc/en-us/articles/16663762658967

status: ok
