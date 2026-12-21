# QA report: bugs-gneral-stupidity-and-wastefulness

## Methodology

Screenshots were collected into `spec_dd/2. in progress/bugs-gneral-stupidity-and-wastefulness/screenshots/`. Every image linked below exists beside this report. The run did not abort at the smoke gate, so every step of the test plan (`3. frontend_qa.md`) was attempted. The two skips are listed under General notes.

Data the dev database lacked was built by `sdd:qa-data-helper` (see Data changes). The dev server hit the 10-minute background limit mid-run and was restarted on the same port (8979).

## Diff scoping

Class: **FULL**. The trigger was template changes under `educator_interface` and `form_engine` (267 files changed in `git diff main...HEAD`). Nothing was skipped: desktop, tablet and mobile passes all ran.

## Smoke gate

**Pass.** Pages loaded: `/` and `/educator/organisations/demodev/learner-courses/cad94459-1009-4061-b7de-e1c7381b1488`.

The front-end check was skipped because `handoff.md` has no `do_qa` qa-base line. This is the first QA run.

## Design check

No design records. No design states tested.

## Bug B1: Answer file download link is underlined

Manifestations:
- 7.2-file-link-underline, desktop
- 7.10, tablet

![](screenshots/page-2026-12-20T22-02-54-748Z.png)
![](screenshots/page-2026-12-20T22-11-04-869Z.png)

Expected: the brand visual checklist underlines only a link in the middle of a sentence. A link on a line of its own has no underline.

Actual: the file name link (`certificate.pdf`) sits on a line of its own and is underlined. `freedom_ls/form_engine/templates/form_engine/answers/file.html` renders it with the class `break-all text-primary underline`. This branch added that class.

## Bug B2: A file download's audit entry reads the same as a page view

Manifestation:
- 7.4, desktop

No screenshot.

Expected: the educator audit log tells a download of an uploaded answer file apart from opening the answers page. The entry stores a `file` detail with the file's id and name.

Actual: the audit log has "Question detail viewed" entries for the page view and for each download, and all read "Form answers: Intake Survey". `_describe_question_view` in `freedom_ls/audit_log/actions.py` ignores the `file` detail the download writes. The wording for a download entry is not defined in any spec document. The test fetched the file twice, so there are two download entries.

## Layout probe

| Test id | Viewport | URL | Screenshot | Result |
|---|---|---|---|---|
| 6.2 | desktop | /educator/organisations/demodev/learner-courses/cad94459-1009-4061-b7de-e1c7381b1488 | [shot](screenshots/page-2026-12-20T22-02-11-908Z.png) | clean (debug toolbar covered the right edge; retaken below) |
| 6.2 | desktop | /educator/organisations/demodev/learner-courses/cad94459-1009-4061-b7de-e1c7381b1488 | [shot](screenshots/page-2026-12-20T22-02-25-687Z.png) | clean |
| 7.2 | desktop | /educator/organisations/demodev/form-answers/dc14aff7-ff2f-451c-990f-5f616ec7c9d4 | [shot](screenshots/page-2026-12-20T22-02-54-748Z.png) | clean |
| 7.5 | desktop | /educator/organisations/demodev/form-answers/9e5e033a-7ece-4406-bd36-29e56d63b3cd | [shot](screenshots/page-2026-12-20T22-03-16-015Z.png) | clean |
| 1.2 | desktop | /educator/organisations/demodev/organisation-settings | [shot](screenshots/page-2026-12-20T22-03-42-667Z.png) | clean |
| 1.11 | mobile | /educator/organisations/demodev/organisation-settings | [shot](screenshots/page-2026-12-20T22-05-33-529Z.png) | clean |
| 2.1 | desktop | /educator/organisations/demodev/organisation-settings/__tabs/settings | [shot](screenshots/page-2026-12-20T22-06-07-760Z.png) | clean |
| 6.5 | mobile | /educator/organisations/demodev/learner-courses/cad94459-1009-4061-b7de-e1c7381b1488 | [shot](screenshots/page-2026-12-20T22-10-24-653Z.png) | clean |
| 7.10 | mobile | /educator/organisations/demodev/form-answers/dc14aff7-ff2f-451c-990f-5f616ec7c9d4 | [shot](screenshots/page-2026-12-20T22-10-41-419Z.png) | clean |
| 2.8 | mobile | /educator/organisations/demodev/organisation-settings/__tabs/settings | [shot](screenshots/page-2026-12-20T22-10-49-053Z.png) | clean |
| 6.5 | tablet | /educator/organisations/demodev/learner-courses/cad94459-1009-4061-b7de-e1c7381b1488 | [shot](screenshots/page-2026-12-20T22-10-57-798Z.png) | clean |
| 7.10 | tablet | /educator/organisations/demodev/form-answers/dc14aff7-ff2f-451c-990f-5f616ec7c9d4 | [shot](screenshots/page-2026-12-20T22-11-04-869Z.png) | clean |

The probe reports no layout flags. The underlined link seen in the 7.2 and tablet 7.10 shots is a visual-checklist failure, not a layout flag, and is documented as B1.

## Data changes

| What changed | Made by | Files written |
|---|---|---|
| Empty DB after the rebase rebuild: ran `create_demo_data --yes` and `content_save demo_content DemoDev`. Built Data A-D: org QA Org Two (no HR settings), cohort QA AutoExit Cohort, learners Ava Autoexit and Cal Clean, course QA Answers Course (Intake Survey, Follow-up Survey, Knowledge Quiz), 3 AutoExit rows, completed and incomplete unscored sittings with a PDF file answer, a quiz sitting, one extra attempt, accounts qa.org1admin@email.com and qa.cohortonly@email.com. Granted demodev organisation_admin on DemoDev. The AutoExit rows use `client_countdown` for the plan's inactivity trigger, which the model lacks. | `sdd:qa-data-helper` | `.claude/agent-memory/sdd-qa-data-helper/reference_autoexit_answers_course_qa.md`, `.claude/agent-memory/sdd-qa-data-helper/MEMORY.md` |
| Uploaded a generated 200x80 PNG as DemoDev's light-background logo and set its bio to "QA bio for DemoDev."; renamed DemoDev several times and back to DemoDev; toggled registration rules on and off for DemoDev and on for QA Org Two; generated one cohort report for QA AutoExit Cohort. | Manual UI during test 8.1 | none |

## Bug status

| Bug | Status |
|---|---|
| B1 | **FIXED** (commit: 8cfa238a2) — Answer file download link is underlined. Re-checked in the browser: the link now has no underline and keeps the primary colour (`page-2026-12-20T22-19-24-605Z.png`) |
| B2 | **FIXED** (commit: b35fa7092) — A file download's audit entry reads the same as a page view. The owner chose the wording "Form answers: Intake Survey, downloaded certificate.pdf". Re-checked in the browser: a new download entry reads that way, and the page-view entry is unchanged |

The tests selected for the fix (`24dc573a6..HEAD`) ran after it: 13,069 passed, 0 failed. After the B2 fix, the tests selected for `ce78c1b52..HEAD` ran: 23,769 passed, 0 failed.

## General notes

Passed with no bug, grouped by test:

- **Test 1 (rename):** passed, including 1.10 (cohort-only account gets a 404 and a refused POST) and 1.11 (mobile).
- **Test 2 (registration rules):** passed, including 2.7 and 2.8.
- **Test 3 (admin organisation page view-only):** passed.
- **Test 4 (removed admin pages):** passed.
- **Test 5 (cohort reports):** 5.1-5.3 passed.
- **Test 6 (automatic exits):** passed.
- **Test 7 (non-quiz form answers):** 7.1, 7.2, 7.3, 7.5-7.11 passed. 7.4 failed (B2).
- **Test 8 (unchanged pages):** 8.1 and 8.2 passed.

Not tested:
- 5.4: no old "From the Django admin" entries exist in the fresh dev DB, and the plan says "if any". The `django_admin` describer branch is still in `audit_log/actions.py`.
- 8.3: the dev data has no quiz with a file-upload question, and the plan says "if the dev data has one".

Differences between the plan and the build, none of them bugs:
- The plan's `/settings` URL 404s. The real URL is `/organisation-settings`, and the menu link is right.
- The plan's "inactivity" trigger does not exist on the model, so `client_countdown` stood in for it.
- The plan says each question heading has its id under it. The answers page shows no id line, because the educator-interface visual checklist says "Each question heading is n. text with no id line". The checklist was followed (Rule 5).
- Save on the organisation name is 32px tall visually with a 44px hit area from its `::after`. The panel-framework skill's touch-target rule specifies this (Rule 5).

Observations with no action:
- An unchanged Registration rules save writes no audit entry but still shows the "saved" toast.
- Screenshot `page-2026-12-20T22-02-11-908Z.png` has the debug toolbar open over the right edge. It was retaken as `page-2026-12-20T22-02-25-687Z.png`. `page-2026-12-20T22-02-48-097Z.png` caught the lazy panel's loading skeleton. `page-2026-12-20T22-04-53-735Z.png` is in the folder but no record cites it. In `page-2026-12-20T22-09-23-899Z.png`, the header band mid-page is the sticky header captured after scrolling, not a layout fault.

status: ok · reason: 2 bugs — 2 fixed, 0 unresolved; report rendered, screenshots verified
