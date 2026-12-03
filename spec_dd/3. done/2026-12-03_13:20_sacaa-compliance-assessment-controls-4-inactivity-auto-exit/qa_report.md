# Frontend QA report

## Methodology

Screenshots were collected into `screenshots/` beside this report. Every image referenced below exists there. Tests ran against the plan in `3. frontend_qa.md`. The browser was driven at desktop (1920), mobile (375) and tablet (768x1024) viewports. The debug toolbar was hidden for every shot after the first (see General notes).

## Diff scoping

Class: FULL. Changed files that triggered it:

- `freedom_ls/learner_interface/templates/...`
- `freedom_ls/learner_interface/static/learner_interface/js/alpine-components.js`
- `freedom_ls/base/templates/...`
- `freedom_ls/learner_interface/*.py`
- `freedom_ls/learner_progress/*`
- `freedom_ls/content_engine/*`
- `freedom_ls/form_engine/*`
- `demo_content/functionality_demo_presence_rule/*`

Nothing was skipped by scoping. Everything in the plan was in scope. Mobile and tablet passes followed the viewport focus guide (1.6, 2.7 and 11 at mobile; 2.7 at tablet) rather than re-running every test. See General notes.

## Smoke gate

Outcome: pass. Pages loaded: `/` and `/courses/functionality-demo-presence-rule/2/`.

## Design check

No design states tested.

## Bug B1: Enter on the warning dialog button also activates the element that had focus before

Manifestations:

- 2.3-keyboard, mobile
- 2.3-keyboard, desktop

No screenshots were captured for this bug.

Expected: Pressing Enter (or Space) on the focused "I'm still here" button closes the warning, resets the clock and returns focus to the earlier element without activating it.

Actual: The warning closes and focus returns to the earlier element. That same Enter press then activates it.

- At 375px the course outline sheet reopens via its toggle (`aria-expanded=true`).
- At 1920px the user menu opens.
- On a quiz page with focus on Next it could submit the page.

Likely cause: the keydown counts as an interaction. The reset closes the dialog and returns focus to the earlier element during keydown. Enter's default action then clicks that element.

## Layout probe

| Test | Viewport | URL | Screenshot | Result |
|---|---|---|---|---|
| 1.1 | desktop | /courses/functionality-demo-presence-rule/2/ | [shot](screenshots/page-2026-12-03T09-42-26-135Z.png) | clean |
| 1.3 | desktop | /courses/functionality-demo-presence-rule/4/ | [shot](screenshots/page-2026-12-03T09-42-55-711Z.png) | clean |
| 2.1 | desktop | /courses/functionality-demo-presence-rule/1/ | [shot](screenshots/page-2026-12-03T09-43-56-289Z.png) | clean |
| 4.3 | desktop | /accounts/login/ | [shot](screenshots/page-2026-12-03T09-48-43-763Z.png) | clean |
| 5.3 | desktop | / | [shot](screenshots/page-2026-12-03T09-53-06-008Z.png) | clean |
| 9.2 | desktop | /courses/functionality-demo-presence-rule/4/fill_form/1 | [shot](screenshots/page-2026-12-03T10-04-01-901Z.png) | clean |
| 13.5 | desktop | /admin/freedom_ls_learner_progress/autoexit/ | [shot](screenshots/page-2026-12-03T10-11-26-234Z.png) | clean |
| 1.6 | mobile | /courses/functionality-demo-presence-rule/1/ | [shot](screenshots/page-2026-12-03T10-13-17-464Z.png) | clean |
| 2.7 | mobile | /courses/functionality-demo-presence-rule/1/ | [shot](screenshots/page-2026-12-03T10-13-52-431Z.png) | clean |
| 2.7 | tablet | /courses/functionality-demo-presence-rule/1/ | [shot](screenshots/page-2026-12-03T10-18-22-684Z.png) | clean |

## Data changes

| What changed | Made by | Files written |
|---|---|---|
| Cleared demodev@email.com's progress on "Functionality Demo - presence rule" left by an earlier run: 4 TopicProgress rows, 1 FormProgress (Presence quiz) with its attempt and 2 answers. CourseProgress percentage went from 80 to 0. Registration, CourseProgress row, AutoExit and LastInteraction rows were kept. | `sdd:qa-data-helper` | none |

## Bug status

- **FIXED** (commit: 279005764) — B1: Enter on the warning dialog button also activates the element that had focus before. The dialog now closes on key release when a key press triggered it. Re-verified in the browser at 1920px (user menu stays closed) and 375px (outline sheet stays closed, focus back on its toggle); a letter key and Escape still close the dialog.
- **FIXED** (commit: 279005764) — test run after the fixes: targeted run over c0e8faf01..HEAD (learner_interface and qa_helpers tests), 1852 passed, 0 failed.

## General notes

Test results: every test passed except 2.3-keyboard (B1). Screenshots linked inline:

- 1.1: ![](screenshots/page-2026-12-03T09-42-26-135Z.png)
- 2.1: ![](screenshots/page-2026-12-03T09-43-56-289Z.png)
- 9.1-9.3: ![](screenshots/page-2026-12-03T10-04-01-901Z.png)

Not run:

- Test 2.7 at desktop is not applicable.
- No design-screenshot tests exist in this plan, so there are no design records.
- Mobile and tablet followed the viewport focus guide, not a full re-run.

Compression ran. Nothing was over 1024KB and there was no failure.

Observations:

- The 1.1 screenshot shows the debug toolbar open. The prep step had not yet run. The toolbar was hidden for every later shot via the djdt cookie.
- The admin console shows a `/favicon.ico` 404 and Django admin's `RelatedObjectLookups.js` "unload" permissions-policy violation. Neither comes from this branch.
- Test 13.1 started a retry attempt of the timed quiz to see its countdown. That left an extra attempt on the demo data.
- Test 14 edited the demo content and restored it. `git status --short demo_content/` was empty afterwards.

status: ok · reason: 1 bug — 1 fixed, 0 unresolved; report rendered, screenshots verified
