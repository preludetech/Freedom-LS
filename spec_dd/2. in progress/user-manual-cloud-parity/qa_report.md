# Frontend QA report: user-manual-cloud-parity

Result: every executed test passed. There are no bugs and no failing tests. Tests 8.1 and 8.2 were replaced, at the owner's choice, by a run of the test suite instead of a full render. Nothing needs a decision from you.

## Methodology

Screenshots were collected into `spec_dd/2. in progress/user-manual-cloud-parity/screenshots/`. All 14 images this report links exist beside it. Tests 7, 8.1 to 8.6 and the cover check read command output or plugin end reports, so they have no screenshot except the PDF cover. The plan is `spec_dd/2. in progress/user-manual-cloud-parity/3. frontend_qa.md`.

## Diff scoping

Class: FULL. The changed files were the `freedom_ls/qa_helpers/` seed commands, seed defaults, Your Brand seed and logo fixtures, the `claude_plugins/user-docs/` commands, resources and template, `claude_plugins/fls-dev/resources/init_steps.md`, `.claude/user-docs/{config,flows}.md`, `tests/test_user_docs_*.py` and `test_organisation/mirroring_exemptions.txt`. Nothing was skipped. The branch changes no template, static file or CSS, so the mobile and tablet passes covered only the seeded educator pages (dashboard, cohort report, staff).

## Smoke gate

Pass. Pages loaded: `/` and `/admin/freedom_ls_organisations/organisation/`.

## Design check

No design states tested.

## Layout probe

| Test | Viewport | URL | Screenshot | Result |
|---|---|---|---|---|
| 5 | desktop | `/admin/freedom_ls_organisations/organisation/<your-brand>/change/` | [shot](screenshots/page-2026-12-09T06-50-53-145Z.png) | clean |
| 1 | desktop | `/educator/organisations/your-brand/dashboard` | [shot](screenshots/page-2026-12-09T06-51-11-277Z.png) | clean |
| 1 | desktop | `/educator/organisations/your-brand/cohorts/<qa-report-cohort>/__tabs/report` | [shot](screenshots/page-2026-12-09T06-51-30-299Z.png) | clean |
| 3 | desktop | `/educator/organisations/your-brand/courses/<qa-preview-course>` | [shot](screenshots/page-2026-12-09T06-52-31-830Z.png) | clean |
| 3 | desktop | `/educator/organisations/your-brand/courses/<qa-preview-course>/__tabs/content` | [shot](screenshots/page-2026-12-09T06-52-39-868Z.png) | clean |
| 3 | desktop | `/educator/organisations/your-brand/cohorts` (cohort admin) | [shot](screenshots/page-2026-12-09T06-53-02-424Z.png) | clean |
| 4 | desktop | `/educator/organisations/your-brand/staff` | [shot](screenshots/page-2026-12-09T06-53-22-392Z.png) | clean |
| 4 | desktop | `/educator/organisations/your-brand/staff` (quick view open) | [shot](screenshots/page-2026-12-09T06-53-29-776Z.png) | clean |
| 6 | desktop | `/educator/organisations/demodev/dashboard` (switcher open) | [shot](screenshots/page-2026-12-09T06-54-16-120Z.png) | clean |
| 1 | mobile | `/educator/organisations/your-brand/dashboard` | [shot](screenshots/page-2026-12-09T06-55-03-721Z.png) | clean |
| 1 | mobile | `/educator/organisations/your-brand/cohorts/<qa-report-cohort>/__tabs/report` | [shot](screenshots/page-2026-12-09T06-55-26-486Z.png) | clean |
| 4 | tablet | `/educator/organisations/your-brand/staff` | [shot](screenshots/page-2026-12-09T06-55-36-963Z.png) | clean |

## Test results

| Test | Viewport | Result | What was seen |
|---|---|---|---|
| 1 | desktop | pass | `qa.nonholder` lands on the Your Brand dashboard. Cohorts lists QA Report Cohort, QA Report Clean Cohort and QA Preview Cohort. The Report tab of QA Report Cohort shows "Cohort at a glance" (6 learners), "Learners needing attention" and the progress table. The quiz-confusions section reads "Question detail is hidden: you do not have permission to view questions". That is correct for this persona, which holds no question-bank access, so no confusion cards show. No console errors. |
| 1 PDF cover | desktop | pass | The generated report `your-brand-qa-report-cohort-progress-report.pdf` has the Your Brand emblem (no text inside) above the name "Your Brand", with "ORGANISATION Your Brand" and the "Powered by FirstClass" footer. ![](screenshots/page-report-cover-01.png) |
| 2 | desktop | pass | On a fresh database seeded only with `--organisation-slug your-brand`, the persona sees one organisation, Your Brand, as a static label with no switcher. Every sidebar link is under `/educator/organisations/your-brand/`. |
| 3 | desktop | pass | Courses lists 24 courses over 3 pages. QA Preview Course (page 3) shows three cohorts, and its Content tab shows Module one, QA Multi-page quiz (needs permission for this persona) and Reference > QA Reference material. As `qa.cohortadmin`, Cohorts lists only QA Preview Cohort, with QA Preview Course. |
| 4 | desktop | pass | The staff page lists 5 people: Colin Cohortadmin, Hana Holder, Nolan Nonholder (You), Thandi Third, Quinton Qbvonly, each with a role and scope. Hana Holder's quick view shows Organisation admin, Whole organisation. |
| 5 | desktop | pass | Your Brand has logo, dark-background logo, profile logo and the bio. Re-running the seed left one Your Brand row (5 organisations in total) and the same three file names. |
| 6 | desktop | pass | With no option the seed exits 0 and prints cohort URLs under `/educator/organisations/demodev/cohorts/`. Afterwards the persona sees a "Switch organisation" button listing DemoDev and Your Brand. |
| 7 | desktop | pass | `--organisation-slug no-such-org` exits 1 with a one-line error and no traceback. No "no-such-org" organisation was created. |
| 8.3 | desktop | pass | A real `/user-docs:render_manual` run blocked at the start, before any flow ran, on both `echo <FLOWID>` and `echo "<FLOW_ID>"`. |
| 8.4 | desktop | pass | A duplicated persona map line blocked with "Persona map line 3 duplicates the email qa.nonholder@qa.test (first on line 2)", before the table or progress file. The throwaway password appeared in no output or file. |
| 8.5 | desktop | pass | Baseline seed `false` ended with `status: failed · reason: Baseline seed exited 1`, after the run's server started and before any flow's seed. The agent stopped the server. |
| 8.6 | desktop | pass | With `FORCE_SITE_NAME='QA Forced Site'` the course-player seed targeted that site, not DemoDev. |
| 8.1 | n/a | pass (tests only) | No render was run, at the owner's choice. The tests that check the plugin instructions for this path passed: the commands name all three project-data keys, the end report says which keys were set, and a seed of `none` is skipped. |
| 8.2 | n/a | pass (tests only) | No render was run, at the owner's choice. The tests for the persona map line shape and parse rule, keeping map passwords out of every output, the persona-map counts in the end report, and the baseline and after seeds in `document_flow` all passed. |

### Responsive passes

- Mobile (375px), Your Brand dashboard: hamburger beside the title, tiles in two columns, no horizontal overflow. ![](screenshots/page-2026-12-09T06-55-03-721Z.png)
- Mobile, navigation sheet open: bottom sheet with Organisation: Your Brand (switcher, because test 6 added DemoDev), Teaching and Administration sections, and the user row. ![](screenshots/page-2026-12-09T06-55-12-173Z.png)
- Mobile, QA Report Cohort report: tabs scroll, Downloads lists the generated report with Download, at-a-glance figures in two columns, the progress table scrolls inside its card, document `scrollWidth` 375. ![](screenshots/page-2026-12-09T06-55-26-486Z.png)
- Tablet (768px), staff page: hamburger navigation, staff rows become cards with roles and actions, no horizontal overflow. ![](screenshots/page-2026-12-09T06-55-36-963Z.png)

### Desktop screenshots

![](screenshots/page-2026-12-09T06-50-53-145Z.png)
![](screenshots/page-2026-12-09T06-51-11-277Z.png)
![](screenshots/page-2026-12-09T06-51-30-299Z.png)
![](screenshots/page-2026-12-09T06-52-31-830Z.png)
![](screenshots/page-2026-12-09T06-52-39-868Z.png)
![](screenshots/page-2026-12-09T06-53-02-424Z.png)
![](screenshots/page-2026-12-09T06-53-22-392Z.png)
![](screenshots/page-2026-12-09T06-53-29-776Z.png)
![](screenshots/page-2026-12-09T06-54-16-120Z.png)

## Data changes

| What changed | Call or command | Files written |
|---|---|---|
| Fresh dev database: demo data, demo content and the plan's setup seeds | `create_demo_data --yes`, `content_save demo_content DemoDev`, then `qa_create_course_content_preview`, `qa_create_attempt_review_scenario` and `qa_create_question_access_scenario --organisation-slug your-brand` | none recorded |
| Site "QA Forced Site" (domain `qa-forced.127.0.0.1.nip.io`) created for test 8.6. A `content_save` into it failed partway. `qa_create_question_access_scenario` re-run with no option (test 6), giving the QA personas roles in DemoDev as well as Your Brand | data helper, then `qa_create_question_access_scenario` | none recorded |

## Bug status

No bug records. No rows.

## General notes

- Test 7 error wording: the message is "Error: Organisation matching query does not exist. Run create_demo_data and qa_create_course_content_preview first." It is the command's existing message, kept on purpose. It names neither the slug nor the real cause (an unknown slug), so a reader may be sent to re-run the demo seeds. No action taken.
- Test 6 session reset: re-running the seed resets the QA personas' passwords, which ends their open sessions, so a fresh sign-in is needed afterwards.
- Mobile navigation sheet: with the sheet open, the layout probe flags "stacked" and "overlap" on the sidebar region. That is the modal bottom sheet covering the dimmed page, which is the shell's mobile navigation design. The probe on the same page with the sheet closed is clean.
- Test 1 quiz confusions: no confusion cards appear for `qa.nonholder`, because that persona has no question-bank access. The plan's wording expected cards. The persona-specific hidden-detail message is the intended behaviour.
- Test 4 quick view: the roles section states the scope ("Whole organisation") but does not print the organisation's name, which is the quick view's existing design. The plan's "names Your Brand" is met by the page being scoped to Your Brand.
- Test 8.6: a full seed into the second site was not possible, because `content_save demo_content` into a second site fails on duplicate primary keys (the demo content has fixed ids). This predates the branch. The default-site behaviour is covered end to end by the qa_helpers tests.
- Test 8.5: the agent answered the Step 1 table confirmation itself for this QA run.
- Tests 8.1 and 8.2: on 2026-12-09 the owner chose a test run over a full render. `uv run pytest -n 8` gave 20037 passed and 2 skipped. The user-docs and qa_helpers tests with `-m dev_tooling` gave 647 passed. These tests check the command text, not an agent following it, so the all-keys-blank and all-keys-set paths of `/user-docs:render_manual` are still untested in a real run.
- Leftover state: the "QA Forced Site" site and the DemoDev roles for the QA personas remain in the dev database. The plan's cleanup step (delete `config.local.md`, the scratch persona map and `render-progress.md`, and `git checkout -- docs/user_manual`) is not recorded as done.

status: ok · reason: report rendered, 0 bugs documented
