# Research: best practices for staff managing learner deadlines

Spec `deadlines-6-educator-management`. This adds to `spec_dd/1. next/deadlines/research_deadlines_user_sentiment.md` (section b, g, implications 2, 3, 8, 14) and `research_lms_deadlines_landscape.md`. It does not repeat them.

Evidence limits: the web search tool returns summaries, not full pages. Vendor and university help pages are mostly "how to" guides, not design rationale. Items marked (inference) are design judgement from the sources, not a source's claim. Items already in the earlier research are only cross-referenced.

## Settled by `answers.md` (checked against the findings below)

- Reason optional for extend and pause. The sources agree with this for ordinary use (see 4).
- Two permissions (view, change). Consistent with Moodle's split: one grant capability for markers (see 3). Note the cost: one "change" permission covers set, extend, revoke, pause and resume, so a role cannot be given extend-only. Accept it and write it down.
- Revoke an extension: yes, per learner.

## 1. Extension semantics that staff screens must make obvious

1. **An extension has an upper and lower bound.** Moodle's extension rule is that the new date must be after the due date and on or before the final (cut-off) date if one is set. https://docs.moodle.org/dev/Assignment_Submission_Date_Extensions (page marked obsolete; the rule is also what the guides describe). Requirement: the extend form validates the new date against the current effective due date (must move it later) and returns 422 on failure, rather than silently accepting a shorter "extension". (inference for the 422; the bound is Moodle's.)
2. **Moodle keeps two things apart and users trip on it:** a "Grant extension" is a status note on the learner's row, while an override changes the date itself. A Moodle tracker report says the "due in 7 days" reminder ignored granted extensions because of this split. https://tracker-old.moodle.org/browse/MDL-85113 . Requirement: in FLS, set-override and extend must both show up in one "effective deadline" read, and the educator screen must show the effective date plus its source (policy, cohort override, learner override, extension). Show the source label next to every date. This agrees with spec 3's single-effective-deadline design; this spec should test that the panels read from it and never compute their own.
3. **Confirm what is replaced.** Open edX and LearnDash differ on whether extend adds to or replaces the end date (LearnDash replaces; see earlier research section b). Requirement: the extend form states the result ("Due 12 Mar 2027 17:00 SAST becomes 19 Mar 2027 17:00 SAST") and says which of "extend by N days" or "extend to date" it is. Pick one meaning for the bulk form. For many learners with different current dates, "extend by N days" gives a different result per learner and "extend to date" gives the same date, so the confirmation must state which. (inference)
4. **Revoke is the missing half in most LMSs' bulk tooling.** Moodle's guides describe granting in bulk from "With selected"; they describe removal only per row. Revoke exists in the idea per learner only; keep it that way, and make revoke restore the learner to the base deadline, not delete the learner's earlier overrides. (inference)

## 2. Bulk operations: patterns that change the requirements

Sources: Moodle bulk grant guide (select learners in View all submissions, "With selected", then Grant extension) https://sites.up.edu/moodle/?p=283 and https://www.waikato.ac.nz/students/eresources/moodle/assignments/moodle-granting-assignment-extension ; SAP Fiori "Processing multiple items" https://www.sap.com/design-system/fiori-design-web/v1-154/foundations/best-practices/global-patterns/messaging/processing-multiple-items ; bulk-action UX summaries https://www.saasui.design/blog/saas-bulk-actions-ux-patterns and https://www.nngroup.com/videos/bulk-actions-design-guidelines/ .

- Keep a visible selection count and state it in the confirmation: "Extend 37 learners in Course X by 7 days". Matches the idea.
- Report per-item outcomes: success, skipped (with a reason), failed. SAP treats success, failure and partial processing as three states, with a per-item summary for skipped items. Requirement: the result message after a bulk run lists skipped learners and why, never a blanket "done". The idea leaves the skipped-learner report open; this settles the form. Skip reasons the FLS screen will need: no registration for the course, learner paused (decide), learner's current run is complete, outside the educator's scope, extension would not move the date later.
- Decide failure rule up front: continue and report, or stop and roll back. Sources describe both. The idea says one audit entry per object inside the action's transaction plus one summary entry; I recommend continue-and-report for per-learner skips (validation) and a single transaction for the writes so a database error does not leave half applied. (inference)
- Retry only the failed subset: offer the skipped learners as a re-selectable list. Optional; flag as a later improvement, not a requirement. The project says don't build what is not requested.
- Undo: NN/g and SaaS guides recommend undo for reversible bulk actions. FLS answer: revoke per learner, not a bulk undo. The audit summary entry should hold the learner ids, so support can reverse a mistaken bulk run. (inference)
- Server-side check on every object, not just on the selection: matches the idea. Re-resolve the selected ids within the educator's scope on submit, since the selection can be stale or forged.

## 3. Permissions

- Moodle gates granting an extension behind one capability for markers (`mod/assign:grantextension`), separate from viewing and grading. https://docs.moodle.org/dev/Assignment_Submission_Date_Extensions . This supports the two-permission answer.
- Accommodation extensions are often owed to a learner as a right (disability services), and instructors are told not to refuse unilaterally. https://www.uvm.edu/accessibility-services/assignment-extension-accommodation-policy . Requirement for FLS: nothing forces a workflow here (approval flows are out of scope), but the audit entry should let an organisation show who granted what. Reasons are optional per `answers.md`; the field must still exist and show in the audit view, because accommodation records are where a reason is later demanded. Some institutions cap length (Charlotte: 24 to 72 hours for disability extensions https://accommodation.charlotte.edu/?p=4913 ). That belongs in spec 3's policy limits, which this spec only shows.
- Access control and audit together: Trinity College Dublin describes access controls plus audit trails as necessary to answer later questions about who could see and change student data. https://www.tcd.ie/disability/information-for-teaching-and-professional-staff/guidance-on-accessing-lens-in-sits/sharing-lens-with-teaching-staff/ . Deadline state (paused, extended with a reason) can reveal sensitive facts such as illness or accommodation. Requirement (inference): the read capability is also sensitive. The cohort_viewer sees dates and pause state, but the optional reason text should be shown only to holders of the change capability, or at least not in the learner-facing message. Decide this in the spec; the idea is silent.

## 4. Reason fields

Policy sources show institutions want a documented reason (earlier research, section b, TESU and Anaheim). Optional-reason is still right for a first build: a mandatory field becomes a dead "n/a" text. Practices that make an optional reason useful (inference):
- One free-text field, same name and place on extend, revoke, pause and resume.
- Stored on the audit entry and on the extension or pause record (spec 3's records), so it survives audit log retention changes.
- Bulk: one reason applies to all, and each per-object audit entry copies it.
- Do not put the reason in the learner's notification unless staff write it for the learner; staff comments often say "doctor's note" and similar. Offer the learner message as the same field only if the spec states it is shown to the learner, and label the field that way.

## 5. Audit trail

- OWASP: audit trails record who did what and when for add, modify and delete, are kept apart from security event logs, and high-value ones need integrity controls such as append-only tables. https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html and https://owasp.org/Top10/2021/A09_2021-Security_Logging_and_Monitoring_Failures/ . The sources I reached did not state before/after values explicitly.
- Canvas's course audit log is API-only and covers a limited set of events (archived community thread https://community.canvaslms.com/t5/Archived-Questions/ARCHIVED-View-Assignment-History/m-p/69778 ). Educators there cannot see who changed a due date. Requirement: show the history on the screen itself. Each deadline panel gets a small "history" of recent changes (actor, when, what, reason), or links into the audit log filtered by learner and course. This makes the audit trail useful to educators, not just compliance. Whether to build it depends on spec 11's filters; at minimum, the audit entry must carry course, learner and registration so spec 11's filters can find it.
- Record before and after values (old due date, new due date, old pause state) in the entry's detail. Without them a revoke or a pause cannot be understood later. (inference)
- Record the date in UTC and the display zone's name; do not store only a rendered string.
- Record actor as the educator, null for the system resume (matches the idea).
- A bulk run: summary entry carries the counts (requested, changed, skipped) and the ids with skip reason; per-object entries link to the summary by a shared run id (inference; it lets support find all rows of one run).

## 6. Time zones and end of day (additions only)

Earlier research already gives: show the zone beside every time, default to end of local day, test DST. Additions that change requirements:
- **Whose zone?** The educator, the learner and the site can differ. Moodle users read unlabelled times as UTC or their own zone, and where the site zone is forced learners forget the difference (earlier research, section g). Requirement: the form labels the zone it interprets input in (the site zone, per the idea), and the confirmation also shows the result in the learner's zone where the learner's zone is known and differs. (inference)
- **Date-only input.** Staff mostly think in days, so offer a date field plus a time field defaulting to end of day, not a free datetime. Canvas's bulk date tool originally changed dates and not times, and users asked for a time option (earlier research, section b). Both fields, with the time defaulting.
- **"End of day" on a DST change day** is a real time that may not be 23:59 in UTC arithmetic; compute it in the zone (build the datetime with the zone, then convert) rather than adding hours to midnight UTC. Test a date on which the site zone changes offset. (inference; the DST problem itself is in the earlier research.)
- **Extend by N days across DST:** add calendar days in the site zone so the local time stays the same, not 24-hour blocks. (inference)
- **Pause resume dates** are dates in the site zone; a system resume at midnight needs a defined moment (start of that day, site zone). State it.

## 7. Notifying the learner

- WebAssign's manual says it does not notify students automatically when an extension is granted. https://webassign.net/manual/instructor_guide/webassign/t_i_granting_extensions_for_multiple_students_or_assignments.htm . Moodle's guides describe the extension appearing as a status comment on the learner's page; I found no source for it emailing. https://warwick.ac.uk/services/digitallearning/support/guides/moodle-guides/mdl-98 . So learners often find out by looking, and the earlier research shows the "reminders ignore extensions" bug. FLS notifying by default is ahead of the field; keep it.
- Requirements (inference): the message states the old and new date with zone, says who it was changed by only if the organisation wants that (default: "your educator"), and links to the course. For a revoke, say the date returned to the earlier one and give the date. For pause and resume, say what happens to deadlines when resumed.
- In a bulk run, one message per learner, not one per object, and sent after the transaction commits (use `transaction.on_commit` in the services) so a rolled-back run does not email anyone. Check spec 3's services do this; this spec should test it for the bulk path because it is the one that can roll back across many learners.
- A learner who is also notified of a due date reminder (spec 5) must not get a reminder for the old date after an extension; spec 3 or 5 owns it, but this spec's bulk path must go through the same service so that the effect holds.

## 8. Cohort-wide changes versus learner overrides

- Canvas's Assign To: removing "Everyone" by mistake wiped access for others (earlier research). The cohort-wide equivalent here is editing a cohort's course registration deadlines. Requirement: before saving a cohort-wide change the screen states how many learners it affects and how many already have a learner override (those are unaffected). (inference; follows implication 4 of the earlier research on overrides that must follow or flag base edits.)
- A cohort-wide "extend" and a learner override should be listed separately: an educator must be able to see "this learner has their own date" on cohort detail without opening each learner. A column or badge on the learner table. This also tells the bulk run what it will skip or override.
- A cohort-wide extension applies to registrations that exist now; learners who join the cohort later get the cohort deadlines as they stand. State this on the form.

## 9. Pause and resume screens

Beyond earlier research section c (thin evidence):
- Show on the pause form what changes: the clock stops, deadlines shift by the pause length on resume (spec 3's rule), learner access continues or not (spec 3). State the rule in one sentence beside the button, using the project's words.
- Pausing an already-paused learner or resuming a learner who is not paused must be a visible no-op or a 422, not an error page; in bulk it is a skip with a reason. (Only extend is bulk in this spec, but the single action still needs it.)
- Show the planned resume date and who set it; allow editing it without a resume-and-pause cycle if spec 3's service allows it; otherwise do not add it.

## What this changes in the spec (summary)

1. Add a skipped-learner report with named reasons to bulk extend (section 2).
2. Show the date source label and the old to new result in every form and confirmation (1, 3).
3. Validate extend direction (must move later) with 422 (1).
4. Audit entries carry before/after values, course, learner, registration, reason, and a run id for bulk (5).
5. Decide that the optional reason is visible only to change-capability holders and is not copied into learner notifications unless written for the learner (3, 4, 7).
6. Notification after commit, one per learner, with zone-labelled old and new dates; revoke and resume messages specified (7).
7. Time handling: site zone label, date plus time fields, end of day computed in the zone, calendar-day extension across DST (6).
8. Cohort edit shows affected and already-overridden counts; learner table marks learners with their own overrides (8).
9. State plainly that one "change" permission means no extend-only role (Settled section).

## Sources

- https://docs.moodle.org/dev/Assignment_Submission_Date_Extensions
- https://sites.up.edu/moodle/?p=283
- https://www.waikato.ac.nz/students/eresources/moodle/assignments/moodle-granting-assignment-extension
- https://warwick.ac.uk/services/digitallearning/support/guides/moodle-guides/mdl-98
- https://tracker-old.moodle.org/browse/MDL-85113
- https://webassign.net/manual/instructor_guide/webassign/t_i_granting_extensions_for_multiple_students_or_assignments.htm
- https://community.canvaslms.com/t5/Archived-Questions/ARCHIVED-View-Assignment-History/m-p/69778
- https://www.sap.com/design-system/fiori-design-web/v1-154/foundations/best-practices/global-patterns/messaging/processing-multiple-items
- https://www.saasui.design/blog/saas-bulk-actions-ux-patterns
- https://www.nngroup.com/videos/bulk-actions-design-guidelines/
- https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html
- https://owasp.org/Top10/2021/A09_2021-Security_Logging_and_Monitoring_Failures/
- https://www.uvm.edu/accessibility-services/assignment-extension-accommodation-policy
- https://accommodation.charlotte.edu/?p=4913
- https://www.tcd.ie/disability/information-for-teaching-and-professional-staff/guidance-on-accessing-lens-in-sits/sharing-lens-with-teaching-staff/

status: ok
