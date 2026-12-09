# QA report: user manual bugs (2026-12-09)

Result: every test in the plan (sections 1 to 8) passed. No bugs were found.

## Methodology

- Test plan: `3. frontend_qa.md`. Server on port 8018; the branch badge confirmed the branch.
- No rebase was needed: the branch already contained origin/main.
- Before testing, the per-branch dev database was dropped, re-created and migrated. It was then seeded with `create_demo_data --yes`, `content_save ./demo_content DemoDev` and the four seed commands from plan section 0. This cleared the learner state the previous run left behind.
- Screenshots were collected into `spec_dd/2. in progress/user-manual-bugs-2026-12-09/screenshots/`. Every PNG linked from this report exists beside it. They were compressed, but none was over the size limit.
- Test 8 is a full pass this run (it was PARTIAL last run).
- There are no `bug` records: Step 13 (triage) did nothing.

## Diff scoping

Class: FULL. Changed files that triggered it:

- templates under base, learner_interface and educator_interface
- `learner_interface/views.py` and `utils.py`
- `reports/*.py`
- `deadlines/admin.py`
- `educator_interface/panels/learner/learner_course.py`
- `base/middleware.py`
- the demo_content quiz form.md

Nothing was skipped. Desktop, tablet and mobile passes ran where the plan asked for them.

## Smoke gate

Passed. Pages loaded: `/` and `/courses/functionality-demo-show-end-with-topic/3/`.

## Test results

| Test | Viewport | Result | Screenshot |
|---|---|---|---|
| 1 Locked item redirects to the reached item, callout shows once, no toast | desktop | pass | ![](screenshots/page-2026-12-09T11-58-07-511Z.png) |
| 1 (same, mobile: wraps, scrollWidth 375) | mobile | pass | ![](screenshots/page-2026-12-09T11-59-07-205Z.png) |
| 1 (same, tablet: no overflow) | tablet | pass | ![](screenshots/page-2026-12-09T11-59-20-781Z.png) |
| 2 Failed gating quiz is where the learner lands | desktop | pass | ![](screenshots/page-2026-12-09T12-01-07-885Z.png) |
| 3 Quiz routes refuse a locked quiz | desktop | pass | ![](screenshots/page-2026-12-09T12-00-07-757Z.png) |
| 4.1-4.3 Continue, no acquisition copy | desktop | pass | ![](screenshots/page-2026-12-09T11-58-26-924Z.png) |
| 4.1-4.3 (same, mobile) | mobile | pass | ![](screenshots/page-2026-12-09T11-59-13-486Z.png) |
| 4.4 Start course, no acquisition copy | desktop | pass | none |
| 4.5 Review course | desktop | pass | none |
| 4.6 Acquisition copy, logged-in unregistered and anonymous | desktop | pass | none |
| 4.7 Coming-soon and application-gated copy unchanged | desktop | pass | none |
| 5 Restart no longer flags the earlier run | desktop | pass | ![](screenshots/page-2026-12-09T12-02-43-585Z.png) |
| 5.5 Positive control: real failed sitting still flagged | desktop | pass | ![](screenshots/page-2026-12-09T12-03-22-643Z.png) |
| 6.1-6.3 Learning time panel part rows | desktop | pass | ![](screenshots/page-2026-12-09T12-04-36-185Z.png) |
| 6.4 Topic rows only when no part minimums | desktop | pass | ![](screenshots/page-2026-12-09T12-05-26-337Z.png) |
| 6.5 Card layout | mobile | pass | ![](screenshots/page-2026-12-09T12-05-31-313Z.png) |
| 6 Table with Part chips | tablet | pass | ![](screenshots/page-2026-12-09T12-05-37-191Z.png) |
| 7 Deadline config admin forms | desktop | pass | ![](screenshots/page-2026-12-09T12-09-38-756Z.png) |
| 8 Demo quiz text | desktop | pass | ![](screenshots/page-2026-12-09T12-10-14-208Z.png) |

Notes per test:

- **1.** `demodev_s1` opened locked item 5 (YouTube Videos) and was redirected to item 4 (Pictures), the reached item. Item 3 had become complete on the smoke visit. The warning callout reads "YouTube Videos is locked." in bold, then "Finish the items before it first. You're on Pictures." It sits under the breadcrumbs, above the h1, with the warning icon. The toast regions are empty. After a reload the callout is gone. The outline shows item 4 in progress and items 5 to 7 locked. Dashboard "Next up" names Pictures and links to `/4/`. On mobile, locked item 6 redirected to item 4. On tablet, locked item 7 did.
- **2.** `demodev_quizqa` failed the gating quiz at 75% (3/4, wrong checkbox). Opening `/3/` lands on the quiz start page `/2/` with the callout. The dashboard "Next up" names the quiz and links to `/2/`. Try Again opens `fill_form/1` normally, and there is no callout on the start page after a reload or on the quiz page. The quiz start page column is narrower than topic pages. That comes from `max-w-xl` in `course_form.html`, which this branch did not touch, so it is the existing form-page design.
- **3.** Cleo: `GET /4/start_form` and `/4/fill_form/1` for the locked End course Quiz both redirect to `/1/` with the callout naming "Content title 2 - Before Quiz". The outline still shows End course Quiz as Locked.
- **4.1-4.3.** `demodev_s1` sees **Continue**, which opens `/4/`, the in-progress item. There is no "Free · open to everyone" and no "One click. No credit card." On mobile the Continue card stacks under the hero with no horizontal scroll.
- **4.4.** `functionality-demo-course-parts` (registered, no progress): Start course opens `/1/`.
- **4.5.** Ada on `functionality-demo-show-end-with-quiz`: Review course opens `/1/`.
- **4.6.** `functionality-demo-minimum-learning-time` shows "Free · open to everyone", "One click. No credit card." and Enrol for free (to `/access/` when logged in), both anonymously and as unregistered `demodev_s1`.
- **4.7.** The coming-soon course (visibility set by QA, see Data changes) shows the "Coming soon" heading, "Register your interest..." and the I'm interested button. The application-gated course shows its price, "Application required" and "Apply now". Both are unchanged.
- **5.** Gia's restart needed a reason: a 422 "This field is required" first, as designed. Run 1 has no "Failed most recent quiz" badge, on the Courses tab or on the run page. The educator dashboard has no Gia or Ben entry. Ben (failed then passed) has no flag. Gia is individually registered, so there is no cohort report row.
- **5.5.** `demodev_quizqa` still shows "Failed most recent quiz" on QA Quiz Progression Block Course.
- **6.1-6.3.** For `demodev@email.com` on `qa-minimum-learning-time`, "Part with a total" has a Part chip and 2 minutes 10 seconds (First 50s plus Last 1m20s), with a minimum of 2 minutes. It sits just before First and Last. "Part ending in a quiz" (Part, 10s, minimum 7 seconds) sits just before Read. The header reads "Item" and the footer "7 items".
- **6.4.** `demodev_s1` on `functionality-demo-show-end-with-topic` (Pictures given a 1-minute topic minimum by QA, no part minimums): topic rows only (Content title 1, Callouts, Pictures at 45 seconds against 1 minute), no Part row.
- **6.5 and tablet.** At 375 the part card shows its Part chip, with scrollWidth 375. At 768 it is a table with Part chips on both part rows and the footer reads 7 items, with no overflow.
- **7.** The admin is at `/admin/freedom_ls_deadlines/`. The add forms for organisation, course, cohort and cohort registration put the subject first, then mark_overdue, close_items, end_course_access and so on, with no site field. Organisation keeps admin-autocomplete. The cohort registration picker lists the QA restart cohort registrations. The Site form and the learner course registration form are unchanged. A new course deadline config for Content Widgets - Demo Reference saved ("added successfully") and its change form keeps course first. An existing cohort config change form has cohort first.
- **8.** The quiz start page in "Part ending in a quiz" says you can start it once you have spent four minutes in the course in total. It also says the quiz ends a part with an estimated minimum, so that part's total has to be met first, and that the start page says how long is left. It does not say "You can submit it only once".

## Design check

No design states tested.

## Layout probe

All rows are clean.

| Test | Viewport | URL | Screenshot | Result |
|---|---|---|---|---|
| 1 | desktop | `/courses/functionality-demo-show-end-with-topic/4/` | [screenshot](screenshots/page-2026-12-09T11-58-07-511Z.png) | clean |
| 4.1-4.3 | desktop | `/courses/functionality-demo-show-end-with-topic/detail/` | [screenshot](screenshots/page-2026-12-09T11-58-26-924Z.png) | clean |
| 1 | mobile | `/courses/functionality-demo-show-end-with-topic/4/` | [screenshot](screenshots/page-2026-12-09T11-59-07-205Z.png) | clean |
| 4.1-4.3 | mobile | `/courses/functionality-demo-show-end-with-topic/detail/` | [screenshot](screenshots/page-2026-12-09T11-59-13-486Z.png) | clean |
| 1 | tablet | `/courses/functionality-demo-show-end-with-topic/4/` | [screenshot](screenshots/page-2026-12-09T11-59-20-781Z.png) | clean |
| 3 | desktop | `/courses/functionality-demo-show-end-with-quiz/1/` | [screenshot](screenshots/page-2026-12-09T12-00-07-757Z.png) | clean |
| 2 | desktop | `/courses/qa-progression-block-course/2/` | [screenshot](screenshots/page-2026-12-09T12-01-07-885Z.png) | clean |
| 5 | desktop | `/educator/organisations/demodev/learners/<gia>/__tabs/courses` | [screenshot](screenshots/page-2026-12-09T12-02-43-585Z.png) | clean |
| 5.5 | desktop | `/educator/organisations/demodev/learners/<quizqa>/__tabs/courses` | [screenshot](screenshots/page-2026-12-09T12-03-22-643Z.png) | clean |
| 6.1-6.3 | desktop | `/educator/organisations/demodev/learner-courses/<min-lt>` | [screenshot](screenshots/page-2026-12-09T12-04-36-185Z.png) | clean |
| 6.5 | mobile | `/educator/organisations/demodev/learner-courses/<min-lt>` | [screenshot](screenshots/page-2026-12-09T12-05-31-313Z.png) | clean |
| 6 | tablet | `/educator/organisations/demodev/learner-courses/<min-lt>` | [screenshot](screenshots/page-2026-12-09T12-05-37-191Z.png) | clean |
| 7 | desktop | `/admin/freedom_ls_deadlines/cohortcourseregistrationdeadlineconfig/add/` | [screenshot](screenshots/page-2026-12-09T12-09-38-756Z.png) | clean |
| 8 | desktop | `/courses/functionality-demo-minimum-learning-time/6/` | [screenshot](screenshots/page-2026-12-09T12-10-14-208Z.png) | clean |

## Data changes

| What changed | How | Files written |
|---|---|---|
| Set `functionality-demo-presence-rule` visibility to coming_soon so 4.7's coming-soon half has a course (demo content has none) | manage.py shell one-liner | none |
| Set learning_seconds on `demodev@email.com`'s topic progress in `qa-minimum-learning-time` (Explicit 30, Estimated 40, First 50, Last 80, Read 10; rows created) so the Learning time panel has recorded time | manage.py shell script | none |
| Gave the Pictures topic of `functionality-demo-show-end-with-topic` minimum_learning_minutes=1 and `demodev_s1` 45s on it, so a course with topic minimums but no part minimums shows the Learning time panel (no demo course has that shape) | manage.py shell script | none |
| Created a course deadline config for Content Widgets - Demo Reference while testing save (test 7.6) | admin UI | none |
| Enrolled `demodev@email.com` on `functionality-demo-minimum-learning-time` (Enrol for free in the UI) and marked its five topics complete with 300 learning seconds each, so the quiz start page is reachable | learner UI + manage.py shell script | none |

## Bug status

No bugs recorded.

| Bug | Status |
|---|---|
| none | n/a |

## General notes

- Plan section 0 says passwords equal the email address. That is wrong for the restart-scenario learners: their password is `qa-password-123`, which the seed prints. The plan should say so.
- The plan's "Deadlines" admin section is at `/admin/freedom_ls_deadlines/`.
- The demo content has no coming-soon course and no course with topic minimums but no part minimums. QA set both up, as listed under Data changes. Those changes live only in the per-branch dev database.
- Test 8 passed in full this run; last run it was PARTIAL.
- The screenshot folder also holds an extra PNG, `page-2026-12-09T12-09-19-763Z.png`, that no record names. It is not linked.
- Nothing was found that looked tangentially out of place.

status: ok · reason: report rendered, 0 bugs documented
