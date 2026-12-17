# Frontend QA report: the retire-content seeds retire their own content

Result: one bug found. Every browser check passed. The seed's printed "Retired at" time is wrong on a re-run (B1, below).

## Methodology

The test plan is `3. frontend_qa.md` in this folder. The dev database was reset to the baseline (`create_demo_data --yes`, `content_save demo_content DemoDev`, `qa_create_dev_org_baseline`) and seeded as the plan's section 0 directs. Screenshots were collected into `screenshots/` beside this report. All ten images referenced below exist there. The run did not abort.

## Diff scoping

Class: FULL. Changed files that triggered it:

- `.claude/user-docs/flows.md`
- `freedom_ls/qa_helpers/management/commands/qa_create_retire_walkthrough_scenario.py`
- `freedom_ls/qa_helpers/management/commands/qa_create_retired_content_scenario.py`
- `freedom_ls/qa_helpers/retirement.py`
- `freedom_ls/qa_helpers/retirement_content.py`
- tests under `freedom_ls/qa_helpers/tests/`
- spec documents

Everything ran. No template changed, so the mobile and tablet passes covered only the cohort report and learner pages (tests 2.2, 3.2 and 1.2), not every page.

## Smoke gate

Pass. Pages loaded: `/` and `/educator/organisations/your-brand/learners`.

## Design check

No design states tested.

## Test results

| Test | Viewport | Result | Screenshot |
|---|---|---|---|
| 1.1 Start URL opens Your Brand, switcher shows its logo | desktop | pass | ![](screenshots/page-2026-12-17T09-53-10-958Z.png) |
| 1.2 Learner list shows the five seed learners | desktop | pass | ![](screenshots/page-2026-12-17T09-53-10-958Z.png) |
| 1.3 DemoDev does not list the seed's people | desktop | pass | none (search results only) |
| 2.2 Cold Store Procedures Retired badge, Progress as of, 2 of 7 (29%), Charging the Battery Retired | desktop | pass | ![](screenshots/page-2026-12-17T09-54-11-052Z.png) |
| 2.3 Quiz confusions show retired question and option | desktop | pass | ![](screenshots/page-2026-12-17T09-54-11-052Z.png) |
| 2.4 No "QA" or "Retire" on the page | desktop | pass (see notes) | ![](screenshots/page-2026-12-17T09-54-11-052Z.png) |
| 3.1 Yusuf Karim's Courses tab: retired course, no Restart course | desktop | pass | ![](screenshots/page-2026-12-17T09-54-35-170Z.png) |
| 3.2 Quiz sitting shows "Version 1 · Retired" | desktop | pass | ![](screenshots/page-2026-12-17T09-54-54-944Z.png) |
| 4.2 Report unchanged after the second seed runs twice | desktop | pass | none (text compared, database stamps checked) |
| 4.3 Night Shift Stock Team report and retired option | desktop | pass | ![](screenshots/page-2026-12-17T09-56-12-714Z.png) |
| 4.4 Walkthrough re-run leaves both reports unchanged | desktop | pass | none (text compared) |
| 4.seed-summary Seed prints the real retirement time | desktop | **fail** (B1) | none |
| 5.1 Demo content has no Retired badge | desktop | pass | ![](screenshots/page-2026-12-17T09-57-01-974Z.png) |
| 5.2 No "QA Retire Cohort" in DemoDev | desktop | pass | none (search results only) |
| 2.2 Cohort report at 375px | mobile | pass | ![](screenshots/page-2026-12-17T09-58-26-032Z.png) |
| 3.2 Quiz sitting at 375px | mobile | pass | ![](screenshots/page-2026-12-17T09-58-35-841Z.png) |
| 1.2 Learner list at 768px | tablet | pass | ![](screenshots/page-2026-12-17T09-58-47-256Z.png) |

Details worth keeping:

- 1.2: the list shows Hugo Lambert, Ingrid Olsen, Thandi Nkosi, Yusuf Karim and Zodwa Mthembu, all `@yourbrand.test`.
- 1.3: searches in DemoDev for yourbrand, Karim, Olsen, Nkosi, Mthembu and Lambert each return "No learners match these filters." The control search "Alice" finds one learner.
- 2.2: Yusuf is on 2 of 7 (29%), Ingrid on 6 of 7, Thandi on 0 of 7. In Forklift Operator Induction, Ingrid is on 2 of 4 (50%).
- 2.3: "Where do damaged goods go?" is Retired, and "Back on the shelf" shows x2 across 2 of 3 learners.
- 3.2: in Stock Handling Quiz attempt 1, "Back on the shelf" is marked incorrect. The other two questions read "Version 1 · Current".
- 4.2: after two runs of `qa_create_retired_content_scenario`, the Warehouse Induction Retire Review report reads the same as in test 2, "Progress as of 17 Dec 2026" included. The course, topic, question and option all still carry the walkthrough's stamp 09:52:20.408933.
- 4.3: the cohort Night Shift Stock Team is in Your Brand. "How many pallets high may you stack in aisle C?" is live with no badge. Its option "As high as the racking allows" is Retired, x1, 1 of 2 learners. The learners are Pieter van Wyk and Amara Osei, both `@yourbrand.test`.
- 5.1: across all three pages of DemoDev's course list, the only Retired badge is on Cold Store Procedures. In the database, both demo courses, "What to Expect" and "What colour is the sky at midday?" have `retired_at` NULL.
- 5.2: searching DemoDev cohorts for "Retire", "Warehouse" and "Night Shift" matches nothing. "QA cohort" finds the baseline's own three cohorts.

## B1: Seed re-run prints a retirement time no row carries

Manifestation: test 4.seed-summary, desktop. No screenshot; this is terminal output.

Expected: when the shared retirement is already in place, `qa_create_retired_content_scenario` and a re-run of `qa_create_retire_walkthrough_scenario` print the `retired_at` the retired rows carry (here 2026-12-17 09:52:20.408933). The tester then notes the real stamp.

Actual: each re-run prints "Retired at" with a fresh time (09:55:15.93 and 09:56:33.02). `retire()` in `freedom_ls/qa_helpers/retirement.py` returns `timezone.now()` even when it stamped no row, and the seeds print that return value. The rows keep 09:52:20.408933.

## Layout probe

| Test | Viewport | URL | Screenshot | Result |
|---|---|---|---|---|
| 1.1 | desktop | `/educator/organisations/your-brand/learners` | ![](screenshots/page-2026-12-17T09-53-05-031Z.png) | clean |
| 1.1 | desktop | `/educator/organisations/your-brand/learners` | ![](screenshots/page-2026-12-17T09-53-10-958Z.png) | clean |
| 2.2 | desktop | `/educator/organisations/your-brand/cohorts/<cohort>/__tabs/report` | ![](screenshots/page-2026-12-17T09-54-11-052Z.png) | clean |
| 3.1 | desktop | `/educator/organisations/your-brand/learners/<pk>/__tabs/courses` | ![](screenshots/page-2026-12-17T09-54-35-170Z.png) | clean |
| 3.2 | desktop | `/educator/organisations/your-brand/quiz-attempts/<pk>` | ![](screenshots/page-2026-12-17T09-54-54-944Z.png) | clean |
| 4.3 | desktop | `/educator/organisations/your-brand/cohorts/<night shift>/__tabs/report` | ![](screenshots/page-2026-12-17T09-56-12-714Z.png) | clean |
| 5.1 | desktop | `/educator/organisations/demodev/courses` | ![](screenshots/page-2026-12-17T09-57-01-974Z.png) | clean |
| 2.2 | mobile | `/educator/organisations/your-brand/cohorts/<cohort>/__tabs/report` | ![](screenshots/page-2026-12-17T09-58-26-032Z.png) | clean |
| 3.2 | mobile | `/educator/organisations/your-brand/quiz-attempts/<pk>` | ![](screenshots/page-2026-12-17T09-58-35-841Z.png) | clean |
| 1.2 | tablet | `/educator/organisations/your-brand/learners` | ![](screenshots/page-2026-12-17T09-58-47-256Z.png) | clean |

## Data changes

No data changes.

## Bug status

| Bug | Status |
|---|---|
| B1 | **FIXED** (commit: 11b0913b3) — Seed re-run prints a retirement time no row carries |
| B1 tests | **FIXED** (commit: 11b0913b3) — test run after the fixes: freedom_ls/qa_helpers/tests (796 passed) |

## General notes

Test plan wording drift. None of these is a bug:

- Course one is "Forklift Operator Induction". The plan suggested "Forklift Safety Basics", but another seed owns that slug.
- The demo courses are titled "Warehouse Induction Programme" and "Stock Count Practice". The plan names them "Functionality Demo - Course Parts" and "Functionality Demo - shuffled quiz".
- The cohort "Warehouse Induction Retire Review" contains "Retire" by the user's decision in `answers.md` (keep the cohort name). The plan's "no cohort contains Retire" clause in test 2.4 is a wording error.

Not tested: no template changed, so no further mobile or tablet pages were visited beyond the three listed. Tests 1.3, 4.2, 4.4 and 5.2 rely on search results, text comparison and database checks, so they have no screenshot. The Night Shift cohort report (4.3) was checked on desktop only.

status: ok · reason: 1 bug — 1 fixed, 0 unresolved; report rendered, screenshots verified
