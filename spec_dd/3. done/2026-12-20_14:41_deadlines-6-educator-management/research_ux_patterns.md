# Research: UX patterns for staff deadline management

Topic `ux_patterns`, spec `deadlines-6-educator-management`. Question: common UX patterns for staff editing deadlines, granting and revoking extensions (single and bulk), and pausing and resuming a learner.

Sources: the idea and answers, `claude_plugins/fls-dev/skills/educator-interface/SKILL.md`, `claude_plugins/fls-dev/skills/panel-framework/SKILL.md` (the panel-framework plugin skills `actions-and-bulk-actions` and `dialogs-and-quick-view` were not found on disk; the FLS skill's examples stand in for them), the done bulk-action spec and its `research_ux_patterns.md`, and web search. Web evidence is thin where flagged. Nothing here changes spec 3's behaviour.

## 1. Settled by the project (apply, do not re-decide)

- **Placement beside the thing changed.** Extend, Pause, Resume and Revoke extension go in the Actions cell of each registration row (learner Courses tab / `LearnerRegistrationsPanel`). The cohort deadlines and cohort-wide extension go on `CohortCoursesPanel` rows. Per the Placement table, a Settings tab holds only actions with no home beside their object.
- **One current run gets the action.** Like Restart course, deadline actions appear only on the row of the registration `learner_for_course` resolves (the current run). Earlier runs and retired courses show none, and a row with no action has no actions cell. When two cohorts grant the same course, the other cohort's row offers none and the dialog names the cohort of the row clicked. This answers the "several registrations" open question for the single-learner screens. The Revoke extension and Extend dialogs should name the course and cohort.
- **Bulk action** reuses the selection bar: Extend deadline is a promoted or More action; More holds error-style actions after a divider. No bar button carries `btn-primary`, `btn-secondary` or `btn-error`. Selection scope, "Select all N" across pages, Clear, and running state are the framework's.
- **Confirm copy** is verb + count + noun ("Extend deadline for 4 learners?"). The body opens with the skip lines, then consequences. A confirm that would change nothing shows a warning callout "Nothing to change: all 3 selected learners will be skipped." and a run whose rows were all skipped reads "0 learners changed." plus "N learners already set up." with no names. Use `<c-panel-callout>`, never `<c-callout>`, in panel templates.
- **Denied experience**: 404 for organisation or instance scope, 403 with a message for a visible action no longer allowed, hidden controls otherwise. `cohort_viewer` sees values and pause state with no controls.
- **Validation**: HTMX 422 re-renders the form inside the modal with errors; selection is kept on error and cleared on success.
- **Toast** from `partials/messages.html` is the message; no extra framework error message.
- **Status and chip vocabulary**: learner-course rows already carry status and at-risk badges; a Paused badge is a new member of that family, not a new component.

## 2. External patterns

### 2.1 How established LMSs expose extensions

- **Moodle**: select rows in the submissions table, choose "Grant extension" from the "With selected" menu, a pop-up asks to confirm for all selected, and all selected share one new due date. Per-student feedback appears in the Status column as "Extension granted until: <date>". The option appears only if the assignment has a due date. Moodle distinguishes an extension (a note in Status; due date column unchanged) from an override (changes the Due date column).
  - Source guides: https://warwick.ac.uk/services/digitallearning/support/guides/moodle-guides/mdl-98 , https://www.waikato.ac.nz/students/eresources/moodle/assignments/moodle-granting-assignment-extension , https://www.monash.edu/learning-teaching/teachhq/moodle/assignment/how-to/extensions-and-resubmissions , https://docs.moodle.org/dev/Assignment_Submission_Date_Extensions , https://docs.moodle.org/en/Assignment_overrides
  - Gap in Moodle: bug MDL-39743 shows the bulk option offered to a user without the capability, who then hits an error only after submitting the form. https://tracker-old.moodle.org/browse/MDL-39743 . Lesson: hide or disable by capability up front and re-check on the server (the idea already requires both).
- **Canvas**: extension is an "Assign To" override on the assignment: pick a student (or several, or a section), give a due date and an "Until" (lock) date, and leave "Everyone Else" untouched. Users must set the Until date too or the student stays locked out. Staff find it tedious per assignment. https://answers.uillinois.edu/124843 , https://servicedesk.uwgb.edu/TDClient/33/Portal/KB/Article/1016/Canvas-Assigning-Alternate-Assignment-Due-Dates-to-Specific-Students , https://www.usu.edu/teach/help-topics/canvas/variable-due-dates.php
  - Lesson: FLS "one extension moves due and close dates together" removes the Canvas trap; the dialog should say so in one line and show both resulting dates.

### 2.2 "Extend by N days" versus "set a new date"

Moodle and Canvas both take an absolute new date. No source found compares the two. Common design practice (inference, not sourced) for the dialog:
- Offer both through a single control: a mode choice "Extend by" (a number and a unit of days) or "Until" (date and time). Default to one; "by N days" is quicker for the common case; "until" is unambiguous for a bulk run where learners have different current dates.
- For bulk over learners with different current due dates, "by N days" gives different results per learner, so the confirmation must say that ("each learner's due date moves 7 days later") and may show a first-few sample of old to new. "Until" gives everyone one date (Moodle's rule: all selected share one new date).
- Whichever the form takes, the stored result is a single effective date; the dialog previews it before submit.
- Open for the spec: whether to offer both modes or only "until a date". Spec 3's `extend_deadline` signature decides (check what it accepts).

### 2.3 Show original and effective dates

Moodle shows the extension in the Status cell, not the Due date column, and the student dashboard shows both original and extended dates (MDL-60957: https://tracker-old.moodle.org/browse/MDL-60957 ). No staff UI showing both side by side was found. Recommended pattern for FLS (design inference):
- Courses tab / registration row: the **effective** date as the main value, with a muted line "Extended from <original date>" (or "Extended by 7 days") and an "Extended" badge when an extension is active. The original is not hidden because staff need it to judge, and revoking returns to it.
- A row with no extension shows just the date. An overridden date (staff-set via spec 1 overrides) reads differently from an extension: "Set for this learner" versus "Extended"; keep Moodle's extension-versus-override distinction.
- A key-value list in the quick view or dialog: Original, Extension, Effective, for both due and close dates, since one extension moves both.
- Revoke extension confirm names the date it reverts to ("Due date returns to 3 March 2027, 17:00 SAST").

### 2.4 Time zones on date and time controls

Search results (no single authority): label the zone next to the control, never leave it blank, default to a zone the user recognises, store UTC and display in the chosen zone, and be wary of bare "UTC" or abbreviations that users misread.
- https://spark.genesys.com/latest/components/forms-and-inputs/time-zone-picker/usage-S6FN97Mo
- https://developer.dynatrace.com/design/components/forms/DateTimePicker/usage/
- https://docs.guidewire.com/jutro/documentation/10.3/date-time-zone
- https://smart-interface-design-patterns.com/articles/time-zone-selection-ux/
- https://www.w3.org/TR/timezone/

Applied to the idea ("dates name their time zone", "due time defaults to end of day in the site's time zone"):
- Fixed suffix or helper next to every date and time field: "Time zone: Africa/Johannesburg (SAST, UTC+2)", with the site's zone, not a picker, since policy says the site zone governs. Show the offset and a city or name, not only an abbreviation.
- A date-only field pre-fills the time as 23:59 (end of day) and says so ("due at end of day, 23:59 SAST"); a time field is editable.
- Display in tables as "3 Mar 2027, 23:59 SAST". Where the educator's own zone could differ from the site's, say whose zone is meant; do not silently convert.
- Native `<input type="date">` and `<input type="time">` carry no zone, so the label does the work; keep them as two fields.
- Watch the daylight-saving boundary: a time that does not exist or repeats on that date should be rejected or normalised with a message (422 in the dialog).

### 2.5 Confirmation copy for bulk changes

NN/g: confirm only serious or hard-to-undo actions, be specific, label buttons with outcomes, avoid a default "Yes". https://www.nngroup.com/articles/confirmation-dialog/ . The done bulk-action research has the fuller treatment (title with count, body consequences, affected-list, Cancel left of primary).

Applied, since an extension is reversible (revoke) and notifies learners, so the confirm earns its place mainly because **learners are emailed or notified**:
- Title: "Extend deadline for 4 learners?" with singular and plural handled.
- Body: what changes ("Due and close dates for <course> move to <date>, SAST"), what happens to whom ("4 learners will be notified"), and the skip lines ("2 are not registered for this course", "1 is paused"; see 2.6).
- Primary label repeats verb and count: "Extend 4 learners". Cancel is first in focus order.
- Optional reason field: optional per answers; label it "Reason (optional)" and say the learner sees it only if spec 3's notification includes it (check).
- Pause confirm names the effect ("The clock stops; due dates move later by the paused time" only if that is spec 3's rule) and the planned resume date if given.
- Revoke is a single-learner action (answers): confirm names what it reverts and that the learner is notified.

### 2.6 Reporting skipped items in a bulk run

Evidence: Moodle reports per student in the Status column; no documented skipped count. A SailPoint forum case is the anti-pattern: a bulk update silently covered only 50 of the selection yet showed success. https://developer.sailpoint.com/discuss/t/entitlements-select-all-bulk-update-applies-only-to-the-first-50-items-in-large-tenants/224235
Pattern (Gmail, Carbon, Polaris as cited in the done bulk research, lower confidence):
- Show the split before the run (confirm) and after it (toast or result): "3 learners extended. 2 skipped." with a reason per group, not only a total.
- The result states every reason group: "not registered for this course", "registration deactivated", "earlier run only", "already extended to a later date", "course paused", "no deadline set", "no permission". Names are listed only if few; otherwise a count per reason, matching the existing "N learners already set up." convention.
- A zero-change run says "0 learners changed." and does not claim success.
- A run where everything was skipped should not write per-object audit entries, but the summary entry still records the attempt and counts (idea: one summary entry with per-object detail).
- Keep the selection on partial failure only if it helps retry; the framework clears on success.
- A learner skipped for permission is a server-side check per object; the confirm should not leak names of learners the viewer cannot see.
- For a long run, the selection bar's "<Label> is running..." state already exists.

### 2.7 Pause and resume: badge, resume date, controls

Evidence from other products:
- Flight Schedule Pro: list status "Enrolled: Paused", a "Training Paused" badge on the active pause, resume by setting an end date; days paused are computed. https://support.flightschedulepro.com/en/articles/14667379-managing-student-enrollment-pauses
- Oracle Student Management: pause has a planned end and an actual resume that can be earlier. https://docs.oracle.com/en/cloud/saas/student-management/fausm/pause-and-resume-student-programs.html
- Arist distinguishes who paused: learner or admin. https://arist.helpcenter.io/content/managing-enrollments
- Docebo "suspended" use cases show admins asking for pause with due dates held. https://community.docebo.com/product-q-a-7/suspended-status-use-cases-2312

Applied:
- **Badge**: a neutral or warning-toned "Paused" badge in the registration Status cell beside the existing status and at-risk badges, with the resume date as muted secondary text ("Resumes 14 Jan 2027") or "Paused by educator" versus "Paused by learner" once spec 4 lands. The idea says learner pause is spec 4; the badge copy should leave room for it.
- **Pause dialog**: a single optional date field "Planned resume date (optional)" with the time-zone note; helper text "If left empty the course stays paused until you resume it". Reject a past date with a 422. Optional reason.
- **Resume**: a one-click action with a light confirm (not destructive); an early resume before the planned date is normal (Oracle). When resuming on the planned date by the system, audit shows a null actor (idea) and the History table should render that as "System", not blank.
- **Single action toggles**: a row shows Pause when running and Resume when paused, never both; the action name names its object ("Pause course" in the dialog title with course and cohort).
- **While paused**: the effective deadline cell should say the clock is stopped rather than show a date that looks live ("Due date paused"), then show the shifted date after resume. Whether the shifted date shows in advance depends on spec 3's model; check before deciding.
- **Extend while paused**: a conflict for the spec to rule on (allowed, blocked with message, or skipped in bulk with a reason). Safer default: skipped with a stated reason, and a disabled control with explanation on the row (disabled with explanation beats hidden for a visible-but-unavailable state, per the done bulk research; but the FLS panel rule is hidden controls for lack of permission, a disabled state for a state-based block).
- **Read-only viewer** (`cohort_viewer`) sees the badge and the resume date and nothing else.

### 2.8 Editing deadlines (overrides) at cohort and learner level

- Inheritance rows: the project has a settled pattern for values that inherit from above: label, "Default: <value> (<source>)", and "Current setting:" with a control whose first choice is "Use default" (`Skill(fls-dev:educator-interface)`, Settings pages). Reuse it for the cohort-registration and learner overrides in the dialog: show the course's default deadline as the Default line, with the source ("Course policy", "Cohort"), and let "Use default" clear the override. No Override or Use-default button, no explanatory paragraph.
- Edit in a dialog from the row; Save in the dialog footer; errors re-render inside it with 422; changing a date affects learners, so say how many ("Applies to the 23 learners in this cohort who have no individual override") and surface learners whose own override wins ("4 have their own deadlines and are unchanged"). This is the same skip-line idea as bulk.
- A cohort-wide extension is a bulk run in effect: reuse the confirm and skip-line copy, with the count of learners, and one summary audit entry.
- Show the policy in force and its limits read-only (idea): a muted key-value list "Policy: ... Maximum extension: ... (change in the Django admin)", no link when the viewer cannot open the admin.

## 3. Where the learner's per-item deadlines go (idea's open question)

Common pattern is a disclosure under the course row rather than a new column per item. Recommended: the Courses tab row shows the course-level effective due date and the status badges; per-item deadlines sit in the learner course page (child rows or a panel), which is the record page for one learner on one course, and the quick view shows a compact "Due <date> / Paused until <date>" line. This avoids colliding with `educator-interface-10-reporting-dashboards`, which owns the Courses-tab drill-down. The educator-interface skill's rule that the Courses panel is one table with one row per run and nothing after it argues against adding a second panel beneath it.

## 4. Decisions the spec needs (surfaced by this research)

1. Extend dialog: "by N days", "until a date", or both; and bulk wording when learners' current dates differ.
2. Wording and reason groups for skipped learners (list in 2.6) and which of them the framework's skip lines already cover.
3. Behaviour of Extend on a paused registration, and of Pause on a registration with no deadlines.
4. Row display: effective date plus "Extended from" line, versus a dedicated original/effective pair; Paused badge copy and resume date placement.
5. Whether the time zone shown is only the site's, or also the educator's own when different.
6. Whether Pause and Extend reasons reach the learner's notification.
7. Where the Revoke extension control sits (row action beside Extend, shown only when an extension is active) and whether it exists in bulk (answers say per learner only, so no).
8. Whether a cohort-wide extension is a row action on `CohortCoursesPanel` or a bulk action over the cohort's learners (idea settles both: the cohort-wide row action and bulk on the cohort Learners tab; confirm they share one confirm template).

## References

- https://www.nngroup.com/articles/confirmation-dialog/
- https://warwick.ac.uk/services/digitallearning/support/guides/moodle-guides/mdl-98
- https://www.waikato.ac.nz/students/eresources/moodle/assignments/moodle-granting-assignment-extension
- https://www.monash.edu/learning-teaching/teachhq/moodle/assignment/how-to/extensions-and-resubmissions
- https://docs.moodle.org/dev/Assignment_Submission_Date_Extensions
- https://docs.moodle.org/en/Assignment_overrides
- https://tracker-old.moodle.org/browse/MDL-39743
- https://tracker-old.moodle.org/browse/MDL-60957
- https://answers.uillinois.edu/124843
- https://servicedesk.uwgb.edu/TDClient/33/Portal/KB/Article/1016/Canvas-Assigning-Alternate-Assignment-Due-Dates-to-Specific-Students
- https://www.usu.edu/teach/help-topics/canvas/variable-due-dates.php
- https://spark.genesys.com/latest/components/forms-and-inputs/time-zone-picker/usage-S6FN97Mo
- https://developer.dynatrace.com/design/components/forms/DateTimePicker/usage/
- https://docs.guidewire.com/jutro/documentation/10.3/date-time-zone
- https://smart-interface-design-patterns.com/articles/time-zone-selection-ux/
- https://www.w3.org/TR/timezone/
- https://support.flightschedulepro.com/en/articles/14667379-managing-student-enrollment-pauses
- https://docs.oracle.com/en/cloud/saas/student-management/fausm/pause-and-resume-student-programs.html
- https://arist.helpcenter.io/content/managing-enrollments
- https://community.docebo.com/product-q-a-7/suspended-status-use-cases-2312
- https://developer.sailpoint.com/discuss/t/entitlements-select-all-bulk-update-applies-only-to-the-first-50-items-in-large-tenants/224235
- Project: `spec_dd/3. done/2026-11-11_06:57_design_educator-interface-bulk-action/research_ux_patterns.md` and `1. spec.md`; `claude_plugins/fls-dev/skills/educator-interface/SKILL.md`; `claude_plugins/fls-dev/skills/panel-framework/SKILL.md`

status: ok · reason: project rules read; panel-framework plugin skills not found on disk so FLS's own panel-framework skill and the done bulk spec were used; external evidence thin on extend-by-N versus new date and on original-versus-effective staff display (flagged as inference)
