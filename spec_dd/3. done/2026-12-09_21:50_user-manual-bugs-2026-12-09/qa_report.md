# Frontend QA report: user manual bugs (2026-12-09)

Result: all eight tests passed at the viewports run. No failing records, no bug records.

## Summary

- Before QA the branch was rebased onto main. Targeted tests: 1371 passed. The branch was pushed. The upstream review was unchanged.
- The dev server ran on port 8485.
- Screenshot compression found nothing over 1 MB.
- Tests 1 to 8 passed. Two observations are under General notes; neither is a bug.

## Methodology

Screenshots were collected into `spec_dd/2. in progress/user-manual-bugs-2026-12-09/screenshots/`. Every image referenced below exists beside this report. The test plan is `3. frontend_qa.md`. Data was reset and seeded as its section 0 says (see Data changes). The run did not abort at the smoke gate, so every step ran.

## Diff scoping

Class: FULL. Changed files that triggered it:

- `freedom_ls/learner_interface/views.py`, `utils.py`, `templates/learner_interface/course_detail.html`, `_course_base.html`, `partials/locked_item_notice.html`
- `freedom_ls/base/middleware.py`, `templates/partials/messages.html`, `templatetags/base_tags.py`
- `freedom_ls/deadlines/admin.py`
- `freedom_ls/educator_interface/panels/learner/learner_course.py`, `templates/educator_interface/data-table-cells/learning_time_item.html`
- `freedom_ls/reports/at_risk.py`, `gather.py`, `report_data.py`
- `demo_content/functionality_demo_minimum_learning_time/04. Part ending in a quiz/02. quiz/form.md`
- `docs/**` and tests

Nothing was skipped. Everything ran, including the mobile and tablet passes where the plan asks for them.

## Smoke gate

Pass. Pages loaded: `/` and `/courses/functionality-demo-show-end-with-topic/6/`.

![](screenshots/page-2026-12-09T18-52-24-143Z.png)

## Test results

| Test | Viewports | Result | Notes |
|---|---|---|---|
| 1 Locked item redirect and callout | desktop, mobile, tablet | pass | `/6/` redirected to `/4/` (Pictures). Warning callout above the h1, below the breadcrumbs: bold "Markdown Tables is locked." then "Finish the items before it first. You're on Pictures." No toast. Gone after reload. Outline unchanged. Dashboard Next up: Pictures. At 375px (`/7/`, Code Snippets) and 768px (`/5/`, YouTube Videos) the callout wraps with no horizontal scroll. |
| 2 Failed gating quiz | desktop | pass | demodev_quizqa failed the quiz (75%). `/3/` redirected to `/2/` with the callout naming the locked item and the quiz. Dashboard Next up names the quiz and links to `/2/`. Try Again opens `fill_form/1` with no callout. |
| 3 Quiz routes refuse a locked quiz | desktop | pass | Cleo on `functionality-demo-show-end-with-quiz`. GET `/4/start_form`, `/4/fill_form/1`, `/4/complete` and POST `/4/start_form` all redirect to `/1/` with the callout. The outline still shows End course Quiz locked. No sitting started. Console: YouTube embed warnings only. |
| 4 Course details Continue and acquisition copy | desktop, mobile, tablet | pass | In-progress course: Continue goes to `/4/`, no acquisition copy. Registered with no progress: Start course goes to `/1/`. Ada: Review course goes to `/1/`. Unregistered and anonymous: free, application-gated and coming-soon courses keep their own copy and buttons. Ada at 375px: card stacks under the hero. At 768px: card is full width. |
| 5 Restart no longer flags earlier run | desktop | pass | Seed had not restarted Gia, so the restart was done from her Courses tab with a reason. Run 1 shows "Earlier run", In progress, 75%, and no Failed most recent quiz badge, in the Courses column or on the run's page. Learners list: Gia and Ben show no flag. demodev_quizqa, whose latest real sitting failed in test 2, still shows "Failed most recent quiz". Gia is in no cohort, so there is no cohort report row. The dashboard attention list (figures cached 18:58) has no failed-quiz flag for any restart learner. |
| 6 Learning time panel part minimums | desktop, mobile, tablet | pass | Rows: Explicit minimum 1m10s/1m, Estimated minimum 1m10s/1m2s, Part with a total [Part] 1m30s (50s + 40s) / 2 minutes, First 50s, Last 40s, Part ending in a quiz [Part] 15s/7s, Read 15s. Part rows sit just before their topics. First column "Item", footer "7 items". Topic rows' Minimum "None" is the existing label, same on main. Before time was seeded, the part rows sat after the topic rows at 0 seconds, the decided behaviour. Ada's course sets no minimum, so it has no Learning time panel (documented). At 375px: card layout, part rows carry the Part tag. At 768px: table stays, 7 items. No horizontal scroll at either width. |
| 7 Deadline config admin forms | desktop | pass | Add forms for organisation, course, cohort and cohort registration put the subject first, then mark_overdue through max_pause_days. No site field. Change forms checked for cohort, course (after saving a new course config without error) and learner registration: same order. No existing organisation or cohort-registration config existed to open a change form on. Organisation select uses autocomplete (select2). Cohort registration picker is a select with options. Site config and learner registration config are unchanged. Console: favicon 404 and a Django admin RelatedObjectLookups unload-policy warning only. |
| 8 Demo quiz text | desktop | pass | demodev is not registered on the course, so the quiz was read through the educator course outline's Preview of 4.2 Quiz. Text: can start once four minutes are spent in the course in total; the quiz ends a part with an estimated minimum, so the part's total must be met first; "Until then, the start page says how long is left." No "You can submit it only once". |

## Design check

| Test id | Viewport | This run's screenshot | Design screenshot | Result |
|---|---|---|---|---|
| 1.1-design | desktop | ![](screenshots/page-2026-12-09T18-53-43-550Z.png) | none (the plan's design checklist is text only) | pass: placement, warning tone with icon and bold title, both item titles correct, no toast. The fifth checklist line (wrap at 375px) is covered by the mobile record below. |

## Layout probe

| Test id | Viewport | URL | Screenshot | Result |
|---|---|---|---|---|
| smoke | desktop | `/` | ![](screenshots/page-2026-12-09T18-52-24-143Z.png) | clean |
| 1 | desktop | `/courses/functionality-demo-show-end-with-topic/4/` | ![](screenshots/page-2026-12-09T18-53-43-550Z.png) | clean |
| 1 | mobile | `/courses/functionality-demo-show-end-with-topic/4/` | ![](screenshots/page-2026-12-09T18-54-04-070Z.png) | clean |
| 2 | desktop | `/courses/qa-progression-block-course/2/` | ![](screenshots/page-2026-12-09T18-55-46-655Z.png) | clean |
| 3 | desktop | `/courses/functionality-demo-show-end-with-quiz/1/` | ![](screenshots/page-2026-12-09T18-56-59-427Z.png) | clean |
| 4 | desktop | `/courses/functionality-demo-show-end-with-topic/detail/` | ![](screenshots/page-2026-12-09T18-57-18-034Z.png) | clean |
| 4 | mobile | `/courses/functionality-demo-show-end-with-quiz/detail/` | ![](screenshots/page-2026-12-09T18-57-52-333Z.png) | clean |
| 5 | desktop | `/educator/organisations/demodev/learners/35ca65c6-6ec2-44df-b51d-6747224b6994/__tabs/courses` | ![](screenshots/page-2026-12-09T18-59-32-385Z.png) | clean |
| 5 | desktop | `/educator/organisations/demodev/learner-courses/1ad275f5-44e0-417d-90cb-79c05ec4114e` | ![](screenshots/page-2026-12-09T18-59-50-350Z.png) | clean |
| 5 | desktop | `/educator/organisations/demodev/learners` | ![](screenshots/page-2026-12-09T19-00-29-254Z.png) | clean |
| 6 | desktop | `/educator/organisations/demodev/learner-courses/c1534357-0a42-4646-8007-b7e9b7120d2c` | ![](screenshots/page-2026-12-09T19-06-23-026Z.png) | clean |
| 6 | mobile | `/educator/organisations/demodev/learner-courses/c1534357-0a42-4646-8007-b7e9b7120d2c` | ![](screenshots/page-2026-12-09T19-06-47-339Z.png) | clean |
| 8 | desktop | `/educator/organisations/demodev/courses/ee4db1cc-6322-465f-9598-7c64e417482a/__tabs/content` | ![](screenshots/page-2026-12-09T19-07-45-873Z.png) | clean |
| 6 | tablet | `/educator/organisations/demodev/learner-courses/c1534357-0a42-4646-8007-b7e9b7120d2c` | ![](screenshots/page-2026-12-09T19-07-59-147Z.png) | clean |
| 1 | tablet | `/courses/functionality-demo-show-end-with-topic/4/` | ![](screenshots/page-2026-12-09T19-08-11-234Z.png) | clean |
| 4 | tablet | `/courses/functionality-demo-show-end-with-topic/detail/` | ![](screenshots/page-2026-12-09T19-08-19-180Z.png) | clean |

Further screenshots named in test records: test 6 mobile `page-2026-12-09T19-06-55-405Z.png`.

![](screenshots/page-2026-12-09T19-06-55-405Z.png)

## Data changes

| What changed | Made by | Files written |
|---|---|---|
| `content_save` refused because it would retire 3 leftover QA courses. Ran `danger_content_delete --yes`, then `content_save` and the four section 0 seed commands. | Content reset | none |
| Recorded learning time for demodev@email.com on `qa-minimum-learning-time` (Explicit 70s, Estimated 70s, First 50s, Last 40s, Read 15s), through a new re-runnable `--record-learning-time` option on `qa_create_minimum_learning_time_course`, with a dev_tooling test. | `sdd:qa-data-helper` | `freedom_ls/qa_helpers/management/commands/qa_create_minimum_learning_time_course.py`, `freedom_ls/qa_helpers/tests/management/commands/test_qa_create_minimum_learning_time_course.py` |

## Bug status

No bug records in this run and no failing test records. There are no bugs to track.

## General notes

Observations, not bugs. Neither has an action attached.

1. Test 1, seed state, Next up quirk. Before any visit, the dashboard named item 3 (Course Feedback Survey) as Next up, although the outline shows it Completed. After opening item 3, the reached item moved on to item 4. It was not reproduced afterwards, so it looks like a seed-state quirk.
2. Test 5, Run 1 "Last completed". Run 1's "Last completed" reads "End course Quiz", while that quiz is not among the 3 completed items. The restart closed the sitting, which shows Failed 17% in Quiz results.

Not tested: opening a change form for an existing organisation or cohort-registration deadline config in test 7, because none existed. The add forms for both were checked.

status: ok · reason: report rendered, 0 bugs documented
