# QA report: course outline after Next, and Markdown in dashboard section descriptions

## Summary

No bugs were found. Every executed test passed. Test 6.1 was skipped because no dashboard section has enough courses to page.

- The plan said the next topic reads "Not started" while the previous topic is unfinished. That was wrong. The topic correctly reads Locked, because a topic unlocks only when the one before it is complete. This is a QA-plan wording slip, not a bug.
- The original bug report (stale outline and `htmx:oobErrorNoTarget` after Next in the First Class manual render) did not reproduce here. The run used a runserver dev server with the debug toolbar active and covered 11 boosted Next and Previous clicks. The user has decided to re-check in First Class after the next FLS pin bump. That item is already in `todo.md`.
- The debug toolbar opened expanded at 1280x800 and covered the Next button until it was collapsed. That may explain the original render's failed clicks.

## Methodology

Screenshots were collected into `screenshots/` next to this report. Every image referenced below exists there. The smoke gate passed, so no steps were skipped because of it. Tests ran in the browser at 1280x800 unless noted, with `window.__htmxErrors` and the console checked after each click.

## Diff scoping

Class: FULL. Changed files that triggered it:

- `freedom_ls/learner_interface/templates/learner_interface/partials/course_list.html`
- `freedom_ls/learner_interface/views.py`
- `freedom_ls/markdown_rendering/markdown_utils.py`
- `freedom_ls/markdown_rendering/templatetags/markdown_rendering_tags.py`
- `freedom_ls/content_engine/schema.py`
- `claude_plugins/fls-content/validate/schema.py`
- `claude_plugins/fls-content/skills/content-types/resources/course-files.md`
- tests and spec files

Nothing was skipped by scoping. Everything ran, apart from the 6.1 skip described under General notes.

## Smoke gate

Pass. Pages loaded: `/` and `/courses/qa-outline-course/1/`.

## Design check

No design states tested.

## Layout probe

| Test | Viewport | URL | Screenshot | Result |
|---|---|---|---|---|
| 1.3 | desktop | /courses/qa-outline-course/1/ | ![](screenshots/page-2026-12-12T11-36-38-901Z.png) | clean |
| 1.5 | desktop | /courses/qa-outline-course/2/ | ![](screenshots/page-2026-12-12T11-36-53-498Z.png) | clean |
| 3.3 | mobile | /courses/qa-outline-course/3/ | ![](screenshots/page-2026-12-12T11-37-43-255Z.png) | clean |
| 3.3-closed | mobile | /courses/qa-outline-course/3/ | ![](screenshots/page-2026-12-12T11-37-54-056Z.png) | clean |
| 4.3 | desktop | /courses/qa-outline-course/1/ | ![](screenshots/page-2026-12-12T11-38-22-558Z.png) | clean |
| 5.6 | mobile | / | ![](screenshots/page-2026-12-12T11-38-57-951Z.png) | clean |
| 5.2 | desktop | / | ![](screenshots/page-2026-12-12T11-38-43-984Z.png) | clean |
| 6.2 | desktop | /courses/qa-form-course/2/ | ![](screenshots/page-2026-12-12T11-42-27-870Z.png) | clean |
| 6.3 | desktop | /courses/qa-outline-course/finish/ | ![](screenshots/page-2026-12-12T11-39-27-153Z.png) | clean |
| tablet-player | tablet | /courses/qa-outline-course/2/ | ![](screenshots/page-2026-12-12T11-42-37-806Z.png) | clean |
| tablet-dashboard | tablet | / | ![](screenshots/page-2026-12-12T11-42-43-187Z.png) | clean |

## Test results

| Test | Viewport | Result | Notes |
|---|---|---|---|
| 1.3 | desktop | pass | 0% complete. Outline One is current and In progress. Outline Two reads Locked (plan said Not started; see Summary). The expanded debug toolbar covered Next until collapsed (first shot `page-2026-12-12T11-36-30-786Z.png`, not kept). |
| 1.5 | desktop | pass | Real click on Next was boosted: same document, URL `/2/`, 20%, One Completed, Two In progress. No htmx errors, empty console. Three reads Locked (plan wording slip). |
| 1.6 | desktop | pass | Reload matches the boosted result. |
| 1.7 | desktop | pass | Next to `/3/`: 40%, Two Completed, Three In progress, no errors. |
| 2.1 | desktop | pass | Previous to Two: 40% unchanged, Two Completed, Three In progress. |
| 2.2 | desktop | pass | Next as a plain link back to `/3/`, 40%, no errors. |
| 2.3 | desktop | pass | Previous twice, Next twice in one document. Outline correct throughout, `__htmxErrors` stayed `[]`. |
| 2.4 | desktop | pass | Reload on Three matches. |
| 3.1-3.2 | desktop | pass | Side panel stayed open and current marker moved to Two. This course has no parts and its outline does not scroll at this height, so the scroll and toggle half had nothing to exercise. |
| 3.3 | mobile | pass | Bottom sheet opened and closed with Escape. After a boosted Next it showed the updated outline. |
| 4.1 | desktop | pass | `/5/` redirected to Outline Three with the locked callout. Five reads Locked. |
| 4.2 | desktop | pass | Reload: Four and Five still Locked. The locked GET wrote no In progress row. |
| 4.3 | desktop | pass | Paused learner: Outline One readable at 20%, no Next or Previous. Two shows Paused, Three to Five Locked. Direct GET of `/2/` redirects to course detail. Console empty. See ![](screenshots/page-2026-12-12T11-38-22-558Z.png). |
| 5.2 | desktop | pass | One `<p class="text-sm text-muted">` with bold, italic and a link with `rel="noopener noreferrer"`. `snake_case_names` unchanged. No nested `<p>`. |
| 5.3 | desktop | pass | Hostile description reads "Heading click" with no heading, script, img, onerror or `javascript:` URL. No alert fired. |
| 5.4 | desktop | pass | Signed-out visitor gets byte-identical description HTML. No dialog. |
| 5.5 | desktop | pass | Sections with no description render no `<p>`, so no gap. |
| 5.6 | mobile | pass | Description wraps inside the section, no horizontal scroll (scrollWidth 375). |
| 6.1 | desktop | skip | Each category holds one course, so there was no page swap. The plan makes this conditional. |
| 6.2 | desktop | pass | Boosted Next from the topic onto the form: 0% to 50%, topic Completed, form Not started. No errors. |
| 6.3 | desktop | pass | Next through to Five, then Finish Course: finish page at 100%, all topics Completed, no errors. Finish page content starts at x=400 against x=488 on topic pages. This is intended (`course_finish.html` sets `header_width` max-w-4xl) and this branch does not touch it. |
| tablet-player | tablet | pass | Outline behind the mobile control, content aligned, no horizontal scroll. |
| tablet-dashboard | tablet | pass | Markdown description on one line with bold, italic and link. Hostile description plain. |

## Data changes

| What changed | Made by | Files written |
|---|---|---|
| QA Outline Course (5 topics), learners `qa.outline` (no progress) and `qa.paused` (Outline One complete, open pause), QA Markdown Category and QA Hostile Category each with one course, via the new `qa_create_outline_render_scenario` command | `sdd:qa-data-helper` | `freedom_ls/qa_helpers/management/commands/qa_create_outline_render_scenario.py`, `freedom_ls/qa_helpers/tests/management/commands/test_qa_create_outline_render_scenario.py`, `.claude/agent-memory/sdd-qa-data-helper/reference_outline_render_scenario_command.md`, `.claude/agent-memory/sdd-qa-data-helper/MEMORY.md` |
| QA Form Course (topic Form Lead-in, then quiz QA Quick Form) with `qa.outline` registered and no progress, via the new `qa_create_form_course_scenario` command | `sdd:qa-data-helper` | `freedom_ls/qa_helpers/management/commands/qa_create_form_course_scenario.py`, `freedom_ls/qa_helpers/tests/management/commands/test_qa_create_form_course_scenario.py`, `freedom_ls/qa_helpers/management/commands/qa_create_outline_render_scenario.py`, `.claude/agent-memory/sdd-qa-data-helper/reference_form_course_scenario_command.md`, `.claude/agent-memory/sdd-qa-data-helper/MEMORY.md` |

## Bug status

No bugs recorded.

| Bug | Status |
|---|---|
| none | n/a |

## General notes

- Test 6.1 was not run: no section has more courses than fit on a page.
- The scroll and part-toggle half of 3.1-3.2 had nothing to exercise, because QA Outline Course has no parts and its outline does not scroll at 1280x800.
- Observation, no action: a description link with a `javascript:` URL keeps its `<a>` (nh3 drops the href). It looks like a link but goes nowhere. It is harmless.
- Observation, no action: the debug toolbar opened expanded at 1280x800 and covered the Next button. This may explain the original render's failed clicks.
- The original First Class bug did not reproduce on a dev server across 11 boosted Next and Previous clicks. The re-check after the next FLS pin bump is already in `todo.md`.

status: ok · reason: report rendered, 0 bugs documented
