# Frontend QA report: deadlines-6-educator-management

Run date: 17 Dec 2026. Branch: `deadlines-6-educator-management`. QA seed: `qa_create_educator_deadlines_scenario` (commit `fdfdab16b`).

## Summary

- Tests recorded: 54 (desktop 46, mobile 6, tablet 2). Pass: 45. Fail: 9 (8 desktop, 1 tablet). Two of the failures are the same bug (B6) on desktop and tablet.
- Bugs documented: 8 (B1 to B8). All are pending triage.
- Layout probe: 9 records, 8 clean, 1 flagged (the B6 missing header row).
- Design check: no design states tested.

## Methodology

The tests were run in the browser through Playwright as the educator, cohort and learner users that the QA seed creates. Screenshots were saved to `screenshots/` beside this report. Every image this report references (16 PNG files) is in that folder. The folder also holds accessibility snapshots (`.yml`), console logs (`.log`) and one PNG this report does not use (`page-2026-12-17T17-35-00-288Z.png`). Files with timestamps from 08:34 to 08:37 come from an earlier session. No record in this run refers to them.

The smoke gate passed, so every planned step ran.

## Diff scoping

- **Class:** `FULL`
- **Changed files that set the class:** `freedom_ls/educator_interface/templates/...`, `freedom_ls/educator_interface/panels/...`, `freedom_ls/deadlines/...`
- **Skipped:** nothing. Every pass ran: desktop functional tests, the mobile pass (375px), the tablet pass (768px) and the layout probe.

## Smoke gate

**Outcome: pass.** The run went ahead.

Pages loaded:

- `/`
- `/educator/organisations/your-brand/learner-courses/3d61b44b-1d9a-4dd0-b446-a328c4e2c002`

## Design check

No design states tested.

## Test results

| Test | Viewport | Result | Screenshot | Notes |
|---|---|---|---|---|
| 1 | desktop | pass | [screenshot](screenshots/page-2026-12-17T17-26-50-654Z.png) | L2 course name links from the Courses tab with no activity. The Deadlines panel lists 5 dated items and the time limit, in SAST, marked "Course default". Welcome is overdue. The policy block includes the staff-pauses line, in a separate "Pause and policy" panel. The page reads "This course is not paused." The Extensions panel is empty. |
| 2.1 | desktop | **fail** (B1) | [screenshot](screenshots/page-2026-12-17T17-27-17-354Z.png) | The refusal of a same-day resume date replaces the form. |
| 2.2 | desktop | **fail** (B2) | [screenshot](screenshots/page-2026-12-17T17-27-36-516Z.png) | The pause works, but the pause line reads UTC. |
| 2.3 | desktop | pass | none | A stale Resume from a second tab answers "The deadlines changed since you opened this." |
| 2.4 | desktop | **fail** (B3) | none | "Pauses used" stays 0 after a staff pause and resume. |
| 2.5 | desktop | pass | none | History shows "Course paused Until 24 Dec 2026" and "Course resumed Deadlines moved by 1 day". |
| 3.1 | desktop | **fail** (B4) | none | Row trigger preselects Key Ideas and the preview is correct. A console error fires on every preview request. |
| 3.2 | desktop | pass | none | Key Ideas moves to 1 Jan 2027, 17:00 SAST. Extensions lists the grant. The Granted time is in UTC (B2). |
| 3.3 | desktop | **fail** (B1) | none | An extend-to date before the current deadline is refused, and the refusal replaces the form. A valid date (20 Mar 2027) works. |
| 3.4 | desktop | pass | none | Header Extend opens on Whole course. A date gives the in-form error "Whole course takes days, not a date." |
| 3.5 | desktop | pass | none | A double-click on Confirm adds exactly one extension. |
| 3.6 | desktop | pass | none | The revoke confirmation and its result are correct. The Revoked time is in UTC (B2). See General notes for the stray "Discard changes?" prompt. |
| 3.7 | desktop | pass | none | The revoke confirmation warns "Welcome becomes overdue." The whole-course revoke text is correct. |
| 3.8 | desktop | pass | none | The learner notifications for the revokes are correct and include no reason text. |
| 4.1 | desktop | pass | [screenshot](screenshots/page-2026-12-17T17-30-28-283Z.png) | Deadline override dialog with the default line and "Use default" selected. |
| 4.2 | desktop | pass | none | A fixed date with no time saves as 23:59 SAST, with source "This learner". |
| 4.3 | desktop | pass | none | Saving unchanged closes the dialog and adds no History entry. |
| 4.4 | desktop | **fail** (B5) | none | "Use default" works, but the audit text prints "None". |
| 4.5 | desktop | pass | none | The time limit dialog offers Date and Days after registration only. |
| 5.1 | desktop | pass | none | The cohort Courses tab Deadlines column reads "Course default", with Edit deadlines and Extend for cohort. |
| 5.2 | desktop | **fail** (B6) | [screenshot](screenshots/page-2026-12-17T17-31-16-822Z.png) | The Edit deadlines dialog content is correct, but the column header row never shows. |
| 5.3 | desktop | pass | none | The column reads "1 set for this cohort". |
| 5.4 | desktop | pass | none | The Cohort source shows on L1 and L3. L3's own override on Key Ideas stays. |
| 5.5 | desktop | pass | none | A learner who joins later (Lerato Molefe) gets the cohort deadline. |
| 5.6 | desktop | pass | [screenshot](screenshots/page-2026-12-17T17-31-59-275Z.png) | The dialog stays open with "A relative deadline needs a number of days." Nothing is saved. |
| 5.7 | desktop | pass | none | A cohort with no learners refuses with "Nothing to change". |
| 6.1 | desktop | pass | [screenshot](screenshots/page-2026-12-17T17-33-10-954Z.png) | The Overdue badge and next deadline show. After pausing, the Paused badge shows with "Resumes 28 Dec 2026". |
| 6.2 | desktop | pass | none | The Quick view shows Paused and the resume date. |
| 6.3 | desktop | pass | none | The Registrations card actions work. Resuming drops the Paused badge. |
| 6.4 | desktop | pass | none | The earlier run page shows deadlines and no change controls. |
| 6.5 | desktop | pass | none | The completed course page shows deadlines and no change controls. |
| 7.1 | desktop | pass | none | More actions includes Extend deadlines. |
| 7.2 | desktop | pass | none | The live confirmation title, skip lines and consequence are correct. |
| 7.3 | desktop | **fail** (B7) | [screenshot](screenshots/page-2026-12-17T17-35-13-625Z.png) | The result counts are right, but the typed reason was lost. |
| 7.4 | desktop | pass | none | The cohort Learners tab bulk extend works: "2 learners changed." |
| 7.5 | desktop | pass | none | The cohort_admin cannot select L6 in the UI, so the permission skip can't be reached there. Unit tests cover it. |
| 7.6 | desktop | pass | none | The staff member who is a learner is skipped: "1 is your own learner and will be skipped." |
| 8.1 | desktop | pass | none | The Extend for cohort form and its confirmation are correct. |
| 8.2 | desktop | pass | none | "4 learners changed. 1 was course complete." A learner whose current run is under an individual registration is not counted. |
| 8.3 | desktop | pass | none | A learner who joins later has no extensions. |
| 9.1 | desktop | pass | none | The cohort_viewer sees the panels read-only, with no buttons and a blank Reason column. |
| 9.2 | desktop | pass | none | The cohort_admin can extend, pause, resume and revoke on L1. L6 answers 404. |
| 9.3 | desktop | **fail** (B8) | none | Staff without a deadline role still see the Deadlines column header, with empty cells. |
| 9.4 | desktop | pass | none | The staff member who is a learner sees their own deadlines with no controls. |
| 9.5 | desktop | pass | none | Submitting after the role changed answers 403 with the role message. |
| 10.1 | desktop | pass | none | The self-pause form requires a reason. |
| 1 | mobile | pass | [screenshot](screenshots/page-2026-12-17T17-43-24-219Z.png) | Deadline rows render as cards with no overflow. |
| 3.2 | mobile | pass | [screenshot](screenshots/page-2026-12-17T17-43-34-255Z.png) | The Extend dialog opens as a bottom sheet. The fields stack and the footer fits. |
| 5.1 | mobile | pass | [screenshot](screenshots/page-2026-12-17T17-44-50-956Z.png) | The Edit deadlines sheet stacks its fields. scrollWidth is 375. |
| 6.1 | mobile | pass | [screenshot](screenshots/page-2026-12-17T17-44-45-210Z.png) | The Deadlines summary and its buttons stack with no overflow. |
| 7.1 | mobile | pass | [screenshot](screenshots/page-2026-12-17T17-45-01-737Z.png) | Extend deadlines is one entry in the selection-bar list. |
| 8.1 | mobile | pass | [screenshot](screenshots/element-2026-12-17T17-45-09-701Z.png) | Extend deadline and Pause course sit on one row on the Registrations card. |
| 1 | tablet | pass | [screenshot](screenshots/page-2026-12-17T17-45-23-441Z.png) | The panels render as cards. The Granted and Revoked times are in UTC (B2). |
| 5.2 | tablet | **fail** (B6) | [screenshot](screenshots/page-2026-12-17T17-45-30-503Z.png) | The rows use three columns, but the header row is missing. |

## Bugs

### B1: Pause and Extend service refusals replace the form instead of re-rendering it with the error

**Seen in:** 2.1 (desktop), 3.3 (desktop)

![](screenshots/page-2026-12-17T17-27-17-354Z.png)

- **Expected:** a resume date of today, or an extend-to date before the current deadline, re-renders the still-open form (422) with the message beside the field.
- **Actual:** a "<action> not done" refusal replaces the dialog, with only a Close button. For example: "Pause course not done / Pick a resume date after today." The educator has to reopen the dialog and enter everything again. The message itself is right.

### B2: Pause start, extension granted and revoked times print in UTC instead of the site zone

**Seen in:** 2.2 (desktop), 1 (tablet). The UTC Granted and Revoked times also appear in 3.2 and 3.6 (desktop).

![](screenshots/page-2026-12-17T17-27-36-516Z.png)

![](screenshots/page-2026-12-17T17-45-23-441Z.png)

- **Expected:** "Paused since 17 Dec 2026, 19:27 SAST", with the Granted and Revoked times in SAST like the deadlines.
- **Actual:** "Paused since 17 Dec 2026, 17:27 UTC", and Granted and Revoked read UTC. `site_zone_text` gets the raw UTC instant (`started_at`, `granted_at`, `revoked_at`) without converting it to the site zone first. The tester traced this to the pause line in `deadlines.py`.

### B3: "Pauses used" stays 0 when learners may not pause

**Seen in:** 2.4 (desktop)

No screenshot.

- **Expected:** after a staff pause and resume, "Pauses used" reads 1, because the panel says staff pauses count toward the limit.
- **Actual:** it reads 0. The panel takes `pauses_used` from `self_pause_decision`, which returns 0 without counting whenever learners may not pause. On a course with self-pause off, the count is therefore always 0.

### B4: The Extend preview logs an hx-disabled-elt console error on every request

**Seen in:** 3.1 (desktop)

No screenshot.

- **Expected:** no console errors while the preview updates.
- **Actual:** every preview request logs `The selector "find button[type=submit]" on hx-disabled-elt returned no matches!`. The preview `<p>` in `partials/deadline_extend_preview.html` inherits the form's `hx-disabled-elt`. The tester rated this minor.

### B5: Deadline override audit text prints the literal word None for a missing override

**Seen in:** 4.4 (desktop)

No screenshot.

- **Expected:** a missing override reads as the default, for example "Knowledge Check: 5 Jan 2027 → Default".
- **Actual:** "Knowledge Check: 5 Jan 2027 → None" and "Deadline override created Knowledge Check: None → 5 Jan 2027". `_override_value_text` in `audit_log/actions.py` returns `"None"`. It reads like a code value and is easy to confuse with "No deadline".

### B6: The Edit deadlines dialog column header row never shows

**Seen in:** 5.2 (desktop), 5.2 (tablet)

![](screenshots/page-2026-12-17T17-31-16-822Z.png)

![](screenshots/page-2026-12-17T17-45-30-503Z.png)

- **Expected:** an Item / Default / Current setting header above the three-column rows at md width and wider.
- **Actual:** the header div has `hidden md:grid md:grid-cols-3`, and `md:grid` is not in the compiled stylesheet. The Tailwind build was not regenerated, or the build did not pick up the class. The header stays hidden, so the three-column rows have no headings.

### B7: The bulk extend form refresh wipes a Reason typed during the refresh

**Seen in:** 7.3 (desktop)

![](screenshots/page-2026-12-17T17-35-13-625Z.png)

- **Expected:** the reason typed in the bulk Extend deadlines dialog is saved on every extension and audit entry.
- **Actual:** the form re-renders on change (`hx-trigger=change` on the form). Leaving Days fires the refresh. The response replaces the Reason textarea with the value posted at that moment, which is empty, so text typed while the refresh is in flight is lost and reason `''` is stored. The tester reproduced this twice by typing quickly. Typing slowly after the refresh keeps the text.

### B8: The Deadlines column header shows on the cohort Courses tab for staff without view_deadlines

**Seen in:** 9.3 (desktop)

No screenshot.

- **Expected (QA plan):** no Deadlines column for staff without a deadline role.
- **Actual:** the "DEADLINES" column header shows, with empty cells. The implementation plan chose a column that is always declared and renders empty without `view_deadlines`, because `get_columns` is static. The QA plan and the implementation plan disagree here, so triage has to decide which one is right. Everything else in 9.3 passed: there are no deadline panels, no summary or Paused badge, and no course link without activity.

## Layout probe

| Test | Viewport | URL | Screenshot | Result |
|---|---|---|---|---|
| 1 | desktop | `/educator/organisations/your-brand/learner-courses/3d61b44b-...` | [screenshot](screenshots/page-2026-12-17T17-26-50-654Z.png) | clean |
| 1 | mobile | `/educator/organisations/your-brand/learner-courses/3d61b44b-...` | [screenshot](screenshots/page-2026-12-17T17-43-24-219Z.png) | clean |
| 3.2 | mobile | `/educator/organisations/your-brand/learner-courses/3d61b44b-...` (Extend dialog) | [screenshot](screenshots/page-2026-12-17T17-43-34-255Z.png) | clean |
| 6.1 | mobile | `/educator/organisations/your-brand/cohorts/be4bc237-.../__tabs/courses` | [screenshot](screenshots/page-2026-12-17T17-44-45-210Z.png) | clean |
| 5.1 | mobile | `/educator/organisations/your-brand/cohorts/be4bc237-.../__tabs/courses` (Edit deadlines dialog) | [screenshot](screenshots/page-2026-12-17T17-44-50-956Z.png) | clean |
| 7.1 | mobile | `/educator/organisations/your-brand/learners` (1 selected) | [screenshot](screenshots/page-2026-12-17T17-45-01-737Z.png) | clean |
| 8.1 | mobile | `/educator/organisations/your-brand/learners/eb618449-...` | [screenshot](screenshots/element-2026-12-17T17-45-09-701Z.png) | clean |
| 1 | tablet | `/educator/organisations/your-brand/learner-courses/3d61b44b-...` | [screenshot](screenshots/page-2026-12-17T17-45-23-441Z.png) | clean |
| 5.2 | tablet | `/educator/organisations/your-brand/cohorts/be4bc237-.../__tabs/courses` (Edit deadlines dialog) | [screenshot](screenshots/page-2026-12-17T17-45-30-503Z.png) | flags: missing column header row (B6) |

## Data changes

| What changed | Made by | Files written |
|---|---|---|
| A new idempotent seed, `qa_create_educator_deadlines_scenario`. It creates Your Brand, the Warehouse Induction Programme, the Night, Day and Weekend Shift Induction cohorts, learners L1 to L7, cohort_admin johan.pretorius, cohort_viewer fatima.ebrahim, mark_moderator grace.okoye, staff learner mandla.zwane and self-pause learner nomsa.shabalala. | QA data helper; committed as `fdfdab16b` | `freedom_ls/qa_helpers/management/commands/qa_create_educator_deadlines_scenario.py`, `freedom_ls/qa_helpers/tests/management/commands/test_qa_create_educator_deadlines_scenario.py` |
| Added learner lerato.molefe@yourbrand.test to Night Shift Induction Cohort, for the later-joiner checks (5.5, 8.3). | The tester, in the browser (Add learner on the cohort) | none (database only) |

## Bug status

- **FIXED** (commit: 55c7e5ddd) — B1: Pause and Extend service refusals replace the form instead of re-rendering it with the error
- **FIXED** (commit: df6b74050) — B2: Pause start, extension granted and revoked times print in UTC instead of the site zone
- **FIXED** (commit: f8eeed5d0) — B3: "Pauses used" stays 0 when learners may not pause
- **FIXED** (commit: 191277dcf) — B4: The Extend preview logs an hx-disabled-elt console error on every request
- **FIXED** (commit: 770c89887) — B5: Deadline override audit text prints the literal word None for a missing override
- **FIXED** (commit: dd1743b4e) — B6: The Edit deadlines dialog column header row never shows (the local Tailwind build was stale; rebuilt, and a test now checks the compiled stylesheet has `md:grid`)
- **FIXED** (commit: django-panel-framework 5550b12 and db4c3f7, pinned in FLS) — B7: The bulk extend form refresh wipes a Reason typed during the refresh. Confirm now posts the live picker fields; a refresh keeps fields edited while it was in flight, leaves focus in the field, and refreshes once more so the title and preview match the fields — after the fix: ![](screenshots/fixed/fixed-b7-before-confirm-desktop.png) ![](screenshots/fixed/fixed-b7-result-desktop.png)
- **FIXED** (commit: 0afab0415) — B8: The Deadlines column header shows on the cohort Courses tab for staff without view_deadlines (decided: hide it, as the QA plan says) — after the fix: ![](screenshots/fixed/fixed-b8-moderator-desktop.png) ![](screenshots/fixed/fixed-b8-moderator-tablet.png) ![](screenshots/fixed/fixed-b8-moderator-mobile.png)
- Test run after the fixes (targeted over fdfdab16b..HEAD): 23391 passed, 0 failed, 118 skipped.

## General notes

- **Not tested in the UI:**
  - 7.5: the permission skip for a learner outside the cohort_admin's cohort. That learner can't be selected in the UI, so a forged request would be needed. Unit tests cover the forged key.
  - 9.1: the Paused badge as cohort_viewer. L1 was not paused at the time. The badge itself was checked as an admin in 6.1.
- **Observation (no action attached): a fresh pause counts as one day.** Right after a pause starts, every deadline reads "moved by 1 day", because the resolver counts an open pause as at least one day. This carries through after a resume (2.4) and into later totals (3.2: "moved by 6 days (1 from the pause)"). It may be intended. Check it against the spec's pause rules.
- **Observation: a stray "Discard changes?" prompt after a double-click (3.6).** After a double-click submit on Extend in 3.5, the next dialog opened with a "Discard changes?" prompt. A single click did not reproduce it, so it is not logged as a bug.
- **Observation: the selection bar varies by role (7.5).** For the cohort_admin, Extend deadlines is a promoted button on the selection bar, because that role is allowed fewer actions. For the org admin, it sits under More actions. This matches the existing selection-bar behaviour.
- **Changed-file paths are truncated.** The changed-file paths in the scoping record end in `...`, so this report lists the directories only.
- **Unrelated files in the screenshots folder.** The folder holds files from an earlier session (timestamps 08:34 to 08:37) and one unreferenced PNG (`page-2026-12-17T17-35-00-288Z.png`), probably an intermediate state from 7.3.

status: ok
reason: 8 bugs — 8 fixed, 0 unresolved; report rendered, screenshots verified
