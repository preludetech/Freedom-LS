# QA report: least-seen-first draw for quiz question pools

Result: all 5 tests passed (plus mobile and tablet checks). No bugs found.

## Methodology

I ran the plan in `3. frontend_qa.md` in a browser against the dev server. Screenshots were collected into `screenshots/` beside this report, and every image referenced below exists there. The smoke gate passed, so no steps were skipped.

Tests 1, 2 and 5 used the fresh learner `qa-pool-learner`. Test 3 used a second fresh learner, `qa-pool-learner-2`. Test 4 used `demodev`.

## Diff scoping

Class: FULL. Changed files:

- `freedom_ls/form_engine/factories.py`
- `freedom_ls/form_engine/migrations/0033_alter_formpage_draw.py`
- `freedom_ls/form_engine/models.py`
- `freedom_ls/form_engine/served_paper.py`
- `freedom_ls/form_engine/tests/test_served_paper.py`
- `freedom_ls/learner_interface/tests/demo_content/test_question_pools.py`
- the spec `.md` documents

The class is FULL because the spec `.md` files are not `.py` files. No template, static or admin file changed. Nothing was skipped, and everything ran, including the mobile and tablet passes.

## Smoke gate

Pass. Pages loaded: `/` and `/courses/functionality-demo-question-pools/1/`.

## Design check

No design states tested.

## Test results

| Test | Viewport | Result | Screenshot | Notes |
|---|---|---|---|---|
| 1 | desktop | pass | ![](screenshots/page-2026-12-08T20-52-52-212Z.png) | `qa-pool-learner` failed sitting 1 on purpose, because a passed quiz offers no retake. Sitting 1, page 1: closest to Sun, Red Planet, largest. Page 2: tides, seasons. Result 0/7. Sitting 2, page 1: most visible rings, live on, farthest (the 3 not served). Page 2: solar eclipse, comet (the 2 not served). Result out of 7. No question repeated. |
| 1 (page 2) | desktop | pass | ![](screenshots/page-2026-12-08T20-52-57-648Z.png) | Sitting 2 page 2 shows the eclipse and comet passages, neither served in sitting 1. |
| 1 (runner) | desktop | pass | ![](screenshots/page-2026-12-08T20-52-27-864Z.png) | Sitting 1 page 1 runner renders normally. |
| 2 | desktop | pass | ![](screenshots/page-2026-12-08T20-53-22-030Z.png) | Third sitting, page 1: largest, Red Planet, farthest. Page 2: seasons, comet. Full paper, no error, result 7/7. |
| 3 | desktop | pass | ![](screenshots/page-2026-12-08T20-57-24-195Z.png) | `qa-pool-learner-2` saw page 1 (closest, rings, farthest) and left. The course page offered Continue Form. Continuing gave the same page 1. Page 2 was comet, seasons, and the sitting was submitted (0/7). The new sitting's page 1 was live on, largest, Red Planet. Its page 2 was eclipse, tides. Nothing repeated and there was no error. |
| 3 (mobile) | mobile | pass | ![](screenshots/page-2026-12-08T20-57-32-075Z.png) | Quiz runner page 2 at 375 wide: passages, options and Next/Previous fit and read well. |
| 3 (result, mobile) | mobile | pass | ![](screenshots/page-2026-12-08T20-57-44-875Z.png) | Result page at 375 wide: score 4/7, review list, outline behind the menu button. |
| 3 (result, tablet) | tablet | pass | ![](screenshots/page-2026-12-08T20-57-49-822Z.png) | Result page at 768 wide: score 4/7 and review cards at full width, outline behind the menu button. |
| 4 | desktop | pass | ![](screenshots/page-2026-12-08T20-56-50-214Z.png) | The "show end with Quiz" quiz has no draw. Sat twice as `demodev`: each sitting served all 6 authored questions over 2 pages and the result page loaded. A 20 s retry cooldown applied between sittings, as configured. |
| 5 | desktop | pass | ![](screenshots/page-2026-12-08T20-54-14-364Z.png) | The educator learner-course page lists Attempts 1 to 3. Attempt 1 paper: closest, Red Planet, largest, tides x2, seasons x2 (matches Test 1 sitting 1). Attempt 2 paper: rings, live on, farthest, eclipse x2, comet x2 (matches sitting 2). |

## Layout probe

| Test id | Viewport | URL | Screenshot | Result |
|---|---|---|---|---|
| 1.1 | desktop | `/courses/functionality-demo-question-pools/1/` | ![](screenshots/page-2026-12-08T20-50-35-735Z.png) | clean |
| 1.runner | desktop | `/courses/functionality-demo-question-pools/1/fill_form/1` | ![](screenshots/page-2026-12-08T20-52-27-864Z.png) | clean |
| 2 | desktop | `/courses/functionality-demo-question-pools/1/complete` | ![](screenshots/page-2026-12-08T20-53-22-030Z.png) | clean |
| 5 | desktop | `/educator/organisations/demodev/quiz-attempts/<attempt 2>` | ![](screenshots/page-2026-12-08T20-54-14-364Z.png) | clean |
| 4 | desktop | `/courses/functionality-demo-show-end-with-quiz/2/complete` | ![](screenshots/page-2026-12-08T20-56-50-214Z.png) | clean |
| 3.mobile | mobile | `/courses/functionality-demo-question-pools/1/fill_form/2` | ![](screenshots/page-2026-12-08T20-57-32-075Z.png) | clean |
| 3.result.mobile | mobile | `/courses/functionality-demo-question-pools/1/complete` | ![](screenshots/page-2026-12-08T20-57-44-875Z.png) | clean |
| 3.result.tablet | tablet | `/courses/functionality-demo-question-pools/1/complete` | ![](screenshots/page-2026-12-08T20-57-49-822Z.png) | clean |

## Data changes

| What changed | Made by | Files written |
|---|---|---|
| Empty dev DB seeded: `create_demo_data --yes`, `content_save demo_content DemoDev`. `demodev@email.com` registered on the question pools and show-end-with-quiz courses. Fresh learner `qa-pool-learner@example.com` registered on the question pools course. | `sdd:qa-data-helper` | none |
| Second fresh learner `qa-pool-learner-2@example.com` registered on the question pools course, for Test 3. | `sdd:qa-data-helper` | none |

## Bug status

No bugs found, so there are no rows.

## General notes

- `demodev` passed sitting 1 (7/7), and a passed quiz offers no retake. Test 1 therefore used a fresh learner who failed sitting 1 on purpose.
- The demo questions on the no-draw quiz (Test 4) all read "Some question blah blah". I checked that quiz by count and page layout, not by question text. Test 4 step 4 ("same questions as the first sitting") is therefore confirmed only by count and layout.
- The 20 s retry cooldown on the Test 4 quiz is configured behaviour, not a defect.

status: ok · reason: report rendered, 0 bugs documented
