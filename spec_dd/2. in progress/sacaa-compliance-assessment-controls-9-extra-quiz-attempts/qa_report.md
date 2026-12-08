# QA report: extra quiz attempts

Six bugs were found. Two are visible to anyone using the feature on a phone (B1, B4). One breaks a validation message (B2), one shows a confusing error on a stale dialog (B3), one is a copy typo (B5), and one is a QA seed problem (B6). Everything else in the plan passed.

## Methodology

I drove the plan in `3. frontend_qa.md` in the browser at desktop, tablet (768px) and mobile (375px) widths. Screenshots were collected into `screenshots/` beside this report, and every image linked below exists there. Tests marked "no screenshot" were checked by reading the page and the console.

## Diff scoping

Class: **FULL**. The change touched templates under `educator_interface/templates/educator_interface/{modal,partials}`, plus Python in `learner_progress`, `reports`, `audit_log`, `educator_interface` and `qa_helpers`. Nothing was skipped: all viewports and all sections ran.

## Smoke gate

**Pass.** Loaded `/` and `/educator/organisations/demodev/learner-courses/42baa2df-30c5-4df7-ad91-a566f12e056c`. The run was not aborted.

## Design check

No design states tested.

## Per-bug sections

### B1: Extra attempts panel cards show empty Details and Actions rows on a phone

Manifestations: `12.cards` (mobile), `6.7` (mobile).

![](screenshots/page-2026-12-08T09-36-40-027Z.png)
![](screenshots/page-2026-12-08T09-41-46-153Z.png)

- **Expected:** The cards behave like the Quiz results cards. An empty cell gets no label row. The Revoke button sits in the card footer, hidden when empty. The actor email wraps at a sensible point.
- **Actual:** The quiz card has an empty "Details" row and a labelled "Actions" row holding Revoke. Each entry card shows "-" for Extra attempts and Unused, plus an empty "Actions" row. The actor email breaks mid-word ("demodev@email.co / m").

### B2: The number field's min/max attributes pre-empt the dialog's bound message

Manifestations: `3.2` (desktop), `6.4` (desktop).

![](screenshots/page-2026-12-08T09-39-21-658Z.png)

- **Expected:** Entering 6 (give) or 3 with 2 unused (revoke) re-renders the dialog with "Give between 1 and 5 extra attempts." or "Revoke between 1 and 2 extra attempts.", and keeps the reason.
- **Actual:** The input carries min and max. The browser blocks the submit with its own bubble ("Value must be less than or equal to 5.") and the server copy never shows. The dialog stays open and the reason is kept. 6.4 had no screenshot.

### B3: A stale revoke dialog shows "Revoke between 1 and 1 extra attempts."

Manifestation: `9.1-9.3` (desktop).

![](screenshots/page-2026-12-08T09-43-56-970Z.png)

- **Expected:** If the learner used an extra attempt after the dialog opened, confirming the old number is refused with "{learner} has only {n} unused extra attempts left." Nothing is revoked.
- **Actual:** Nothing is revoked, which is safe. But the form's bound is rebuilt from the fresh unused count, so the field error "Revoke between 1 and 1 extra attempts." shows. The service refusal is never reached.

### B4: "Let them start now" checkbox is a 16px target on its own line on a phone

Manifestation: `4.2` (mobile).

![](screenshots/page-2026-12-08T09-40-28-818Z.png)
![](screenshots/page-2026-12-08T09-39-49-423Z.png)

- **Expected:** The checkbox sits beside its label like other FLS checkboxes, with a 44px touch target below md.
- **Actual:** The label line "Let them start now:" is followed by a bare 16x16 checkbox on the next line.

### B5: Stray space before the full stop in the "Let them start now" hint

Manifestation: `4.2-copy` (desktop).

![](screenshots/page-2026-12-08T09-39-49-423Z.png)

- **Expected:** "Their next attempt opens 8 Dec 2026, 10:38. Tick this to open it now, for the next attempt only."
- **Actual:** "... 10:38 . Tick this ..." The `<c-datetime>` output is followed by whitespace before the full stop.

### B6: QA scenario gives extra-viewer a role that cannot view learners

Manifestation: `8.1` (desktop). No screenshot.

- **Expected:** extra-viewer can open the learner course pages of the cohort's learners and sees no Give or Revoke button.
- **Actual:** `qa_create_extra_attempts_scenario` assigns `organisation_staff_viewer`, which has no `view_learner`, so the pages return 404. The check "no Give / no Revoke without the capability" could not run. Suggested fix from the tester: give a role that can view the cohort's learners but lacks `change_learnercourseregistration` (`cohort_viewer` on the Extra attempts QA cohort).

## Layout probe

| Test | Viewport | URL | Screenshot | Result |
|---|---|---|---|---|
| 1.2 | desktop | `/educator/organisations/demodev/learner-courses/42baa2df-30c5-4df7-ad91-a566f12e056c` | [shot](screenshots/page-2026-12-08T09-35-53-538Z.png) | clean |
| 1.5 | desktop | same | [shot](screenshots/page-2026-12-08T09-36-19-930Z.png) | clean |
| 1.6 | mobile | same | [shot](screenshots/page-2026-12-08T09-36-40-027Z.png) | clean |
| 1.6 | tablet | same | [shot](screenshots/page-2026-12-08T09-37-19-920Z.png) | clean |
| 6.7 | mobile | `/educator/organisations/demodev/learner-courses/6cc1b5d7-a66b-4fcd-951f-d5773e62ab35` | [shot](screenshots/page-2026-12-08T09-41-46-153Z.png) | clean (the probe flags nothing; B1 is a content and layout-quality issue it does not catch) |
| 6.7 | tablet | same | [shot](screenshots/page-2026-12-08T09-41-55-208Z.png) | clean |
| 12.4 | desktop | `/educator/organisations/demodev/cohorts/7dc71fb0-26ef-462a-817a-c782d74c12a3/__tabs/report` | [shot](screenshots/page-2026-12-08T09-47-56-408Z.png) | clean |
| 12.4 | desktop | `/educator/organisations/demodev/learners` | [shot](screenshots/page-2026-12-08T09-46-53-867Z.png) | clean |

## Data changes

| What changed | Made by | Files written |
|---|---|---|
| Ran `create_demo_data --yes` (DemoDev site, demodev admin) and `qa_create_extra_attempts_scenario` | `sdd:qa-data-helper` | none |
| Loaded `demo_content` into DemoDev (additive `save_content_to_db`) and ran `qa_create_rich_dashboard_learner DemoDev` for demodev_s1 | `sdd:qa-data-helper` | none |

## Bug status

- **FIXED** (commit: b4b6ecd7f) — B1: Extra attempts panel cards show empty Details and Actions rows on a phone. Re-checked at 375px: [after](screenshots/page-b1-reverify-375.png)
- **FIXED** (commit: aacd0cbea) — B2: Number field min/max attributes pre-empt the dialog's bound message. Giving 6 now shows "Give between 1 and 5 extra attempts." with the reason kept: [after](screenshots/page-b2-reverify.png)
- **FIXED** (commit: 3532bcb66) — B3: Stale revoke dialog shows "Revoke between 1 and 1 extra attempts." Now refused with "Gail Extra has only 1 unused extra attempts left." and nothing revoked: [after](screenshots/page-b3-reverify.png). The copy says "attempts" for 1, as the spec's copy table does.
- **FIXED** (commit: 9d505bb7e) — B4: "Let them start now" checkbox is a 16px target on its own line on a phone. It now sits beside its label in a 44px label: [after](screenshots/page-b4-reverify-375.png)
- **FIXED** (commit: b36dcd454) — B5: Stray space before the full stop in the "Let them start now" hint: [after](screenshots/page-b5-reverify.png)
- **FIXED** (commit: c2e5457d7) — B6: QA scenario gives extra-viewer a role that cannot view learners. With `cohort_viewer` on the QA cohort, 8.1 now passes: both pages open, no Give or Revoke button: [after](screenshots/page-b6-reverify.png)

## General notes

Everything else in the plan passed. Highlights:

- **Educator give flow (1.x):** the table and card layouts, the give dialog, the Extra attempts panel and the mobile bottom sheet all behaved as planned. Screenshots: [1.3](screenshots/page-2026-12-08T09-36-08-326Z.png), [1.6 dialog](screenshots/page-2026-12-08T09-37-08-108Z.png).
- **Learner view (2.x):** the learner sees only "Attempts: n of m used, k left" and no mention of extra attempts. Learner screenshots also exist: [start](screenshots/page-learner-start-1796722701070.png), [results](screenshots/page-learner-results-1796722728771.png).
- **Wait and "start now" (4.x):** the unticked and ticked paths and the wait-only row all behaved. Tablet check: [4.2 tablet](screenshots/page-2026-12-08T09-40-41-410Z.png).
- **Review page (5.x, 12.3):** [5.2](screenshots/page-2026-12-08T09-40-59-494Z.png), [12.3](screenshots/page-2026-12-08T09-47-29-531Z.png).
- **Revoke (6.x):** [6.6](screenshots/page-2026-12-08T09-41-42-172Z.png). When no capped quiz applies there is no panel or button: [6.8 / 12.1](screenshots/page-2026-12-08T09-42-00-306Z.png).
- **Restarted runs (7.x, 9.4):** [7.2](screenshots/page-2026-12-08T09-42-33-676Z.png), [9.4](screenshots/page-2026-12-08T09-45-47-159Z.png).
- **Cohort, history, admin (10.x, 11):** [10.4](screenshots/page-2026-12-08T09-46-19-441Z.png), [11](screenshots/page-2026-12-08T09-46-42-962Z.png). The console shows only Django admin's own RelatedObjectLookups unload-policy warning.
- **Demo course with no capped quiz (12.2):** [1920](screenshots/page-demo-course-1920-1796723339211.png), [375](screenshots/page-demo-course-375-1796723340665.png), [768](screenshots/page-demo-course-768-1796723342150.png). At 375 the quiz cards hide their empty footer, which is the behaviour B1 asks the Extra attempts panel to match.

8.1 was blocked by B6 during the run and passed after the seed fix.

Two unlinked screenshots exist in the folder (`page-2026-12-08T09-44-44-752Z.png`, `page-2026-12-08T09-45-31-413Z.png`) with no matching record.

status: ok · reason: 6 bugs — 6 fixed, 0 unresolved; report rendered, screenshots verified
