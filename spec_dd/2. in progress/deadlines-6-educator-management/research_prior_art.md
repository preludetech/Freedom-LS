# Prior art: deadlines-6-educator-management

Question: what has already been tried for educator deadline management, here or elsewhere, and what happened? In-repo paths are relative to the repo root; "spec N" is the Deadlines effort numbering. Web terms keep the originating system's names. Written from reading the done specs, QA reports and research files; no code was run.

## 1. In this repo

### 1.1 What spec 3 built for staff, and what it left for this spec

`spec_dd/3. done/2026-11-15_13:44_deadlines-3-extensions-and-pause/1. spec.md` (merged):

- Staff got extension and pause only in the Django admin, as detail-page actions on `CourseProgressAdmin` (`pause_view`, `resume_view`, `extend_view`, forms `PauseCourseForm`, `ResumeCourseForm`, `ExtendDeadlineForm`).
- The services in `freedom_ls/deadlines/actions.py` are "the only writers" (Decision 13): `pause_course`, `resume_course`, `announce_planned_resume`, `extend_deadline`. Each runs in `transaction.atomic()`, locks the record, writes the audit entry, defers the webhook and notification to `on_commit`. Spec 3 names spec 6 as a caller. This spec's idea already relies on this.
- Spec 3's out-of-scope line hands this spec three things: "Educator-interface screens, bulk extension across learners, revoking an extension (spec 6)."
- Extensions and pauses attach to the `CourseProgress` record, not to a cohort registration (Decision 12). **Consequence:** there is no cohort-level extension record. "Extend for the whole cohort" can only fan out as one `extend_deadline` call per member's `CourseProgress`. Spec 3's answers.md already says "Bulk across learners stays in spec 6", and spec 3's `answers.md` question 3 fixed the single-learner shapes: one item, the time limit, or "whole course" (every unmet deadline plus the time limit).
- Extensions stack by addition and are stored as rows (`DeadlineExtension`, `days` 1 to 3650). Nothing in spec 3 deletes or reverses one. The admin shows them in a read-only inline. **Revocation is therefore new design**: delete the row, or add a state, or add a reversing row. Spec 3's own prior-art research (`research_prior_art.md`, section 4.6, citing the Canvas "Assign To" pitfalls) advised: "Deleting an EXTENSION record from the admin must be treated as an undo (the date drops back), and the admin must make that obvious."
- Learner notification categories exist: `course.paused`, `course.resumed`, `deadline.extended`. The notification message text for `deadline.extended` is built for a grant ("extended ... to <date>" or "moved ... by N days"). There is no revoke wording, and spec 3 says "this spec raises them and adds no category of its own" only for this spec's idea. The answers.md for this spec now says a revoke is "announced to the learner like the others", so reuse of `deadline.extended` with a different summary, or a new code, is a decision the spec must take.
- Audit codes exist: `course.paused`, `course.resumed`, `deadline.extended`, in a "Course progress" group, with `describe` renderers and glossary nouns/verbs (`deadline`; `paused`, `resumed`, `extended`). A revoke needs a new verb (for example `revoked`) in the glossary's "Changes" section first, because `audit_log/tests/test_vocabulary.py` rejects codes outside it. (The `api_key.revoked` code already exists, so the verb `revoked` is in the vocabulary; the noun `deadline` is the thing to check.)
- Spec 3's reason is staff-only (Decision 10): "No payload, notification or learner copy carries it." This matches answers.md here (reason optional, still not shown to the learner).
- The admin forms require a reason ("Give a reason."). This spec's answers.md makes it optional. The services accept a `reason` argument; check whether `pause_course`/`extend_deadline` refuse an empty reason (spec 3 lists "a reason longer than `REASON_LENGTH`" as the refusal, not an empty one, so likely fine, but the admin form is what requires it).

### 1.2 Spec 3 QA: bugs on the staff surfaces this spec reproduces in the educator interface

`.../deadlines-3-extensions-and-pause/qa_report.md` (27 tests, 4 bugs; B1 to B4 all fixed, one order-dependent audit test flake left, later fixed by `2026-12-17_04:27_audit-log-describe-test-flake`):

- **B1** "Paused since" printed in UTC instead of the site zone. Fix: convert the stored UTC instant before formatting. **Lesson for this spec:** the idea's "dates name their time zone" rule is exactly this. Every panel that shows `started_at`, `ended_at`, `due_at` must go through the site-zone formatter, not format the raw DB value.
- **B3** A planned resume date was shown as "18 Nov, 00:00". The planned resume is a date, not an instant. Fix: the access decision carries `planned_resume_on` (a `date`) and pages format it as a date. **Lesson:** the educator panels must also show it as a date.
- **B4** "(+1 days)" was not pluralised; fixed with the shared `days_text` helper. Reuse it.
- **B2** Admin forms rendered unstyled inputs: not relevant to the educator interface, which uses FLS components.
- General notes worth carrying over (these were observed and not fixed, so they are candidate defects to avoid):
  - The pause form re-rendered after "This course is already paused." kept the stale intro "<learner> can open this course now."
  - The extend form with 3651 days showed a misleading extra "Give either days or a date." beside the range error.
  - The extend item picker labels carried content file paths and were not in course order (reused override picker).
  - The Course pauses "started by" filter listed every user on the site.
  - The educator audit log's "Course paused" detail read "Until 2026-11-16" in ISO form. This is the audit vocabulary bug the idea's brief asks about: the `describe` renderer for `course.paused` formats a date in ISO. The educator panels and the log should show the same human date.
  - Resume rounds a pause "a minute past whole days" up to the next day (test 4 read 3 days not 2). A confirmation in the educator UI that states "moves deadlines by N days" should use the same `paused_days` helper so the preview matches the result.
  - Re-running the QA seed logs the superuser out of the admin.
- Admin tests passed for view-only staff: "View-only staff see no action buttons; pause, resume and extend URLs return 403" (test 12). The educator interface needs the same plus its own denied experience.

### 1.3 Spec 4 (learner self-pause, merged 2026-12-15) and spec 5 (reminders, merged 2026-12-15)

- Spec 4 QA (`.../deadlines-4-learner-self-pause/qa_report.md`): all pass, no bugs. Relevant facts:
  - A staff pause counts toward the learner's `max_pauses` (Test 7: "The earlier staff pause counted ... a staff pause from the shell still succeeded"). Staff are never limited by policy.
  - A staff-paused learner sees "Paused by your educator." with no Resume button, and a learner-side resume POST is refused (422 "Only they can resume it."). So a staff pause must be marked as staff-started (`started_by` not the learner) and a staff resume is the only way out.
  - Spec 4's `research_known_complaints.md` line 91: "Admin visibility. ... spec 6 should surface paused learners." Staff must see the self-pause reason (spec 4 required a learner reason, labelled staff-visible). So the learner's pause panel here should show who paused, the reason, and the planned resume date.
  - The service signatures were not changed by spec 4 (its research said not to), so spec 6 can still call them as spec 3 defined.
- Spec 5 (`.../deadlines-5-reminders/1. spec.md`, Decision 4): "The due instant is part of the key, so a moved deadline re-arms itself ... A due instant that returns to an earlier value (a revoked extension) stays quiet." Its `research_codebase.md` section 10 says: "a revoked extension moves `due_at` back, which re-arms or re-fires reminders keyed on `due_at`; this should be a conscious statement in the spec." **Already settled by spec 5: revoking an extension does not re-fire a reminder.** This spec should state that revocation is quiet for reminders, and say whether a `missed` reminder already claimed stays claimed (it does: rows are never deleted).

### 1.4 Spec 8 bulk operations (merged 2026-11-01) and its design follow-up

`educator-interface-8-bulk-operations/1. spec.md`, `qa_report.md`; `design_educator-interface-bulk-action/qa_report.md`.

What was built that this spec plugs into:

- `BulkAction` contract in `panel_framework/bulk_actions.py`: `classify_all` (read-only, fixed query count), `apply` (one object, own `transaction.atomic()`), `BulkOutcome` (`changed`, `skipped`, `failed` plus a reason), `BulkResult`, `form_class` for a picker shown above the confirmation, `confirmation_wording`, `expected_count` (stale selection gives 422 "The selection changed since you opened this."), "select all N matching" (`all_matching`, with `excluded` keys), `max_rows` 500 inline, `BULK_BACKGROUND_THRESHOLD` 250 for a background run with a polled result modal and a `bulk_action.finished` notification.
- Decision 5: bulk actions are gated by the single action's capability, not by a bulk capability; each object is checked; a `cohort_admin` gets bulk actions within their cohorts; a partly permitted selection runs on the permitted objects and the rest are skipped under their own reason. This is the model for "a server-side permission check on every object" in the idea.
- Decision 7: each object goes through the same service as the single action, so side effects (webhooks, notifications) fire once per object. For extend this means one learner notification per learner, which is right, and one webhook per learner.
- **Cohort learners tab was explicitly out of scope** ("Bulk actions on the cohort's learners tab (`CohortLearnersPanel`) and on the members section"). `docs/product` still lists that under Limits (`educator-interface-12-docs-and-polish/research_codebase.md`). The idea here asks for bulk extend "also offered on a cohort's learners tab", so this spec adds the first bulk actions to that panel. Today `CohortLearnersPanel` (`educator_interface/panels/cohort/data_table_panels.py:54`) has no bulk action registry entry; `cohort/config.py:94` has `get_bulk_actions`, which belongs to the cohort list. Refactor spec 6's UX research (`educator-interface-refactor-6-cohort/research_ux_patterns.md:30`) warned that the bulk registry is populated on import: a new `bulk_actions.py` module that is not imported at startup makes the buttons vanish or the POST 404. Test that the extend button appears on both tables.
- Spec 8 QA (59 tests, 1 desktop failure): B1 was JavaScript-off bulk action answering with a redirect plus toast rather than a result page. Resolved in favour of the redirect (so Back and refresh cannot re-run the action), and the spec, QA plan and no-JS test were updated. **Lesson:** a bulk extend with JS off redirects with a flash; it must not be a re-runnable POST, because an extension stacks, so a repeated POST would add days twice. This matters more for extend than for deactivate (which is idempotent). Spec 8 QA test 9.2 covers double submission for imports; there is no equivalent for a stacking action yet.
- Bulk-action design QA (`design_educator-interface-bulk-action/qa_report.md`): one UNRESOLVED bug, the JS-off "More actions" `<details>` panel overflowing the viewport at 375px (fix attempt reverted after it crushed the panel at `md`). Notes: at 375px the wrapped selection bar is about 305px tall and covers about 40% of the viewport while scrolling. Adding another bulk button ("Extend deadline") to a bar that already wraps makes both worse; put it inside "More actions" or the buttons list deliberately and re-check at 375 and 768.
- The confirmation sentence shape is "<Verb> N learners ... M are ... and will be skipped.", with the result in the past tense one sentence per skip reason, and Confirm disabled when nothing would change. Spec 8 QA §7 noted wording drift against the plan ("1 is inactive"). The idea's "a confirmation stating what will happen to how many" fits this directly.
- Learner-table per-row menus do not exist; learners rows use Quick view (design QA 8.2). `LearnerQuickView` is the place for the compact due/paused summary.

### 1.5 Audit log: what exists, and the bulk-audit gap

`educator-interface-11-audit-log/1. spec.md` (merged) and `design_educator_interface_audit_log`:

- Spec 11 Decision 3: "A bulk run writes a normal entry per changed object and one summary entry, all sharing a `run_id`" (`record_run_summary`, code `bulk_action.completed`, summary row with the per-object entries folded under "Show N entries"; per-object entries show on the learner History tab and not in the organisation log). It also puts an optional reason input in the bulk confirmation.
- **That was not built for bulk runs.** `spec_dd/1. next/bulk-run-audit-summary/idea.md` (filed from `extract_panels_framework-3-standalone-backend/qa_report.md`, closed there as WONTFIX): "A bulk action ... writes one audit-log entry per changed object and nothing else ... `record_run_summary` exists, but only the `qa_create_audit_log_history` seed command calls it." Its proposed fix (an `after_run(run, result)` hook on `RecordedBulkAction`, a `run_id` threaded through the `learner_management` writers, a `reason_form_class` on the bulk confirmation) is still in `1. next/`, so unbuilt as of this research.
- **Impact on this spec:** the idea says "a bulk run writes one summary entry with the per-object detail". Without `bulk-run-audit-summary`, `EducatorBulkAction` has no after-run hook, no `run_id` reaches `extend_deadline`, and the bulk confirmation has no reason input. Also `extend_deadline` already writes its per-object entry inside its own transaction (spec 3), so per-object entries exist for free; the summary entry and `run_id` are the new part. Two choices follow: build the generic hook here (colliding with that idea), or sequence behind it. This needs the spec's attention, and it is the biggest in-repo dependency not named in the idea.
- Related in-flight work: `spec_dd/2. in progress/audit-log-coverage-gaps/idea.md` (Django admin edits get generic `record.*` entries, registration-rule activity gets entries as the system, bulk deletes from admin share a `run_id`). Its Django-admin hook would also log deadline override edits made in the admin; the educator panels here must not double-write. Its "Entries with no organisation are invisible in the educator interface" finding is a reminder that every deadline entry here needs an organisation so it shows in the educator log.
- The audit vocabulary rule: a code is `noun.verb` in the past tense, the noun and verb must be in the glossary's "Changes" section (`fls-dev:domain-glossary`) and an `AuditAction` entry needs a `describe` renderer. Set/edit override actions are new (spec 1 defines overrides; today they are written in the admin with no audit entry), so new codes are needed for "override set/changed/cleared" on a cohort course registration and on a learner. Candidate vocabulary: noun `deadline` already added by spec 3; verbs `extended` and `paused` and `resumed` exist; `revoked` exists for `api_key`. Whether "override" is a noun is a glossary question.
- Spec 11's rule for system actions: a resume on the planned resume date is a system action with a null actor. Spec 3 Decision 14 and `announce_planned_resume` already do this, so the audit entry for it exists; the educator panel should render a null actor as "System".
- The latent test flake that broke audit `describe` tests in full runs was fixed in `2026-12-17_04:27_audit-log-describe-test-flake`; new `describe` tests added by this spec can rely on that.

### 1.6 Educator interface rebuild: the panels this spec extends

- `educator-interface-refactor-*` specs (done 2026-11-20 to 2026-11-25) rebuilt the screens as panels: `CohortCoursesPanel` and `CohortLearnersPanel` on cohort detail, `LearnerRegistrationsPanel` and `LearnerQuickView` on learner detail. The idea correctly places its controls in those. The rebuild's `spec-order.md`, `research_collisions.md` and `research_code_inventory.md` in `educator-interface-refactor/` record what was put where; this spec runs in parallel with `deadlines-7-educator-at-risk` and collides with it only at `reports/at_risk.py` per the roadmap, and with `educator-interface-10-reporting-dashboards` on the learner courses tab (the idea's open question).
- Educator-interface 5 (permissions, `educator-interface-5-permissions/1. spec.md`, `notes_from_spec_1_review.md`) defined the denied experience (404 for scope not visible, 403 with a message for a visible but no longer allowed action, hidden controls otherwise) and the role matrix. Spec 8 Decision 5 narrowed one matrix row. New capabilities are added in `role_based_permissions/roles.py` with a data migration, per the file's note. The idea's two-permission decision (view, change) is simple relative to spec 8, which had to carve "bulk_manage_learners" apart from per-action capabilities; the same carving applies here only if bulk extend were to need a different permission from single extend, which answers.md says it does not.

### 1.7 Earlier attempt

The February 2026 deadlines spec (`spec_dd/3. done/2026-02-19_19:25_deadlines/`) put student/cohort deadline inlines in the Django admin only (QA screenshots: cohort course registration inlines, student deadline inline). Nothing in it covered educator screens, extension or pause. Spec 1 replaced it. This confirms spec 3's note that the educator interface rebuild "left deadlines out on purpose", so there is no earlier educator deadline UI to reuse or repair.

### 1.8 Summary of in-repo outcomes that change the design

| Finding | Source | What it means here |
| --- | --- | --- |
| Services exist and are idempotent where noted; admin is the only existing caller | spec 3 | Call them; add no second writer |
| No revoke exists | spec 3 out of scope | Revoke is new: row delete vs reversing row vs flag must be chosen; audit, webhook, notification all need wording |
| Revoke must stay quiet for reminders | spec 5 Decision 4 | State it; no work needed |
| No cohort-level extension record | spec 3 Decision 12 | Cohort-wide extend is a per-member fan-out; use the bulk framework |
| Cohort learners tab has no bulk actions | spec 8 out of scope | First bulk actions on `CohortLearnersPanel`; mind registry-on-import |
| Bulk runs write no summary entry or `run_id` | `bulk-run-audit-summary` idea, unbuilt | The idea's "one summary entry" depends on it |
| Stacking action must not be re-runnable | spec 8 B1 resolution | JS-off POST redirects with a flash; guard double submit with `expected_count` and a once-only token if needed |
| Audit detail shows ISO date | spec 3 QA general note | Fix or avoid in the shared renderer |
| UTC and midnight display bugs | spec 3 QA B1, B3 | Use site-zone and date formatters |
| Staff pause counts toward the self-pause limit | spec 4 QA | Staff controls should show the learner's count |
| Staff-paused learner cannot self-resume | spec 4 QA | Resume is staff-only for a staff pause |
| No bulk-selection bar fits well at 375px | design QA | Place "Extend" in More actions or recheck mobile |

## 2. Elsewhere

Web evidence is from standard-mode search summaries, not pages opened in full. Where a claim is already recorded in an earlier spec's research it is cited to that file, and the URLs there are repeated.

### 2.1 Moodle: bulk "Grant extension" works, but has traps

- How it works: on "View all submissions", tick students, use "With selected", choose "Grant extension", set a date (Warwick: <https://warwick.ac.uk/services/digitallearning/support/guides/moodle-guides/mdl-98>; Waikato: <https://www.waikato.ac.nz/students/eresources/moodle/assignments/moodle-granting-assignment-extension>; Bath: <https://teachinghub.bath.ac.uk/guide/add-student-extensions-for-assignments/>; Monash: <https://www.monash.edu/learning-teaching/TeachHQ/moodle/assignment/how-to/extensions-and-resubmissions>). Waikato describes "Select all" then untick individuals, the same shape as FLS's `all_matching` with `excluded` keys.
- Outcome and limits the guides report:
  - One date per run. Different dates need separate runs (Bath filters by an "extension group", applies one length, then repeats; City says individuals need individual dates). **Lesson:** the FLS bulk extend takes one value (days) for the whole selection; staff needing mixed lengths run it more than once. State that in the modal copy.
  - The grader option is unavailable with anonymous marking, so staff fall back to overrides (City: <https://city-uk-ett.libguides.com/staff/moodle/extensions-resubmissions/moodle-anonymous>). **Lesson:** FLS has one path, not two parallel mechanisms (extension vs override), so this cannot arise. Spec 3 already took this from the Moodle trackers (`research_prior_art.md` 4.3, MDL-85113, MDL-85403, MDL-57708, MDL-77441, MDL-78639): two representations of "this learner's date" disagree across surfaces. This spec adds new surfaces (panels, quick view, courses tab); each must read the resolver, not raw rows.
  - The extension option only appears when the assignment has a due date (Warwick). **Lesson:** FLS's `extend_deadline` refuses "This item has no deadline"; the bulk run must report these as skipped with that reason, and the confirmation must count them up front.
  - Group overrides are the fix for "several students, same adjustment" (Warwick; Moodle docs on overrides: <https://docs.moodle.org/502/en/Assignment_overrides>). FLS's equivalent is the cohort-level override (set on the cohort course registration), which the idea provides; a cohort-wide extension is a different thing (adds days to each member's current dates), and the panel copy should say which one staff are using.

### 2.2 Canvas: per-student extension is tedious, bulk is for assignments not students

- Search summary: Canvas "Assign To" bulk edit changes dates for many assignments at once, but per-student extensions stay one assignment at a time; a Canvas Community question about "Modifying due dates for accommodations" says instructors "must enter extensions for each assignment individually, which takes a LOT of time", and notes bulk change is possible for date but not time (<https://community.canvaslms.com/t5/Canvas-Question-Forum/Modifying-due-dates-for-accommodations/m-p/615568>; official bulk-date doc <https://community.canvaslms.com/docs/DOC-26665-how-do-i-bulk-update-due-dates-and-availability-dates-as-an-instructor>; a university guide on extending to a subset of students <https://online.uky.edu/faculty-resources/canvas-tips-setting-extended-due-date-or-availability>). A third-party tool (Cidi Labs MultiTool Due Date Modifier, <https://www.usu.edu/teach/help-topics/canvas/multi-tool-due-date-modifier>) exists because the built-in one does not do it.
- **Lesson:** the pain is repeating the same extension over many learners and many items, which is what the idea's "whole course" and bulk choices target. Applying "+N days to every unmet deadline for this course" in one action for many learners at once is the case Canvas does not serve. The accommodation case (same extension, every assignment, for a student with a standing need) has no standing-extension concept in FLS; this spec's out-of-scope list does not mention it, and it should stay out unless asked for. Note that the date-but-not-time complaint is answered by the idea's "dates and times name a zone; a due time defaults to end of day".
- Earlier research already recorded that extending only "Until" in Canvas leaves the late flag on (spec 3 `research_prior_art.md`, Canvas "Assign To" pitfalls, <https://help.harmonizelearning.com/hc/en-us/articles/32768471875469>). FLS moves due and close together by construction (spec 2 Decision 6), so the panel must not offer a separate "close date" input.

### 2.3 Other systems, from earlier spec research (not re-searched)

- LearnDash "Extend access" replaces the end date rather than adding to it (<https://learndash.com/support/kb/add-ons/users/extend-access/>); a third-party plugin exists for stacking (<https://ko.wordpress.org/plugins/course-access-extender-for-learndash/>). FLS stacks; revocation of one stacked row is the thing to design, and neither LearnDash nor Moodle documents it (in Moodle you re-set or clear the extension date). No source found describing "revoke one extension of several" in any LMS, so the FLS revoke has no precedent to copy; test it from first principles (stacked rows, revoke the middle one, check the sum and the audit/webhook/notification).
- Coursera "reset deadlines" destroyed learner work in several forum reports (<https://community.deeplearning.ai/t/resetting-deadline-removed-quiz-and-home-submissions/7643>). Date operations must write only date records. Spec 3's QA covered this for pause and extend; the same must hold for revoke and bulk runs.
- Moodle and TalentLMS record who gave an extension weakly or not at all; Moodle 5.2 added a "Reason for override" note (spec 3's `research_lms_deadlines_landscape.md`). FLS records actor, reason and time per row and per audit entry.
- Open edX learners reset their own dates and educators have no per-learner staff extension in the course UI beyond course-level settings (<https://docs.openedx.org/en/ulmo/educators/how-tos/course_development/set_course_pacing.html>). This is not comparable to a staff panel; no lesson beyond "keep one shift implementation", which spec 3 already honoured.
- Evidence limits: no changelog or forum thread was found that reports on the outcome of a "pause the clock for this learner" button in an LMS (spec 3 reached the same conclusion). The Moodle bulk-extension praise comes from institutional how-to guides, not user studies. The Canvas complaint rests on one community thread.

## 3. Open questions this research leaves for the spec

1. **Revoke mechanics.** Delete the `DeadlineExtension` row (history only in the audit log) or keep the row with a revoked marker (history in the table, resolver must skip it). Spec 3's models have no state field; adding one needs a migration and a resolver change. Deleting is simpler but the admin inline and `DeadlineExtensionAdmin` list would lose the row. Audit-code and webhook name, and notification wording ("Your educator removed an extension ..."), are also open. A revoke of one row among several must report the new effective date.
2. **Bulk run audit summary.** Build the `after_run` hook, `run_id` and the reason input here, or depend on `bulk-run-audit-summary` landing first. The idea's wording assumes it exists.
3. **Cohort-wide extend and members with several registrations.** The framework's bulk target is the learner row; spec 3's extension target is a `CourseProgress`. The registration `learner_for_course` resolves picks one; learners with no `CourseProgress` for the course, learners whose course is complete ("a finished course is never extended"), paused learners, and items with no deadline all need a skip reason. Spec 8's `classify_all` is the place; its `BulkOutcome.reason` strings become the result sentence.
4. **Idempotence of a stacking bulk action.** Extending twice adds twice. The `expected_count` check protects against a changed selection, not a repeated confirmed POST. JS-off redirect-with-flash (spec 8 B1) protects Back and refresh.
5. **Reason in the bulk confirmation.** Answers.md makes it optional. The bulk confirmation has no reason input today (see 1.5), so the single-action dialogs (`EducatorReasonForm`) and the bulk dialog would differ unless the framework gains it.

## Sources

Repo files read: `spec_dd/2. in progress/deadlines-6-educator-management/idea.md`, `answers.md`; `spec_dd/1. next/roadmap.md` (Deadlines); `spec_dd/1. next/bulk-run-audit-summary/idea.md`; `spec_dd/2. in progress/audit-log-coverage-gaps/idea.md`; under `spec_dd/3. done/`: `2026-11-15_13:44_deadlines-3-extensions-and-pause/` (spec, answers, qa_report, upgrade_notes, research_prior_art); `2026-12-15_00:01_deadlines-4-learner-self-pause/` (qa_report, research_known_complaints, research_codebase grep); `2026-12-15_11:50_deadlines-5-reminders/` (spec, research_codebase section 10); `2026-11-01_14:50_educator-interface-8-bulk-operations/` (spec, qa_report); `2026-11-11_06:57_design_educator-interface-bulk-action/qa_report.md`; `2026-10-29_08:48_educator-interface-11-audit-log/1. spec.md`; `2026-12-17_04:27_audit-log-describe-test-flake/1. spec.md`; `2026-11-19_06:59_extract_panels_framework-3-standalone-backend/qa_report.md` (by grep); `2026-02-19_19:25_deadlines/` (file list). Not read in full: the deadlines-1 and deadlines-2 specs and QA reports, the educator-interface-refactor specs, `educator-interface-10-reporting-dashboards` and `educator-interface-5-permissions` (only referenced through other documents and greps). Code checked: `freedom_ls/educator_interface/panels/cohort/` (class locations only).

Web:
- <https://warwick.ac.uk/services/digitallearning/support/guides/moodle-guides/mdl-98>
- <https://www.waikato.ac.nz/students/eresources/moodle/assignments/moodle-granting-assignment-extension>
- <https://teachinghub.bath.ac.uk/guide/add-student-extensions-for-assignments/>
- <https://www.monash.edu/learning-teaching/TeachHQ/moodle/assignment/how-to/extensions-and-resubmissions>
- <https://city-uk-ett.libguides.com/staff/moodle/extensions-resubmissions/moodle-anonymous>
- <https://docs.moodle.org/502/en/Assignment_overrides>
- <https://community.canvaslms.com/t5/Canvas-Question-Forum/Modifying-due-dates-for-accommodations/m-p/615568>
- <https://community.canvaslms.com/docs/DOC-26665-how-do-i-bulk-update-due-dates-and-availability-dates-as-an-instructor>
- <https://online.uky.edu/faculty-resources/canvas-tips-setting-extended-due-date-or-availability>
- <https://www.usu.edu/teach/help-topics/canvas/multi-tool-due-date-modifier>
- <https://help.harmonizelearning.com/hc/en-us/articles/32768471875469>
- <https://learndash.com/support/kb/add-ons/users/extend-access/>
- <https://ko.wordpress.org/plugins/course-access-extender-for-learndash/>
- <https://community.deeplearning.ai/t/resetting-deadline-removed-quiz-and-home-submissions/7643>
- <https://docs.openedx.org/en/ulmo/educators/how-tos/course_development/set_course_pacing.html>

status: ok · reason: in-repo specs, QA reports and open follow-ups read; web evidence is search-summary level and no source on revoking one stacked extension was found
