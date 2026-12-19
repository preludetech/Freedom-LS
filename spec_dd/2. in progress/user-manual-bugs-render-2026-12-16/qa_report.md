# QA report: user-manual-bugs-render-2026-12-16

This is the frontend QA run for the user manual render fixes. It tested 10 flows in a browser, on desktop, mobile and tablet. Five bugs were found. Four are fixed and re-checked in the browser. One, B5, needs a decision about which video to use.

## Methodology

Every screenshot was collected into `screenshots/` beside this report, and every image linked below was checked and exists there. The dev database was dropped, created and migrated before the run, so that Test 10 could start on a database with no demo content. Data was then set up with `sdd:qa-data-helper`. See the Data changes section.

The browser was set to Pacific/Auckland from test 1 on.

The tests ran in the order 10, 1 to 7, 9, 8. Test 10 needs a database with no demo content, and test 8 loads demo content, so they sit at the start and the end.

## Diff scoping

Class: FULL. The diff touched 118 files. Templates and panels changed, for example `freedom_ls/accounts/templates/emails/base_email.html`, `freedom_ls/educator_interface/templates/educator_interface/data-table-cells/audit_who.html`, `freedom_ls/educator_interface/templates/educator_interface/partials/audit_row_detail.html` and `freedom_ls/form_engine/templates/form_engine/answers/question.html`.

Nothing was skipped. Desktop, mobile and tablet passes all ran where the tests apply to them.

## Smoke gate

Outcome: pass. The pages loaded were `/` and `/educator/organisations/your-brand/learners`. Both loaded cleanly (see the Layout probe rows with test id `smoke`). The run was not aborted.

## Design check

No design states tested.

## Test records

| Test id | Viewport | Status | Notes |
|---|---|---|---|
| 10.1 | desktop | pass | `qa_create_seeded_courses` and the fresh-learner seed exit 0 on a database with no demo content |
| 10.2 | desktop | pass | Dashboard and catalogue show only the 11 seeded courses |
| 10.3 | desktop | pass | Warehouse Induction has three parts, Welcome first |
| 10.4 | desktop | pass | Both pictures and the YouTube embed load; the course ends with a topic. A fresh learner opens topic 1 first, because topic 2 is locked until then (the page says so) |
| 10.4-video | desktop | fail | The topic says the video walks through a delivery schedule; the embedded video is "Getting Git 02 01 what is a graph" (bug B5) |
| 10.5 | desktop | pass | Pages, questions and options come in a different order for two learners |
| 10.5-heading | desktop | fail | The topic "Why We Count Stock" repeats its title as the first heading of its text. The same happens in "Why Honest Work Matters", "The Papers That Travel With a Load" and "Recognising Hazardous Goods" (bug B1) |
| 10.6 | desktop | pass | Assessment Integrity asks for a signed declaration; Hazardous Goods shows a 10 minute limit; Claire's failed sitting lists the incorrect answers with the correct ones |
| 10.7 | desktop | pass | Deadlines, direct messaging and force-delete seeds exit 0 without asking for `content_save` |
| 10.8 | desktop | pass | Every educator Start path loads; the course filter lists only seeded courses |
| 10.9 | desktop | pass | All seeds run again: 11 courses, 42 users, 34 learners, 8 cohorts before and after; no duplicate titles |
| 1.1-1.5 | desktop | pass | Browser zone Pacific/Auckland: the learner's note says 19:16; Started, Completed and Disturbed at on the review page say 19:16 too |
| 1.6 | desktop | pass | An undisturbed attempt has no Disturbed at row; Next attempt opens shows 20:12 in the browser's zone |
| 1-other-times | desktop | fail | Times of the same attempt are still in server time elsewhere: "Saved 06:13" on the Paper beside the 19:16 summary, "Next attempt opens 06:21" in Quiz results (19:21 on the review page), and Started and Completed in the attempt's quick view (06:13, 19:13 on the full page) (bug B3) |
| 2 | desktop | pass | The quiz stays expanded and the attempt selected as the quick view turns the table into cards; stays expanded after closing; a collapsed quiz stays collapsed; each state survives 375px and back |
| 3 | desktop | pass | Ticks and the "2 selected" count survive 1280 to 375 and back; unticking at 375 carries over; select-all ticks all 10 cards; Add to cohort changed exactly 2 learners |
| 4 | desktop | pass | Who, row detail, CSV and the History tab say Amara Okafor (AO) |
| 4.6 | desktop | pass | A role removed in the staff page names Vanessa Moyo with her initials; the deleted Marcus Ellis keeps his stored name beside the neutral person icon |
| 5.2 | desktop | pass | No question id under the questions on the Paper |
| 5.3 | desktop | fail | A question button opens the quick view. Its link opened directly (`...#question-<id>`) loads the page at the top and does not go to the question (bug B4) |
| 6 | desktop | pass | Footer, reset link and logo all use 127.0.0.1:8277 in both the HTML and the text part. Read from Mailpit, because the app clears a sent email's body in the admin |
| 7 | desktop | pass | Signup and reset refuse short, similar and all-numeric passwords; no account was made; a long password works; the old admin password still logs in. 1234567890123 reads as too common, which the signup form shows alone; an uncommon number reads as entirely numeric |
| 8 | desktop | pass | Northwind had no logo after `content_save` and has one after the learner administration seed; DemoDev keeps its initials; Ben Carter shows 33% with no activity flag |
| 9.1-9.2 | desktop | fail | No test-data wording and no repeated full name in 128 learners, 19 cohorts and 22 courses, but 32 learners have numbered surnames such as "Amara Okonkwo-2" and "Anush Sarkissian-2" (bug B2) |
| 9.3 | desktop | pass | Claire's course restarts, the seed runs again, and it restarts a second time |
| 9.4 | desktop | pass | No course URL contains `qa-` |
| 1 | mobile | pass | Review page stacks cleanly and shows browser-zone times |
| 4 | mobile | pass | Audit log reads as cards with the current name |
| 2 | mobile | pass | Attempts listed under the expanded quiz |
| 3 | mobile | pass | Selection bar and ticked cards fit 375px |
| 10.4 | mobile | pass | Pictures scale to the width |
| 1 | tablet | pass | Review page reads well |
| 3 | tablet | pass | Two ticked cards, "2 selected" |
| 4 | tablet | pass | Cards with the current name |
| 10.4 | tablet | pass | Pictures and text fit |

## Bug sections

### B1: Four seeded topics repeat their title as a heading

Manifestations: `10.5-heading` (desktop). No screenshot was taken.

Expected: a topic page shows its title once, as Receiving Goods does.

Actual: the title shows, then the same words again as the first heading of the text. The topics are Why We Count Stock, Why Honest Work Matters, The Papers That Travel With a Load and Recognising Hazardous Goods.

### B2: Seeded learners get numbered surnames

Manifestations: `9.1-9.2` (desktop).

![](screenshots/page-2026-12-19T06-27-04-421Z.png)

Expected: every learner the manual's seeds make has a name a person could have.

Actual: when the name list runs out the seed adds a number, for example "Amara Okonkwo-2" and "Anush Sarkissian-2". 32 learners are affected, with emails to match.

### B3: Some times of a quiz attempt still show server time

Manifestations: `1-other-times` (desktop).

![](screenshots/page-2026-12-19T06-16-55-524Z.png)

![](screenshots/page-2026-12-19T06-17-27-926Z.png)

Expected: every time shown for one attempt is in the viewer's browser zone.

Actual: "Saved" on the Paper, "Next attempt opens" in Quiz results, and Started and Completed in the quick view show UTC server time. The review page beside them shows browser-zone times.

### B4: A link to one question does not go to that question

Manifestations: `5.3` (desktop). No screenshot was taken.

Expected: opening the attempt review page with `#question-<id>` shows that question.

Actual: the Paper loads after the page, so the browser finds no target and stays at the top.

### B5: The receiving goods topic embeds a Git video

Manifestations: `10.4-video` (desktop).

![](screenshots/page-2026-12-19T06-10-00-181Z.png)

Expected: the video fits the topic, which says it walks through a delivery schedule.

Actual: the embed is "Getting Git 02 01 what is a graph".

## Layout probe

| Test id | Viewport | URL | Screenshot | Result |
|---|---|---|---|---|
| smoke | desktop | `/` | [screenshot](screenshots/page-2026-12-19T06-08-35-796Z.png) | clean |
| smoke | desktop | `/educator/organisations/your-brand/learners` | [screenshot](screenshots/page-2026-12-19T06-08-45-133Z.png) | clean |
| 1 | mobile | `/educator/organisations/your-brand/quiz-attempts/fdb4b8df-5e05-4c64-85d6-9a7fff824f11` | [screenshot](screenshots/page-2026-12-19T06-24-50-986Z.png) | clean |
| 4 | mobile | `/educator/organisations/your-brand/audit-log` | [screenshot](screenshots/page-2026-12-19T06-24-52-441Z.png) | clean |
| 2 | mobile | `/educator/organisations/your-brand/learner-courses/33647c49-dce1-4133-a531-11d81fb073fe` | [screenshot](screenshots/page-2026-12-19T06-24-54-882Z.png) | clean |
| 3 | mobile | `/educator/organisations/your-brand/learners` | [screenshot](screenshots/page-2026-12-19T06-17-48-628Z.png) | clean |
| 10.4 | mobile | `/courses/receiving-goods/2/` | [screenshot](screenshots/page-2026-12-19T06-25-21-351Z.png) | clean |
| 1 | tablet | `/educator/organisations/your-brand/quiz-attempts/fdb4b8df-5e05-4c64-85d6-9a7fff824f11` | [screenshot](screenshots/page-2026-12-19T06-25-12-381Z.png) | clean |
| 3 | tablet | `/educator/organisations/your-brand/learners` | [screenshot](screenshots/page-2026-12-19T06-25-14-360Z.png) | clean |
| 4 | tablet | `/educator/organisations/your-brand/audit-log` | [screenshot](screenshots/page-2026-12-19T06-25-15-765Z.png) | clean |
| 10.4 | tablet | `/courses/receiving-goods/2/` | [screenshot](screenshots/page-2026-12-19T06-25-20-718Z.png) | clean |
| 10.4 | desktop | `/courses/receiving-goods/2/` | [screenshot](screenshots/page-2026-12-19T06-10-00-181Z.png) | clean |
| 10.5 | desktop | `/courses/stock-counting/2/fill_form/2` | [screenshot](screenshots/page-2026-12-19T06-10-29-478Z.png) | clean |
| 10.6 | desktop | `/courses/hazardous-goods-handling/2/` | [screenshot](screenshots/page-2026-12-19T06-11-09-502Z.png) | clean |
| 10.6 | desktop | `/courses/assessment-integrity/2/` | [screenshot](screenshots/page-2026-12-19T06-11-10-796Z.png) | clean |
| 10.6 | desktop | `/courses/delivery-schedules/2/complete` | [screenshot](screenshots/page-2026-12-19T06-11-35-353Z.png) | clean |
| 10.8 | desktop | `/educator/organisations/your-brand/learners` | [screenshot](screenshots/page-2026-12-19T06-11-52-831Z.png) | clean |
| 1 | desktop | `/courses/timed-quiz-practice/3/complete` | [screenshot](screenshots/page-2026-12-19T06-16-39-194Z.png) | clean |
| 1 | desktop | `/educator/organisations/your-brand/quiz-attempts/fdb4b8df-5e05-4c64-85d6-9a7fff824f11` | [screenshot](screenshots/page-2026-12-19T06-16-55-524Z.png) | clean |
| 2 | desktop | `/educator/organisations/your-brand/learner-courses/33647c49-dce1-4133-a531-11d81fb073fe` | [screenshot](screenshots/page-2026-12-19T06-17-27-926Z.png) | clean |
| 2 | desktop | `/educator/organisations/your-brand/learner-courses/33647c49-dce1-4133-a531-11d81fb073fe` | [screenshot](screenshots/page-2026-12-19T06-17-39-213Z.png) | clean |
| 3 | desktop | `/educator/organisations/your-brand/learners` | [screenshot](screenshots/page-2026-12-19T06-17-59-643Z.png) | clean |
| 3 | desktop | `/educator/organisations/your-brand/learners` | [screenshot](screenshots/page-2026-12-19T06-18-06-308Z.png) | clean |
| 4 | desktop | `/educator/organisations/your-brand/audit-log` | [screenshot](screenshots/page-2026-12-19T06-19-16-997Z.png) | clean |
| 4 | desktop | `/educator/organisations/your-brand/learners/4e3b63dc-e06f-48fe-b238-8ff9ca0df0e1/__tabs/history` | [screenshot](screenshots/page-2026-12-19T06-19-38-015Z.png) | clean |
| 4 | desktop | `/educator/organisations/your-brand/audit-log` | [screenshot](screenshots/page-2026-12-19T06-19-57-189Z.png) | clean |
| 5 | desktop | `/educator/organisations/your-brand/quiz-attempts/cb3166d9-dd09-4a57-92cc-7752b7382c63` | [screenshot](screenshots/page-2026-12-19T06-20-12-560Z.png) | clean |
| 9 | desktop | `/educator/organisations/your-brand/learners/73dda3c2-4120-4fea-975a-aba776a1466a/__tabs/courses` | [screenshot](screenshots/page-2026-12-19T06-23-28-559Z.png) | clean |
| 8 | desktop | `/educator/organisations/your-brand/learners` | [screenshot](screenshots/page-2026-12-19T06-27-04-421Z.png) | clean |

## Data changes

| What changed | Made by | Files written |
|---|---|---|
| Dev database rebuilt with no demo content so Test 10 could run first | DB drop, DB create and migrate | none |
| DemoDev site, organisations and superuser; `qa_create_seeded_courses`, fresh learners (chloe.martin, rachel.ndlovu, aisha.khan), quiz declaration, course restart, deadlines, direct messaging and force-delete seeds; persona map applied | `sdd:qa-data-helper` | none |
| Test 10 seeds run a second time; disturbance, attempt review, audit log, mark moderation, extra attempts, report cohort, content preview and question access seeds run (the last four twice); Northwind's logo cleared; learner administration seed and persona map | `sdd:qa-data-helper` | none |
| Course restart seed and persona map run again, which also put back the admin password changed in Test 7 | `sdd:qa-data-helper` | none |
| Northwind's three logos cleared; `content_save demo_content DemoDev --allow-course-retire`, which retired the 23 seeded courses; learner administration seed and persona map run again | `sdd:qa-data-helper` | none |
| Dev database rebuilt again with no demo content, to re-check the fixes on fresh seeds | DB drop, DB create and migrate | none |
| DemoDev site, organisations and superuser; seeded courses, fresh learner (chloe.martin), attempt review, audit log, extra attempts, report cohort and content preview seeds; persona map applied. The audit log seed deletes its own Marcus Ellis user | `sdd:qa-data-helper` | none |

## Bug status

| Bug | Title | Status |
|---|---|---|
| B1 | Four seeded topics repeat their title as a heading | **FIXED** (commit: 83a4293d1) |
| B2 | Seeded learners get numbered surnames | **FIXED** (commit: cc33125a8) |
| B3 | Some times of a quiz attempt still show server time | **FIXED** (commit: 8b7f665cc) |
| B4 | A link to one question does not go to that question | **FIXED** (commit: 24ef97b17) |
| B5 | The receiving goods topic embeds a Git video | **UNRESOLVED** (reason: the choice of video is the user's) |

## Re-checks after the fixes

Checked on a fresh database, with the browser in Pacific/Auckland.

- B1: the first topics of Stock Counting, Receiving Goods and Warehouse Induction each show one heading. The fix covers nine topics, because five more repeated their title too, and a test covers all 11 seeded courses.
- B2: none of the 87 users has a digit in their surname, and no two learners of Your Brand share a full name.
- B3: "Next attempt opens" reads 20:55 in Quiz results and on both review pages. The Saved time on the Paper and the times in the quick view match the summary.
- B4: opening the link to the last question scrolls the page to it at 1280px and 375px. The same page without the question in the link stays at the top.

![](screenshots/page-2026-12-19T07-00-17-913Z.png)

Tests after the last fix: 4,490 passed and 2 errored. The 2 errors came from an out-of-date generated CSS file on this machine, `tailwind.panel_framework.css`. Both tests passed once it was rebuilt, with no code change. The rebuilt stylesheet is identical to the one this QA run used.

## General notes

- Tests ran in the order 10, 1 to 7, 9, 8, because test 10 needs a database with no demo content and test 8 loads it.
- Test 8: `content_save` refuses to run over courses that have no files unless it is given `--allow-course-retire`. It retired the 23 seeded courses, and the seeds do not bring a retired course back, so a manual render needs a database without that retirement.
- Test 4: no seed writes a role removal in Your Brand, so one was made from the Staff page.
- Test 5 step 3: question buttons open the quick view in the page; only the link itself carries the anchor.
- After the restart seed runs again, Claire's original run is active again with the progress she made in the browser (25%), not 0%.
- The signup form shows only the first password error; the reset form shows them all.
- In Add to cohort, pressing the button within milliseconds of choosing a cohort, before the dialog refreshes, gives "This field is required". A person cannot do this by hand at normal speed.
- The browser was set to Pacific/Auckland from test 1 on.

status: ok · reason: 5 bugs documented, 4 fixed, 1 needs a decision
