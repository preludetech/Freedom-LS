# Reference implementations: staff grant one learner extra quiz attempts

Builds on spec 8's `research_reference_implementations.md` and `research_prior_art.md` (`spec_dd/3. done/2026-12-07_17:13_sacaa-compliance-assessment-controls-8-educator-attempt-status/`). Those covered the staff view (Moodle Grades report, Canvas Moderate tab, Open edX reset). This file covers the grant itself. Only what I read is stated as fact; the rest is marked unconfirmed. Mostly vendor and university help pages, no first-hand incident threads.

## Headline findings

1. Two data models exist. Moodle, Blackboard and D2L store a per-user override of the cap (replace the number). Canvas New Quizzes stores an additive "Additional Attempts" number per student. Cornerstone and Open edX/TalentLMS instead act on existing attempts (add a new attempt, reset, delete). None of those keep a grant ledger. Our "additive grant records with who, when, how many, reason" is closest to Canvas's additive number, plus Moodle's visible reason, plus an audit trail the references mostly lack.
2. Only Moodle shows a reason, and only as an optional note visible to teachers. Nothing I read makes the reason required.
3. I found no reference that documents interaction between an extra-attempt grant and a wait between attempts. Our "start now" box is new design.
4. Revocation exists in Blackboard (remove the exception) and, implicitly, Moodle (delete the override). Canvas, D2L: not documented in what I read.
5. No reference tells the learner a grant happened in the pages I read. The learner just sees the changed limit. That matches the user's answer.

## Per system

### Moodle (override replaces the cap)
- https://docs.moodle.org/en/Quiz_overrides (fetched)
- https://docs.moodle.org/503/en/Quiz_configuration (search summary)
- A user override sets "Attempts allowed" to a number. It replaces the quiz default; unset fields keep defaults. A user override beats group overrides; among several group overrides the most lenient wins.
- Optional "Reason for override", visible to teachers in the override list.
- Delay between attempts: the overrides page does not list it as an override field. Unconfirmed whether it is overridable; the docs I read are silent. If not, a learner in Moodle can get more attempts but still waits.
- Permissions, deletion and logging: the page does not cover them. Unconfirmed.
- Consequence: replace-style overrides need staff to know the current cap and type a new total. That is easy to get wrong (setting 3 when the cap is already 3 grants nothing). Additive avoids this, and is what the user chose.

### Canvas New Quizzes (additive number per student)
- https://cdil.bc.edu/resources/canvas/canvas-management/extra-time-attempts-new-quizzes/ (fetched)
- https://www.usu.edu/teach/help-topics/canvas/moderate-quiz (search summary)
- https://it.umn.edu/node/152376 (search summary)
- Quiz Build page, Moderate, per-student pencil icon, "Additional Attempts" number field (arrows) and extra time per attempt. Changes save automatically, per one guide. The panel also shows the base allowed attempts from the quiz settings. Scope is that quiz and that student only. Not available until the quiz is published. No bulk moderation in New Quizzes.
- A number, not a flag, and additive on the base cap. Setting it back to 0 appears to be the removal path, but no source I read says so. Unconfirmed.
- No reason field mentioned. No wait setting in New Quizzes to interact with. Mid-attempt behaviour: not documented in what I read.
- Prior research (spec 8) noted that reopening reopens the most recent attempt and keeps responses. That is a different model: reopen, not new attempt.

### Blackboard (per-user exception)
- https://help.blackboard.com/Learn/Instructor/Ultra/Tests_Pools_Surveys/Resolve_Issues_With_Tests (search summary only; the page redirects and the new URL showed nothing)
- https://edtechguides.mssm.edu/blackboard-echo360-guides/guides-for-course-builders-and-faculty/how-to-add-an-exception-on-a-test-for-time-multiple-attempts-or-alternate-date (search summary)
- https://www.tcd.ie/itservices/vle/staff-guides/assessment/exceptions-and-exemptions/ and https://desystemshelp.leeds.ac.uk/minerva-staff/assess-and-evaluate/gradebook/setting-exceptions-and-accommodations/ (search summary)
- Exceptions (Original: Test Availability Exceptions; Ultra: ellipsis menu, "Add or edit exceptions") override attempts, timer, auto-submit and availability dates for one user or group on one test. Removed with the X on the user's row (Original).
- Ultra also offers "clear attempt", which removes the submission from the Gradebook so the learner can retake. Exception and clear are two separate tools: one raises allowance, the other destroys a sitting. Our "no deleting sittings" scope matches the exception side.
- Some universities split a module-level "accommodation" from a per-test "exception" (Leeds). Out of scope for us (per-cohort and cross-quiz overrides are excluded).
- Exact attempt-field semantics (total versus extra): unconfirmed.

### Brightspace / D2L (special access)
- https://www.vanderbilt.edu/brightspace/quiz-faqs/ (search summary)
- https://carleton.ca/brightspace/instructors/special-access-in-quizzes-setting-up-quiz-overrides/ (search summary)
- https://www.pcc.edu/instructional-support/tools/d2lbrightspace/tutorials/adding-special-access-to-a-quiz/ (search summary)
- Restrictions tab, Special Access, "Add Users to Special Access". Tick "Override attempts allowed" and set a number, choose the user, save. That is override-the-cap, like Moodle. Some guides mention an optional condition so the extra attempt is earned only on reaching a score.
- A separate accommodations tool applies special access to all quizzes for a term.
- Removal of a user from special access, reason field, audit: not found.
- The official D2L documentation URL redirected to a community landing page, so I did not read it first-hand.

### Cornerstone (adds an attempt after exhaustion)
- https://help.csod.com/help/csod_0/Content/Content/Test_Engine/Review_Test/Adjust_User_Test_Attempts.htm (fetched)
- Admin > Catalog Management > Tests > Review > Adjust Test Attempts. "Add new attempt" appears only when the user has no attempts remaining. Admin may set a lockout period (days or months, default zero) before the retake. Only admins with permission to review the test can do it. Other actions: reset an attempt so the user can continue from the disruption point, or delete an attempt.
- This is the one reference with a grant and a wait together: the grant carries its own wait, default none. It supports the user's "start now" idea in spirit (grant and wait are decided at grant time), but it sets the wait, whereas ours ends an existing wait.
- Learner screens and audit trail: not described.

### Docebo (workaround only)
- https://community.docebo.com/product-q-a-7/restricting-new-test-attempts-until-instructor-approval-after-max-attempts-reached-14125 (fetched)
- A customer wants "attempts exhausted, instructor approves another attempt after a phone call". Instructors reset the test manually from the course Reports tab. Their stated pain is not knowing when a learner has hit the limit, not the grant itself. This is spec 8's flag, and supports pairing view with grant.

### TalentLMS and Open edX (reset, no grant)
- https://help.talentlms.com/hc/en-us/articles/360014659773-How-to-reset-user-progress-in-tests-and-surveys (search summary)
- https://docs.openedx.org/projects/edx-platform/en/ulmo/references/docstrings/lms/lms.djangoapps.instructor.html (from spec 8)
- TalentLMS: admins reset a user's test from Test reports; a pop-up can reset only not-passed or all completed attempts. The test settings carry a cap and a delay between attempts. I found no way to add one extra attempt. Reset is the workaround.
- Open edX: Student Admin resets attempts (3 of 3 back to 0 of 3) or deletes state; the reset is logged as a server event. No grant concept and no wait.
- Reset models lose history or the count, which is the drift complaint in spec 2's research. Not our model.

## Patterns

| Question | What the references do |
| --- | --- |
| Data model | Override of the cap (Moodle, Blackboard, D2L) or additive number (Canvas). Reset or add-attempt actions (Cornerstone, TalentLMS, Open edX). None documents a grant ledger. |
| Grain | Per user per quiz. Canvas, Moodle, Blackboard, D2L agree. Bulk and cross-quiz variants are separate tools (accommodations). |
| Reason | Optional in Moodle. Not seen elsewhere. None required. |
| Revocation | Blackboard: remove the exception. Moodle: delete the override (inferred). Others: not documented. Revoking an override mid-use is not discussed anywhere I read. |
| Wait between attempts | Not documented as interacting with grants, except Cornerstone's grant-time lockout. |
| Permissions | Cornerstone: only admins who may review the test. Others: not documented beyond "instructor". |
| Audit | Open edX logs reset events. Others: not documented. |
| Learner view | Not described. The learner sees the changed limit. No mention of a grant found. |

## What this means for the spec

1. Additive is the safer model: no "type the new total" mistake. Show staff the current allowance next to the number field (Canvas shows the base cap in the panel), for example "Allowed now: 3. After this grant: 4."
2. A required reason and an audit entry go beyond every reference. That is justified by the SACAA rules, so no reference wording applies; write our own.
3. Revocation while unused: nothing contradicts it. Define "unused" cleanly. With additive grants, a grant is used once completed sittings exceed the base cap plus earlier grants. Decide whether a revoke of one grant of several is allowed, and which grants a sitting consumes (oldest first). The references give no guidance, so this is our design. Revoke should be a new record or a marked state, not a deletion, so the audit trail keeps the original.
4. Cornerstone's "action appears only when attempts are exhausted" is one option. Our idea recommends the action whenever `max_attempts` is set. Granting ahead of exhaustion is harmless with an additive count, but it is worth deciding.
5. "Start now": no reference matches. Keep it a one-off at grant time that ends the wait for the next sitting only, and record it on the audit entry. Cornerstone shows grant plus wait can be set in one dialog.
6. No reference confirmed a learner notification. Learner sees only the raised count, as the user decided. The pain in Docebo's thread is staff finding exhausted learners, so keep spec 8's flag as the entry point to the grant.
7. Unverified, worth a direct look before quoting: whether Moodle overrides can change the delay between attempts; Canvas removal behaviour; Blackboard attempt-field semantics; D2L first-party docs; any audit event in Moodle or Canvas for overrides.

status: ok
