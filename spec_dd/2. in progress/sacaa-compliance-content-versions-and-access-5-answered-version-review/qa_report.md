# QA report: the version line on the Paper panel

Result: all 6 tests passed. No bugs found.

## Methodology

Screenshots were collected into `screenshots/` beside this report. Every image linked below exists
there. Tests ran in the browser against this branch's server, at 1920x1080 (desktop), 768x1024
(tablet) and 375x812 (mobile). Not every test has a screenshot at every viewport: some checks were
made by measuring the DOM (element heights, `scrollWidth`) and those are noted with no image.

## Diff scoping

Class: `FULL`. Changed files that triggered it:

- `freedom_ls/educator_interface/panels/common/badges.py`
- `freedom_ls/educator_interface/panels/learner/quiz_attempt.py`
- `freedom_ls/educator_interface/templates/educator_interface/panels/quiz_attempt_paper_region.html`
- `freedom_ls/educator_interface/templates/educator_interface/partials/quiz_attempt_version.html`
- `freedom_ls/educator_interface/tests/panels/common/test_badges.py`
- `freedom_ls/educator_interface/tests/panels/learner/test_quiz_attempt.py`
- `freedom_ls/form_engine/tests/helpers.py`

Nothing was skipped. All viewports and all tests ran.

## Smoke gate

Passed. Pages loaded:

- `/`
- `/educator/organisations/demodev/quiz-attempts/0ab2072c-da72-48b5-958c-00452f1b6c2c`

## Design check

No design states tested.

## Test results

| Test | Viewport | Result | Screenshot | Notes |
|---|---|---|---|---|
| 1 Current, date, commit (S3) | desktop | pass | ![](screenshots/page-2026-12-08T07-24-33-538Z.png) | QA and QC read `Version 1 · Current` (success tone), then `Saved 8 Dec 2026, 07:23` in a `<time>`, then `0123456` in small monospace with the full 40-character commit as title. The row is first in each question, above number and wording. Wording, options, answer key, verdict and mark details button are unchanged. No console errors. Times are UTC, matching the Summary panel. |
| 2 Retired wins (S3, QB) | desktop | pass | ![](screenshots/page-2026-12-08T07-24-33-538Z.png) | QB reads `Version 1 · Retired` in a muted chip, not Superseded, despite its version 2. It is second of three, with version 1 wording, options and `Marked correct`. |
| 3 Superseded on one line (S1) | desktop | pass | ![](screenshots/page-2026-12-08T07-24-46-955Z.png) | Q1 reads `Version 1 · Superseded (latest is 4)` in amber, clearly unlike green Current. Wording is version 1's. Q2 reads `Version 1 · Current`. Row is one line. No links in the row. No commit shown because this scenario's versions have none. |
| 3 | tablet | pass | none (DOM measured) | Every row on S1, S3, S4 is one line. Badges 20px high. `scrollWidth` 768. |
| 3 | mobile | pass | ![](screenshots/page-2026-12-08T07-25-21-275Z.png) | Badge stays on one line (20px). Date wraps beneath on S1, commit wraps beneath on S3. Question keeps full card width (309px). `scrollWidth` 375, no sideways scroll. |
| 4 Version not recorded (S4) | desktop | pass | ![](screenshots/page-2026-12-08T07-24-57-823Z.png) | Predates callout shows with wording unchanged. QA and QC read `Version not recorded` with no date and no commit. QB reads `Version not recorded · Retired`. |
| 4 | tablet | pass | ![](screenshots/page-2026-12-08T07-25-17-025Z.png) | Full page as at desktop. |
| 4 | mobile | pass | none (DOM measured) | Each badge fits one line (20px). Widest ends at x=217. |
| 5 Non-holder viewer | desktop | pass | ![](screenshots/page-2026-12-08T07-27-59-419Z.png) | On S1 and S3 the Paper panel shows only the hidden-detail note. No `question-version` element and none of the words `Version 1`, `Superseded`, `Retired`, `Version not recorded`. Header stats and Summary show. A direct GET of `/__panels/paper?loaded=1` returns 200 with the note and no version row. |
| 6 Side effects | desktop | pass | none | Mark details quick view for S3 Q1 opens, shows the mark, no version row. One S3 load added one `question.viewed` audit entry (15 to 16). Reload gives identical rows. Learner results page `/courses/qa-versioned-course/1/complete` shows no version row, badge, date or commit. Course content preview of "QA Version Line Quiz" shows no version row. |

## Layout probe

All rows clean.

| Test | Viewport | URL | Screenshot | Result |
|---|---|---|---|---|
| 1 | desktop | `/educator/organisations/demodev/quiz-attempts/0ab2072c-da72-48b5-958c-00452f1b6c2c` | [link](screenshots/page-2026-12-08T07-24-33-538Z.png) | clean |
| 3 | desktop | `/educator/organisations/demodev/quiz-attempts/f2950812-966a-4d21-be93-09f85d3e7537` | [link](screenshots/page-2026-12-08T07-24-46-955Z.png) | clean |
| 4 | desktop | `/educator/organisations/demodev/quiz-attempts/57e69b00-198b-4ccc-9e1c-e409d7f08b03` | [link](screenshots/page-2026-12-08T07-24-57-823Z.png) | clean |
| 3 | mobile | S1, S3, S4 attempt reviews | [link](screenshots/page-2026-12-08T07-25-21-275Z.png) | clean |
| 4 | tablet | S1, S3, S4 attempt reviews | [link](screenshots/page-2026-12-08T07-25-17-025Z.png) | clean |
| 5 | desktop | `/educator/organisations/demodev/quiz-attempts/0ab2072c-da72-48b5-958c-00452f1b6c2c` (non-holder) | [link](screenshots/page-2026-12-08T07-27-59-419Z.png) | clean |

## Data changes

| What changed | Made by | Files written |
|---|---|---|
| The dev DB was empty (no DemoDev site). It was seeded with `create_demo_data --yes`, `content_save demo_content DemoDev` and `qa_create_question_versions_scenario`. A new command then added S3, S4, Q1 revised to v4, and the non-holder viewer. | `create_demo_data --yes`, `content_save demo_content DemoDev`, `qa_create_question_versions_scenario`, `qa_create_version_line_scenario` | `freedom_ls/qa_helpers/management/commands/qa_create_version_line_scenario.py` (new, untracked) |

## Bug status

No `bug` records. Nothing to list.

## General notes

- The plan's setup needed seeded data the repo did not yet have, so the run added the
  `qa_create_version_line_scenario` command. It is untracked and should be committed if it is to
  stay.
- Tablet and mobile checks for tests 3 and 4 were partly done by measuring the DOM, so some of
  those rows have no screenshot.
- Dates are shown in UTC, the same as the Summary panel. The plan says "the site's local time"; the
  two agree in this setup, so this was not treated as a failure.

status: ok · reason: report rendered, 0 bugs documented
