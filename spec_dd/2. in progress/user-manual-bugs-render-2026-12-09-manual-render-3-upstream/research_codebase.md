# Research: codebase (user-manual-bugs-render-2026-12-09-manual-render-3-upstream)

Paths are relative to the repo root unless absolute. I could not run a browser or a server (read/search tools only), so the client-side cause of Bug 1 is narrowed down, not proven. What is read from code is marked as such, and what needs a live reproduction is marked UNVERIFIED.

## Bug 1: the Course outline lags after a boosted Next

### How the page is wired (read from code)

- The Next/Previous footer is `<c-player-footer>` (`freedom_ls/learner_interface/templates/cotton/player-footer.html:28`), which wraps `<c-player-nav>`. Used by `course_topic.html:28`, `course_form.html:74`, `course_form_complete.html:283`, `course_item_closed.html:36`, `form_declaration.html:67`, and (directly) `course_reference_topic.html:24`.
- `cotton/player-nav.html:26-31` is a `<div hx-boost="true" hx-target="#interface-main" hx-select="#interface-main" hx-swap="outerHTML show:window:top" hx-select-oob="#course-toc-region">`. htmx 2 inherits all of these onto the anchors and forms inside. htmx 2.0.8 reads them with `getClosestAttributeValue(elt, 'hx-select-oob')` and `getClosestAttributeValue(elt, 'hx-select')`. This is from the htmx source at https://raw.githubusercontent.com/bigskysoftware/htmx/v2.0.8/src/htmx.js.
- The topic's Next is not a link when the learner can record progress and the topic is not yet complete. It is `<form method="post">` with a `mark_complete` submit button (`course_topic.html:31-55`). When the topic is already complete, or there is no record, it is a plain `<c-button href=next_url>` (`course_topic.html:56-59`).
- htmx loads from the CDN, not from a vendored file. The version is **2.0.8** (`freedom_ls/base/templates/_base.html:54`). There is no vendored htmx in the repo; `Glob **/htmx*.js` found none. `htmx-config` is at `_base.html:87-88` (`historyCacheSize: 0`, `attributesToSettle: ["class","width","height"]`).
- **Where `#course-toc-region` sits.** The outline is *outside* `#interface-main`. In `freedom_ls/base/templates/_base_interface.html`, the sidebar `<dialog x-ref="panelDialog" class="side-panel-dialog ...">` is at lines 240-260 and holds `{% block sidebar_content %}`. `<div id="interface-main">` is a sibling at line 263. `_course_base.html:85-122` fills `sidebar_content` with `<div id="course-toc-region">` (line 99). It is absent when `hide_outline_panel` is set (line 98). So the swap is an out-of-band swap into a node in the `<dialog>`, and it is unrelated to the `hx-select` of `#interface-main`. The template comment at `_course_base.html:92-97` says it sits "inside the `<dialog>` / sidePanel x-data ancestor, so the panel's open / scroll / Alpine state survives the swap".
- The id is unique in the shell. Grep found `id="course-toc-region"` only at `_course_base.html:99`. `hx-swap-oob` is used only on the dashboard (`partials/course_list.html:83`), not on player pages.
- `freedom_ls/base/static/base/js/interface-swap-fallback.js` is a `htmx:beforeSwap` guard. It only fires when the target is `#interface-main` and the response lacks `id="interface-main"`. It does not touch OOB.

### What the server does (read from code)

- Mark-complete is a POST to the same item URL. `view_course_item` (`freedom_ls/learner_interface/views.py:1960`) builds the outline, then calls `view_topic` (`views.py:2156`). `view_topic` handles `request.method == "POST" and "mark_complete" in request.POST` (`views.py:2382-2402`). It sets `topic_progress.complete_time` and saves (`2394-2396`), then returns `redirect(next_url)` (`2398-2399`), or `course_finish` on the last item. So the flow is POST -> 302 -> GET of the next item, as the idea says.
- The follow-up GET is a fresh request that rebuilds the outline from the database. `get_course_index` (`freedom_ls/learner_interface/utils.py:575`) bulk-fetches progress each time (`utils.py:625-627`). There is no caching: `views.py:1615` and `views.py:3084` say the index is "not cached". So **a fresh GET after the POST has the new completion** and renders item 1 `COMPLETE` and the percentage 14%. The idea's statement that "the stale outline comes from that response" is therefore doubtful: the fresh response should contain the right outline, and the symptom fits the OOB swap not replacing the outline, so the old DOM stays. UNVERIFIED without capturing the actual response body.
- The stale state the idea describes is exactly the outline from the first render of item 1: 0%, "Welcome to the Operator" Not started, "Your Operations Manual" Locked. Status text comes from `partials/course_minimal_toc.html:28` (BLOCKED=Locked, READY=Not started, IN_PROGRESS=In progress, COMPLETE=Completed). The evidence matches a client-side swap that never replaced the outline on the first Next.

### Separate server-side ordering problem (read from code, will bite even once the swap works)

- On a first visit to an item, the outline is built **before** the item's `TopicProgress` row exists. `view_course_item` builds `player_index` at `views.py:2010-2016`, and `_player_chrome_context` reuses it (`2089-2100`). `view_topic` only creates the row with `TopicProgress.objects.get_or_create` at `views.py:2363`, after the index. `get_content_status` (`utils.py:343-353`) gives COMPLETE if `complete_time`, IN_PROGRESS only if a row exists, READY ("Not started") if the previous item is complete, else BLOCKED. So the page that **Next** opens will render the open item as **Not started** (READY), not **In progress**, even with a perfect OOB swap. A reload then shows In progress because the row now exists. That matches "Reloading the page showed ... the current one In progress", and means the Expected text in the idea ("the open item as In progress") needs a server change too. `update_current_run` (`views.py:2129`) and `finalise_stale_incomplete` (`2059-2081`, rebuilds the index) are the nearest existing "write then rebuild" precedents.
- A fix choice for the spec: create the `TopicProgress` before the index is built, or rebuild the index after `view_topic` has written it. The rebuild pattern at `views.py:2074-2081` shows how.

### Why `htmx:oobErrorNoTarget` fires (UNVERIFIED)

The htmx 2.0.8 source (fetched) shows that `hx-select-oob` is handled in `swap()` before the `hx-select` filtering. `oobSwap` looks the id up with `querySelectorAllExt(rootNode, "#id")`. `rootNode` is `getRootNode(swapOptions.contextElement)`, or the document when there is no context element. The error is raised only when the element is in the response fragment but the lookup finds no matching node in `rootNode`. Candidates to check with a live run, in order:

1. `rootNode` is not the document at swap time: the element that issued the request (the form or link) is detached or in a different root. The POST -> 302 -> GET boosted form path is the unusual case here, as the plain link Next/Previous use the same attributes. Capture `evt.detail` of `htmx:oobErrorNoTarget` and `evt.detail.content`, then compare `document.querySelectorAll('#course-toc-region').length`.
2. The page the learner is on lacks `#course-toc-region` (`hide_outline_panel`, line 98) while the response has it, or the reverse.
3. The OOB element is swapped but is replaced again or reverted by something else (an Alpine `x-data` re-init in the sidePanel, `shell-components.js`). The "one step behind" wording in the idea hints that the outline does change, but to an earlier state. This may point at the element being restored from a stale copy, not at a missing target.

Next step for the spec: reproduce in Playwright with a console listener and a `htmx:oobErrorNoTarget` handler that records `evt.detail`. The test needs a topic-then-topic course with a registered learner, as `qa_manual_learner_courses` seeds.

### Existing tests and what a regression test needs

- `freedom_ls/learner_interface/tests/views/test_course_player.py:1043-1056` (`test_form_completion_page_footer_is_boosted_like_the_rest_of_the_player`) only asserts the string `hx-select-oob="#course-toc-region"` is in the rendered HTML. It cannot see the swap.
- `freedom_ls/learner_interface/tests/playwright/test_revision_flow.py:117` defines `outline = page.locator("#course-toc-region")`. It uses it only for the Revision entry (`:140-147`), not for a Next swap.
- Other outline tests, all server-render only: `test_course_player.py:4517, 4899, 5117, 5421, 5480, 5517`; `test_course_access.py:1459, 1477`; `test_course_reference.py:569, 698, 734-935`; `test_course_revision.py:815`.
- No Playwright test clicks Next on a topic and reads the outline afterwards (the grep for `oob`/`hx-boost` in `learner_interface/tests/playwright` found only a docstring).
- A regression test needs two layers:
  1. A Playwright test (real htmx, the CDN script must load, or be stubbed) that opens topic 1 of a two-topic course, clicks Next, then asserts inside `#course-toc-region` that topic 1 reads Completed, the percentage is updated, topic 2 reads In progress (not Locked or Not started), and that no `htmx:oobErrorNoTarget` was logged. Add Previous too.
  2. A view test that GETs the item right after a POST, or a first visit, and asserts `current_entry(course_index)["status"] == "IN_PROGRESS"` for the open topic. This covers the ordering problem above, which a browser test would also catch.

## Bug 2: raw Markdown in the dashboard section description

### What `section` is (read from code)

- `learner_interface/templates/learner_interface/partials/course_list.html:105-117` is the `course-section` partial. Lines 111-113 render `<p class="text-sm text-muted">{{ section.description }}</p>` (autoescaped plain text).
- `section` is a `DashboardSection` (`freedom_ls/learner_interface/dashboard_sections.py:80`, `description: str = ""`). The only place that fills it is `_category_section` in `views.py:588-607`, `description=category.description`. The built-in sections (In progress, Recommended, Available, History) pass no description.
- The model is `CourseCategory(TitledContent)` (`freedom_ls/content_engine/models/courses.py:164-184`: `order`, `show_on_dashboard`). `description` comes from `TitledContent` at `freedom_ls/content_base/models.py:109-111`: `models.TextField(blank=True, default="", help_text=_("Optional description"))`. The same field is on `Course` and every other titled content model, so changing its `help_text` would touch all of them.
- Authoring: the single repo-wide `course_categories.yaml`, with `description: str | None = None` in `CourseCategoryEntry` (`freedom_ls/content_engine/schema.py:213-222`), saved by `save_course_categories` (`content_save.py:725-748`, via `save_with_uuid`). The row has no admin form: grep found no `CourseCategory` in an `admin.py`. The schema is mirrored in `claude_plugins/fls-content/validate/schema.py:503-` and documented in `claude_plugins/fls-content/skills/content-types/resources/course-files.md:572-635`. Any "takes Markdown" statement belongs there and in the schema field's description. There is no educator-interface edit screen for it (no other `category.description` / `section.description` readers outside `course_list.html:111-112` and `views.py:605`).
- Tests: `content_engine/tests/management/commands/test_content_save.py:1576-1616` check a description round-trips (`Deep dive --- for advanced learners.`). No dashboard test checks category description rendering (`test_dashboard.py` mentions no description).

### Markdown helpers that exist

- `render_markdown(markdown_text, request, context=None)` in `freedom_ls/markdown_rendering/markdown_utils.py:55-126`: python-markdown (`fenced_code`, `md_in_html`, `mdx_headdown`, `tables`, `pymdownx.tasklist`), then `nh3.clean` with `MARKDOWN_ALLOWED_TAGS` (`config.MARKDOWN_ALLOWED_TAGS`, `freedom_ls/markdown_rendering/config.py`; list in `claude_plugins/fls-dev/resources/markdown_content.md:81-107`), then the Cotton pass (`MARKDOWN_TEMPLATE_RENDER_ON`), returning a `SafeString`. It always produces block output (a `<p>` wrapper, `mdx_headdown` turns `#` into `<h2>`, and allows tables, fenced code and cotton widgets).
- `{% markdown value %}` in `freedom_ls/content_engine/templatetags/content_tags.py:158-166` (a `simple_tag` taking context, so it uses the request). `{% markdown_body %}` (`:169-185`) is for slot widgets and is not relevant.
- `MarkdownContent.rendered_content()` is at `freedom_ls/content_base/models.py:129`. `TitledContent.description` is a plain `TextField`, not a `MarkdownContent`, so it has no `rendered_content`.
- Precedent for rendering markdown from a view: `accounts/templates/accounts/legal_doc.html:16` (`{{ rendered|safe }}`).
- **There is no inline-markdown filter/tag.** Nothing strips the wrapping `<p>`, and nothing restricts the allowed tags to inline ones. The recorded answer (inline Markdown) therefore needs either a new inline path (a filter or tag in `content_tags.py`, or a new function in `markdown_utils.py`) or `{% markdown %}` with the `<p>` in `course_list.html:112` swapped for a `<div>`/`<span>`. A `<p>` cannot contain the `<p>` that `render_markdown` emits, so the current `<p class="text-sm text-muted">` has to change either way. Sanitization is already covered by `nh3.clean` inside `render_markdown`, so an inline variant should reuse it (and keep only inline tags such as `strong`, `em`, `a`, `code`) and not hand-roll an `|safe`.
- The dashboard partial is also rendered as an htmx fragment (`hx-swap-oob="true"` at `course_list.html:83`, `section-gone-response` at `:98-103`) and for signed-out visitors (`/`). Whichever helper is used must work without a logged-in `request` (the dashboard also renders anonymous, see `views.py:860-870`); `render_markdown` accepts `request=None`.
- Other places that show a category description: none found beyond `course_list.html:112`. `course.description` is rendered separately (`markdown_course_card_body.html:6`, `views.py:1070` meta description, `article-card.html:25`) and is out of scope here.

### Concrete project (First-Class-LMS, read-only)

- `/home/sheena/workspace/first_class/First-Class-LMS.git/main` has **no template override** of `course_list.html`, `_course_base.html`, `player-nav.html`, `_base_interface.html` or `_base.html`. The glob found only the copies under `submodules/Freedom-LS/freedom_ls/...` (the pinned FLS submodule). `.test_durations` there lists `player-nav.html` in two invariants (`test_app_templates_use_no_content_widget_or_callout_level`, `test_profile_picture_fallback`), which also apply to any edit to those templates in FLS.
- `qa_manual_learner_courses` (`apps/qa_helpers/management/commands/qa_manual_learner_courses.py`): loads `demo_courses_a` and seeds seven learners (`:69-99`). Musa Khoza is `CONTINUE_A_COURSE` (`:75-77`): registered on `INDUCTION_SLUG` and `FLIGHT_PREP_SLUG`, `completed` empty, progress reset to zero by `_reset_progress` (`:106-120`). Kabelo Seabi has "Welcome to the Operator" and "Your Operations Manual" completed (`:72`). The two item titles match the idea.
- `qa_manual_sign_in.py` has no category/description handling (grep found none). The "Get Qualified" description (`...SACAA. **IMPORTANT:** First Class will route you to an SACAA-approved training provider when you apply for these courses`) is not in the First-Class-LMS source outside a screenshot yml (`spec_dd/fls_integration/2026-11-17_10:34/.../page-2026-11-17T10-21-13-922Z.yml:60`). It comes from the course content repo (`/home/sheena/workspace/first_class/first-class-courses`), via its `course_categories.yaml`; I did not open it.

## What this work touches, reuses, conflicts with

Touches: `cotton/player-nav.html`, `learner_interface/_course_base.html`, `views.py` (`view_course_item`, `view_topic`, `_category_section`), `partials/course_list.html`, `content_tags.py` or `markdown_utils.py` (new inline helper), the `course_categories.yaml` schema docs, tests in `test_course_player.py`, `test_dashboard.py`, a new Playwright test.

Reuses: `render_markdown` + nh3 sanitization, `{% markdown %}`, `current_entry`/`get_course_index`, the `finalise_stale_incomplete` rebuild pattern.

Conflicts / watch for:
- Fixing the ordering (index built before `TopicProgress` exists) changes what first-visit outlines show. Tests asserting READY for the open item may exist; grep `test_course_player.py` for `READY` / `Not started` before editing.
- `TitledContent.description`'s `help_text` is shared by every titled model, so a Markdown note there would say it for Course and others too; better placed on the schema field and in the fls-content docs.
- The downstream First Class repo pins FLS as a submodule, so the fix lands upstream (this branch) and is picked up by a pin bump.

status: ok
