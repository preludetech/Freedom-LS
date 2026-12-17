# Frontend QA report (second run, after the pull-request review fixes)

Result: every test in `3. frontend_qa.md` passed. No bugs found.

## Methodology

Screenshots were collected into `screenshots/` beside this report. All 12 referenced PNGs exist there. Compression ran and no PNG was over the size limit.

Setup followed section 0 of the plan:
- The dev database was dropped, recreated and migrated.
- The baseline was loaded with `create_demo_data --yes`, `content_save demo_content DemoDev` and `qa_create_dev_org_baseline`.
- `qa_create_retire_walkthrough_scenario` and `qa_apply_persona_map .claude/user-docs/personas.md` ran next.
- The server ran on port 8384 and the branch badge matched this branch.
- The stored `retired_at` is 2026-12-17 16:40:02.627290+00:00.

This run re-checks the work after the review fixes. Those fixes changed only seed code. The walkthrough seed now keeps its cohort active on its own three courses only, and the seed-owned content refuses a second site. The first run's bug B1 (a seed re-run printed a fresh "Retired at" time) was fixed before the PR. Test 4.seed-summary re-checks it and passes.

## Diff scoping

Class: FULL. Changed files that triggered it:
- `.claude/user-docs/flows.md`
- `freedom_ls/qa_helpers/management/commands/qa_create_retire_walkthrough_scenario.py`
- `freedom_ls/qa_helpers/management/commands/qa_create_retired_content_scenario.py`
- `freedom_ls/qa_helpers/retirement.py`
- `freedom_ls/qa_helpers/retirement_content.py`
- `freedom_ls/qa_helpers/tests/...`
- spec docs and screenshots

Non-`.py` files (the flows doc and spec docs) make the class FULL (rule 4). Nothing was skipped. No templates changed, so the mobile and tablet passes were a light pass: a few pages at 375px and 768px instead of every test.

## Smoke gate

Pass. Pages loaded: `/` and `/educator/organisations/your-brand/learners`.

## Design check

No design states tested. The plan has no design tests.

## Layout probe

All rows are `clean`. Screenshot paths are relative to this report.

| Test id | Viewport | URL | Screenshot | Result |
|---|---|---|---|---|
| 1.1 | desktop | `/educator/organisations/your-brand/learners` | [page-2026-12-17T16-40-51-171Z.png](screenshots/page-2026-12-17T16-40-51-171Z.png) | clean |
| 2.2 | desktop | `/educator/organisations/your-brand/cohorts/<cohort>/__tabs/report` | [page-2026-12-17T16-41-34-973Z.png](screenshots/page-2026-12-17T16-41-34-973Z.png) | clean |
| 2.3 | desktop | `/educator/organisations/your-brand/cohorts/<cohort>/__tabs/report` | [page-2026-12-17T16-41-41-021Z.png](screenshots/page-2026-12-17T16-41-41-021Z.png) | clean |
| 3.1 | desktop | `/educator/organisations/your-brand/learners/<pk>/__tabs/courses` | [page-2026-12-17T16-42-09-520Z.png](screenshots/page-2026-12-17T16-42-09-520Z.png) | clean |
| 3.2 | desktop | `/educator/organisations/your-brand/quiz-attempts/<pk>` | [page-2026-12-17T16-42-31-434Z.png](screenshots/page-2026-12-17T16-42-31-434Z.png) | clean |
| 4.3 | desktop | `/educator/organisations/your-brand/cohorts/<cohort>/__tabs/report` | [page-2026-12-17T16-43-11-408Z.png](screenshots/page-2026-12-17T16-43-11-408Z.png) | clean |
| 5.1 | desktop | `/educator/organisations/demodev/courses/<pk>/__tabs/content` | [page-2026-12-17T16-44-20-837Z.png](screenshots/page-2026-12-17T16-44-20-837Z.png) | clean |
| 5.1 | desktop | `/educator/organisations/demodev/courses/<pk>/__tabs/content` | [page-2026-12-17T16-44-31-750Z.png](screenshots/page-2026-12-17T16-44-31-750Z.png) | clean |
| 2.2 | mobile | `/educator/organisations/your-brand/cohorts/<cohort>/__tabs/report` | [page-2026-12-17T16-44-54-339Z.png](screenshots/page-2026-12-17T16-44-54-339Z.png) | clean |
| 3.2 | mobile | `/educator/organisations/your-brand/quiz-attempts/<pk>` | [page-2026-12-17T16-45-04-005Z.png](screenshots/page-2026-12-17T16-45-04-005Z.png) | clean |
| 3.2 | mobile | `/educator/organisations/your-brand/quiz-attempts/<pk>` | [page-2026-12-17T16-45-08-746Z.png](screenshots/page-2026-12-17T16-45-08-746Z.png) | clean |
| 1.2 | tablet | `/educator/organisations/your-brand/learners` | [page-2026-12-17T16-45-17-469Z.png](screenshots/page-2026-12-17T16-45-17-469Z.png) | clean |

## Test results

| Test | Viewport | Result | Notes |
|---|---|---|---|
| 1.1 | desktop | pass | Fresh session. The Start URL opens Your Brand and the switcher shows its logo. ![](screenshots/page-2026-12-17T16-40-51-171Z.png) |
| 1.2 | desktop | pass | 5 learners: Hugo Lambert, Ingrid Olsen, Thandi Nkosi, Yusuf Karim, Zodwa Mthembu, all `@yourbrand.test`. No "QA", "Retire A/B" or `@example.com`. |
| 1.3 | desktop | pass | DemoDev searches for the seed's people return nothing. The control search "Alice" returns a row. |
| 2.2 | desktop | pass | Cold Store Procedures has a Retired badge and "Progress as of 17 Dec 2026". Yusuf 2 of 7 (29%), Ingrid 6 of 7 (86%), Thandi 0 of 7. Ingrid's last item in Forklift Operator Induction is "Charging the Battery", Retired. ![](screenshots/page-2026-12-17T16-41-34-973Z.png) |
| 2.3 | desktop | pass | "Where do damaged goods go?" is Retired. "Back on the shelf" is Retired x2, 2 of 3 learners. ![](screenshots/page-2026-12-17T16-41-41-021Z.png) |
| 2.4 | desktop | pass | The only "Retire" text is the cohort name, which the user chose to keep (see General notes). |
| 3.1 | desktop | pass | Yusuf Karim's Courses tab: Cold Store Procedures is Retired, 29%, 2 of 7, with no Restart course. ![](screenshots/page-2026-12-17T16-42-09-520Z.png) |
| 3.2 | desktop | pass | Stock Handling Quiz attempt 1: the damaged-goods question reads "Version 1 · Retired" and "Back on the shelf" is marked incorrect. Other questions read "Current". ![](screenshots/page-2026-12-17T16-42-31-434Z.png) |
| 4.2 | desktop | pass | After two runs of the second seed, the walkthrough report (minus the "Figures as of" clock) hashes the same as in test 2 (1abe8e6f155b4070). |
| 4.3 | desktop | pass | Cohort "Night Shift Stock Team" in Your Brand. "As high as the racking allows" is Retired x1, 1 of 2 learners, on a question without a badge. Learners Pieter van Wyk and Amara Osei, `@yourbrand.test`. ![](screenshots/page-2026-12-17T16-43-11-408Z.png) |
| 4.seed-summary | desktop | pass | Every re-run of both seeds printed "Retired at 2026-12-17 16:40:02.627290", the stamp the retired rows carry. This re-checks fixed bug B1. |
| 4.4 | desktop | pass | After another walkthrough re-run both reports hash as before (1abe8e6f155b4070 and 1a0adb3a3d6cbd0e). The printed "Retired at" matches the stored stamp. The walkthrough cohort still shows Courses 3, so the review fix holds. |
| 5.1 | desktop | pass | Neither demo course has a Retired badge across all 3 pages of DemoDev's course list. "What to Expect" shows none. The DB has `retired_at` NULL for both courses, "What to Expect" and the sky question. ![](screenshots/page-2026-12-17T16-44-31-750Z.png) |
| 5.2 | desktop | pass | DemoDev cohort searches for Retire, Warehouse and Night Shift match nothing. The control "QA cohort" finds the baseline's three cohorts. |
| 2.2 | mobile | pass | At 375px the Retired badge and "Progress as of" line are readable. The table scrolls inside its own region and page scrollWidth is 375. ![](screenshots/page-2026-12-17T16-44-54-339Z.png) |
| 3.2 | mobile | pass | "Version 1 · Retired" and the learner's answer fit at 375px. The header stacks the score figures cleanly. ![](screenshots/page-2026-12-17T16-45-08-746Z.png) |
| 1.2 | tablet | pass | At 768px the learner list switches to cards. Cold Store Procedures has its Retired badge. The Night Shift learners from test 4 are now listed, all `@yourbrand.test`. ![](screenshots/page-2026-12-17T16-45-17-469Z.png) |

## Data changes

No data changes. The plan's own setup reset is not a data change.

## Bug status

No bugs. No bug records were written and no fixer was spawned.

## General notes

- Plan wording drift recorded in the first run, still true:
  - The plan's "Forklift Safety Basics" is seeded as "Forklift Operator Induction", because another seed owns that slug.
  - The plan's demo course names are now titled "Warehouse Induction Programme" and "Stock Count Practice".
  - The cohort name "Warehouse Induction Retire Review" contains "Retire" by the user's decision in `answers.md`, so test 2.4's clause about the cohort is a plan wording error. Nothing else on the page contains "QA" or "Retire".
- Test 1.3 and the DemoDev checks searched the learner and cohort lists. They did not need screenshots, so none were taken.
- Nothing tangential seemed out of place.

status: ok · reason: report rendered, no bugs found, 12 screenshots verified
