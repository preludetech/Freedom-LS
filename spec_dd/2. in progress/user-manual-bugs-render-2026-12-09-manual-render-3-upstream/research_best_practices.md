# Research: best practices

Topic `best_practices`. Two bugs: (1) stale Course outline after a boosted Next, (2) raw Markdown in a
dashboard section description (recorded answer: render it as inline Markdown).

## Local state found (relevant facts)

- `freedom_ls/learner_interface/templates/cotton/player-nav.html` puts `hx-boost="true"`,
  `hx-target="#interface-main"`, `hx-select="#interface-main"`, `hx-swap="outerHTML show:window:top"`
  and `hx-select-oob="#course-toc-region"` on one wrapper div, inherited by every Previous/Next link
  and form inside it.
- `_course_base.html` (`sidebar_content` block) renders `<div id="course-toc-region">` only
  `{% if not hide_outline_panel %}`. Tests in `test_course_access.py` (lines ~1459, 1477) and
  `test_course_reference.py` (~698) assert the id is absent in some states. When the id is absent from
  the page or the response, OOB cannot find a target or a source.
- The ds `htmx` skill says: prefer `HX-Location` (not `HX-Redirect`) after a mutation, and use
  `HX-Trigger` with a JSON event for "other parts of the page refetch themselves". It has nothing on
  OOB, boost or PRG.
- `learner_interface/middleware.py` already applies `add_never_cache_headers` for enforced cases;
  `test_dashboard.py` shows the project already uses `Vary` for HTMX-vs-full-page responses.
- Bug 2 site: `learner_interface/templates/learner_interface/partials/course_list.html:112`,
  `<p class="text-sm text-muted">{{ section.description }}</p>`. Also
  `markdown_course_card_body.html:6` outputs `course.subtitle|default:course.description` as text.
- The project's renderer is `freedom_ls/markdown_rendering/markdown_utils.py::render_markdown` (Markdown
  with fenced_code, md_in_html, mdx_headdown, tables, tasklist; then `nh3.clean` with
  `MARKDOWN_ALLOWED_TAGS`; then Cotton). The `{% markdown value %}` tag in
  `content_engine/templatetags/content_tags.py` wraps it. It is block-level: output is wrapped in `<p>`,
  runs Cotton, and allows widgets. Not suited unchanged to a one-line description inside an existing `<p>`.

## Part A. Updating secondary regions alongside an HTMX swap

### Options compared

| Option | How | Fits when | Cost |
|---|---|---|---|
| `hx-select-oob` (client-side) | Request element lists ids to lift from the response and swap by id | Regions are always in the full-page response and the same template renders both | Target id must exist in the live DOM and in the response; inherited attribute; easy to mis-scope |
| `hx-swap-oob` (server-side) | Response contains extra elements marked `hx-swap-oob` | Server decides per response which regions to update; response is partial-only | Needs a partial/dual render path; not inherited; wrapper rules for `tr`/`li` (use `<template>`) |
| `HX-Trigger` event + listener that refetches (`hx-trigger="progressChanged from:body"`, `hx-get`) | Server sets header, a region refetches itself | Region is independent and cheap to refetch; many consumers | Second request, flicker/race, and **headers are ignored on 3xx** so cannot ride a 302 |
| Swap a larger container | Target an ancestor holding both content and sidebar | Both regions are always updated together | Loses Alpine/scroll/open state in the larger subtree; the project deliberately kept the `<dialog>`/`sidePanel` outside the swap (see `_course_base.html` comment) |

Best-practice summary: htmx's own docs offer OOB as the way to update several places from one response;
use `hx-select-oob` when the response is the normal full page and you only want to pick fragments from
it (our case, no new server path); use `hx-swap-oob` when the server builds a purpose-made partial; use
`HX-Trigger` when regions are decoupled. Do not use `HX-Trigger`-only to carry state across a redirect.

### Behaviour facts (sourced)

- `hx-select-oob` takes a comma-separated list of selectors, optionally `#id:swapStyle`; default swap is
  `outerHTML`; it is inherited and "usually paired with `hx-select`". Selected elements must have an id,
  which is how htmx finds the matching element in the current DOM. (htmx.org/attributes/hx-select-oob)
- `hx-swap-oob` is **not inherited**; with no selector the element with the matching id is replaced;
  `htmx.config.allowNestedOobSwaps` (default true) controls whether OOB elements nested inside the main
  response element are processed. (htmx.org/attributes/hx-swap-oob)
- `htmx:oobErrorNoTarget` "is triggered when an out of band element does not have a matching ID in the
  current DOM" (htmx events reference, found via search; GitHub PRs #2215 and #2387 fixed cases where the
  event did not fire). Treat it as: the id was found in the response but there is no element with that id
  in the page at swap time.
- hx-boost defaults to target `body` / `innerHTML` for both links and forms; overriding with `hx-target`,
  `hx-select`, `hx-swap` on the boosted element or an ancestor is supported. Boosted requests send
  `HX-Boosted: true`. Boost pushes the URL for forms and anchors. The docs say redirects need thought
  because everything is AJAX. (htmx.org/attributes/hx-boost)
- 302/3xx: the browser's XHR follows the redirect transparently and htmx sees only the final 200
  response, and its URL (`responseURL`) is used for history. htmx docs: response headers (`HX-Trigger`,
  `HX-Retarget`, `HX-Reswap`...) "are not provided to htmx for processing with 3xx Redirect response
  codes", so a header set on the 302 is lost; use a 200 (or `HX-Location`) if headers are needed.
  (htmx.org/docs, "Response Headers")
- htmx 4 swaps OOB content after the main content; htmx 2 swaps before. We are on 2.x, so the OOB
  swap runs before the main swap; do not rely on main-swap results inside an OOB target.
  (four.htmx.org migration notes)

### Common causes of `oobErrorNoTarget` (checklist for diagnosis)

1. The element with that id is not in the **live** DOM: conditional rendering (`hide_outline_panel`),
   a previous OOB/outerHTML swap that replaced an ancestor and lost the id, or the id sits inside a
   `<dialog>` or template not yet rendered on that page type.
2. The attribute is inherited by controls that are inside the region being swapped, or by a form/anchor
   whose page does not contain the region (for example from a page type with no outline).
3. The OOB id is selected from the response but the *response* omitted it (wrong template branch), which
   usually shows as "no source", not "no target"; check which one the console reports.
4. Duplicate ids (desktop sidebar plus mobile dialog both rendering `#course-toc-region`): htmx swaps
   the first match only, so the visible one may stay stale.
5. `hx-select` plus `outerHTML` on a target that is replaced while OOB lookup runs against the old
   DOM (htmx 2 does OOB first).
6. Nested OOB disabled or an `hx-select-oob` on an element inside the content being swapped away: the
   attribute disappears with the swap, and the next click works from a different inheritance chain.

The project's stale-by-one symptom is not explained by the docs alone. A stale outline that is exactly one
step behind each click suggests the *rendered response* is fine on reload but the swapped fragment is
taken from a render made before progress was recorded, or the OOB swap lands but the response outline is
computed before the POST's side effect is visible (for example a cached/precomputed `course_index` on the
request, a queryset evaluated before the write, or a transaction/`on_commit` write). The spec's research
and design should first capture the actual boosted response body (curl with `HX-Request: true`,
`HX-Boosted: true`, a session cookie) and compare `#course-toc-region` in it with a fresh full reload.
If the body is stale, the bug is server-side; if the body is right and the DOM is stale, it is the
OOB/target path. That one check separates the two causes and is the cheapest first step.

### PRG with HTMX

- Post/Redirect/Get works with boosted forms: the XHR follows the 302 and htmx swaps the final GET. The
  GET must therefore be fully computed after the write is committed. Make sure no view, middleware or
  template-level cache serves a pre-write computation of the outline or progress to the GET.
- Keep HTMX validation errors as 422 (project convention); success redirects are 302/303. For a POST,
  prefer 303 See Other so a method-preserving redirect is never ambiguous (Django `redirect()` is 302,
  which browsers already turn into GET after POST; 303 is the explicit form).
- If a header (`HX-Trigger`, `HX-Retarget`) is needed on the success path, return 200 with `HX-Location`
  (ds skill) instead of a 302, since headers on 3xx are dropped.
- Back/forward: htmx snapshots history to localStorage and restores it; a partial response cached under the
  same URL as the full page causes a broken Back. The project already sets `Vary` for this (see
  `test_dashboard.py` line ~94). Keep `Vary: HX-Request` (and `HX-Boosted` if responses differ for boost)
  on every view that returns different bodies for HTMX.

### Cache headers on boosted requests

- A progress-bearing page for a signed-in learner should not be served stale: `Cache-Control: no-store`
  (or `private, no-cache`) via `never_cache` / `add_never_cache_headers`. Django's `Vary` handling via
  `patch_vary_headers` for `HX-Request`/`HX-Boosted`. The issue records the GET returns 200 (not 304), so
  the browser cache is not the cause here; still assert the headers in a test so it stays so.
- htmx adds `HX-Current-URL` and can use `hx-history="false"` on sensitive regions to keep them out of the
  history snapshot; consider it for the outline so Back does not restore old progress. (htmx docs,
  `hx-history`)

### Testing guidance

- Server-side: assert the boosted GET response body contains `#course-toc-region` with the new
  percentage and the correct item states after the POST (lxml cssselect pattern already used in
  `test_course_player.py`). This is the regression test for a server-side cause.
- Browser-side: a Playwright test (the project has `tests/playwright/`) that clicks Next and asserts the
  outline text and that no `htmx:oobErrorNoTarget` event fired (add a listener via `page.evaluate`).
  Console-clean checks catch the second symptom the issue reports.

## Part B. Inline Markdown from authored fields in Django

### Established practice

1. **Treat Markdown as untrusted input and sanitise the HTML output**, never the Markdown. Markdown
   allows raw HTML, so rendering then `nh3.clean` with an allow-list is the standard. nh3 (Rust
   `ammonia` binding) is the maintained successor to the deprecated bleach (bleach was deprecated in 2023).
   The project already uses nh3 in `render_markdown`; reuse it rather than adding a second sanitiser.
2. **Use an allow-list for inline fields**: `strong`, `em`, `code`, `a` (with `href`; nh3 forces
   `rel="noopener noreferrer"` by default and strips `javascript:` schemes), optionally `br`. Block
   elements (headings, lists, tables, images, Cotton widgets) do not belong in a one-line description.
3. **Inline-only rendering**: Python-Markdown always wraps text in `<p>`. Options: (a) render with
   `render_markdown`-like pipeline and strip the single outer `<p>` when it is the only block; (b) use a
   restricted Markdown instance (no block processors) or a library that has an inline-only mode (mistune
   `renderer` with `parse_inline`, `markdown-it-py` `renderInline`); (c) render normally and put the
   description in a `<div>` rather than a `<p>` (avoids invalid nested `<p>`, simplest, keeps paragraphs
   for multi-paragraph text). Never leave a `<p>` inside a `<p>`, which browsers auto-close and break
   layout.
4. **Escape first, then allow formatting**: mark output safe (`mark_safe`) only *after* nh3, and only in
   the template tag/filter, not in the model. A `|markdown_inline` filter/tag in templates is the
   idiomatic Django shape (cf. `django.utils.html.format_html`, `mark_safe` docs).
5. **Where to render**: at display time in a template filter (cheap for short text, always matches the
   current sanitiser config) rather than storing HTML in the database. Storing rendered HTML needs a
   re-render migration when the allow-list changes.
6. **Plain-text fallbacks**: any other consumer of the field (meta tags, `title=`/`aria-label`, JSON,
   emails, search) needs the text without markup. Provide a `strip_tags` of the rendered output (or a
   small helper) and do not reuse the HTML version in attributes.
7. **Authoring contract**: tell the author what is accepted. Either label the field help text
   ("Supports **bold**, *italic* and links") or, if keeping plain text, say "Plain text only" in the
   field `help_text`, which also shows in the Django admin and any educator editing screen.
8. **Do not run Cotton / widgets for this field**: the existing pipeline's allow-list includes widgets
   (`c-*`) and runs template rendering; for a short description this widens the attack surface and cost
   with no benefit.
9. Cheap safety tests: `<script>`, `<img onerror>`, `javascript:` links and `**bold**` in the field, each
   asserted on the rendered output; plus a no-nested-`<p>` assertion.

### Local conventions to follow

- Per `markdown-content/SKILL.md`: "Render with `instance.rendered_content()`. Pipeline: markdown ->
  sanitize (nh3) -> cotton components -> safe HTML." This is for `MarkdownContent` models. A section
  description is not a `MarkdownContent` model, so a **new, small inline renderer** that shares the nh3
  dependency (and ideally lives next to `render_markdown` in `freedom_ls/markdown_rendering/`) is the
  consistent place; it should be a template filter/tag so the two description sites
  (`course_list.html:112` and `markdown_course_card_body.html:6`) both use it ("avoid repeating code").
- If the field is also edited in the Django admin or an educator screen, put the Markdown hint in model
  `help_text` (a migration for help_text-only change is generated; project rule: never edit old
  migrations, run `makemigrations`).
- Decide section-description vs course-description scope once: the idea file only names the section
  description, but `markdown_course_card_body.html` shows the same text-as-plain pattern for course
  descriptions; the spec should state whether it is in scope ("Don't build functionality not requested").

## Recommendations for the spec

1. First diagnose bug 1 by comparing the boosted GET body with a fresh reload (server-side stale versus
   client-side OOB). Record the result in the spec.
2. Keep `hx-select-oob="#course-toc-region"` as the mechanism if the body is right; it is the minimal,
   documented approach, and a larger container swap would reset Alpine panel state. Fix the id/target
   problem the console reports (conditional `hide_outline_panel`, duplicate ids, inheritance on controls
   on pages without the region).
3. If the body is stale, fix the server ordering/caching so the GET after the POST computes progress
   from committed data; add a view test with the lxml pattern.
4. Add tests: server body assertion, Playwright outline-after-Next plus no `oobErrorNoTarget`.
5. For bug 2, add an inline-Markdown renderer built on the project's nh3 pipeline (allow-list `strong`,
   `em`, `code`, `a`, `br`), no outer `<p>`, mark safe only after sanitising, and tests for XSS and
   bold.

## Sources

- https://htmx.org/attributes/hx-select-oob/
- https://htmx.org/attributes/hx-swap-oob/
- https://htmx.org/attributes/hx-boost/
- https://htmx.org/docs/#oob_swaps (response headers ignored on 3xx)
- https://htmx.org/reference/ (events including `htmx:oobErrorNoTarget`)
- https://github.com/bigskysoftware/htmx/pull/2215 and https://github.com/bigskysoftware/htmx/pull/2387
  (oobErrorNoTarget handling fixes)
- https://four.htmx.org/reference/attributes/hx-select-oob (htmx 4 OOB ordering note)
- Not fetched (from prior knowledge, verify before citing in the spec): nh3 docs
  https://nh3.readthedocs.io/, bleach deprecation notice https://github.com/mozilla/bleach/issues/698,
  Django `mark_safe`/`format_html` docs https://docs.djangoproject.com/en/stable/ref/utils/#module-django.utils.safestring

status: ok
