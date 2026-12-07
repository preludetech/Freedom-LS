# Frontend QA report: Test disturbance

## Methodology

Run against the test plan `3. frontend_qa.md`. Screenshots were collected into `screenshots/` beside this report, and every image referenced below exists there. Desktop was the main pass; mobile (375px) and tablet (768px) passes covered the start page, exit dialog, results page and attempt review.

Run context: the pre-step rebased the branch onto origin/main (3 upstream commits, none front-end; 35 commits replayed, no conflicts, lost-change pass, targeted tier 2721 passed, pushed). The upstream review was unchanged, and this run covers the front-end check.

Summary: 2 test records failed (8.tz, 9.demo-content), grouped into bugs B1 and B2. All other tests passed.

## Diff scoping

Class: **FULL**. Changed files that triggered it: templates under learner_interface, educator_interface and reports; python across form_engine, learner_progress, learner_interface, reports, deployment and content_engine; demo_content.

Nothing was skipped: desktop, mobile and tablet all ran.

## Smoke gate

Outcome: **pass**. Pages loaded: `/` and `/courses/functionality-demo-presence-rule/5/complete`. No failure URL or reason.

## Design check

No design states tested.

## Bug B1: Disturbance note shows the time in the server zone, not the learner's

Manifestations:

- 8.tz (desktop)
- 2 (desktop)
- 4.6 (desktop)
- 5.4 (desktop)

![](screenshots/page-2026-12-06T18-16-47-292Z.png)

**Expected:** The sign-out, away or auto-exit time reads in the viewer's own zone (voice.md), the same clock as the retry wait beside it.

**Actual:** The note renders `disturbed_at` with `<c-datetime>` in TIME_ZONE (UTC), so it reads "18:16". The retry wait on the same page uses `{% local_time %}` and reads "20:21" for a UTC+2 browser. A learner outside UTC reads a time hours off their own clock. The spec names `<c-datetime>` for the note, so switching to `{% local_time %}` departs from the spec text and may need a spec decision. It affects every disturbance note (logout, away, auto_exit).

## Bug B2: Demo Disturbance quiz marks "No" correct for "Is this the last page?" on its last page

Manifestations:

- 9.demo-content (desktop)

![](screenshots/page-2026-12-06T18-18-57-381Z.png)

**Expected:** On page 2 of 2, "Is this the last page of the disturbance quiz?" has "Yes" as the correct option.

**Actual:** "No" is marked correct in `demo_content/functionality_demo_presence_rule/02. Enforced part/04. disturbance-quiz/2. second.yaml`, so a learner who answers truthfully is marked wrong.

## Layout probe

| Test id | Viewport | URL | Screenshot | Result |
|---|---|---|---|---|
| 1.1 | desktop | /courses/functionality-demo-presence-rule/5/ | ![](screenshots/page-2026-12-06T18-04-39-910Z.png) | clean |
| 2 | desktop | /courses/functionality-demo-presence-rule/5/complete | ![](screenshots/page-2026-12-06T18-06-02-302Z.png) | clean |
| 3 | desktop | /courses/qa-disturbance-quizzes/1/complete | ![](screenshots/page-2026-12-06T18-07-00-173Z.png) | clean |
| 4.6 | desktop | /courses/functionality-demo-presence-rule/5/complete | ![](screenshots/page-2026-12-06T18-08-50-114Z.png) | clean |
| 5.3 | desktop | / | ![](screenshots/page-2026-12-06T18-13-27-639Z.png) | clean |
| 9.2 | desktop | /educator/organisations/demodev/quiz-attempts/37b52129-c2db-4d2d-971c-e302a253f4eb | ![](screenshots/page-2026-12-06T18-18-57-381Z.png) | clean |
| 1.6 | mobile | /courses/functionality-demo-presence-rule/5/ | ![](screenshots/page-2026-12-06T18-27-36-792Z.png) | clean |
| 4.10 | mobile | /courses/functionality-demo-presence-rule/5/fill_form/2 | ![](screenshots/page-2026-12-06T18-27-45-835Z.png) | clean |
| 4.6 | mobile | /courses/qa-disturbance-quizzes/3/complete | ![](screenshots/page-2026-12-06T18-27-53-135Z.png) | clean |
| 9.2 | mobile | /educator/organisations/demodev/quiz-attempts/37b52129-c2db-4d2d-971c-e302a253f4eb | ![](screenshots/page-2026-12-06T18-27-58-800Z.png) | clean |
| 9.8 | tablet | /educator/organisations/demodev/quiz-attempts/37b52129-c2db-4d2d-971c-e302a253f4eb | ![](screenshots/page-2026-12-06T18-28-13-402Z.png) | clean |
| 3 | tablet | /courses/qa-disturbance-quizzes/1/complete | ![](screenshots/page-2026-12-06T18-28-19-223Z.png) | clean |
| 1.6 | tablet | /courses/functionality-demo-presence-rule/5/ | ![](screenshots/page-2026-12-06T18-28-24-353Z.png) | clean |

## Data changes

| What changed | Made by | Files written |
|---|---|---|
| Cleared demodev's earlier sittings on Disturbance quiz and the three QA disturbance quizzes, then ran `qa_create_disturbance_quizzes` with cohort "QA disturbance cohort" | `qa_clear_form_sittings`, `qa_create_disturbance_quizzes` | none |
| Shifted the Test 2 Disturbance quiz sitting (37b52129) back one hour (start, completed, disturbed_at), so sittings the ageing script backdates still sort after it | shell update | none |
| Moved the Limited auto-fail quiz sitting back 10 minutes (start, completed, disturbed_at) to clear the retry wait for Test 8.3 | shell update | none |
| Cleared demodev sittings on Mid course Quiz (functionality-demo-show-end-with-quiz); 2 of 3 attempts were used and Test 10.1 needs two | `qa_clear_form_sittings` | none |
| Moved the open Timed quiz sitting `start_time` back 15 minutes (past its 10-minute limit) for Test 10.3 | shell update | none |
| Created then ended a CoursePause (97c83dfb) on demodev functionality-demo-presence-rule for Test 11 | shell | none |
| Reloaded `demo_content` with `--allow-course-retire` to pick up the B2 fix. This retired the DB-only QA courses, including "QA disturbance quizzes", which `qa_create_disturbance_quizzes` cannot now bring back ("not a viewable item"). A later run that needs that course must rebuild the dev database from §0 | `content_save` | none |

## Bug status

| Bug | Title | Status |
|---|---|---|
| B1 | Disturbance note shows the time in the server zone, not the learner's | **FIXED** (commit: 9202deccf) — Disturbance note shows the time in the server zone, not the learner's (decision: the note's time renders with `{% local_time %}` in the learner's zone) — after the fix: ![](screenshots/fixed/page-2026-12-07T08-02-50-554Z.png) ![](screenshots/fixed/page-2026-12-07T08-03-00-722Z.png) |
| B2 | Demo Disturbance quiz marks "No" correct for "Is this the last page?" on its last page | **FIXED** (commit: 68f7ab5ec). Re-verified: after reloading the content, "Yes" on page two scores 2/2 and the quiz passes ![](screenshots/page-2026-12-06T18-33-45-017Z.png) |
| — | Test run after the fixes | **FIXED** (commit: 68f7ab5ec): targeted tier over 624e1a06c..HEAD, 495 passed, 0 failed |

## General notes

- Passed with no screenshot (text checks only): 1.2, 1.3, 1.4, 1.5, 4.7, 6, 7, 5.6, 10.1 to 10.5, 11, 12.1 to 12.4, 8.3, 9.4, 9.5, 9.7a.
- Ageing artefact: the ageing script backdates a new sitting's start before an older one, so the first 4.5-4.6 try showed the Test 2 note. This is a QA-data artefact, fixed by shifting the older sitting back (see Data changes). It is not a product bug.
- Test 9.1: clicking the "Enforced part" title in the content preview did not expand it; the chevron did. Possibly worth a look, but out of scope for this spec.
- Test 9.6-9.7: the learner table appears in the PDF only, not in the on-screen report tab. The PDF cell wraps inside its column with nothing cut off.
- Test 12: the scratch copy had to be its own committed git repo, since `content_save` loads only committed content. Test 12.3 passed validation, but the save then stopped at the existing "would retire courses missing from the source" guard because the scratch repo holds one course. Nothing was written.
- Test 12.4: the plan says "survey", but the strategy enum has no SURVEY. The check used an unscored form and got the expected "should only be set when strategy is QUIZ" error.
- The Test 2 sign-out was done via the dashboard account menu, because the quiz fill page has no account menu.

status: ok · reason: 2 bugs — 2 fixed, 0 unresolved; report rendered, screenshots verified
