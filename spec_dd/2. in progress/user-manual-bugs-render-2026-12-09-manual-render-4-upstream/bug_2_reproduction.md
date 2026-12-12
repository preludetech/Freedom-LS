# Bug 2: the inactivity warning and the desktop course layout

Result: no failing reproduction found. No fix made.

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
5. Topic reached through `/courses/<slug>/` with the part collapsed then expanded by a click. The
   harness could not find the topic link on the course home page before the topic opened, so
   this trigger was not exercised.
6. Not tried: viewport set before the login page loads, and the Playwright MCP dev-server
   inspection (the pytest runs already read the grid columns, `open` and `:modal` state).
