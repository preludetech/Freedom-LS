# Prior art: deactivated learner self-registration

No earlier spec, idea, bug file or QA report in `spec_dd/` treats the self-registration reactivation as a defect. Every mention records it as accepted behaviour. This idea is the first to reverse it.

## Here

### 1. `learners-associated-with-organisations` (done, 2026-08-23): why `ensure_learner` reactivates

Path: `spec_dd/3. done/2026-08-23_17:20_learners-associated-with-organisations/1. spec.md`, sections 4, 4.1, 7.4 and test list item 11.

- `ensure_learner` was introduced here as an idempotent helper built on `Learner._base_manager.update_or_create(..., defaults={"is_active": True})`.
- The stated reason (section 4): "it reactivates a row that was previously removed: a fresh enrolment is a live signal of re-association." The code docstring in `freedom_ls/learner_management/utils.py` repeats it.
- Technical reason, section 7.4: reactivating makes the admin round-trip produce one row. Inserting a second row would violate the `unique_learner_per_organisation` constraint. `update_or_create` expresses create-or-reactivate in one call.
- Section 7.4 knew the consequence and accepted it. "A self-service registration on the default organisation silently un-removes them. That is correct, since they are studying again, but it is worth a line in the model docstring."
- At that point "deactivated" meant "removed" through the admin only. There was no educator-facing deactivate action and no staff-decision semantics.
- The spec said `ensure_learner` has exactly two callers: `initiate_course_access` (self-registration on the default organisation) and `LearnerFactory`. Section 4.2 makes the factory delegate to it, and section 9 calls its idempotence load-bearing for tests. The factory callers, QA seed commands and `create_demo_data` therefore depend on the reactivating behaviour.
- The spec's section 4 line "removed learner is written directly, not through `ensure_learner`, since `is_active=False` is exactly what it will not produce" shows the helper was designed to produce only active rows.
- Test 11: `ensure_learner` reactivates a removed learner. This test will need to change or be replaced.

### 2. `educator-interface-7-learner-administration` (done, 2026-10-20): the first educator Deactivate and Reactivate

Path: `spec_dd/3. done/2026-10-20_13:37_educator-interface-7-learner-administration/`.

- `1. spec.md`, decision 10: "Self-registration can still undo a deactivation or unregistration on the site's default organisation (`learner_interface/views.py:889-905`). No behaviour change; the confirmations say so." The decision was to document it, not fix it.
- The same spec's dialog copy table (line 360) says "On the default organisation, self-registering for an open course reactivates them." The plan (line 637) wires this to an `on_default_organisation` flag.
- `3. frontend_qa.md` step 6 checks that the Deactivate dialog does say it.
- The sentence in `docs/product/educator-interface.md` line 62 states the same. The idea's "reads as affecting only that one course" complaint concerns this copy.
- The reason it was left alone is not recorded. The inference is that it was inherited from section 7.4 above and judged out of scope. This spec's decision list is the only place the trade-off was named.

### 3. `educator-interface-13-staff-roles` (done, 2026-11-13): why `get_or_create_staff_member` does not reactivate

Path: `spec_dd/3. done/2026-11-13_08:06_educator-interface-13-staff-roles/2. plan.md` (lines 57, 368 to 404, 471) and `qa_report.md` (2.4, 4.6, 9.1).

- `ensure_staff_member` was already the "get-or-create, never reactivates" helper. The plan refactors it into `get_or_create_staff_member(user, organisation, *, is_active=True) -> (row, created)`, with `ensure_staff_member` as a thin wrapper.
- Docstring reason, in `freedom_ls/learner_management/utils.py`: a deactivated staff member "stays deactivated until someone explicitly reactivates them, so a fresh grant cannot silently undo that decision." `is_active` applies only to a row created there.
- The caller is `role_assignment.py:292`. A role grant on an inactive staff member is refused with `RefusalReason.INACTIVE_STAFF_MEMBER` and the dialog points the user at "Reactivate staff member". The refusal is 422 ("is an inactive staff member here. Use Reactivate staff member instead."). QA 2.4 passed, and QA 4.6 and 9.1 confirm the explicit Reactivate path.
- The test `test_utils.py` has "reports creation once and never reactivates".
- Staff reactivation is therefore a separate, explicit staff action by design. This is the pattern the idea names as the model to follow. It is also the only precedent in the codebase for refuse-and-point-at-Reactivate (a 422 with a pointer) rather than silently reactivating.

### 4. Other mentions that depend on the behaviour

- `spec_dd/3. done/2026-11-21_20:19_multi-step-course-applications-1-review-states/research_codebase.md` line 263: the audit-log README says the log "records staff actions only" and `self_register` writes `learner.reactivated` and `registration.reactivated` as the system only when it undoes something. This is the "system reactivation" the idea objects to. The audit-log doc (`docs/user_manual/reference/about-audit-log-entries.md` lines 49, 83 and 99) documents "Self-registered for" as a reason for Learner reactivated, and "(self-registered)" on course registration reactivated. These need editing.
- `spec_dd/3. done/2026-11-16_17:30_referral-attribution-over-time/3. frontend_qa.md` Test 5 step 4: deactivate a learner's registration (not the Learner), self-register again, and expect the registration active again with one conversion. This is about registration deactivation, which the idea's "never adds a registration under one" does not obviously cover. The spec should decide whether a staff-deactivated registration may be self-reactivated while the Learner is active. If it may not, this QA flow changes.
- `spec_dd/3. done/2026-10-23_20:02_corporate-job-course-recommendations-2-registration-rules/1. spec.md` line 366: rules never take over an existing staff-made or self-registered row, active or inactive. A registration touched by staff or by the learner is detached from the rule. It is consistent with the idea.
- `spec_dd/3. done/2026-11-06_14:22_apis-for-lead-monitoring-4-registrations-and-interest/qa_report.md` line 99: a self-registration on a course with no organisation goes through the default organisation, creating a separate row from the learner's row in another organisation. This is relevant to the answered question that deactivation is per organisation. A learner deactivated in one organisation but active in another gets the registration through the active one.
- Callers waiting on `ensure_learner` as it is now: `multi-step-course-applications-3-approval-outcome/idea.md` (lines 37, 58, 79) and `multi-step-course-applications-10-intake-courses/idea.md` (lines 62, 104), plus `multi-step-course-applications/research_review_foundations.md` (lines 166 to 191, 509, 549, 593). Approval would register an applicant through `ensure_learner` or `add_learner`. If `ensure_learner` stops reactivating, an approved applicant who staff deactivated earlier stays deactivated, which is a decision for those specs. `add_learner` is the staff path and keeps reactivating. Also `corporate-job-course-recommendations/research_fls_backends_and_toggles.md` line 116 and `research_fls_user_attributes_and_registrations.md` lines 16, 47, 102, 173 plan rule-engine auto-registration through `ensure_learner`, with the self-registration gate `get_course_access_backend().get_access(...).can_self_register`. An auto-registration rule must not reactivate a deactivated learner either, so the same fix helps.
- `spec_dd/1. next/educator-interface-full-polish/comparable-systems-learner-management.md` line 161: "Today `ensure_learner` only reactivates on self-registration." This was written before the Reactivate action existed, and it treats the missing staff-side Reactivate as the gap. It is background that the Reactivate action later closed.
- `docs/product/educator-interface.md` line 62 and the deactivate dialog (`educator_interface/modal/deactivate_learner_confirmation.html`) say self-registration reactivates. The user manual page `docs/user_manual/educator/deactivate-a-learner.md` line 82 covers registration deactivation. Edit all of these.

### 5. Current code: `self_register`

`freedom_ls/learner_management/learner_actions.py` line 361: it reads the existing row, calls `ensure_learner`, writes `learner.reactivated` with `actor=None` and `details={"self_service": True}` when the row was inactive, then calls `_ensure_registration(self_registered=True)`. A refusal needs to go before `ensure_learner`, probably as a new error next to `CourseNotOpenError`. It must be raised before `transaction.atomic()` writes anything.

### Summary of the decisions

| System | Decision | Reason |
|---|---|---|
| `ensure_learner` | Reactivates on self-registration | A fresh enrolment signals re-association. One row per learner and organisation, so reactivating avoids a unique-constraint clash. |
| Educator-interface-7 | Left it, documented it | No behaviour change was in scope. The dialog tells staff. |
| `get_or_create_staff_member` | Never reactivates | A fresh grant must not silently undo a staff decision. Reactivation is an explicit action. |

No prior spec rejected the idea's fix, and none considered it.

## Elsewhere

Evidence is thin. No Moodle tracker issue turned up for "suspended user re-enrols themselves", and none is claimed here. What I found:

- Moodle documents suspension as keeping the user's data while stopping access to the course, and enrolment status as a per-enrolment-record status that a teacher changes. Docs: https://docs.moodle.org/en/Unenrolment and https://docs.moodle.org/500/en/Unenrolment. The docs do not say that a self-enrolment click clears a suspension.
- A moodle.org forum thread reports learners who self-enrolled and then showed as suspended. The reply suggests an automated process (a Moodle Workplace dynamic rule) that suspends users, and it isn't resolved: https://moodle.org/mod/forum/discuss.php?d=473660. It shows the reverse concern: automation and self-service fighting over an enrolment status.
- Inference from Moodle's design (not confirmed by a source): the enrolment plugin's self-enrol path checks for an existing enrolment before adding one, so a suspended enrolment blocks the self-enrol instance rather than being overwritten. FLS can follow the same principle.

I did not search Canvas, Open edX, TalentLMS or Docebo for this. The existing `educator-interface-full-polish/comparable-systems-learner-management.md` covers those systems for deactivate and reactivate in general and does not discuss self-registration.

Sources:
- https://docs.moodle.org/en/Unenrolment
- https://docs.moodle.org/500/en/Unenrolment
- https://moodle.org/mod/forum/discuss.php?d=473660

status: ok
