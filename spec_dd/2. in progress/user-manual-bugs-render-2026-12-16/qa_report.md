# Frontend QA report: user manual bugs from the 2026-12-16 render

This is the second QA run. It re-checks the branch after the PR review fixes: the Who column now sorts on the live name in History and the audit log, seeded courses get organisations, the report-cohort seed writes proper emails, and the deadlines seed is atomic. Ten tests ran from `3. frontend_qa.md`. Nine passed. One check inside test 5 failed and is documented as B1.

## Methodology

Screenshots were collected into `spec_dd/2. in progress/user-manual-bugs-render-2026-12-16/screenshots/`. Every image linked below exists beside this report. Tests ran at 1280px unless noted, with extra 768px and 375px passes on tests 3, 4 and 10, and a 375px pass on tests 2 and 3. Tests 1 to 9 ran on the branch dev database. Test 10 ran on a dropped, recreated and migrated database with no demo content.

| Test | Subject | Result |
|---|---|---|
| 1 | Quiz attempt times in the browser zone (Pacific/Auckland) | pass |
| 2 | Quiz results stay expanded with the quick view open | pass |
| 3 | Ticked learners survive a resize; bulk action names two learners | pass |
| 4 | History and audit log name the actor by current name, including Who sort | pass |
| 5 | The Paper shows no question id, anchors still work | pass |
| 5 (versions) | Version line saved before the attempt | **fail, B1** |
| 6 | Email footer and logo use the server's own host and port | pass |
| 7 | Password validators on signup and reset | pass (see plan slips) |
| 8 | Northwind logo, Ben Carter progress | pass |
| 9 | Seeds read as real data and run twice | pass |
| 10 | Manual flows on seeded courses only | pass (see plan slips) |

Result details by test:

- **1.** David Botha was disturbed by signing out mid-quiz. The learner's note reads "21 Dec 2026, 00:14", and the educator review shows Started, Completed and Disturbed all at the same time (UTC 11:14). Undisturbed attempts have no Disturbed at row. The capped quiz with a wait shows "Next attempt opens 21 Dec 2026, 01:13" on both the attempt page and the learner course page.
- **2.** Expanded and collapsed states hold when the quick view opens and closes, and across 1280 to 375 to 1280.
- **3.** Two ticked learners stay ticked at 375px with select-all unticked. Unticking one at 375px gives one row ticked at 1280px. Select-all at 1280px ticks all 10 cards at 375px. The add-to-cohort dialog named two learners and exactly two gained the cohort.
- **4.** The audit log Who column shows Amara Okafor for rows written before the persona map renamed her. The CSV does too (Amara Okafor x107, Priya Naidoo, Marcus Ellis, System). To check the sort fix, Priya Naidoo was renamed Abena in `/admin/`. Her rows then moved ahead of Amara Okafor ascending and after her descending, on the audit log and on Tomas Berg's History tab. The name was restored afterwards. A deactivated role shows the person's initials (NP) as the target. Deleted Marcus Ellis shows his stored name beside the neutral person icon.
- **5.** Every Paper question shows number and text with no UUID. A `#question-<id>` URL scrolls to its question once the lazy paper arrives.
- **6.** The text footer reads `FirstClass | 127.0.0.1:8199`, the HTML footer reads `© 2026 FirstClass | 127.0.0.1:8199`, and the reset link and logo URL both use `http://127.0.0.1:8199`. The admin's outbound email record scrubs the body after sending, so the message was read from Mailpit, the dev SMTP sink.
- **7.** `short1` gives "too short". Password equal to the email gives "too similar". `1234567890123` gives "too common". Reset with `short1` gives too short and too common. A valid password reaches Verify Your Email Address. `demodev@email.com` still logs in.
- **8.** Northwind Logistics and Harbour College show their logo images. DemoDev keeps its DE initials tile. Ben Carter shows Workplace Communication 33% with no "No recorded activity" flag.
- **9.** Every listed seed ran twice with exit 0. The Learners CSV (112 rows) has no placeholder emails, no QA-style text and no duplicates. Cohorts (15) and Courses (22) read as real, and course slugs contain no `qa-`. Claire Dubois's restart is offered again after the seed re-runs, and it works.
- **10.** Chloe's dashboard and `/courses/` list exactly the 11 seeded courses. Warehouse Induction has three parts with Welcome first. Receiving Goods item 2 shows both pictures and a YouTube embed, and the course ends with a topic. The Stock Counting quiz opened on different first pages for Chloe and Aisha. Assessment Integrity asks for a declaration. Hazardous Goods Handling shows a 10-minute limit. Claire Dubois's failed Schedule Check lists incorrect answers with the correct ones. The deadlines, direct-messaging and force-delete seeds each exit 0 without `content_save`. All six educator Start paths return 200. A second run of every seed leaves 11 courses with no duplicates.

## Diff scoping

Class: **FULL**. The changed files were templates and static files under `freedom_ls/educator_interface`, `freedom_ls/accounts/templates/emails` and `freedom_ls/form_engine/templates`, plus the `qa_helpers` seeds and tests. Nothing was skipped: desktop, tablet and mobile passes all ran where the tests call for them.

The frontend check was skipped. `handoff.md` has no `do_qa` qa-base line, so there is no earlier QA base to diff `main` against.

## Smoke gate

Passed. It loaded `/` and `/educator/organisations/your-brand/learners`.

## Design check

No design tests exist in this plan, so no design states were tested.

## Bug B1: Attempt review seed saves question versions after the backdated attempt

Manifestations:

- test `5-versions`, desktop

![](screenshots/page-2026-12-20T11-07-54-907Z.png)

**Expected.** On the attempt review Paper, the version line above each question ("Version 1 · Current  Saved <date>") shows a save date before the attempt's Started time. `qa_create_mark_moderation_scenario` already does this, following spec B2: each `FormQuestionVersion.saved_at` falls before the backdated attempt's start.

**Actual.** `qa_create_attempt_review_scenario` backdates the sittings. Carla Botha's attempt started 13 Dec 2026 08:56. It leaves `FormQuestionVersion.saved_at` at seed time, so every question reads "Saved 19 Dec 2026, 08:56", six days after the learner sat it. This seed feeds the review-a-quiz-attempt manual flow, whose focus is that version line. The spec fixed the same defect in the mark-moderation seed but not this one.

## Layout probe

| Test | Viewport | URL | Screenshot | Result |
|---|---|---|---|---|
| 3 | desktop | `/educator/organisations/your-brand/learners` | ![](screenshots/page-2026-12-20T11-04-52-313Z.png) | clean |
| 3 | mobile | `/educator/organisations/your-brand/learners` | ![](screenshots/page-2026-12-20T11-05-07-746Z.png) | clean |
| 2 | desktop | `/educator/organisations/your-brand/learner-courses/5c9d951c-c9a8-4438-b3bb-0d2aa4f49ced` | ![](screenshots/page-2026-12-20T11-07-14-750Z.png) | clean |
| 2 | mobile | `/educator/organisations/your-brand/learner-courses/5c9d951c-c9a8-4438-b3bb-0d2aa4f49ced` | ![](screenshots/page-2026-12-20T11-07-43-174Z.png) | clean |
| 5 | desktop | `/educator/organisations/your-brand/quiz-attempts/5ee74599-9ed2-4c75-a08b-75753f5028f6` | ![](screenshots/page-2026-12-20T11-07-54-907Z.png) | clean |
| 4 | desktop | `/educator/organisations/your-brand/audit-log` | ![](screenshots/page-2026-12-20T11-10-35-160Z.png) | clean |
| 4-history | desktop | `/educator/organisations/your-brand/learners/98730921-6c80-4d35-afab-ed2bb3849f10/__tabs/history` | ![](screenshots/page-2026-12-20T11-13-11-558Z.png) | clean |
| 1 | desktop | `/educator/organisations/your-brand/quiz-attempts/27c06c7a-2632-4063-b68d-88239b32ef23` | ![](screenshots/page-2026-12-20T11-14-47-116Z.png) | clean |
| 1-learner | desktop | `/courses/timed-quiz-practice/1/complete` | ![](screenshots/page-2026-12-20T11-14-21-132Z.png) | clean |
| 8 | desktop | `/educator/organisations/your-brand/dashboard` | ![](screenshots/page-2026-12-20T11-19-07-936Z.png) | clean |
| 9 | desktop | `/educator/organisations/your-brand/learners/fbb82ba6-a703-46d3-8294-f6f07f587017/__tabs/courses` | ![](screenshots/page-2026-12-20T11-21-09-938Z.png) | clean |
| 4 | tablet | `/educator/organisations/your-brand/audit-log` | ![](screenshots/page-2026-12-20T11-21-26-690Z.png) | clean |
| 3 | tablet | `/educator/organisations/your-brand/learners` | ![](screenshots/page-2026-12-20T11-21-36-279Z.png) | clean |
| 10 | desktop | `/` | ![](screenshots/page-2026-12-20T11-25-12-990Z.png) | clean |
| 10-receiving-goods | desktop | `/courses/receiving-goods/2/` | ![](screenshots/page-2026-12-20T11-26-47-006Z.png) | clean |
| 10-declaration | desktop | `/courses/assessment-integrity/2/declaration` | ![](screenshots/page-2026-12-20T11-27-55-860Z.png) | clean |
| 10-incorrect-answers | desktop | `/courses/delivery-schedules/2/complete` | ![](screenshots/page-2026-12-20T11-28-54-939Z.png) | clean |
| 10 | mobile | `/educator/organisations/your-brand/courses` | ![](screenshots/page-2026-12-20T11-29-47-439Z.png) | clean |

Screenshots without a layout row, referenced by tests above:

- Test 3 dialog (add to cohort, empty submit gives 422 with "This field is required."): ![](screenshots/page-2026-12-20T11-05-38-403Z.png)
- Test 6 (password reset email read from Mailpit): ![](screenshots/page-2026-12-20T11-17-08-043Z.png)

## Data changes

| What changed | Made by | Files written |
|---|---|---|
| Ran the plan's test 1 to 9 seeds (seeded courses, disturbance quizzes, David Botha registration, attempt review, audit log history, mark moderation, extra attempts, learner administration, course restart, quiz declaration, report cohort Intake October 2027, content preview, question access) and `qa_apply_persona_map`. `content_save demo_content DemoDev` was refused because it would retire "Warehouse Safety Basics"; demo content was already present. | test plan seed list | none |
| Added Amara Delacroix and Anjali Ravindran to the Graduate Programme cohort through the bulk action | browser (test 3 failure branch) | none |
| Deactivated Nora Petersen's Cohort viewer role on Private Pilot Theory Cohort; added Tomas Berg to Graduate Programme; renamed Priya Naidoo in `/admin/` and restored the name | browser | none |
| Second failed Meteorology assessment sitting for Wren Fraser completed 2026-12-20 11:13:50 UTC so the 60-minute retry wait is running; David Botha has one disturbed sitting of Manual Handling Assessment | sdd:qa-data-helper | none |
| Signed up lerato.dube@yourbrand.test (unverified); requested two password resets for demodev@email.com (password unchanged) | browser | none |
| Re-ran the test 9 seeds; restarted Claire Dubois's Reading Delivery Schedules twice | test plan seed list + browser | none |
| Dropped, recreated and migrated the branch dev database so test 10 starts with no demo content | DB drop, DB create, Migrate | none |
| On the empty database: DemoDev site only, superuser demodev@email.com, organisations DemoDev, Your Brand, Northwind Logistics and Harbour College, demodev as organisation_admin on Your Brand; then `qa_create_seeded_courses`, fresh learners chloe.martin and aisha.khan, quiz declaration and course restart seeds, persona map | sdd:qa-data-helper | three files under `.claude/agent-memory/sdd-qa-data-helper/` (a bootstrap script, a note and a MEMORY.md line). CLAUDE.md forbids memory, so they are left uncommitted. |
| Ran `qa_create_deadlines_seed`, `qa_create_direct_messaging_scenario` and `qa_create_force_delete_users`, then every test 10 seed a second time; Chloe and Aisha each started the Stock Counting quiz; Aisha opened the Assessment Integrity declaration; Claire Dubois failed Schedule Check once | test plan seed list + browser | none |

## Bug status

| Bug | Title | Status |
|---|---|---|
| B1 | Attempt review seed saves question versions after the backdated attempt | **FIXED** (commit: a04fc51a3). The seed now builds its forms with the clock set 40 days back, as the mark moderation seed does. Re-verified on a fresh run of the seed: Carla Botha's attempt started 15 Dec 2026, and its questions read "Saved 11 Nov 2026". ![](screenshots/page-2026-12-20T11-37-44-139Z.png) A database seeded before the fix keeps its old dates, because the seed only adds missing versions. |

## General notes

- **Plan slip, test 7.** Step 3 expects an "entirely numeric" error for `1234567890123`. The base validators have no `NumericPasswordValidator`, and spec C only asks the dev server to run the base list. The password was still refused, with "This password is too common." The plan's wording should change, not the code.
- **Plan slip, test 10.** The Setup's DB drop, create and migrate leaves no DemoDev site, so every seed fails with "Site 'DemoDev' not found". The site, superuser and organisations were made through sdd:qa-data-helper, as in the previous QA run. The Setup should include that step.
- `content_save demo_content DemoDev` refused to run for tests 8 and 9, because it would have retired "Warehouse Safety Basics". The demo content and Northwind already existed, so the tests did not need it.
- The video frame on Receiving Goods renders blank in headless Chromium. The user accepted this in the last QA pass.
- At 375px the collapsed Django Debug Toolbar tab sits over the selection bar's Clear area on the Learners page. It is dev tooling only.
- The sdd-qa-data-helper wrote three files under `.claude/agent-memory/` despite CLAUDE.md saying not to use memory. They are uncommitted and `.claude/agent-memory/sdd-qa-data-helper/MEMORY.md` shows as modified in `git status`.
- Screenshot `page-2026-12-20T11-19-17-556Z.png` is a stray: an admin media 404 from a truncated logo URL typed by hand during test 8. The real logo URLs load. It is not evidence of a bug and is not linked above.
- Screenshots from 19 Dec in the folder belong to the first QA run and are not referenced here.

status: ok · reason: 1 bug — 1 fixed, 0 unresolved; report rendered, screenshots verified
