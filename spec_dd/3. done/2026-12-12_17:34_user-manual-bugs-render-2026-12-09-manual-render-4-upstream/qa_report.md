# QA report: six FLS bugs met rendering the manual (manual-render-4)

Result: every test that ran passed. Two were skipped because there was nothing to compare or no page to open. No bugs were found.

## Methodology

I drove the QA plan (`3. frontend_qa.md`) in a browser against the dev server. Screenshots were collected into `screenshots/` beside this report. Every image linked below exists in that folder.

The dev server hit its background time limit once and was restarted between Test 4 and Test 5. No test was affected.

## Diff scoping

Class: FULL. Changed files that triggered it:

- `config/settings_base.py`
- `freedom_ls/accounts/allauth_config.py`
- `freedom_ls/accounts/migrations/0008_alter_sitesignuppolicy_options.py`
- `freedom_ls/accounts/models.py`
- `freedom_ls/deadlines/admin.py`
- `freedom_ls/educator_interface/panels/learner/extra_attempts_actions.py`
- `freedom_ls/educator_interface/panels/learner/learner_course.py`
- tests and `spec_dd/` documents

Nothing was skipped. The desktop, tablet and mobile passes all ran.

## Smoke gate

Pass. Pages loaded: `/` and `/educator/organisations/demodev/learner-courses/940df606-8b31-4f6a-8f2d-0a3743a9fca0`.

## Design check

No design states tested.

## Results by test

### Test 1: cohort admin gives and revokes extra attempts (desktop)

| Test | Result | Notes |
|---|---|---|
| 1.3 | pass | As cohort-admin-own, extra-spent's course page opens. The Capped quiz row's Actions cell shows Give extra attempts. ![](screenshots/page-2026-12-12T11-32-21-084Z.png) |
| 1.4 | pass | Gave 1 with a reason. The dialog closed and the row went to 2 of 3 used, 1 left. The Extra attempts panel listed the Given entry by Olive Own. ![](screenshots/page-2026-12-12T11-32-42-563Z.png) |
| 1.5 | pass | Revoked 1 with a reason. The allowance went back to 2 of 2 used, no attempts left. The Extra attempts panel shows Capped quiz 0/0 with both Revoked and Given history rows. The history is kept and the net extra attempts drop to 0, which is how revoke is designed. ![](screenshots/page-2026-12-12T11-32-56-573Z.png) |
| 1.6 | pass | The attempt review page opened for the cohort admin with Give extra attempts in the Summary panel (before: ![](screenshots/page-2026-12-12T11-33-08-622Z.png)). Gave 1 with a reason. The dialog closed and the standing is now 2 of 3 used, 1 left. ![](screenshots/page-2026-12-12T11-33-17-436Z.png) |
| 1.7 | pass | extra-passed's course page shows Capped quiz 1 of 2 used, Passed. There is no Give extra attempts button anywhere on the page. |

### Test 2: staff who may not, still may not (desktop)

| Test | Result | Notes |
|---|---|---|
| 2.1 | pass | cohort-admin-other's learner list shows no learners, so extra-spent is not listed. extra-spent's course page URL returns 404 with no Quiz results. |
| 2.2 | pass | The attempt review page URL returns 404 (Django debug 404 page), with no Give extra attempts. ![](screenshots/page-2026-12-12T11-33-45-599Z.png) |
| 2.3 | pass | As extra-viewer, the course page returns 200 and the Capped quiz Actions cell is empty. The attempt review page returns 200 with no Give extra attempts. |
| 2.4 | pass | As demodev (organisation admin), Give extra attempts shows on extra-spent's Capped quiz row. |

### Test 3: a quiz with no pass mark shows a dash

| Test | Viewport | Result | Notes |
|---|---|---|---|
| 3.2 | desktop | pass | On extra-waiting's course page the Wait-only quiz shows `—` in Pass mark, and "None" appears nowhere on the page. The Capped quiz with wait still shows 80%. ![](screenshots/page-2026-12-12T11-34-12-574Z.png) |
| 3.3 | desktop | pass | In the expanded Wait-only quiz, the Attempt 1 child row's Pass mark cell is empty. Same screenshot as 3.2. |
| 3.4 | mobile (375px) | pass | The table shows as cards. The Wait-only quiz card's Pass mark reads `—`. The Capped quiz with wait card still reads 80% and keeps its Give extra attempts button. ![](screenshots/page-2026-12-12T11-40-21-583Z.png) |
| 3.4 | tablet (768px) | pass | The table shows as cards and the Wait-only quiz card's Pass mark reads `—`. No horizontal overflow (scrollWidth 768). ![](screenshots/page-2026-12-12T11-41-50-536Z.png) |
| 3.5 | desktop | pass | The attempt quick view shows Result "No pass mark" and Pass mark (current setting) "No pass mark". ![](screenshots/page-2026-12-12T11-34-22-671Z.png) |

In 3.5 the collapsed Django debug toolbar tab sits over the end of the "Pass mark (current setting)" label at the right edge. That is dev tooling only.

### Test 4: inactivity warning keeps the desktop layout

| Test | Viewport | Result | Notes |
|---|---|---|---|
| 4.2 | 1280x800 | pass | On topic First at `/courses/qa-minimum-learning-time/3/` the outline is docked open, 320px wide, with grid `320px 848px` and `#interface-main` at x=400. Part with a total was already expanded because it holds the current topic. |
| 4.4 | 1280x800 | pass | After 27s untouched, "Are you still there?" opened. The outline stayed open, not `:modal`, 320px. The grid stayed `320px 848px` and the content column stayed at x=400, dimmed behind the backdrop. ![](screenshots/page-2026-12-12T11-36-36-267Z.png) |
| 4.5 | 1280x800 | pass | Clicking I'm still here closed the warning. The pointer moving onto the button already counts as activity and closes it, so Playwright reported the click as intercepted. The visible result is the same. Layout unchanged: outline 320px open, grid `320px 848px`, content at x=400. ![](screenshots/page-2026-12-12T11-36-58-579Z.png) |
| 4.6 | 1280x800 | pass | The warning opened again and Escape closed it. The outline was 320px open and the grid `320px 848px`, before and after. ![](screenshots/page-2026-12-12T11-37-33-199Z.png) |
| 4.7 | 1920x1080 | pass | With the warning open, the outline stays open, not `:modal`, 320px. The grid is `320px 1488px` and content is at x=400. Escape closed it. ![](screenshots/page-2026-12-12T11-41-43-294Z.png) |
| 4.8 | mobile 375x812 | pass | The outline was opened from Open course outline (modal, full width). When the warning opened the outline closed and "Are you still there?" showed on its own, inside the viewport (x=19, w=337). Escape closed it. ![](screenshots/page-2026-12-12T11-41-01-361Z.png) |
| 4.9 | 1280x800 | pass | I let the timer run out without responding. The learner was moved to the dashboard (`/`) as before. |
| 4.note | 1280x800 | pass | `bug_2_reproduction.md` records that no failing reproduction was found and no fix was made. I ran steps 1-5 anyway and the page kept the desktop layout throughout. |
| 4.tablet | tablet 768x1024 | pass | Not in the plan. The outline is collapsed by default at this width (not docked). The content column is x=24, w=720 before and while the warning is open. The warning is centred in the viewport and Escape closed it. ![](screenshots/page-2026-12-12T11-42-25-848Z.png) |

### Test 5: Site administration groups and names (desktop)

| Test | Result | Notes |
|---|---|---|
| 5.2 | pass | `/admin/` has exactly one Accounts group (Legal consents, Site signup policies, Users) in both the index and the sidebar. A separate Email addresses group holds Email addresses. "policys" appears nowhere on the page. ![](screenshots/page-2026-12-12T11-38-48-534Z.png) |
| 5.3 | pass | The Site signup policies list shows "Accounts > Site signup policies" in the header and breadcrumb. The browser title uses the singular "site signup policy", as Django does. ![](screenshots/page-2026-12-12T11-39-27-414Z.png) |
| 5.4 | pass | The Email addresses list and the record `/admin/account/emailaddress/17/change/` load (200). The breadcrumb reads "Email addresses > Email addresses > Cohort-admin-other@example.com". ![](screenshots/page-2026-12-12T11-39-35-943Z.png) |
| 5.5 | pass | I cleared the session and logged in again as demodev through `/accounts/login/`. It redirected to the dashboard, so allauth works. Logins for cohort-admin-own, cohort-admin-other and extra-viewer also worked earlier in the run. |

The console on 5.4 shows Django admin's own `RelatedObjectLookups.js` "unload is not allowed" permissions-policy warning. It is unrelated to this branch.

### Test 6: effective deadline policy labels (desktop)

| Test | Result | Notes |
|---|---|---|
| 6.2 | pass | extra-spent's course progress record shows these Effective deadline policy lines: `Mark overdue: On (course)`, `Close items: Off (settings)`, `End course access: Off (settings)`, `Notify educators: Off (settings)`, `Learners may pause: Off (settings)`, `Grace window: 0:00:00 (settings)`, `After access ended: Outline and results (settings)`, `Max pauses: No limit (settings)`, `Max pause days: No limit (settings)`. No code names appear. ![](screenshots/page-2026-12-12T11-39-52-510Z.png) |
| 6.3 | skip | The record has no Access ends line because no access end date applies, so there was nothing to compare. |
| 6.4 | pass | The course deadline config change form labels are Mark overdue, Close items, End course access, Notify educators, Learners may pause, Grace window, After access ended, Max pauses and Max pause days. They match the policy line labels. |
| 6.5 | skip | Course progress admin is read-only (`CourseProgressAdmin` uses `ReadOnlyAdminMixin`), so there is no Add course progress page. `/add/` returns 403 "You do not have access to this page", which is the designed behaviour. |

## Layout probe

| Test | Viewport | URL | Screenshot | Result |
|---|---|---|---|---|
| 1.3 | desktop | `/educator/organisations/demodev/learner-courses/940df606-8b31-4f6a-8f2d-0a3743a9fca0` | ![](screenshots/page-2026-12-12T11-32-21-084Z.png) | clean |
| 1.4 | desktop | same | ![](screenshots/page-2026-12-12T11-32-42-563Z.png) | clean |
| 1.5 | desktop | same | ![](screenshots/page-2026-12-12T11-32-56-573Z.png) | clean |
| 1.6 | desktop | `/educator/organisations/demodev/quiz-attempts/5adb7c8d-3be7-4f84-9a98-9c09593c3d0f` | ![](screenshots/page-2026-12-12T11-33-17-436Z.png) | clean |
| 3.2 | desktop | `/educator/organisations/demodev/learner-courses/03a6aca7-8f85-47ec-ac67-63a3e6bb4826` | ![](screenshots/page-2026-12-12T11-34-12-574Z.png) | clean |
| 3.5 | desktop | same | ![](screenshots/page-2026-12-12T11-34-22-671Z.png) | clean |
| 4.4 | desktop-1280 | `/courses/qa-minimum-learning-time/3/` | ![](screenshots/page-2026-12-12T11-36-36-267Z.png) | 1 flag, judged a false positive (see below) |
| 4.5 | desktop-1280 | same | ![](screenshots/page-2026-12-12T11-36-58-579Z.png) | clean |
| 5.2 | desktop | `/admin/` | ![](screenshots/page-2026-12-12T11-38-48-534Z.png) | clean |
| 3.4 | mobile | `/educator/organisations/demodev/learner-courses/03a6aca7-8f85-47ec-ac67-63a3e6bb4826` | ![](screenshots/page-2026-12-12T11-40-21-583Z.png) | clean |
| 4.8 | mobile | `/courses/qa-minimum-learning-time/3/` | ![](screenshots/page-2026-12-12T11-41-01-361Z.png) | clean |
| 4.7 | desktop (1920) | same | ![](screenshots/page-2026-12-12T11-41-43-294Z.png) | clean |
| 3.4 | tablet | `/educator/organisations/demodev/learner-courses/03a6aca7-8f85-47ec-ac67-63a3e6bb4826` | ![](screenshots/page-2026-12-12T11-41-50-536Z.png) | clean |
| 4.tablet | tablet | `/courses/qa-minimum-learning-time/3/` | ![](screenshots/page-2026-12-12T11-42-25-848Z.png) | clean |

The flag on 4.4 read "misaligned: header ink starts at x=488, content at x=416 (-72px)". The ink at x=416 is the centred presence warning dialog, which is open at that moment. The same probe returns no flags once the dialog closes (4.5).

## Data changes

| What changed | Made by | Files written |
|---|---|---|
| Created cohort-admin-own (cohort_admin on Extra attempts QA cohort) and cohort-admin-other (cohort_admin on new Other QA cohort). Set Wait-only quiz `quiz_pass_percentage=None`. Set presence 45s/20s on topic First in Part with a total. Added course deadline config `mark_overdue=on` on extra-attempts-qa-course. | `sdd:qa-data-helper` | `.claude/agent-memory/sdd-qa-data-helper/qa_extra_attempts_cohort_admins_script.py`, `.claude/agent-memory/sdd-qa-data-helper/qa_extra_attempts_cohort_admins_staff_script.py`, `.claude/agent-memory/sdd-qa-data-helper/reference_extra_attempts_cohort_admins.md`, `.claude/agent-memory/sdd-qa-data-helper/MEMORY.md` |
| Unlocked topic First for demodev in QA minimum learning time. Marked Explicit minimum and Estimated minimum complete (TopicProgress 6cbf98f2..., e6f0795a...) with their minimum learning seconds. | `sdd:qa-data-helper` | `.claude/agent-memory/sdd-qa-data-helper/MEMORY.md` |

## Bug status

No bugs recorded. No rows.

## General notes

- Tests 6.3 and 6.5 were skipped for the reasons given above.
- The dev server was restarted once, between Test 4 and Test 5, after hitting its background time limit. No test was affected.
- The Test 1 steps for extra-spent changed its extra attempts in the QA database. The revoke in 1.5 and the later give in 1.6 leave the Capped quiz at 2 of 3 used, 1 left.

status: ok · reason: report rendered, 0 bugs documented
