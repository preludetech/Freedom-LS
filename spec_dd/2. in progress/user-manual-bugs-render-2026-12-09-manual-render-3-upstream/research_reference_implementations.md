# Research: reference implementations

Topic: how reference implementations solve (a) keeping a course outline in sync with the main swap, and (b) rendering short Markdown descriptions inline. Recorded answer for Bug 2: the course category description renders as inline Markdown on the learner dashboard.

Confidence: the in-house findings and the htmx docs were read directly. The LMS comparisons (Open edX, Moodle, Canvas, LearnDash, Tutor, Kolibri) and the Discourse and GitHub comparisons come from background knowledge and were not fetched in this run. Treat them as pattern evidence, not citations.

## In-house references (read in the repo)

### The outline already has an OOB sync

- `freedom_ls/learner_interface/templates/cotton/player-nav.html` wraps the Previous, Next, mark-complete and form controls in `hx-boost="true"` with `hx-target="#interface-main"`, `hx-select="#interface-main"`, `hx-swap="outerHTML show:window:top"` and `hx-select-oob="#course-toc-region"`. So the sidebar sync is already designed as "swap main, pull the fresh sidebar out of the same response".
- `freedom_ls/learner_interface/templates/learner_interface/_course_base.html` (lines 85-122) renders `<div id="course-toc-region">` inline inside `sidebar_content`. It holds `course_toc_header.html` (progress %), the `course_minimal_toc.html#course-children` rows (status per item), the reference link and the revision partial. Its comment says the wrapper sits inside the `<dialog>` / `sidePanel` x-data ancestor so panel state survives the swap.
- Implication for Bug 1: the mechanism exists. The stale outline plus `htmx:oobErrorNoTarget` is a defect in how that mechanism meets the POST then 302 flow. Candidates to check in the design step, not verified here:
  - Which element triggers the swap. A form POST that redirects makes the browser's XHR follow the 302 transparently, so `hx-select-oob` runs against the redirected GET body. That only works if the element carrying the boost attributes is the one clicked.
  - Whether the POST path (mark-complete then Next) is inside a `c-player-nav` at all.
  - Whether `course_index` and the progress header are computed from state read before the completion write is committed or cached. The log shows the redirect GET returns 200, and the outline is one step behind, so it may be reading a stale or cached progress value.
  - `oobErrorNoTarget` means some element named as OOB has no matching id in the live DOM. Candidates are `#course-toc-region` missing on the page being left (for example `hide_outline_panel`, or an item page that does not extend `_course_base.html`), or an id-bearing OOB fragment such as the toast carrier or header avatar. The `hide_outline_panel` condition omits the wrapper entirely, so on those pages `hx-select-oob` has nothing to match.
- Existing OOB patterns to copy:
  - `freedom_ls/learner_interface/templates/learner_interface/partials/course_list.html` (lines 74-83): a partial that carries `hx-swap-oob="true"` only when the fragment is rendered for an htmx request (`{% if section %}`). Dashboard sections swap by id from the `HX-Target` header (`dashboard_sections.py`).
  - `freedom_ls/base/templates/cotton/breadcrumbs.html`, `partials/header_avatar.html`, `accounts/partials/sidebar_nav.html`, `comms/partials/*.html`: each takes an `oob` flag so one partial serves both first paint and fragment responses.
  - Toasts (`base/templates/partials/messages.html`, `base/middleware.py`): the server appends carrier `<div hx-swap-oob="beforeend:#toast-region-...">` to the response; the file's comment records that an OOB element carrying its own id loses attributes on swap, so a carrier wrapper is used.
  - `HX-Trigger` is used with named events (`ACCOUNT_CHANGED`, `CONVERSATION_CHANGED` in `accounts/panels/personal_details/actions.py` and `comms/messaging_views.py`) so other regions re-fetch themselves. That is a second in-house pattern for syncing a region that is not in the response.
  - `HX-Redirect` (204 plus header) is used where a full page load is wanted (`accounts/utils.py`, `base/middleware.py`, `learner_interface/presence.py`). The base middleware treats a 204 with `HX-Redirect` as a redirect.

### Markdown rendering already exists

- `freedom_ls/markdown_rendering/markdown_utils.py` has `render_markdown(markdown_text, request, context)`: Python-Markdown with `fenced_code`, `md_in_html`, `mdx_headdown`, `tables`, `pymdownx.tasklist`, then `nh3.clean` with an allow-list, then optional Cotton rendering. It always yields block output (`<p>...</p>`, headings, tables).
- `freedom_ls/content_engine/templatetags/content_tags.py` exposes it as the `{% markdown value %}` simple tag (line ~159).
- The dashboard description is plain: `learner_interface/templates/learner_interface/partials/course_list.html` line 111-112 renders `<p class="text-sm text-muted">{{ section.description }}</p>`. Django autoescape shows the asterisks as typed.
- Gap: `render_markdown` has no inline mode. Calling it inside a `<p>` would nest a `<p>` in a `<p>` (invalid HTML), and it allows tables, headings, task-list inputs and Cotton widgets, far more than a one-line description should carry. The Cotton step also renders author text through the Django template engine, which is not wanted for a description edited by educators or admins.

## (a) Outline sync in other systems

Background knowledge, not fetched.

- Open edX courseware (the learning MFE): the sidebar outline is client state fed from the course outline and progress APIs. Completing a unit updates the completion data the sidebar reads, and a mark-complete triggers a refetch or local update. The sidebar is not part of the unit's HTML response.
- Moodle course index drawer: a server-rendered tree loaded once, then updated through JS state and web-service calls when completion changes; completion state lives in one service, and the drawer reads from it.
- Canvas Modules and the module sequence footer: Prev/Next links are plain navigations; the modules sidebar and progress are re-rendered on page load, so freshness comes from a full page render after the completion write.
- LearnDash and Tutor LMS: the lesson sidebar is rendered server-side per request; "Mark complete" posts and reloads the page (or re-fetches the sidebar fragment), so the sidebar reads post-write state.
- Kolibri: the lesson/resource side nav is client state in a Vue store, and progress is updated optimistically on completion.
- Common pattern across all: one source of truth for completion, read after the write. Either the write and the next render happen in strict order (server-rendered, reload after write), or the client updates its store on completion.

## (a) htmx patterns for a sidebar alongside a main swap

- Out-of-band swaps: elements with `hx-swap-oob` in the response replace the element with the same id elsewhere on the page. Not inherited; by default nested OOB elements are processed, and with `htmx.config.allowNestedOobSwaps=false` only adjacent ones are. https://htmx.org/attributes/hx-swap-oob/
- `hx-select-oob`: a comma-separated list of selectors; picks matching elements from the response and swaps them into same-id targets without needing `hx-swap-oob` on them. Each entry takes an optional `:swapstyle`; default `outerHTML`. Inherited, so it can sit on a parent. https://htmx.org/attributes/hx-select-oob/ This is the form FLS already uses.
- `htmx:oobErrorNoTarget` fires when an OOB fragment has no matching id in the live DOM. The attribute pages do not cover it. Related htmx pull requests on the event firing: https://www.github.com/bigskysoftware/htmx/pull/2215 and https://www.github.com/bigskysoftware/htmx/pull/2387. Search summary of event meaning: https://docs.w3cub.com/htmx/reference/
- Alternatives documented for refreshing a region the response does not carry: `HX-Trigger` response header with `hx-trigger="myEvent from:body"` plus `hx-get` on the sidebar so it re-fetches itself. This is the pattern in the Hypermedia Systems book (chapter on htmx patterns / "updating other content") and in the htmx "Updating other content" examples: https://htmx.org/examples/update-other-content/ (lists four options: expand the target, OOB swaps, `hx-trigger` events, and `hx-select`). Not fetched in this run.
- The 302 case: browsers follow a redirect inside XHR, so htmx receives the final GET body. An htmx POST to a URL that 302s therefore behaves like the GET target's response. If the redirect target is a different page shape than the one the swap expects, selectors can miss. The alternative is a 204 with `HX-Location` or `HX-Redirect`, as FLS does for non-boosted exits.
- A boosted form POST with a redirect: community advice is `hx-target="body" hx-swap="outerHTML" hx-push-url="true"` (from the search summary; unverified).

## (b) Short Markdown descriptions inline

Background knowledge, not fetched.

- Discourse category descriptions: the category "About" post is cooked Markdown; the short description shown in lists is the first paragraph of the cooked HTML, with block markup stripped. So: render Markdown, then take the first paragraph.
- GitHub repository descriptions: plain text with emoji shortcodes only. The decision is "plain text, and say so", with no Markdown at all.
- Open edX `short_description`: plain text (course overview); the long description is HTML. Short text is deliberately plain.
- Django apps with Markdown plus nh3 or bleach: the common recipe is a `markdown_inline` filter that renders Markdown, then sanitises with a very small allow-list (`strong`, `em`, `code`, `a`, `br`), and unwraps the single outer `<p>`. In Python-Markdown this can also be done by registering a custom extension that disables block processors, or by stripping the outer `<p>`/`</p>` after conversion. Sanitising with `nh3.clean(html, tags={...}, attributes={...}, link_rel="noopener noreferrer")` is the standard last step.

## Options this research supports

1. Add a small inline renderer next to `render_markdown` (for example `render_inline_markdown`) that runs Python-Markdown, unwraps the outer `<p>`, and runs `nh3.clean` with an inline allow-list (`strong`, `em`, `code`, `a`, `br`). Expose it as a filter and use it at `course_list.html` line 112. Matches the recorded answer, uses the already-installed stack, and avoids the Cotton and block-level surface of `render_markdown`.
2. Reuse `render_markdown` and swap the `<p>` for a `<div>`. Fewer lines but allows headings, tables and widgets in a one-line description.
3. Plain text only plus help text on the editing field. Rejected by the recorded answer.

For Bug 1, the reference pattern is to read progress after the write and swap the outline from the same response, which FLS already does; the work is finding why the redirect GET's `#course-toc-region` reads stale state and why an OOB target is missing, then adding a regression test (the existing `accounts` tests assert on `hx-swap-oob` presence and show the style).

## References

- https://htmx.org/attributes/hx-swap-oob/
- https://htmx.org/attributes/hx-select-oob/
- https://htmx.org/examples/update-other-content/ (not fetched)
- https://www.github.com/bigskysoftware/htmx/pull/2215
- https://www.github.com/bigskysoftware/htmx/pull/2387
- https://docs.w3cub.com/htmx/reference/

status: ok · reason: in-house patterns and htmx docs verified; LMS and Discourse comparisons are from background knowledge and marked unfetched
