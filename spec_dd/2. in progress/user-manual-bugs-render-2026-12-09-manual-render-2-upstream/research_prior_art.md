# Prior art: Staff table overflow, learner Courses tab Retired badge, retired-course report

Paths below are relative to the repo root.

## Summary

- Bug 1 (Staff table): the earlier spec `2026-12-12_21:51_user-manual-bugs-render-2026-12-09-upstream` already fixed the same
  screen and is merged in this worktree. The fix is present in the code (`line-clamp-2`, `max-w-3xs`). The
  new report says the table is still 1163px wide with one row, so the earlier fix did not cover the reporter's data. It
  was tested with one staff member on three cohorts, and the new data differs.
- Bug 2 (Retired badge): the retire-content spec listed the places that get the badge. The learner's Courses tab
  is not on that list. This looks like an omission. No decision to leave it out was found. The course-restart spec did
  decide a retired course cannot be restarted.
- Bug 3 (report 0/0): the retire spec decided what the report shows for retired items inside a live course. It
  did not cover a course whose items are all retired. The "all children retired" case is mentioned only for
  completion and records.

## 1. Staff table overflow

### Earlier spec (done)

`spec_dd/3. done/2026-12-12_21:51_user-manual-bugs-render-2026-12-09-upstream/` holds `idea.md`, `1. spec.md`, `2. plan.md`,
`qa_report.md` and research files.

- Idea: the Roles cell reads "A, B +1 more" on one unbreakable line. The cause is `truncate` (which carries `white-space: nowrap`)
  on the scope span in `staff_roles.html`. Under automatic table layout a nowrap line sets the column's minimum width, and
  `overflow: hidden` does not lower it.
- Decisions in `1. spec.md`:
  - The scope takes at most two lines: names on line 1 with `truncate`, "+N more" on line 2. `line-clamp-2` is used.
    `break-words` is off, because `visual.md` says a cell breaks only between words.
  - In the table each role's buttons stack. On a card they stay side by side.
  - Roles and Role actions `<li>`s share one minimum height so each role's buttons sit beside it.
  - The role name keeps `truncate`.
  - The Roles `<ul>` gets `max-w-3xs`, because a max-width on the `<td>` does not bind once the table has spare room. This follows
    `TargetedAuditLogEntryTable`, which caps its What column the same way (commit `e4d05b176`).
- Out of scope in that spec: the panel framework package (its `data-table.html` sets no width rules), the staff card, the
  `RoleEntry.scope` text, moving actions, and the viewer whose Roles cell is empty.
- Test: `freedom_ls/educator_interface/tests/playwright/test_staff_table_layout.py` at 1280x800 and 1920x1080. The seed is one multi-cohort staff
  member (three long cohort names) and one whole-organisation staff member, both with short names and emails.
  It asserts no sideways scroll, no ellipsised name or email, Deactivate inside the region, "+1 more" whole on line 2, and
  level role lines.
- QA (`qa_report.md`, run 2): pass except B1, the admin's own email cut at the person link's `max-w-56` cap. Fixed in
  commit `f923a2163` (the spec text now says `max-w-64`). Filter and search checks passed: search "multi" gives one row and the table fits.
  The role filter gives three rows with level buttons. Checked at 1280, 1920, 1024, tablet and 375.
- Present in code now: `staff_roles.html` line 19 `max-w-3xs` on the `<ul>`, line 26 `line-clamp-2`.

### Did it cover the filtered case?

Only partly. The filter and search QA used the QA seed (`qa_create_staff_table_render_scenario`): one multi-cohort member
with a single role entry and short names. It never tested:

- Ayesha Patel's data from this report: four cohorts, and likely several role entries in one cell. Each entry takes a role
  name plus two lines, so the cell grows tall, but the spec's own height logic should keep width fixed.
- Long names and emails in the Staff member column, or a longer **Staff member actions** column.
- Whether other columns, not Roles, are now the widest. The 1920 QA widths were Staff member 451, Roles 508, Role actions 268, Staff
  member actions 371. That sum is 1598px, which already exceeds a 958px card at 1280. At 1280 the earlier QA reported a fit with that seed, so
  the budget is tight, and the Roles cap of 256px plus the stacked actions leave little slack.

Hypotheses for the new 1163px width (not verified here): (a) the unbreakable text now comes from the Role actions
buttons or Staff member actions, since Roles is capped; (b) the cohort names are single long tokens that `line-clamp-2` cannot
break (no `break-words`); (c) `max-w-3xs` on the `<ul>` does not bind when its content has a larger min-content width; (d) the
unfiltered table shows eight rows, so one wide row widens the whole table. The reproduction should measure each column's width in the browser first.

### Other width and wrap prior art

- `spec_dd/3. done/2026-12-12_17:23_user-manual-bugs-render-2026-12-09-manual-render-3-upstream/` and `...manual-render-4-upstream/`:
  sibling bugfix specs from the same render runs. Not read in depth. Their `research_prior_art.md` may hold related table notes.
- `freedom_ls/educator_interface/tests/playwright/test_cohort_report_layout.py` and `test_audit_log_flow.py` are the
  patterns the earlier spec copied (`table.scrollWidth <= table.parentElement.clientWidth`).
- Panel framework `data-table.html` sets no width rules (stated in the earlier spec), so a fix has stayed in FLS templates.
  Whether that still holds is for the codebase research to confirm.

### Manual

The manual's give-a-staff-role and quiz-question access pages tell the reader to scroll the table sideways
(`docs/user_manual/images/educator-give-access-to-quiz-questions-03.png` and `-04.png`). These pages need their captures redone
once the bug is fixed.

## 2. Retired badge on the learner's Courses tab

- Retire spec: `spec_dd/3. done/2026-11-26_09:02_sacaa-compliance-content-versions-and-access-2-retire-removed-content/1. spec.md`
  (lines 218-244). It adds `retired_badge(retired_at)` in `educator_interface/panels/common/badges.py`, and lists where it shows:
  `CourseDataTable`, the course page header, the course content preview, "course-title cells in learner and cohort registration lists
  (`panels/learner/`, `panels/cohort/`)", and the course filter choices. "Retired content stays listed and openable in the educator interface."
  The spec says nothing about the learner **Courses** tab, and no sentence there leaves it out on purpose. The tab's panel
  (`panels/learner_courses.html`) probably came from the later educator-interface refactor, or was missed.
- Retire QA (`qa_report.md` in the same directory): B1 found a Register button on the retired course page (fixed, commit `71b8bdbfc`).
  B3 fixed the Status label at 375. Nothing about the learner Courses tab.
- Restart spec: `spec_dd/3. done/2026-12-06_20:31_sacaa-compliance-assessment-controls-7-course-restart/1. spec.md` line 430:
  "Can a course no longer open to the learner's organisation, or retired, be restarted? A: No (assumed default)." `2. plan.md` has
  `require_course_open_to` raising `CourseRetiredError`, which refuses a retired course. So the **Restart course** button on
  a retired course is a UI gap: the service refuses, but the panel offers the button anyway. In the current code
  `learner_courses.html` (lines 31, 47, 71, 78) gates the button only on `detail.run.is_current` and the action URL, with no retired check.
  `panels/common/registration_actions.py` defines the action (line 292).
- User manual `docs/user_manual/educator/spot-retired-content.md` lists where the badge appears (Report tab, Cohorts page, cohort
  Overview, Learners page, learner **Registrations** panel, cohort **Courses** tab, quiz attempt Paper, Courses page). The learner's own **Courses**
  tab is not listed. Step 6 only covers the **Registrations** panel on the Overview tab. This matches the report's "no capture; not a step".
- Product docs: `docs/product/content-editing-workflow.md` line 9 and `docs/product/reports.md` line 76 describe retirement. Neither names the learner Courses tab.

## 3. Cohort report shows 0/0 Not started for a retired course

- Retire spec decisions (`1. spec.md`):
  - Retirement never cascades to children, so a retired course's topics and forms keep their own `retired_at` only if their own
    uuid is missing. When a whole course's files go, the sweep retires each row by its own absence.
  - Cohort report (lines 235-238): `build_course_catalogue` reads `viewable_items` with retired children included. A retired Topic
    or Form stays a column with its recorded progress and answers, and is left out of completion denominators. The PDF matches the screen.
  - Testing: "a course with every child retired keeps its records" (completion line ~286), and "the cohort report shows a retired column outside the denominator".
  - Progress rows are not changed on retire (`CourseProgress` completed stays completed). Stored `progress_percentage` is recalculated after a retire.
  - Retire QA line 118: "the retired course's LESSONS count reads 0 because `lesson_count` counts live items only, as the spec documents."
    This is the same root cause as bug 3: counts are taken against live items. The earlier team accepted it for the course list and did not follow it into the report.
- Product doc `docs/product/reports.md` line 76: "Retired content stays in the report but not in completion... keeps the progress and
  answers learners recorded on it and is marked as retired." The report for a retired course shows neither the work nor a retired status, so it
  breaks this stated promise.
- Manual `spot-retired-content.md` says "Completion counts only live content" and the example uses a live course with one retired topic. It does not
  describe a fully retired course. The evidence image for the bug is `docs/user_manual/images/educator-spot-retired-content-03.png`.
- Idea says the expected outcome is open: show the work done before retirement, or a status that says retired. The retire spec
  gives a precedent for the first (keep recorded progress, exclude from the denominator) and a precedent for the second (a muted **Retired** badge,
  `retired_badge`, on the course heading in the report, which the manual says is already shown).
- Related: `2026-12-12_17:34_user-manual-bugs-render-2026-12-09-manual-render-4-upstream/` and
  `spec_dd/2. in progress/user-manual-bugs-open-a-cohort-report-2026-12-09-upstream/` touch cohort reports. Not read in depth. Check for overlap.
- Progress spec `spec_dd/3. done/2026-08-28_14:19_better-course-progress-tracking/` (research_enrolment_bound_progress_lifecycle.md,
  decision.md) is the origin of the progress model and mentions retirement. Not read in depth.

## 4. External prior art (brief)

The search found vendor forum reports, not a tracker entry that matches our case. The pattern is the same: archived or
removed content, then reports show blank or "not started".

- Docebo: courses in maintenance mode still show in-progress learners in a widget. https://community.docebo.com/product-q-a-7/in-maintenance-courses-in-continue-your-learning-activity-widget-14037
- Intercom Learn: archived user profiles drop out of Not Started and In Progress lists and reports. https://intercom.help/WCM/en/articles/13193480-improving-learn-course-lists-with-archived-profiles
- Oracle Learning: progress shows blank rather than 0 for some learners. https://community.oracle.com/CustomerConnect/discussion/766269/why-is-the-offerings-progress-field-blank-for-some-learners
- Adobe Learning Manager: learners who completed a course show as not started in a report. https://community.adobe.com/questions-471/learners-showing-as-not-started-in-report-but-they-completed-course-246891
- Oracle thread on archiving learning courses: https://community.oracle.com/CustomerConnect/discussion/684584/archiving-learning-courses

No Moodle, Canvas or Open edX tracker entry was found. Lesson: other vendors either hide or blank archived data. Our retire spec's choice
to keep the records and mark them is the stronger one, so bug 3 is a gap in applying it.

## Not covered

- I did not read `2. plan.md` or the research files of the sibling render specs, and did not read the code that builds the report table or the
  `learner_courses` panel context. The codebase research topic should do that.

status: ok
