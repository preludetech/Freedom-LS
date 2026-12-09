# QA report: Audit log Targets name the person the object belongs to

Result: 10 of 11 tests pass, test 4 is PARTIAL (steps 4.3 and 4.4 not run). No failures, no bugs.

## Methodology

Tests were driven in the browser against the dev server on port 8101, following `3. frontend_qa.md`. Screenshots were collected into `screenshots/` beside this report, and every image referenced below exists there. Tests 9 and 10 recorded no screenshot: 9 was a structural read of Ada's History tab and 10 fetched the CSV export in-page rather than through the download dialog.

## Diff scoping

Class: `FULL`. Changed files that triggered it:

- `freedom_ls/educator_interface/templates/educator_interface/data-table-cells/audit_target.html`
- `freedom_ls/educator_interface/templates/educator_interface/partials/audit_row_detail.html`
- `freedom_ls/educator_interface/templates/educator_interface/partials/audit_target_person.html`
- `freedom_ls/educator_interface/panels/audit_log/data_tables.py`
- `freedom_ls/educator_interface/panels/audit_log/targets.py`
- `freedom_ls/course_applications/transitions.py`
- `freedom_ls/audit_log/writer.py`

Skipped: nothing. Desktop, tablet and mobile passes all ran.

## Smoke gate

Outcome: pass. Pages loaded: `http://127.0.0.1:8101/` and `http://127.0.0.1:8101/educator/organisations/demodev/audit-log`.

## Design check

No design states tested.

## Test results

| Test | Viewport | Result | Screenshot | Notes |
|---|---|---|---|---|
| 1 Each in-scope kind names the learner | desktop | pass | ![](screenshots/page-2026-12-09T14-14-50-448Z.png) | Extra attempts given/revoked, mark moderated, question viewed (attempt_review), conversation viewed and the old-way row all read "<label> for [AL] Ada Lovelace". Label first, muted "for", chip after. Rows were read directly rather than through the What filter, since the 17 entries fit one page. |
| 2 Rows that must not change | desktop | pass | ![](screenshots/page-2026-12-09T14-14-50-448Z.png) | Person targets (Role assigned: Quentin Auditor, Quinn Tutor; Learner force deleted: Gone Learner) show the person once, with no "for". Cohort and organisation targets (Cohort registered: QA Target cohort; Bulk action completed: DemoDev) are plain text. Who column unchanged. |
| 3 Several people, deleted people, anonymous applicants | desktop | pass | ![](screenshots/page-2026-12-09T14-14-50-448Z.png) | Two-person entry reads "for [AL] Ada Lovelace +1 more". Gone Learner's entry reads "for a deleted learner" with a neutral circle, no link, no key. Approved application reads "... application 971241c2-... for [GH] Grace Hopper". Rejected anonymous application is plain, with no "for". |
| 4 Links follow what the viewer may open | desktop | PARTIAL (skip) | none | 4.1 pass: Ada's chip opens `/learners/c5cd5b73-...`. 4.2 pass: Grace Hopper's chip href is `/learners/0958512f-...` and opens Grace's learner page. 4.3 and 4.4 not run: see General notes. |
| 5 Layout at 1280px | desktop | pass | ![](screenshots/page-2026-12-09T14-14-50-448Z.png) | Long-name row: label, then "for" and chip on one line (same top). Name truncated with an ellipsis (331 > 147px) and the title carries the full name. Table scrollWidth 958 equals container 958, so no overflow. Object label never truncated. |
| 6 Phone cards | mobile (375px) | pass | ![](screenshots/page-2026-12-09T14-16-10-751Z.png) | One Target row reading "<label> for [chip]". Two-person card shows "+1 more" in the same row. Document width 375 equals viewport. Ada's short name truncates to "Ada Lovela..." in that card to make room for "+1 more" (title carries the full name). |
| 6 Phone cards | tablet (768px) | pass | ![](screenshots/page-2026-12-09T14-16-20-059Z.png) | Target row "Cohort quiz, extra attempts for [AL] Ada Lovelace" on one line. No horizontal overflow (768 equals 768). |
| 7 Bulk run row detail | desktop | pass | ![](screenshots/page-2026-12-09T14-15-12-821Z.png) | Row detail lists each folded entry with "for" and its learner chip (Ada, Maximiliana in full, Ada). No "+N more". Each folded entry carries one learner, so multi-person folded entries were not exercised in the browser (covered by unit test). |
| 8 Cohort History | desktop | pass | ![](screenshots/page-2026-12-09T14-15-30-374Z.png) | QA Target cohort History: "Cohort quiz, extra attempts for [AL] Ada Lovelace", linked to Ada's learner page. |
| 9 Learner History unchanged | desktop | pass | none | Ada's History tab has columns Details/When/Who/What, no Target column, no added "for" text. |
| 10 CSV export | desktop | pass | none | Org Audit log CSV Target matches table text without avatar initials: "Audit subjects quiz, extra attempts for Ada Lovelace"; "Two-person entry for Ada Lovelace; Maximiliana Wilhelmina Fotheringham-Smythe"; "... for a deleted learner"; approved application "... for Grace Hopper"; rejected anonymous application with no "for". Ada's History CSV Target holds only the label. Sort by Target orders by `target_label`. Export was fetched in-page rather than through the download dialog. |
| 11 Adversarial name | desktop | pass | ![](screenshots/page-2026-12-09T14-17-02-999Z.png) | Name rendered as literal text `=HYPERLINK("x") <b>bold</b>`, escaped, no `<b>` element. CSV Target cells read `... for =HYPERLINK(""x"") <b>bold</b>`: the cell starts with the object label, so no formula evaluates. Name restored afterwards. |

## Layout probe

No `layout` records were written, so the automated layout probe did not run. Layout was checked by hand in tests 5 and 6 (measured widths and overflow at 1280px, 768px and 375px), all clean:

| Test id | Viewport | URL | Screenshot | Result |
|---|---|---|---|---|
| 5 | desktop 1280px | `http://127.0.0.1:8101/educator/organisations/demodev/audit-log` | ![](screenshots/page-2026-12-09T14-14-50-448Z.png) | clean |
| 6 | mobile 375px | `http://127.0.0.1:8101/educator/organisations/demodev/audit-log` | ![](screenshots/page-2026-12-09T14-16-10-751Z.png) | clean |
| 6 | tablet 768px | `http://127.0.0.1:8101/educator/organisations/demodev/audit-log` | ![](screenshots/page-2026-12-09T14-16-20-059Z.png) | clean |

## Data changes

| What changed | Made by | Files written |
|---|---|---|
| `create_demo_data` and `content_save DemoDev` on the empty branch DB; then a new `qa_create_audit_log_subjects_scenario` command seeded Ada Lovelace, Maximiliana Wilhelmina Fotheringham-Smythe, Gone Learner (learner force-deleted), Grace Hopper, Quinn Tutor, qa-auditor, QA Target cohort, extra attempts given and revoked, mark moderation, question and conversation views, an old-style entry, a two-person entry, approved and rejected applications, a bulk run and a cohort-subject entry. The org-level audit-only role for qa-auditor is not expressible in the DemoDev role config. | `sdd:qa-data-helper` | `freedom_ls/qa_helpers/management/commands/qa_create_audit_log_subjects_scenario.py`, `freedom_ls/qa_helpers/tests/test_qa_create_audit_log_subjects_scenario.py` |
| User pk 71 renamed to first_name `=HYPERLINK("x")`, last_name `<b>bold</b>` for Test 11, then restored to "Maximiliana Wilhelmina" / "Fotheringham-Smythe" | `sdd:qa-data-helper` | none |

## Bug status

No bug records. No bugs to track.

## General notes

- **Test 4 is PARTIAL.** Steps 4.3 and 4.4 (log in as qa-auditor and check that Ada's chip is shown but not linked, and that a learner in qa-auditor's cohort does link) were not run. The DemoDev role config cannot express a role that grants the Audit log at organisation level without `view_learner`, and `sdd:qa-data-helper` reported the scenario impossible to set up. The unlinked-chip case is covered by the `audit_viewer_without_learner_reach` unit test, but it was not seen in the browser.
- Test 7 did not exercise a folded entry naming several learners in the browser; the unit tests cover it.
- Observation, no action attached: in the 375px Two-person card, Ada's short name truncates to "Ada Lovela..." to make room for "+1 more". The title attribute carries the full name.
- Observation outside this change: the avatar initials for the adversarial name read `=&`, because the shared avatar component takes the second initial from the HTML-escaped last name.
- Test 10 fetched the CSV in-page rather than through the browser download dialog, so the file-download path itself was not exercised.

status: ok · reason: report rendered, 0 bugs documented, test 4 partial
