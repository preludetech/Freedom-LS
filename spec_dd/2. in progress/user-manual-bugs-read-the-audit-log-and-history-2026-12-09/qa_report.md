# Frontend QA report: Audit log Targets name the person the object belongs to

## Methodology

Screenshots were collected into `spec_dd/2. in progress/user-manual-bugs-read-the-audit-log-and-history-2026-12-09/screenshots/`. Every image linked below exists beside this report. Tests 4.1-4.2 and 10 have no screenshot (link navigation and CSV content were checked directly). Console errors were checked at all three viewports: none.

## Diff scoping

Class: FULL. Changed files that triggered it include `audit_target.html`, `audit_row_detail.html`, `audit_target_person.html`, `panels/audit_log/targets.py`, `panels/audit_log/data_tables.py`, `audit_log/writer.py`, `course_applications/transitions.py`, `config/role_based_permissions/demodev.py`, `pyproject.toml` and `uv.lock` (the lockfile change selected the full tier), plus docs, tests and spec files. Nothing was skipped: desktop, tablet and mobile passes all ran.

## Smoke gate

Pass. Pages loaded: `/` and `/educator/organisations/demodev/audit-log`.

Smoke screenshot: ![](screenshots/page-2026-12-11T04-25-15-234Z.png)

A first capture check (`page-2026-12-11T04-25-07-551Z.png`) showed the debug toolbar still open. The toolbar was hidden and the shot retaken. Not an app fault.

## Design check

No design states tested.

## Per-bug sections

### B1: Applied filter chip naming several values runs past the table card's right edge

Manifestations:
- Test 1.3, desktop (1280px)

![](screenshots/page-2026-12-11T04-26-02-644Z.png)

Expected: the table toolbar stays one row at desktop width and inside the card. A long applied-filter chip is capped and truncated, with the full text available as a tooltip (package visual checklist: "The table toolbar is one row at tablet and desktop widths").

Actual: with six What values selected at 1280px, the chip "What: Extra quiz attempts revoked, Application approved, Application rejected, Conversation viewed, Question detail viewed, Quiz mark moderated" is one unbroken line. It pushes the toolbar onto two rows, runs past the card and the viewport, and makes the document 1337px wide. The cause is pre-existing, in django-panel-framework's `cotton/panel-applied-filter.html` (`chip_text` joins every selected label). It is not in this branch's code. The Target cell content in this test was correct.

## Layout probe

| Test id | Viewport | URL | Screenshot | Result |
|---|---|---|---|---|
| smoke | desktop | /educator/organisations/demodev/audit-log | ![](screenshots/page-2026-12-11T04-25-15-234Z.png) | clean |
| 1 | desktop | /educator/organisations/demodev/audit-log?audit_log-what=extra_attempts.given | ![](screenshots/page-2026-12-11T04-25-48-015Z.png) | clean |
| 1.3 | desktop | /educator/organisations/demodev/audit-log?audit_log-what=(6 values) | ![](screenshots/page-2026-12-11T04-26-02-644Z.png) | overflow: document is 1337px wide in a 1280px viewport |
| 3 | desktop | /educator/organisations/demodev/audit-log?audit_log-page=2 | ![](screenshots/page-2026-12-11T04-26-35-528Z.png) | clean |
| 7 | desktop | /educator/organisations/demodev/audit-log?audit_log-page=2 | ![](screenshots/page-2026-12-11T04-26-44-888Z.png) | clean |
| 9 | desktop | /educator/organisations/demodev/learners/<ada>/__tabs/history | ![](screenshots/page-2026-12-11T04-27-06-189Z.png) | clean |
| 8 | desktop | /educator/organisations/demodev/cohorts/<qa-target>/__tabs/history | ![](screenshots/page-2026-12-11T04-27-32-133Z.png) | clean |
| 6 | mobile | /educator/organisations/demodev/audit-log?audit_log-page=2 | ![](screenshots/page-2026-12-11T04-27-53-994Z.png) | clean |
| 6 | tablet | /educator/organisations/demodev/audit-log?audit_log-what=extra_attempts.given | ![](screenshots/page-2026-12-11T04-28-01-525Z.png) | clean |
| 11 | desktop | /educator/organisations/demodev/audit-log?audit_log-what=extra_attempts.given | ![](screenshots/page-2026-12-11T04-30-24-417Z.png) | clean |
| 4.3 | desktop | /educator/organisations/demodev/audit-log?audit_log-what=extra_attempts.given | ![](screenshots/page-2026-12-11T04-30-40-832Z.png) | clean |

## Test results

| Test | Viewport | Result | Notes |
|---|---|---|---|
| 1 | desktop | pass | Every extra-attempts row reads label, muted "for", then chip. Old-way row, revoked, mark moderated, question viewed and conversation viewed all correct. |
| 1.3 | desktop | fail | Target content correct; the filter chip overflows (see B1). |
| 2 | desktop | pass | Learner-targeted rows show the person once with no "for". Cohort and org targets are plain text. Who column unchanged. |
| 3 | desktop | pass | Two-person entry shows "Ada Lovelace" in full with "+1 more" on the next line. Gone Learner reads "for a deleted learner" with a grey circle, no link and no UUID. The approved application reads "for Grace Hopper". The anonymous rejected application has no "for". |
| 4.1-4.2 | desktop | pass | As demodev, Ada's chip and Grace Hopper's chip open their learner pages. |
| 4.3-4.4 | desktop | pass | As qa-auditor, Ada's name and chip show with no link. A learner in the auditor's cohort does link. |
| 5 | desktop | pass | Long name is ellipsized with the full name in the title attribute. "for" and the chip share a line. Label never truncated. No horizontal scroll. |
| 6 | mobile, tablet | pass | One Target row per card. "Ada Lovelace" in full, "+1 more" on the next line. Nothing past the card edge (document 375px). |
| 7 | desktop | pass | Each folded entry lists its learner in full, no "+N more". |
| 8 | desktop | pass | Cohort History reads "Cohort quiz, extra attempts for [Ada chip]", linked. |
| 9 | desktop | pass | Learner History has When, Who, What only, no "for". Seeded hand-written entries read "0 extra attempts at" with no quiz name. This is seed data, not a product fault. |
| 10 | desktop | pass | CSV Target text matches the table. Unfiltered export matches the plan. Ada's History CSV holds only the label. Sort by Target orders by label. |
| 11 | desktop | pass | Name shows as literal text with no markup. Avatar initials read "=<". The CSV Target cell starts with the label, so no formula is evaluated. |

## Data changes

| What changed | Made by | Files written |
|---|---|---|
| Renamed learner user pk 71 (Maximiliana Wilhelmina Fotheringham-Smythe) to first_name `=HYPERLINK("x")`, last_name `<b>bold</b>` for Test 11. qa-auditor@example.com (pk 75) already had its password, verified email and DemoDev audit_reader role from an earlier run, so nothing was written for it. | sdd:qa-data-helper | none |
| Restored user pk 71's names to "Maximiliana Wilhelmina" / "Fotheringham-Smythe" after Test 11. | sdd:qa-data-helper | none |

## Bug status

- **FIXED** (commit: django-panel-framework `55e90dc`, pinned in FLS by `12d5f586a`) — Applied filter chip naming several values runs past the table card's right edge

Re-verified at 1280px: the toolbar stays on one row, the chip is capped at 448px and ends in an ellipsis with the full text as a tooltip, the remove control is still visible, and the document is 1280px wide. Spot-checked at 375px: the chip sits inside the card. The new `sm:max-w-md` class needs `npm run tailwind_build` in FLS to show up.

![](screenshots/page-2026-12-11T04-36-31-410Z.png)

- **FIXED** (commit: `9c6cf33ba`) — test run after the fixes: `freedom_ls/educator_interface/tests/panels/common/test_table_toolbar_markup.py::test_the_toolbar_with_a_filter_applied_renders_the_same_controls_in_order`. Its expected toolbar markup was updated to the new chip markup. The full local run had 21,403 passed with this single failure, and the failed-only re-run of the file passed 3 of 3.

## General notes

- Pre-step rebase: 28 commits replayed onto origin/main with no conflicts. The lost-change check exited 2 with REVIEW paths (educator-interface SKILL.md, pyproject.toml, uv.lock). The range-diff showed every commit unchanged. The makemigrations check and pre-commit were clean, and the branch was force-pushed. The upstream-change review found the direction unchanged. This full QA run covered the post-rebase front-end check at all three viewports.
- Both bugs from the previous QA run are confirmed fixed. Ada Lovelace's name is no longer truncated beside "+1 more" (desktop and mobile). Avatar initials for a name starting with "<" read "=<", not "=&".
- B1 comes from the django-panel-framework package, which is outside this branch's code.
- No design states exist for this spec, so there are no design comparisons.

status: ok · reason: 1 bug — 1 fixed, 0 unresolved; report rendered, screenshots verified
