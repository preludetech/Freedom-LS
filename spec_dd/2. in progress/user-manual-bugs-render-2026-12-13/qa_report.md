# Frontend QA report: user manual bugs, render run 2026-12-13

Second QA run of this branch (the first run's report was replaced). Dev server on port 8818, branch `user-manual-bugs-render-2026-12-13`. The run found one bug (B1), left UNRESOLVED. No fixer was spawned and no commits were made.

## Methodology

Tests from `3. frontend_qa.md` were driven in the browser at 375x812 (phone), 768 (tablet, where noted) and 1280x800 (desktop). Screenshots were collected into `screenshots/` beside this report, and every image linked below exists there. The smoke gate passed, so no steps were skipped because of it.

Results: 1.2, 1.3, 1.5-1.9, 2.2-2.8, 3.3-3.8, 5.2-5.4, 6.1-6.5, 6.7, 6.8, 4.1-4.8, 7.1-7.5 and the two tablet checks passed. 5.5 was skipped. 6.6 failed (bug B1).

## Diff scoping

Class: FULL. Changed files that triggered it:

- `freedom_ls/learner_interface/templates/learner_interface/*`
- `freedom_ls/learner_interface/static/learner_interface/js/alpine-components.js`
- `freedom_ls/base/templates/403_role_without_staff_member.html`
- `freedom_ls/educator_interface/scoping.py`
- `demo_content/*`
- `freedom_ls/qa_helpers/management/commands/*`
- `freedom_ls/dev_tools/*`

Nothing was skipped: phone, tablet and desktop passes all ran.

## Smoke gate

Pass. Pages loaded: `/` and `/educator/` (which redirects to `/educator/organisations/demodev/dashboard`).

## Design check

No design states tested. The plan has no design tests, so there are no design records.

## Bug B1: A relative deadline shows one day late for a learner east of the site's time zone

Manifestations:

- 6.6, desktop

Screenshot (course parts outline, where the deadline shows):

![](screenshots/page-2026-12-15T13-52-37-461Z.png)

Expected: a learner registered on 15 Dec sees Welcome (`due_days_after_registration: 3`) due 18 Dec, three days from today.

Actual: Welcome reads "Deadline 19 Dec". `deadlines/resolver.py` `due_instant` ends the day in the site's zone (`site_time_zone`; DemoDev is UTC), so the due instant is 18 Dec 23:59:59 UTC. The learner page shows it in the learner's zone (UTC+2) as 19 Dec 01:59. Every deadline on the site shows the same 01:59 next-day time (Knowledge Check reads "6 Jan 2027, 01:59"). No row showed Missed deadline. The resolver is not in this branch's diff, so the bug was there before.

Triage: red lane, UNRESOLVED. It needs a product decision. A deadline's day could end in the site's zone (the current, deliberate code) or in the learner's zone. Alternatively, the DemoDev site could be given a local time zone.

## Layout probe

| Test | Viewport | URL | Screenshot | Result |
|---|---|---|---|---|
| 1.2 | mobile | /educator/organisations/demodev/learners/&lt;id&gt; | ![](screenshots/page-2026-12-15T13-47-29-256Z.png) | clean |
| 1.3 | mobile | /educator/organisations/demodev/learners/&lt;id&gt; | ![](screenshots/page-2026-12-15T13-47-41-371Z.png) | clean |
| 1.5 | mobile | /educator/organisations/demodev/learners/&lt;id&gt;/__tabs/history | ![](screenshots/page-2026-12-15T13-47-52-897Z.png) | clean |
| 1.6 | mobile | /educator/organisations/demodev/cohorts/&lt;id&gt; | ![](screenshots/page-2026-12-15T13-48-21-842Z.png) | clean |
| 1.8 | mobile | /educator/organisations/demodev/organisation-settings | ![](screenshots/page-2026-12-15T13-48-38-461Z.png) | clean |
| 1.9 | desktop | /educator/organisations/demodev/courses/&lt;id&gt; | ![](screenshots/page-2026-12-15T13-48-52-941Z.png) | clean |
| 2.2 | desktop | /courses/functionality-demo-quiz-declaration/3/declaration | ![](screenshots/page-2026-12-15T13-49-19-099Z.png) | clean |
| 2.8 | mobile | /courses/functionality-demo-quiz-declaration/2/declaration | ![](screenshots/page-2026-12-15T13-51-07-520Z.png) | clean |
| 3.3 | desktop | /courses/functionality-demo-course-parts/5/ | ![](screenshots/page-2026-12-15T13-52-37-461Z.png) | clean |
| 3.5 | desktop | /courses/functionality-demo-course-parts/detail/ | ![](screenshots/page-2026-12-15T13-52-56-790Z.png) | clean |
| 3.6 | mobile | /courses/functionality-demo-course-parts/5/ (outline sheet open) | ![](screenshots/page-2026-12-15T13-53-18-571Z.png) | flags judged intended: the sidebar ink spans x=0..375 and overlaps the content because this is the open modal outline sheet over a dimmed page. Pass. |
| 3.8 | desktop | /courses/qa-outline-course/1/ | ![](screenshots/page-2026-12-15T13-54-34-957Z.png) | flag judged intended: header ink starts at x=488 and content at x=581 (93px apart). This is the centred icon-and-text state `visual.md` prescribes for a page the learner cannot use. Pass. |
| 5.2 | desktop | /courses/ | ![](screenshots/page-2026-12-15T13-55-23-841Z.png) | clean |
| 5.3 | desktop | /courses/forklift-safety-basics/detail/ | ![](screenshots/page-2026-12-15T13-55-54-557Z.png) | clean |
| 6.2 | desktop | /courses/functionality-demo-show-end-with-quiz/1/ | ![](screenshots/page-2026-12-15T13-56-58-229Z.png) | clean |
| 6.3 | desktop | /courses/functionality-demo-show-end-with-quiz/2/fill_form/1 | ![](screenshots/page-2026-12-15T13-57-20-328Z.png) | clean |
| 6.7 | desktop | /educator/organisations/your-brand/learners/&lt;id&gt;/__tabs/courses | ![](screenshots/page-2026-12-15T14-01-22-948Z.png) | clean |
| 6.8 | mobile | /courses/functionality-demo-show-end-with-quiz/1/ | ![](screenshots/page-2026-12-15T14-01-39-365Z.png) | clean |
| 4.1 | desktop | /educator/ | ![](screenshots/page-2026-12-15T14-02-02-895Z.png) | clean |
| 4.7 | mobile | /educator/ | ![](screenshots/page-2026-12-15T14-02-26-693Z.png) | clean |
| 7.2 | desktop | /educator/organisations/your-brand/quiz-attempts/&lt;id&gt; | ![](screenshots/page-2026-12-15T14-04-07-720Z.png) | clean |
| 7.2 | desktop | /educator/organisations/your-brand/quiz-attempts/&lt;id&gt; (Quiz M) | ![](screenshots/page-2026-12-15T14-03-20-692Z.png) | clean |
| 7.5 | desktop | /educator/organisations/northwind-logistics/staff | ![](screenshots/page-2026-12-15T14-05-15-840Z.png) | clean |
| 1.9-tablet | tablet | /educator/organisations/demodev/cohorts/&lt;id&gt; | ![](screenshots/page-2026-12-15T14-05-40-709Z.png) | clean |
| 3.3-tablet | tablet | /courses/functionality-demo-show-end-with-quiz/4/ (outline sheet open) | ![](screenshots/page-2026-12-15T14-05-55-328Z.png) | flags judged intended: the sidebar ink spans x=0..768 and overlaps the content because this is the open modal outline sheet. Pass. |

The flags on the 3.6, 3.3-tablet and 3.8 records were judged intended (an open modal outline sheet, and the centred unusable-page state `visual.md` prescribes). Those three records are pass.

## Data changes

| What changed | Made by | Files written |
|---|---|---|
| `content_save demo_content DemoDev` needed `--allow-course-retire` because it would retire 3 seed-made courses (Assessment Moderation Practice, Aviation Safety Fundamentals, Timed Quiz Practice). The 108 rows it retired were un-retired by their `retired_at` timestamp in the shell. | `content_save` plus a shell fix-up | none |
| Seeded `qa.paused@example.com` (QA Outline Course, open CoursePause) for test 3.8. | `qa_create_outline_render_scenario` | none |
| Created `qa.role.a/b/c@yourbrand.test` on DemoDev. A: Mark moderator in Your Brand, no StaffMember. B: the same plus an inactive Your Brand StaffMember. C: Mark moderator in Your Brand (no StaffMember there) plus Organisation admin in Northwind Logistics with an active StaffMember. | `sdd:qa-data-helper` (script kept in the session scratchpad, not the repo) | none |

## Bug status

| Bug | Title | Status | Reason |
|---|---|---|---|
| B1 | A relative deadline shows one day late for a learner east of the site's time zone | **FIXED** (commit: fd2cf8634) — A relative deadline shows one day late for a learner east of the site's time zone — after the fix: ![](screenshots/fixed/page-2026-12-17T06-53-26-083Z.png) | Decided in /sdd:qa_fix: a deadline set as a date alone reads as its own date, with no time, in every zone; it still falls due at the end of that day in the site's zone. Checked at desktop in a UTC+9 browser (the DemoDev site is now UTC+2): the outline reads "13 Jan 2027" for an instant that is 14 Jan 06:59 there. |

## General notes

- 5.5 (dark mode) was skipped. The theme offers no dark mode: no toggle in the user menu, no `.dark` class and no `prefers-color-scheme: dark` rules.
- 5.2: Harbour College's card could not be seen in the catalogue because its course (`workplace-safety-essentials`, audience `organisation_learners`) is not visible to the admin. Harbour's logo was checked in the organisation switcher (5.4).
- 3.3: a topic opened but not finished shows no visible chip, only screen-reader text, as the plan expects. Knowledge Check is a single page in this course, so it was answered and left through Exit test > Leave and save instead of the multi-page route.
- 3.6: the title was short enough to fit at 375, so the ellipsis was checked at 1280 (3.4) instead.
- 4.3: the plan's `/educator/<slug>/` URLs live under `/educator/organisations/<slug>/`.
- 6.1: three "QA ..." titles appear in the catalogue (QA Hostile Course, QA Markdown Course, QA Outline Course). They come from `qa_create_outline_render_scenario`, which this run added for test 3.8, and that seed is not in the spec's R9 list.
- 7.1: two seeded quiz titles read like tester labels ("Aviation Safety Quiz C (revised)" and "Aviation Safety Quiz D (item removed)"). The attempt review course slug is `qa-attempt-review-course`. Neither breaks the plan's no-"QA"-name check.
- 3.8, 7.1: the `qa.role.a/b/c` staff rows in Your Brand are this run's own Test 4 users.

status: ok · reason: report rendered, 1 bug documented (B1, FIXED by /sdd:qa_fix); 0 unresolved
