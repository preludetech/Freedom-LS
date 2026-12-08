# QA report: educators give a learner extra quiz attempts

Test plan: `3. frontend_qa.md`. Result: 3 bugs (B1, B2, B3); every other test passed.

## Methodology

Screenshots were collected into `screenshots/` beside this report, and every image referenced here exists there. The run was driven in the browser at 1920x1080 (desktop), 375x812 (mobile) and 768x1024 (tablet) against the seeded `qa_create_extra_attempts_scenario` data. Tests 1, 4 and 6 ran at all three viewports, and test 12 ran at all three. The rest ran on desktop.

## Diff scoping

Class: FULL. The changed files that triggered it:

- `freedom_ls/educator_interface/templates/...`
- `freedom_ls/educator_interface/panels/learner/*.py`
- `freedom_ls/learner_progress/*.py`
- `freedom_ls/reports/*.py`
- `docs/...`

Nothing was skipped. Everything ran.

## Smoke gate

Outcome: pass. Pages loaded: `/` and `/educator/organisations/demodev/learner-courses/<extra-spent>`.

## Design check

No design states tested.

## Bug B1: Quiz results shows attempt rows with a collapsed chevron after a give or revoke refreshes the page

Manifestations:

- `1.5-toggle` (desktop)
- `1.6-toggle` (mobile)
- `4.3-4.4` (desktop)
- `6.4-6.6` (desktop)

![](screenshots/page-2026-12-08T13-48-35-125Z.png)
![](screenshots/page-2026-12-08T13-49-56-411Z.png)
![](screenshots/page-2026-12-08T13-53-02-906Z.png)

Expected: after the action's refresh, each Quiz results quiz row is collapsed (`child_rows_collapsed = True`). The attempt rows are hidden, the chevron points down and `aria-expanded=false`. If a row stays open, its chevron points up and `aria-expanded=true`.

Actual: after the refresh the Attempt 1 and Attempt 2 child rows (child cards on a phone) are visible, while the row toggle has `aria-expanded=false` and the chevron points down. This happens even when the row was never expanded. A fresh navigation shows the rows collapsed correctly. The Extra attempts panel, which is not collapsed by default, is unaffected.

## Bug B2: Extra attempts panel stays a cramped table at 768px while Quiz results above it switches to cards

Manifestations:

- `1.tablet-siblings` (tablet)
- `6.7` (tablet)

![](screenshots/page-2026-12-08T13-50-17-864Z.png)
![](screenshots/page-t6-panel-768.png)

Expected: sibling panels on the learner course page switch to cards at the same width. The Extra attempts panel uses its card template at 768px, like Quiz results.

Actual: `LearnerCourseExtraAttemptsTable` (`freedom_ls/educator_interface/panels/learner/learner_course.py`) has `card_template_name` but not `cards_when_narrow = True`. At 768px it renders a 5-column table under a Quiz results panel already drawn as cards. "Capped quiz" and the "Extra attempts" header wrap, the reason wraps leaving a lone "2", and the Actions header sits far from the Quiz column. There is no horizontal overflow.

## Bug B3: Revoke refusal says "1 unused extra attempts" (plural with a count of one)

Manifestation: `9.3-copy` (desktop).

![](screenshots/page-t9-stale-revoke.png)

Expected: "Gail Extra has only 1 unused extra attempt left." Singular for 1, plural otherwise, as the plan's test 9.3 words it.

Actual: "Gail Extra has only 1 unused extra attempts left." The text comes from `freedom_ls/learner_progress/extra_attempts.py:240`, which formats `{n} unused extra attempts` with no pluralisation. The spec's copy table also has no singular form, so the fix may need the spec copy amended.

## Layout probe

| Test id | Viewport | URL | Screenshot | Result |
|---|---|---|---|---|
| 1.1 | desktop | /educator/organisations/demodev/learner-courses/&lt;extra-spent&gt; | ![](screenshots/page-2026-12-08T13-48-10-803Z.png) | clean |
| 1.3 | desktop | .../learner-courses/&lt;extra-spent&gt; (give dialog) | ![](screenshots/page-2026-12-08T13-48-23-579Z.png) | clean |
| 1.5 | desktop | .../learner-courses/&lt;extra-spent&gt; | ![](screenshots/page-2026-12-08T13-48-35-125Z.png) | clean |
| 1.6 | mobile | .../learner-courses/&lt;extra-spent&gt; | ![](screenshots/page-2026-12-08T13-49-16-456Z.png) | clean |
| 1.6 | mobile | .../learner-courses/&lt;extra-spent&gt; (give sheet) | ![](screenshots/page-2026-12-08T13-49-29-404Z.png) | clean |
| 1.tablet | tablet | .../learner-courses/&lt;extra-spent&gt; | ![](screenshots/page-2026-12-08T13-50-17-864Z.png) | clean (the Extra attempts panel table is recorded under B2) |
| 2.2 | desktop | /courses/extra-attempts-qa-course/1/ | ![](screenshots/page-2026-12-08T13-50-48-636Z.png) | clean |
| 2.3 | desktop | /courses/extra-attempts-qa-course/1/complete | ![](screenshots/page-2026-12-08T13-51-42-529Z.png) | clean |
| 3.2 | desktop | .../learner-courses/&lt;extra-given&gt; (give dialog, error) | ![](screenshots/page-2026-12-08T13-52-13-742Z.png) | clean |
| 4.2 | desktop | .../learner-courses/&lt;extra-waiting&gt; (give dialog) | ![](screenshots/page-2026-12-08T13-52-47-060Z.png) | clean |
| 4.4 | desktop | .../learner-courses/&lt;extra-waiting&gt; | ![](screenshots/page-2026-12-08T13-53-02-906Z.png) | clean |
| 4.mobile | mobile | .../learner-courses/&lt;extra-waiting&gt; (give sheet) | ![](screenshots/page-2026-12-08T13-53-26-821Z.png) | clean |
| 4.tablet | tablet | .../learner-courses/&lt;extra-waiting&gt; (give dialog) | ![](screenshots/page-t4-dialog-768.png) | clean |
| 4.5 | desktop | /courses/extra-attempts-qa-course/2/ | ![](screenshots/page-2026-12-08T13-53-51-932Z.png) | clean |
| 5.2 | desktop | /educator/organisations/demodev/quiz-attempts/&lt;extra-spent latest&gt; | ![](screenshots/page-2026-12-08T13-54-17-019Z.png) | clean |
| 6.3 | desktop | .../learner-courses/&lt;extra-given&gt; (revoke dialog) | ![](screenshots/page-2026-12-08T13-54-47-436Z.png) | clean |
| 6.6 | desktop | .../learner-courses/&lt;extra-given&gt; | ![](screenshots/page-2026-12-08T13-55-09-776Z.png) | clean |
| 6.7 | mobile | .../learner-courses/&lt;extra-given&gt; | ![](screenshots/page-t6-panel-375.png) | clean |
| 6.7 | tablet | .../learner-courses/&lt;extra-given&gt; | ![](screenshots/page-t6-panel-768.png) | clean (cramped panel recorded under B2) |
| 6.8 | desktop | .../learner-courses/&lt;extra-passed&gt; | ![](screenshots/page-2026-12-08T13-55-24-285Z.png) | clean |
| 7.2 | desktop | .../learner-courses/&lt;extra-restarted run 1&gt; | ![](screenshots/page-2026-12-08T13-55-59-720Z.png) | clean |
| 10.1 | desktop | /educator/organisations/demodev/cohorts/&lt;qa cohort&gt;/__tabs/learners | ![](screenshots/page-2026-12-08T13-58-12-020Z.png) | clean |
| 10.4 | desktop | /educator/organisations/demodev/learners/&lt;extra-spent&gt;/__tabs/history | ![](screenshots/page-2026-12-08T13-58-26-129Z.png) | clean |
| 12 | desktop | learner course, review, learners list, cohort report | ![](screenshots/page-t12-12.2-1920.png) | clean |
| 12 | mobile | learner course, review, learners list, cohort report | ![](screenshots/page-t12-12.2-375.png) | clean |
| 12 | tablet | learner course, review, learners list, cohort report | ![](screenshots/page-t12-12.2-768.png) | clean |

## Data changes

| What changed | Call or command | Files written |
|---|---|---|
| Test 9.4 restarted extra-spent's course, so the scenario was reseeded before Test 10 (the plan's own seed command). Earlier entries went with the reseed. | `qa_create_extra_attempts_scenario` | none |

## Bug status

| Bug | Title | Status |
|---|---|---|
| B1 | Quiz results shows attempt rows with a collapsed chevron after a give or revoke refreshes the page | **FIXED** (commit: d4db6a9fb). htmx's attribute settle copied `style` from the new markup and wiped Alpine's `display:none` on the `<tr id>` child rows; `_base.html` now settles only class, width and height. Re-verified at 1920 and 375 (rows hidden, `aria-expanded=false`), and search, expand/collapse and tab switches still work (`page-reverify-b1-1920.png`, `page-reverify-b1-375.png`, `page-reverify-spotcheck.png`). The package's own `shell/scripts.html` has the same htmx-config, so other hosts of django-panel-framework have the same bug: a follow-up for the package. |
| B2 | Extra attempts panel stays a cramped table at 768px while Quiz results above it switches to cards | **FIXED** (commit: 909168d9c). `cards_when_narrow = True` on `LearnerCourseExtraAttemptsTable`. Re-verified: cards at 768, table at 1920, no overflow (`page-reverify-b2-768.png`). |
| B3 | Revoke refusal says "1 unused extra attempts" (plural with a count of one) | **FIXED** (commit: fffc0fd53). Pluralised with ngettext. Re-verified: "Gail Extra has only 1 unused extra attempt left." (`page-reverify-b3.png`). |

## General notes

Everything in the plan was tested. The notes below are observations with no bug attached.

- After a give refreshes the page on desktop, the page sits at scrollY 40, so the Back link is under the sticky top bar (test 1.5).
- After a give from a card on mobile, the viewport lands at scrollY 1200 (the Extra attempts panel), away from the card acted on (test 1.6).
- The Quiz results and Extra attempts tables keep an Actions header over an empty column when no row offers an action (tests 6.8, 7.2, 12.2). The spec adds the column unconditionally (Rule 5), so this matches the spec.
- The Extra attempts child rows put the count under Details and "-" under Extra attempts and Unused. This is the plan's design (Rule 5).
- Test 11: the admin list is titled "Extra attempts entries", the glossary's noun, where the plan wrote "Extra attempt entries". The only console error was the pre-existing `/favicon.ico` 404.
- The 422 responses in the console during tests 3.2 and 3.3 are the HTMX validation convention, not errors.
- Tests 4.6, 8.2 and 8.3 have no screenshot and were verified by inspection.
- Screenshots `page-t4-dialog-375.png`, `page-t6-revoke-error.png` and other supporting images sit in `screenshots/` and are not linked above.

status: ok · reason: 3 bugs — 3 fixed, 0 unresolved; report rendered, screenshots verified
