# Frontend QA report: deactivated-learner-self-registration

Second QA run, after the pull-request review fixes. All tests passed. No bugs were found.

## Methodology

I drove the pages in a browser at three viewports: desktop, tablet (768px) and mobile (375px). Screenshots were collected into `spec_dd/2. in progress/deactivated-learner-self-registration/screenshots/`. Every image linked below exists beside this report.

The test names come from `3. frontend_qa.md`. Test 8 step 5 is called 8.5 and step 6 is called 8.6. The smoke check is called "smoke".

| Test | What it checks | Result |
|---|---|---|
| smoke | Course P detail page loads for Dan, "Enrol for free" shows | pass |
| 1 | Deactivated learner is refused with a toast | pass (desktop, tablet, mobile) |
| 2 | Repeat attempts change nothing | pass |
| 3 | Hand-made POST cannot get round the refusal | pass |
| 4 | Active in another organisation, registration goes there | pass |
| 5 | Deactivated in A only, public course owned by A | pass |
| 6 | Organisation course in the deactivated organisation still 404s | pass |
| 7 | Deactivated registration under an active learner is restored | pass |
| 8 | Deactivate-learner dialog wording | pass |
| 8.5 | Deactivate-registration dialog keeps its sentence | pass (desktop, tablet, mobile) |
| 8.6 | No gap where the removed sentence was | pass (desktop, tablet, mobile) |
| 9 | Deactivate then reactivate restores enrolment | pass |
| 10 | Re-running the baseline seed | pass |

Key results:

- **Test 1.** Dan clicked "Enrol for free" and landed back on the course P detail page, not the player. The toast read exactly "Your access through DemoDev is paused. Contact them to restore it." It used the display name. It sat in the polite status region with a warning icon and a dismiss button, and it faded on its own. The page still showed "Enrol for free". P was not on Dan's dashboard.
- **Test 2.** Two more clicks, with reloads, gave one toast each time. Dan's History had only the two 16 Dec baseline entries. He stayed Inactive.
- **Test 3.** The call to action is a GET link, not a POST form. A hand-made POST with the page's CSRF token and a direct GET both redirected to the detail page with the same toast. Dan stayed Inactive.
- **Tests 4 and 5.** `qa.twoorg` went straight into the player on S and on T, with no toast. On S the registration went to QA Org B. On T the user got a new Active learner in the default organisation. QA Org A stayed Inactive.
- **Test 6.** `/courses/qa-twoorg-course-u/` gave a 404 page and no toast.
- **Test 7.** Quinn went into the player with no toast. His History shows a System "Learner course registration reactivated" entry.
- **Tests 8, 8.5 and 8.6.** Aaron's Deactivate dialog has exactly the two planned sentences. The QA Org B learner's dialog matches. Neither mentions self-registration, and there is no empty paragraph or gap at any viewport. The Deactivate registration dialog still says "If they self-register for this course, the registration is reactivated."
- **Test 9.** A deactivated Aaron got the toast and no registration. After reactivation he went into the player.
- **Test 10.** The re-run of the seed exited 0. Aaron was Active again, Dan stayed Inactive, and Dan's History had no second deactivation entry. The seed's reactivation of Aaron writes no History entry, because it goes through the factory. The review fix decided that.

## Diff scoping

Class: FULL. Nothing was skipped. The three viewports all ran.

The changed files that triggered it:

- `freedom_ls/educator_interface/templates/educator_interface/modal/deactivate_learner_confirmation.html`
- `freedom_ls/educator_interface/templates/educator_interface/modal/deactivate_registration_confirmation.html`
- `freedom_ls/learner_interface/views.py`
- `freedom_ls/learner_management/utils.py`
- `freedom_ls/learner_management/learner_actions.py`
- plus docs, `qa_helpers` seeds and tests

## Smoke gate

Pass. Two pages loaded:

- `/` as `qa.dan`
- `/courses/functionality-demo-reference-material/detail/` as `qa.dan`

## Design check

No design states tested.

## Layout probe

| Test | Viewport | URL | Screenshot | Result |
|---|---|---|---|---|
| smoke | desktop | `/courses/functionality-demo-reference-material/detail/` | ![](screenshots/page-2026-12-17T05-47-38-239Z.png) | clean |
| 1 | desktop | `/courses/functionality-demo-reference-material/detail/` | ![](screenshots/page-2026-12-17T05-47-53-655Z.png) | clean |
| 2 | desktop | `/educator/organisations/demodev/learners/<dan>/__tabs/history` | ![](screenshots/page-2026-12-17T05-49-43-944Z.png) | clean |
| 4 | desktop | `/courses/qa-twoorg-course-s/1/` | ![](screenshots/page-2026-12-17T05-48-30-172Z.png) | clean |
| 8 | desktop | `/educator/organisations/demodev/learners/<aaron>/__tabs/settings` | ![](screenshots/page-2026-12-17T05-50-23-437Z.png) | clean |
| 8.5 | desktop | `/educator/organisations/demodev/learners/<quinn>` | ![](screenshots/page-2026-12-17T05-50-51-275Z.png) | clean |
| 8.6 | mobile | `/educator/organisations/demodev/learners/<aaron>/__tabs/settings` | ![](screenshots/page-2026-12-17T05-52-20-247Z.png) | clean |
| 8.5 | mobile | `/educator/organisations/demodev/learners/<quinn>` | ![](screenshots/page-2026-12-17T05-52-44-423Z.png) | clean |
| 1 | mobile | `/courses/functionality-demo-reference-material/detail/` | ![](screenshots/page-2026-12-17T05-52-58-605Z.png) | clean |
| 1 | tablet | `/courses/functionality-demo-reference-material/detail/` | ![](screenshots/page-2026-12-17T05-53-09-523Z.png) | clean |
| 8.6 | tablet | `/educator/organisations/demodev/learners/<aaron>/__tabs/settings` | ![](screenshots/page-2026-12-17T05-53-24-178Z.png) | clean |
| 8.5 | tablet | `/educator/organisations/demodev/learners/<quinn>` | ![](screenshots/page-2026-12-17T05-53-34-815Z.png) | clean |

Other screenshots in the folder:

- ![](screenshots/page-2026-12-17T05-47-46-070Z.png) is the smoke retake (see General notes).
- ![](screenshots/page-2026-12-17T05-52-28-878Z.png) is the second mobile shot with the Deactivate button hovered (see General notes).
- ![](screenshots/page-2026-12-17T05-52-36-706Z.png) is the clean mobile Deactivate dialog for 8.6.

## Data changes

| What changed | Made by | Files written |
|---|---|---|
| Ran `qa_create_dev_org_baseline` and `qa_create_deactivated_self_registration_scenario`. Deleted the previous run's residue: Aaron's registration on P, qa.twoorg's registrations on S and T with their 3 CourseProgress and 3 TopicProgress rows, and qa.twoorg's default-organisation Learner. Added terms and privacy consents for Dan, Aaron, Quinn and demodev@. `content_save` refused (it would retire S/T/U) and changed nothing. | `sdd:qa-data-helper` | `.claude/agent-memory/sdd-qa-data-helper/reference_deactivated_self_registration_scenario_command.md` |
| Tests 9 and 10 deactivated and reactivated Aaron in the browser and registered him on P. The Test 10 re-run of the baseline seed reactivated him and set Quinn's standard-markdown-demo-finance registration inactive again. Tests 4, 5 and 7 registered qa.twoorg on S and T (new default-organisation Learner) and reactivated Quinn's registration. | `qa_create_dev_org_baseline` (Test 10 step) and the browser tests | none |

## Bug status

No bugs were found, so there are no rows.

## General notes

- **Rebase before this run.** The branch was rebased onto main first. That brought in 19 commits from `forced-site-name-for-host-based-site-lookup`, with no conflicts and a clean lost-change check. The targeted test run passed (21414 passed, 0 failed, 109 skipped). Pre-commit was clean. The branch was force-pushed. An upstream-change review found that the incoming change, a dev-only `ForcedSiteHostMiddleware`, does not affect this spec. The rebase front-end smoke check was folded into this run, which visits the same pages at the same three viewports.
- **Dev server.** It ran on port 8017. The branch badge named this branch.
- **Screenshot folder.** The shared `qa-screenshots/` folder held snapshot `.yml` files and console logs from earlier runs. The collect step moved them along with the PNGs, and they were moved back. Only this run's 15 PNGs are in the spec directory.
- **Test 3 method.** The "Enrol for free" call to action is a GET link to `/courses/<slug>/access/`, not a POST form. So Test 3 exercised both a hand-made GET and a CSRF-bearing POST. Both were refused the same way.
- **Smoke shot.** The first smoke screenshot (`page-2026-12-17T05-47-38-239Z.png`) was covered on the right by the debug toolbar. The capture check had misread its visibility. I hid the toolbar and retook it as `page-2026-12-17T05-47-46-070Z.png`. This was not a page fault.
- **Paler Deactivate button.** The first mobile shots of Aaron's dialog (`05-52-20` and `05-52-28`) showed a paler Deactivate button. That was its hover state, because the pointer rested on it. Computed style confirmed it. The clean mobile shot is `page-2026-12-17T05-52-36-706Z.png`. The mobile 8.6 layout row links the hover shot.
- **Dev tooling overlap.** At 375px the dev-only branch badge and the debug toolbar tab sit over the toast's bottom-left edge and the hero subtitle. This is dev tooling only, not the product. The toast itself fits inside 375px with no horizontal overflow.
- **Not tested.** Nothing in the plan was skipped.

status: ok · reason: report rendered, 0 bugs documented
