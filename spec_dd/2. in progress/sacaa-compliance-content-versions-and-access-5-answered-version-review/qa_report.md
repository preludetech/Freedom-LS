# Frontend QA report: the version line on the Paper panel

## Methodology

Screenshots were collected into `screenshots/` beside this report, and every image linked below exists there. Tests ran against this branch's server as the admin, the non-holder viewer and the learner, at desktop (1920x1080), tablet (768x1024) and mobile (375x812) as the plan lists. The seed data came from `qa_create_question_versions_scenario` and `qa_create_version_line_scenario`.

## Diff scoping

Class: **FULL**. Skipped: nothing. Every viewport and every test ran.

The changed files that triggered it include:
- `freedom_ls/educator_interface/panels/common/badges.py`
- `freedom_ls/educator_interface/panels/learner/quiz_attempt.py`
- `freedom_ls/educator_interface/templates/educator_interface/panels/quiz_attempt_paper_region.html`
- `freedom_ls/educator_interface/templates/educator_interface/partials/quiz_attempt_version.html`
- the matching tests, `freedom_ls/form_engine/tests/helpers.py` and `freedom_ls/qa_helpers/management/commands/qa_create_version_line_scenario.py`
- the user manual pages and images under `docs/user_manual/`
- `docs/product/educator-interface.md`
- the spec directory files

## Smoke gate

**Pass.** Pages loaded: `/` and `/educator/organisations/demodev/quiz-attempts/0ab2072c-da72-48b5-958c-00452f1b6c2c`.

## Test results

All tests passed on every viewport run.

| Test | Viewport | Result | Screenshot | Notes |
|---|---|---|---|---|
| 1 Current, date, commit (S3) | desktop | pass | ![](screenshots/page-2026-12-08T11-35-07-498Z.png) | QA and QC: one row above the heading, green `Version 1 · Current`, muted `Saved 8 Dec 2026, 07:23` (site TZ is UTC; matches saved_at 07:23:28Z), `0123456` in 12px monospace with the full 40-char commit as title. The row precedes number and wording. Options, answer key, `Marked correct` and the mark-details button follow in order. 0 console errors. An earlier shot, ![](screenshots/page-2026-12-08T11-35-00-151Z.png), has the debug toolbar open (a prep slip, superseded). |
| 1 | mobile | pass | ![](screenshots/page-2026-12-08T11-38-06-951Z.png) | S3 at 375x812: hamburger menu, header stats stack, cards fit. Three rows, chips one line (20px), Current / Retired / Current. scrollWidth 375. |
| 2 Retired wins (S3, QB) | desktop | pass | ![](screenshots/page-2026-12-08T11-35-07-498Z.png) | QB badge `Version 1 · Retired` (not Superseded despite v2), second of three, v1 wording "What does QNH set the altimeter to read?", options and verdict present. Badge is chip-muted, the same tone `retired_badge()` uses for retired content. |
| 3 Superseded one line (S1) | desktop | pass | ![](screenshots/page-2026-12-08T11-35-22-841Z.png) | Q1 `Version 1 · Superseded (latest is 4)` in the yellow warning chip, wording "What is the reserve fuel for a VFR day flight?". Q2 `Version 1 · Current` green. Row one line (21px). No links in either row. S1's versions carry no commit, so the row ends at the date. |
| 3 | mobile | pass | ![](screenshots/page-2026-12-08T11-37-48-969Z.png) | Superseded chip one line (20px tall, 208px wide). `Saved …` wraps beneath it. Q2 Current row stays on one line. Question block and wording keep the full card width (309px both). scrollWidth 375 = viewport. |
| 3 | tablet | pass | ![](screenshots/page-2026-12-08T11-38-15-481Z.png) | Both rows one line (21px), Superseded warning chip distinct from Current. scrollWidth 768. |
| 4 No served paper (S4) | desktop | pass | ![](screenshots/page-2026-12-08T11-35-32-882Z.png) | Callout "This attempt predates the record of the served order… Answered questions show the version they were answered on; others show the current version." QA `Version 1 · Current` + date + 0123456. QB `Version 1 · Retired` with v1 wording. QC `Version not recorded`, no date or commit. The "quiz has changed since marked" warning also shows, because QC's answer was removed after marking to match the plan (see Data changes). That is correct product behaviour for the edited data. |
| 4 | mobile | pass | ![](screenshots/page-2026-12-08T11-37-58-889Z.png) | All three chips one line (20px). For QA and QB the date then the commit wrap beneath. `Version not recorded` alone. No sideways scroll. |
| 4 | tablet | pass | ![](screenshots/page-2026-12-08T11-38-23-894Z.png) | Callout full text, three rows each one line (21px) including date and commit. `Version not recorded` alone. |
| 5 Non-holder | desktop | pass | ![](screenshots/page-2026-12-08T11-37-11-626Z.png) | As `qa-version-nonholder@example.com`, S1 and S3: Paper shows only "Question detail is hidden: you do not have permission to view questions." 0 question-version elements. No `Version N`, Superseded, Retired or `Version not recorded` text in `#interface-main`. Header stats and Summary as for admin (S1 1/2 50% Passed; S3 3/3 100% Passed). Direct GET `<url>/__panels/paper?loaded=1` returns 200 with the hidden note and no version row, for both. |
| 5 | mobile | pass | ![](screenshots/page-2026-12-08T11-38-35-154Z.png) | Non-holder on S3 at 375x812: only the hidden note once the lazy panel loads. No version rows or text. No sideways scroll. |
| 6 Side effects | desktop | pass | ![](screenshots/page-2026-12-08T11-35-53-720Z.png) | The mark details quick view for S3 Q1 opens with `Marked correct` + `Remove mark` and 0 version rows. `question.viewed` entries went 50 -> 51 for one S3 Paper load (one per load, not per question); opening the quick view added none. The audit log shows one "Question detail viewed" row per load: ![](screenshots/page-2026-12-08T11-36-21-020Z.png). Reload gives the same three rows. Learner results `/courses/qa-versioned-course/1/complete` as versions-learner shows no version row, chip, date or commit: ![](screenshots/page-2026-12-08T11-37-25-893Z.png). Content preview of "QA Version Line Quiz" shows no version row: ![](screenshots/page-2026-12-08T11-36-57-255Z.png). |

## Design check

No design states tested. The run has no `design` records.

## Layout probe

| Test | Viewport | URL | Screenshot | Result |
|---|---|---|---|---|
| 1 | desktop | `/educator/organisations/demodev/quiz-attempts/0ab2072c-da72-48b5-958c-00452f1b6c2c` | ![](screenshots/page-2026-12-08T11-35-07-498Z.png) | clean |
| 3 | desktop | `/educator/organisations/demodev/quiz-attempts/f2950812-966a-4d21-be93-09f85d3e7537` | ![](screenshots/page-2026-12-08T11-35-22-841Z.png) | clean |
| 4 | desktop | `/educator/organisations/demodev/quiz-attempts/57e69b00-198b-4ccc-9e1c-e409d7f08b03` | ![](screenshots/page-2026-12-08T11-35-32-882Z.png) | clean |
| 5 | desktop | `/educator/organisations/demodev/quiz-attempts/f2950812-966a-4d21-be93-09f85d3e7537` | ![](screenshots/page-2026-12-08T11-37-11-626Z.png) | clean |
| 6 | desktop | `/educator/organisations/demodev/quiz-attempts/0ab2072c-da72-48b5-958c-00452f1b6c2c` (quick view) | ![](screenshots/page-2026-12-08T11-35-53-720Z.png) | clean |
| 6 | desktop | `/educator/organisations/demodev/audit-log` | ![](screenshots/page-2026-12-08T11-36-21-020Z.png) | clean |
| 6 | desktop | `/educator/organisations/demodev/courses/1cd73511-fba8-47a8-b938-ae82e0cca461/__tabs/content` (preview dialog) | ![](screenshots/page-2026-12-08T11-36-57-255Z.png) | clean |
| 6 | desktop | `/courses/qa-versioned-course/1/complete` | ![](screenshots/page-2026-12-08T11-37-25-893Z.png) | clean |
| 3 | mobile | `/educator/organisations/demodev/quiz-attempts/f2950812-966a-4d21-be93-09f85d3e7537` | ![](screenshots/page-2026-12-08T11-37-48-969Z.png) | clean |
| 4 | mobile | `/educator/organisations/demodev/quiz-attempts/57e69b00-198b-4ccc-9e1c-e409d7f08b03` | ![](screenshots/page-2026-12-08T11-37-58-889Z.png) | clean |
| 1 | mobile | `/educator/organisations/demodev/quiz-attempts/0ab2072c-da72-48b5-958c-00452f1b6c2c` | ![](screenshots/page-2026-12-08T11-38-06-951Z.png) | clean |
| 5 | mobile | `/educator/organisations/demodev/quiz-attempts/0ab2072c-da72-48b5-958c-00452f1b6c2c` | ![](screenshots/page-2026-12-08T11-38-35-154Z.png) | clean |
| 3 | tablet | `/educator/organisations/demodev/quiz-attempts/f2950812-966a-4d21-be93-09f85d3e7537` | ![](screenshots/page-2026-12-08T11-38-15-481Z.png) | clean |
| 4 | tablet | `/educator/organisations/demodev/quiz-attempts/57e69b00-198b-4ccc-9e1c-e409d7f08b03` | ![](screenshots/page-2026-12-08T11-38-23-894Z.png) | clean |

## Data changes

| What changed | Made by | Files written |
|---|---|---|
| Deleted QuestionAnswer `8a1fb947-0608-4e05-a96f-60275eb329f0` (S4, QC) in the dev DB. Reason: plan S4 needs QC unanswered, and `qa_create_version_line_scenario` answers all three. | Direct dev DB deletion | none |

## Bug status

No bugs. No `bug` records were written and no test failed.

## General notes

Observations:
- **Pre-step rebase.** The branch was rebased onto origin/main (16 commits, no conflicts, lost-change check pass). Main moved the ds/sdd/productivity/plugin-base plugins to control_plane_plugins; the upstream-change review found the direction unchanged. The remote full test run gave 20485 passed and 1 failed: `tests/test_user_docs_fls_wiring.py::test_flow_map_holds_the_fls_flows_once_it_has_any`, because main's quiz-disturbance manual flow was missing from `EXPECTED_FLOWS`. This was fixed in c5b43caf7 and pushed. Pre-commit is clean.
- **Stale docstring, outside the plan, not a failure.** The docstring of `question_version_badge` in `freedom_ls/educator_interface/panels/common/badges.py` says "Every tone is neutral or a warning", but Current renders as success (green), as the spec's Status table requires. The comment is stale; behaviour matches the spec.
- **Pre-existing, not from this branch.** The content preview's stats read "Questions 2" while listing three questions (retired QB is left out of the count). It was noted in the previous run too.

Nothing was left untested.

status: ok · reason: report rendered, 0 bugs documented
