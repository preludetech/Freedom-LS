# Frontend QA report: the rebuilt user manual

No application screen changed. This run checked that the rebuilt manual in `docs/user_manual/` says what the running app does.

Result: 8 of 9 tests passed. Test 2 passed on routes and failed on screenshots. One bug (B1) is open.

## Methodology

Screenshots were collected into `spec_dd/2. in progress/improve-user-docs-plugin/screenshots/`. Every image this report links exists beside the report. Test 1 and Test 7 read the manual files only and used no browser. The other tests used the browser at 1280px, then 375px and 768px for Test 9.

## Diff scoping

Class: FULL. Changed files that triggered it:

- `claude_plugins/user-docs/**`
- `claude_plugins/fls-dev/**`
- `.claude/user-docs/**`
- `docs/user_manual/**`
- `tests/test_user_docs_*.py`

Skipped: no application screen changed, so mobile and tablet were limited to the pages in the plan's Test 9. Everything else ran.

## Smoke gate

The scratch file has no `smoke_gate` record. The run did not abort. Every planned test has a record.

## Design check

No design states tested.

## Test results

| Test | Viewport | Result | Notes |
| --- | --- | --- | --- |
| 1 Files match the plan | desktop | pass | Seven new pages exist. Six shared pages carry the listed `ends_on`. `give-a-staff-role` has none. All linked steps are at the listed number and target. `check_manual.sh --role-table-audience educator` prints nothing. All 13 educator task pages have the eight-row table in order. The old "On any page, select your initials" phrase is now "On the page you land on after signing in, select your initials", used only by the two shared pages. "select your course card" is now "Select the course card", only in `open-a-course.md`. |
| 2 Routes end where they say | desktop | pass | All six routes followed as written. Every bold label is present, every orientation sentence is true and each route ends on its `ends_on` screen. Linked-first chains work with no missing step. Screenshot: [page-2026-12-08T15-52-56-967Z.png](screenshots/page-2026-12-08T15-52-56-967Z.png) |
| 2 Manual screenshots | desktop | fail | See B1. |
| 3 Linked step is enough | desktop | pass | Each linked step names its screen. Step 2 controls exist on those screens. `view-quiz-questions` has its second linked step at step 5. |
| 4 Two shared pages deep | desktop | pass | Sign-in as Admin through the chain reaches the attempt quick view. `check_manual.sh` reports no over-nesting. |
| 5 Roles tables are true | desktop | pass | Every table row matched the app. See the note on Admin below. |
| 6 Giving a role | desktop | pass | Greyed **Needs permission** rows, the add-role flow and the **Preview** result all worked as written. The dialog lists exactly the seven roles of the choice table, in order, with Site admin absent. A held role is marked Already held. |
| 7 Roles concept page | desktop | pass | `about-educator-roles` keeps what each role covers. Its former who-can-give text now links `give-a-staff-role`. |
| 8 Pages that kept their way in | desktop | pass | Sign-out step, the cross to the educator interface and the speech-bubble starts all work. The author page has no steps, linked step or roles table. |
| 9 Phone width | mobile | pass | See General notes. Screenshot: [page-2026-12-08T15-58-00-761Z.png](screenshots/page-2026-12-08T15-58-00-761Z.png) |
| 9 Tablet width | tablet | pass | No layout flags. Screenshot: [page-2026-12-08T15-58-13-783Z.png](screenshots/page-2026-12-08T15-58-13-783Z.png) |

## B1: Rebuilt manual screenshots show the collapsed debug toolbar tab

Manifestations:

- Test 2.screenshots, desktop

![](screenshots/page-2026-12-08T15-51-23-521Z.png)

Expected: no debug toolbar in any manual screenshot (QA plan, Test 2).

Actual: 92 images this branch retook, across 20 pages, show the DjDT tab at the right edge. Examples are `educator-view-course-content-05.png`, `learner-open-a-course-01.png` and `admin-open-the-admin-panel-02.png`. No older image shows it.

Cause: Screenshot prep in `.claude/user-docs/config.md` says to collapse the toolbar to its tab, not hide it. The config rule and the QA plan disagree. Which one is intended is the owner's decision. Acting on it means changing Screenshot prep and retaking the 92 images with `/user-docs:render_manual`.

Lane: red.

## Layout probe

| Test id | Viewport | URL | Screenshot | Result |
| --- | --- | --- | --- | --- |
| 2 | desktop | `/educator/organisations/northside/dashboard` | [page-2026-12-08T15-51-35-381Z.png](screenshots/page-2026-12-08T15-51-35-381Z.png) | clean |
| 9 | mobile | `/educator/organisations/northside/dashboard` | [page-2026-12-08T15-58-00-761Z.png](screenshots/page-2026-12-08T15-58-00-761Z.png) | clean |
| 9 | tablet | `/courses/functionality-demo-course-parts/1/` | [page-2026-12-08T15-58-13-783Z.png](screenshots/page-2026-12-08T15-58-13-783Z.png) | clean |

## Data changes

No data changes were recorded. One change happened outside the records. In Test 6, the run gave Hana Holder the Question bank viewer role through the UI. It then re-ran `qa_create_question_access_scenario`, which takes the role away again.

## Bug status

| Bug | Title | Status |
| --- | --- | --- |
| B1 | Rebuilt manual screenshots show the collapsed debug toolbar tab | **FIXED** (commit: 2a53af5ae) — Rebuilt manual screenshots show the collapsed debug toolbar tab. Screenshot prep now hides the whole toolbar. The 95 existing images keep the tab until their flows are re-rendered for a feature change, as the owner decided. |

## General notes

- Console error: a 404 for `/favicon.ico` on the Django admin pages. It predates this branch and is unrelated to the manual.
- Test 5, Admin: `demodev` can award a mark although `moderate-a-quiz-mark` says Site admin: No. `demodev` is a superuser with no Site admin role grant, and `can()` lets a superuser through. `roles.py` shows the `site_admin` role holds neither `moderate_quiz_marks` nor `view_course_questions`. So the table rows are right. The QA plan's premise that Admin is a Site admin is not.
- Test 3: `take-a-shuffled-quiz` step 2 says "On the quiz page" after a linked step that ends on the course page. It relies on the course page opening at the quiz as its next item. It works, but the owner may want the wording tightened.
- Test 9, phone: at 375px the educator sidebar sits behind a menu button beside the page title. The initials button and user menu work. The page is written for the 1280px layout, so this is a note for the owner, not a failure. The learner's In progress card opens the course page with breadcrumb and Next, and the page has no horizontal overflow.
- Test 7: one table row labelled "Who can give it" remains on `about-educator-roles`. It points at the staff role page where the rows used to stand. This fits the plan.

status: ok · reason: report rendered, 1 bug documented, 1 fixed, 0 unresolved
