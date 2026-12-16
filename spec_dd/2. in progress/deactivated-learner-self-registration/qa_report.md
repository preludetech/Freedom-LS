# QA report: a deactivated learner cannot undo their deactivation by self-registering

Result: all 10 tests passed. No failing tests, no bugs, no design tests.

## Methodology

Screenshots were collected into `screenshots/` beside this report, and every image referenced below exists there. Tests ran in a browser against the dev server, with database checks for registrations and audit entries. Tests 1 and 8 were run at desktop, mobile and tablet viewports. The other tests ran at desktop only.

## Diff scoping

Class: **FULL**. Changed files that triggered it:

- `freedom_ls/educator_interface/templates/educator_interface/modal/deactivate_learner_confirmation.html`
- `freedom_ls/learner_interface/views.py`
- `freedom_ls/learner_management/*`
- `freedom_ls/educator_interface/panels/learner/actions.py`
- `freedom_ls/qa_helpers/management/commands/*`

Nothing was skipped. Everything ran.

## Smoke gate

Pass. Pages loaded: `/` and `/courses/functionality-demo-reference-material/detail/`.

## Test results

| Test | Title | Viewport | Result | Screenshot |
|---|---|---|---|---|
| 1 | A deactivated learner is refused with a toast | desktop | pass | ![](screenshots/page-2026-12-16T02-58-02-213Z.png) |
| 1 | same | mobile | pass | ![](screenshots/page-2026-12-16T03-01-43-461Z.png) |
| 1 | same | tablet | pass | ![](screenshots/page-2026-12-16T03-01-52-348Z.png) |
| 2 | A repeat attempt changes nothing | desktop | pass | ![](screenshots/page-2026-12-16T02-58-02-213Z.png) |
| 3 | Hand-made POST cannot get round the refusal | desktop | pass | none |
| 4 | Active in another organisation, registration goes there | desktop | pass | none |
| 5 | Deactivated in A only, public course owned by A | desktop | pass | none |
| 6 | An organisation course in the deactivated organisation still 404s | desktop | pass | none |
| 7 | A deactivated registration under an active learner is still restored | desktop | pass | none |
| 8 | The deactivate-learner dialog | desktop | pass | ![](screenshots/page-2026-12-16T02-59-42-190Z.png) |
| 8 | same | mobile | pass | ![](screenshots/page-2026-12-16T02-59-48-569Z.png) |
| 8 | same | tablet | pass | ![](screenshots/page-2026-12-16T02-59-53-635Z.png) |
| 9 | Deactivating then reactivating restores enrolment | desktop | pass | none |
| 10 | Re-running the baseline seed | desktop | pass | none |

Notes per test:

- **1.** Dan clicks "Enrol for free" on P and lands back on the detail page. The warning toast reads exactly "Your access through DemoDev is paused. Contact them to restore it." It has a warning icon and a close button, and it auto-fades. "Enrol for free" is still shown, with no Continue or Start. P is absent from Dan's dashboard. The first desktop shot had the debug toolbar open, so the retake `page-2026-12-16T02-58-02-213Z.png` is the one used. The first shot is ![](screenshots/page-2026-12-16T02-57-46-792Z.png). On mobile the toast fits at 375px with its message and close button readable. On tablet (768px) it sits at the bottom right inside the viewport.
- **2.** Two more reload-and-click attempts each showed exactly one toast and stayed on the detail page. Dan's DemoDev Learner is still inactive, with no registrations. No audit entries were written after the seed (no reactivated, no self-registered).
- **3.** A hand-made `fetch` POST to `/courses/<P>/access/` with the CSRF token follows the redirect to the detail page, which carries the paused message. Dan stays deactivated and no audit entry was written.
- **4.** `qa.twoorg` enrols on S and lands in the course player `/courses/qa-twoorg-course-s/1/` with no toast. The Org B Learner is active and registered on S. The Org A Learner is still inactive, with no registrations.
- **5.** `qa.twoorg` enrols on public course T (owned by A) and lands in the course player with no toast. A new active DemoDev (default organisation) Learner is registered on T. Org A is still inactive.
- **6.** `/courses/qa-twoorg-course-u/` returns the 404 page with no toast. The console shows only the 404 resource errors for the page and favicon.
- **7.** Quinn enrols on `standard-markdown-demo-finance` and lands in the course player with no toast. The registration is active again. The audit log has a `registration.reactivated` entry with no actor (system) and details course + `self_service`.
- **8.** The deactivate dialog for Aaron reads "Deactivate Aaron Abrahams?" plus the two expected sentences, with no self-registration sentence and no empty gap. The QA Org B learner's dialog has the same two sentences. The "Deactivate registration" dialog (Quinn, Standard Markdown - Demo Finance) still says "If they self-register for this course, the registration is reactivated." ![](screenshots/page-2026-12-16T03-00-37-464Z.png). On mobile the dialog is a bottom sheet with both sentences, the reason field and Cancel/Deactivate all inside the viewport. On tablet it is centred with every button inside the viewport.
- **9.** The admin deactivated Aaron with reason "QA test". Aaron's "Enrol for free" on P showed the DemoDev paused toast and stayed on the detail page. After the admin reactivated Aaron through Settings > Reactivate, "Enrol for free" landed in the course player `/courses/functionality-demo-reference-material/1/`.
- **10.** Aaron was deactivated again, then `qa_create_dev_org_baseline --site-name DemoDev` was re-run with no error. Aaron is active again (seed output, and no Inactive badge on the educator page). Dan is still `active=False`, with exactly one `learner.deactivated` entry.

## Design check

No design states tested.

## Layout probe

| Test id | Viewport | URL | Screenshot | Result |
|---|---|---|---|---|
| 1 | desktop | `/courses/functionality-demo-reference-material/detail/` | [page-2026-12-16T02-58-02-213Z.png](screenshots/page-2026-12-16T02-58-02-213Z.png) | clean |
| 8 | desktop | `/educator/organisations/demodev/learners/<aaron>/__tabs/settings` | [page-2026-12-16T02-59-42-190Z.png](screenshots/page-2026-12-16T02-59-42-190Z.png) | clean |
| 8 | mobile | `/educator/organisations/demodev/learners/<aaron>/__tabs/settings` | [page-2026-12-16T02-59-48-569Z.png](screenshots/page-2026-12-16T02-59-48-569Z.png) | clean |
| 8 | tablet | `/educator/organisations/demodev/learners/<aaron>/__tabs/settings` | [page-2026-12-16T02-59-53-635Z.png](screenshots/page-2026-12-16T02-59-53-635Z.png) | clean |
| 1 | mobile | `/courses/functionality-demo-reference-material/detail/` | [page-2026-12-16T03-01-43-461Z.png](screenshots/page-2026-12-16T03-01-43-461Z.png) | clean |
| 1 | tablet | `/courses/functionality-demo-reference-material/detail/` | [page-2026-12-16T03-01-52-348Z.png](screenshots/page-2026-12-16T03-01-52-348Z.png) | clean |

## Data changes

| What changed | Made by | Files |
|---|---|---|
| Created QA Org A and QA Org B, user `qa.twoorg@email.com` (deactivated in A, active in B), and courses S, T and U (`qa-twoorg-course-s`, `-t`, `-u`). Set audience to public on `functionality-demo-reference-material` (P) and on `standard-markdown-demo-finance`. | qa-data-helper, through the new seed command `qa_create_deactivated_self_registration_scenario` | `freedom_ls/qa_helpers/management/commands/qa_create_deactivated_self_registration_scenario.py`, `.claude/agent-memory/sdd-qa-data-helper/reference_deactivated_self_registration_scenario_command.md`, `.claude/agent-memory/sdd-qa-data-helper/MEMORY.md` |

## Bug status

No bugs recorded.

## General notes

- The plan's `/courses/<slug>/` URLs redirect to `/courses/<slug>/detail/`. On the detail page "Enrol for free" is a link to `/access/`. Every test used the detail page after the redirect, so the plan's wording is slightly out of date but the behaviour matches.
- The data helper added a new seed command, `qa_create_deactivated_self_registration_scenario`, and agent-memory notes. These are new untracked files in the worktree (see Data changes).
- The first desktop screenshot for test 1 had the debug toolbar open, so it was retaken. In the mobile test 1 shot, the collapsed DjDT tab and the branch badge are dev tooling only.
- Nothing was left untested.

status: ok · reason: report rendered, 0 bugs documented
