# Frontend QA report: Audit log Targets name the person the object belongs to

## Methodology

Screenshots were collected into `screenshots/` beside this report. Every image referenced below was checked and exists there. Tests ran in the browser against the plan `3. frontend_qa.md`; Test 10 (CSV) was verified by reading the downloaded files, so it has no screenshot.

Before testing, the branch was rebased onto main: 22 commits replayed, no conflicts, lost-change check passed, targeted tests 326 passed, force-pushed. The upstream change was config docs only; the post-rebase front-end smoke pass was covered by this full QA run.

## Diff scoping

Class: **FULL**. Triggering changed files include the audit target cell and detail templates (`audit_target.html`, `audit_row_detail.html`, `audit_target_person.html`), `educator_interface/panels/audit_log/targets.py` and `data_tables.py`, `audit_log/writer.py`, `course_applications/transitions.py`, `config/role_based_permissions/demodev.py`, plus docs, tests and spec files. Nothing was skipped: desktop, tablet and mobile passes all ran.

## Smoke gate

Passed. Pages loaded: `/` and `/educator/organisations/demodev/audit-log`.

## Design check

No design tests in this plan (no `-design` test), so none ran. No design states tested.

## Test results

| Test | Viewport | Result | Screenshot |
|---|---|---|---|
| 1 Each in-scope kind names the learner | desktop | pass | ![](screenshots/page-2026-12-09T19-05-19-152Z.png) |
| 2 Rows that must not change | desktop | pass | ![](screenshots/page-2026-12-09T19-05-57-748Z.png) |
| 3 Several people, deleted people, anonymous applicants | desktop | **fail** on 3.1 (B1); 3.2 to 3.4 pass | ![](screenshots/page-2026-12-09T19-05-57-748Z.png) |
| 4 Links follow what the viewer may open | desktop | pass (4.3/4.4 ran, see notes) | ![](screenshots/page-2026-12-09T19-06-48-497Z.png) |
| 5 Layout at 1280px | desktop | pass | ![](screenshots/page-2026-12-09T19-07-17-227Z.png) |
| 6 Phone cards | mobile | pass (Ada's short name truncates, B1) | ![](screenshots/page-2026-12-09T19-11-00-530Z.png) |
| 6 Phone cards | tablet | pass | ![](screenshots/page-2026-12-09T19-11-14-666Z.png) |
| 7 Bulk run row detail | desktop | pass | ![](screenshots/page-2026-12-09T19-07-29-173Z.png) |
| 8 Cohort History | desktop | pass | ![](screenshots/page-2026-12-09T19-07-48-867Z.png) |
| 9 Learner History unchanged | desktop | pass | ![](screenshots/page-2026-12-09T19-08-02-456Z.png) |
| 10 CSV export | desktop | pass | none |
| 11 Adversarial name | desktop | pass for the name text; initials defect is B2 | ![](screenshots/element-2026-12-09T19-09-18-384Z.png) |

## Bugs

### B1: Short learner name truncates beside '+1 more' in the Audit log Target cell

Manifestations: Test 3 (desktop). The same truncation also appears in Test 6 at mobile (375px).

![](screenshots/page-2026-12-09T19-05-57-748Z.png)
![](screenshots/page-2026-12-09T19-11-00-530Z.png)

- Expected: at 1280px, "Two-person entry for [Ada chip] +1 more" on one line, with Ada Lovelace's name in full (the plan's Test 3.1).
- Actual: the Target column is about 214px wide at 1280px. The cell wraps to two lines and the bold linked "Ada Lovelace" is ellipsized to "Ada Lovela..." to fit "+1 more". It is the same at 375px. As qa-auditor (unbolded, unlinked name) it fits. Fixing it means choosing how to make room (wider Target column, narrower What column, or accepting truncation of short names), which the spec does not settle.

### B2: Avatar initials show an HTML entity's '&' for a name starting with '<'

Manifestations: Test 11 initials check (desktop).

![](screenshots/element-2026-12-09T19-09-18-384Z.png)

- Expected: initials "=<" for a learner named `=HYPERLINK("x") <b>bold</b>`.
- Actual: initials "=&". The name reaches the panel framework's `initials` filter already HTML-escaped (`&lt;b&gt;...`), so the second initial is the "&" of the entity. The visible name text is correct. Pre-existing and outside this branch: the avatar chip and filter live in the extracted django-panel-framework package (`cotton/panel-avatar-chip.html`, `templatetags/panel_tags.py`).

## Layout probe

| Test | Viewport | URL | Screenshot | Result |
|---|---|---|---|---|
| 1 | desktop | `/educator/organisations/demodev/audit-log?audit_log-what=extra_attempts.given` | [shot](screenshots/page-2026-12-09T19-05-19-152Z.png) | clean |
| 3 | desktop | `/educator/organisations/demodev/audit-log?audit_log-page=2` | [shot](screenshots/page-2026-12-09T19-05-57-748Z.png) | clean |
| 4 | desktop | `/educator/organisations/demodev/audit-log?audit_log-page=2` | [shot](screenshots/page-2026-12-09T19-06-48-497Z.png) | clean |
| 5 | desktop | `/educator/organisations/demodev/audit-log?audit_log-page=2` | [shot](screenshots/page-2026-12-09T19-07-17-227Z.png) | clean |
| 7 | desktop | `/educator/organisations/demodev/audit-log?audit_log-page=2` | [shot](screenshots/page-2026-12-09T19-07-29-173Z.png) | clean |
| 8 | desktop | `/educator/organisations/demodev/cohorts/c3dc5718-0679-4f4a-baca-6e8ed10ea91f/__tabs/history` | [shot](screenshots/page-2026-12-09T19-07-48-867Z.png) | clean |
| 9 | desktop | `/educator/organisations/demodev/learners/c5cd5b73-07d9-4eca-a8a7-973deb533a40/__tabs/history` | [shot](screenshots/page-2026-12-09T19-08-02-456Z.png) | clean |
| 6 | mobile | `/educator/organisations/demodev/audit-log?audit_log-page=2` | [shot](screenshots/page-2026-12-09T19-11-00-530Z.png) | clean |
| 6 | tablet | `/educator/organisations/demodev/audit-log?audit_log-page=2` | [shot](screenshots/page-2026-12-09T19-11-14-666Z.png) | clean |

## Data changes

| What changed | How | Files written |
|---|---|---|
| Renamed learner user pk 71 (Maximiliana Wilhelmina Fotheringham-Smythe) to `=HYPERLINK("x")` / `<b>bold</b>` for Test 11, then restored the original name | `manage.py shell` | none |

## Bug status

| Bug | Title | Status |
|---|---|---|
| B1 | Short learner name truncates beside '+1 more' in the Audit log Target cell | **UNRESOLVED** — Short learner name truncates beside '+1 more' in the Audit log Target cell (reason: needs a layout decision: widen the Target column, narrow What, or accept truncating short names; the spec only says long names truncate) |
| B2 | Avatar initials show an HTML entity's '&' for a name starting with '<' | **UNRESOLVED** — Avatar initials show an HTML entity's '&' for a name starting with '<' (reason: pre-existing defect in the extracted django-panel-framework package; the fix goes through the paired package worktree and a release, not this branch's auto-fixer) |

Both bugs were triaged to the red lane; no fixer was spawned.

## General notes

- Tests 4.3 and 4.4 were blocked in the earlier run and now ran: the new DemoDev "Audit reader" role let qa-auditor@example.com see the log without learner reach. Ada and Grace chips showed but did not link; Maximiliana, in the auditor's cohort, linked. The earlier todo item about this can be considered superseded (observation only).
- Test 7: each folded entry in the seeded bulk run carries a single learner, so a multi-learner folded entry (the "list every learner, not +N more" case) was not exercised.
- Test 9 observation: the two QA-seeded `record_entry` rows (Cohort quiz, Old quiz) read "Extra quiz attempts given 0 extra attempts at" with nothing after "at". The seed called `record_entry` without the quiz-name parameter the description expects. Rows written by the real `give_extra_attempts` writer read fully. This is a seeding artefact, not a product defect.
- Test 10: the CSV was read with Python's csv module, not opened in a spreadsheet app. The adversarial Target cell starts with the object label, so a spreadsheet treats it as text. Sorting by Target orders rows by `target_label` only.
- Test 11: the Audit log shows the adversarial name as literal text with no `<b>` element, and the name was restored afterwards.

status: ok · reason: 2 bugs — 0 fixed, 2 unresolved; report rendered, screenshots verified
