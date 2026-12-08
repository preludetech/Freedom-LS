# QA report: sacaa-compliance-content-versions-and-access-5-answered-version-review

Result: 1 bug documented (B1, UNRESOLVED, red lane). Tests 1, 2, 3, 5 and 6 passed; Test 4 failed on desktop, mobile and tablet.

## Methodology

Test plan: `3. frontend_qa.md` in this directory. Server on port 8482, branch badge matched. Screenshots were collected into `screenshots/` beside this report, and every image referenced here exists in that folder. Test 4 was run at desktop, mobile (375) and tablet (768); Test 3 was run at all three; Test 1 at desktop and mobile.

Seed data: the commands `qa_create_question_versions_scenario` and `qa_create_version_line_scenario` were run. The scenario already existed, so they created nothing new.

## Diff scoping

Class: FULL. Changed files that triggered it:

- `freedom_ls/educator_interface/templates/educator_interface/panels/quiz_attempt_paper_region.html`
- `freedom_ls/educator_interface/templates/educator_interface/partials/quiz_attempt_version.html`
- `freedom_ls/educator_interface/panels/learner/quiz_attempt.py`
- `freedom_ls/educator_interface/panels/common/badges.py`
- `freedom_ls/qa_helpers/management/commands/qa_create_version_line_scenario.py`
- docs and spec files

Nothing was skipped. Everything ran.

## Smoke gate

Pass. Pages loaded: `/` and `/educator/organisations/demodev/quiz-attempts/0ab2072c-da72-48b5-958c-00452f1b6c2c`.

## Design check

No design-comparison tests are in this plan. None were run (no design states tested).

## Bug B1: Attempt with no served paper: version labels follow the review fix, not the spec, and the predates callout now misstates the wording shown

Manifestations:

- Test 4, desktop
- Test 4, mobile
- Test 4, tablet (no screenshot taken; rows were one line at 768 and the content failure was the same)

![](screenshots/page-2026-12-08T11-09-42-320Z.png)

![](screenshots/page-2026-12-08T11-12-31-325Z.png)

Expected: per the spec (Decisions and Tests) and this QA plan's Test 4, on S4 (served_paper None) every question reads "Version not recorded" (QB reads "Version not recorded · Retired"), with no date or commit, under the unchanged predates callout.

Actual: commit 05817bf4b (PR review fix) reads each answered question as the version its answer records. S4 therefore shows "Version 1 · Current", "Version 1 · Retired" and "Version 1 · Current", with date and commit. QB shows its v1 wording "What does QNH set the altimeter to read?", while the live wording is "What does setting QNH make the altimeter read?". The product docs and manual were updated to match the code, but the spec and the QA plan were not. The predates callout still ends "Question and option wording and the answer key are the quiz's current ones", which is no longer true for answered questions.

Red lane: the spec documents and the code disagree on the intended behaviour, so which is right is a product decision. If the review-fix behaviour stays, the callout wording is a copy decision as well.

## Layout probe

| Test id | Viewport | URL | Screenshot | Result |
|---|---|---|---|---|
| 1 | desktop | /educator/organisations/demodev/quiz-attempts/0ab2072c-da72-48b5-958c-00452f1b6c2c | ![](screenshots/page-2026-12-08T11-08-23-320Z.png) | clean |
| 3 | desktop | /educator/organisations/demodev/quiz-attempts/f2950812-966a-4d21-be93-09f85d3e7537 | ![](screenshots/page-2026-12-08T11-08-51-713Z.png) | clean |
| 4 | desktop | /educator/organisations/demodev/quiz-attempts/57e69b00-198b-4ccc-9e1c-e409d7f08b03 | ![](screenshots/page-2026-12-08T11-09-42-320Z.png) | clean |
| 6 | desktop | /educator/organisations/demodev/quiz-attempts/0ab2072c-da72-48b5-958c-00452f1b6c2c (quick view open) | ![](screenshots/page-2026-12-08T11-10-08-333Z.png) | clean |
| 6 | desktop | /educator/organisations/demodev/courses/1cd73511-fba8-47a8-b938-ae82e0cca461/__tabs/content (preview dialog) | ![](screenshots/page-2026-12-08T11-11-17-564Z.png) | clean |
| 5 | desktop | /educator/organisations/demodev/quiz-attempts/0ab2072c-da72-48b5-958c-00452f1b6c2c (non-holder) | ![](screenshots/page-2026-12-08T11-11-43-823Z.png) | clean |
| 6 | desktop | /courses/qa-versioned-course/1/complete (learner) | ![](screenshots/page-2026-12-08T11-11-55-902Z.png) | clean |
| 3 | mobile | /educator/organisations/demodev/quiz-attempts/f2950812-966a-4d21-be93-09f85d3e7537 | ![](screenshots/page-2026-12-08T11-12-17-914Z.png) | clean |
| 4 | mobile | /educator/organisations/demodev/quiz-attempts/57e69b00-198b-4ccc-9e1c-e409d7f08b03 | ![](screenshots/page-2026-12-08T11-12-31-325Z.png) | clean |
| 3 | tablet | /educator/organisations/demodev/quiz-attempts/f2950812-966a-4d21-be93-09f85d3e7537 | ![](screenshots/page-2026-12-08T11-12-46-637Z.png) | clean |

## Data changes

None. No data was changed by hand, and there are no data_change records.

## Bug status

| Bug | Status |
|---|---|
| B1 | **UNRESOLVED** — Attempt with no served paper: version labels follow the review fix, not the spec, and the predates callout now misstates the wording shown (reason: spec and QA plan say a sitting with no served paper reads "Version not recorded"; commit 05817bf4b reads answered questions as their recorded version. Pick one; if the review-fix behaviour stays, the predates callout wording and the spec and QA plan need updating) |

## Test results

| Test | Viewport | Result | Notes |
|---|---|---|---|
| 1 | desktop | pass | QA and QC read "Version 1 · Current" (success chip), muted "Saved 8 Dec 2026, 07:23" (site TIME_ZONE is UTC, matches the stored 07:23+00:00), and mono "0123456" with the full 40-char commit as its title. The row is the first child of each question block, above the number and wording. Options, answer key, verdict and mark details button are unchanged. No console errors. |
| 1 | mobile | pass | S3 at 375: chips on one line, date and commit wrap beneath, scrollWidth 375. |
| 2 | desktop | pass | QB reads "Version 1 · Retired" (chip-muted, data-tone=muted), not Superseded. It is second of three, with v1 wording "What does QNH set the altimeter to read?", options and verdict. |
| 3 | desktop | pass | Q1 "Version 1 · Superseded (latest is 4)" (warning/amber chip) with v1 wording; Q2 "Version 1 · Current" (green). Rows 21px tall, one line, no links. S1 versions have no commit, so no code element shows. |
| 3 | mobile | pass | Superseded chip on one line (20px); the date wraps beneath (row 45px); the question uses the full 309px card width; scrollWidth 375, no sideways scroll. |
| 3 | tablet | pass | Every version row is one line (21px) on S1, S3 and S4 at 768; scrollWidth 768. |
| 4 | desktop | fail | See B1. |
| 4 | mobile | fail | Badges fit one line at 375 (20px chips, no overflow). Same content failure as desktop. See B1. |
| 4 | tablet | fail | Rows are one line on S4 at 768. Same content failure. See B1. |
| 5 | desktop | pass | As the non-holder, S1 and S3 Paper shows only "Question detail is hidden: you do not have permission to view questions." There are 0 question-version elements, and none of "Version 1", "Superseded", "Retired" or "Version not recorded" in the page text. Header stats and Summary match the admin's. A direct GET of the paper panel (`?loaded=1`) for S1 and S3 returned 200, the hidden note, no version row and no leaked labels. |
| 6 | desktop | pass | The Mark details quick view for S3 Q1 opens with "Marked correct" and "Remove mark" and no version row. `question.viewed` audit entries went 36 to 37 for one Paper load (one entry, not one per question; counted in the DB). A reload gives the same three rows. The learner results page shows no version row, badge, date or commit. The content preview of "QA Version Line Quiz" has no version row. |

## General notes

- The first screenshot (`page-2026-12-08T11-08-14-197Z.png`) shows the debug toolbar opened by a prep misclick. It is not a page fault.
- Observation, outside the plan: the content preview's stats say "Questions 2" while listing three questions (retired QB is left out of the count). This predates the branch.
- Nothing was left untested.

status: ok · reason: report rendered, 1 bug documented
