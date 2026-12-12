# Bug 2: the inactivity warning and the desktop course layout

Result: no trigger reproduced the fault, so no fix was made. Tried: direct topic URL, a click
expansion of the group, two course parts, real timers, the course home's start button, the
viewport set before the login page and a real login, a live dev-server inspection, and the original steps in the First Class project. Closed as not
reproducible.

Test kept as a guard: `test_the_warning_keeps_the_outline_column_and_content_column_at_1280`
in `freedom_ls/learner_interface/tests/playwright/test_presence_flow.py`. At 1280x800 it expands
the outline's course part group and asserts the outline column is 320px wide with `open` set, and
that `#interface-main` starts to its right, before the warning, while "Are you still there?" is
open, and after it closes.

## Attempts

1. Topic inside a course part, `page.clock.install()`, topic URL loaded directly, group
   expanded by a click, fast-forward 65s. Passed: at warning time the grid was
   `320px 848px`, the warning was `:modal`, and both columns held. After Escape both held.
2. Same, closing with a click on "I'm still here" instead of Escape. The click never lands
   (Playwright reports `#interface-main` intercepts pointer events): moving the pointer onto the
   button counts as an interaction and closes the warning before the click, so the button is
   gone on retry. A harness effect, not a layout fault; the test closes with Escape, as the
   existing outline test does.
3. Real timers (timeout 6s, warning 4s) instead of `page.clock`. Passed.
4. Two course parts in the outline. Passed.
5. Topic reached through `/courses/<slug>/`: the course home links to the topic through its
   "Start"/"Continue" button (`start_url`); a course whose first item is reachable forwards
   `/courses/<slug>/` straight to item 1. A test that opens the course home, clicks that button,
   expands the outline group by a click and fast-forwards 65s passed (`test_the_columns_hold_for_a_topic_reached_from_the_course_home_at_1280`).
6. Viewport set to 1280x800 before the login page loads, then signing in through the real login
   form and opening the topic. Passed (`test_the_columns_hold_after_signing_in_at_1280`).
7. Playwright MCP against a dev server (1280x800 set before the login page loaded, real login,
   `qa_create_minimum_learning_time_course` data with a 120s/60s presence rule set on its first
   topic, `page.clock` fast-forward 65s). The seeded course locks every item after the first, so
   the rule sat on "Explicit minimum" (item 1); the outline's part groups were clicked. Outline
   `open` stayed set and `:modal` false, the grid stayed `320px 848px` and `#interface-main`
   stayed at x=400 in the initial state, after expanding, with the warning open (dialog visible)
   and after Escape closed it.
8. The original steps in the First Class project (its `main` worktree, FLS submodule at
   `a2561bee1`), on 2026-12-12: `qa_manual_inactivity_auto_exit`, signed in as
   `ayanda.khoza@yourbrand.test` at 1280x800, opened `/courses/fc-rpc-exam-revision/` (forwarded
   to **Before You Begin**, 45s rule, 20s warning), expanded **Supervised Revision**, waited with
   no input. Real timers, no clock control. Passed: before, while **Are you still there?** was
   open, after Escape, and after a second warning closed, the outline stayed `open`, not `:modal`,
   320px wide, the grid stayed `320px 848px` and `#interface-main` stayed at x=400.
   ![](screenshots/bug2-first-class-warning-open-1280.png)

   The First Class dev database had both seed courses (`fc-rpc-exam-revision`,
   `fc-rpc-mock-exams`) and all their items retired at 2026-12-11 05:00:57 UTC, so the seed
   command failed with `LookupError` until they were un-retired. They were put back to that
   timestamp afterwards.

## Decision

Closed as not reproducible, by the user's decision after attempt 8. The three guard tests stay.
