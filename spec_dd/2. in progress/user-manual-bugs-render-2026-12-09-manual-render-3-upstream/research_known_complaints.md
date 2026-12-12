# Known complaints: stale progress UI and Markdown in short fields

Recorded answer: Bug 2's course category description renders as inline Markdown on the learner dashboard.

Sources are web searches and the pages they returned. I did not open each page in full, so check details against the linked page.

## Area 1: progress or outline not updating until reload

### What users and admins complain about

- Moodle: completion changed outside the viewer's own request does not show until the cache expires or the user logs out and in. Reported as a deferred tracker issue (https://tracker-old.moodle.org/browse/MDL-46960 and related MDL-27850, MDL-43331).
- Moodle: activities that complete "on view" (new window, H5P, LTI) do not update the course index or navigation until the page is reloaded. See https://h5p.org/node/353318 and https://tracker-old.moodle.org/browse/MDL-84334.
- Moodle: course-level completion is recalculated on cron, so the course shows incomplete for minutes (https://docs.moodle.org/503/en/Course_completion_FAQ).
- The common pattern: the content area updates and the navigation or outline does not. The learner reads this as "my work was not saved".

### HTMX-specific complaints

- `htmx:oobErrorNoTarget` means an `hx-swap-oob` element's id is not in the current DOM. The swap is dropped silently apart from the console event (https://htmx.org/attributes/hx-swap-oob/, https://www.github.com/bigskysoftware/htmx/pull/2387, https://www.github.com/bigskysoftware/htmx/pull/2215).
- Boosted navigation: the response is parsed and only the boost target (usually `body`) is swapped. OOB elements whose target is missing from the old page, or that sit nested in the main content, behave unexpectedly. In htmx 4 the swap order changes (main first), and nested OOB handling changes too (https://four.htmx.org/docs/core-concepts/multi-target-updates, https://four.htmx.org/docs/get-started/migration.md).
- Boosting everything is a common source of hard-to-debug errors. Boost specific containers (https://tessl.io/registry/alonso-skills/htmx/files/references/gotchas.md).
- Redirects: a POST that returns 302 makes the browser follow with a GET. The final response is what htmx swaps, so OOB fragments must be in that GET response, not the POST's.
- Debug aid: `htmx.logAll()` and the `htmx:targetError` event.

### Pitfalls the spec should guard against

1. Do not assume the outline is rendered from the same state as the content. The outline must be computed after the POST has saved progress. Check that the GET after the 302 reads fresh progress, with no cached queryset, cached property or per-request memo built before the save. The idea says the 200 response itself is stale, so look at the server render first, not the browser.
2. Check that "Locked" and "In progress" for the open item derive from the same progress record that Next just created or updated. Opening an item should mark it In progress in the same request.
3. Find what `oobErrorNoTarget` refers to. It may be the same fault as the stale outline: an OOB outline fragment whose id is missing from the outline on the page, so the update is dropped. Fix the cause and do not hide the console error.
4. Make sure an OOB fragment and a full-page response do not both carry the outline. The result could be a duplicate id, or an update to the wrong copy.
5. Decide whether the outline updates by OOB swap or by full render. A full render on a boosted navigation is the simpler path. An OOB path needs ids that exist on both the old and new page.
6. Add a regression test that goes through the POST, follows the redirect, and asserts the outline shows Completed, the new percentage and In progress in the final response. A test of the view alone would miss the lag.
7. Do not fix this with a reload hint in the manual or with polling. The manual's "reload" advice should be removed once the fix lands.
8. Percentage, status labels and locked state should come from one source so they cannot disagree (for example 0% next to "In progress").

## Area 2: Markdown in short text fields

### Raw symbols leaking

- Plain-text rendering of a field that authors write in Markdown shows literal `**bold**`, backticks or `[text](url)`. This is Bug 2.
- Admin screens that do not say whether a field takes Markdown lead authors to type it anyway.

### Complaints when Markdown is rendered in short fields

- Full block rendering wraps text in `<p>`, which adds margins and breaks a card layout, or nests a block in an inline or truncated element such as `<span>`, `<a>` or a line-clamped `<p>`. Laravel's `inlineMarkdown` exists to avoid this (https://laravel-news.com/inlinemarkdown).
- Headings, lists, images or code blocks in a description blow up card layout.
- Links inside text that sits inside a card link produce nested `<a>` elements, which are invalid. Browsers split them and the click target breaks.
- Raw HTML in Markdown is an XSS route. Output should pass a sanitiser, and unsafe schemes (`javascript:`, `data:`) should be blocked (https://markdown-it-py.readthedocs.io/en/stable/_sources/security.md, https://tanstack.com/markdown/v1/docs/core-concepts/security). Do not sanitise with regex (https://talk.commonmark.org/t/make-commonmark-safe-by-default/1265/25).
- Truncation (`truncatewords`, `truncatechars`) applied to rendered HTML can cut a tag in half. Truncate the source, or truncate after stripping.
- `|safe` or `mark_safe` on author text, with no escaping step, is the Django form of the XSS risk (https://dev.to/guzmanojero/how-i-made-my-django-blog-safe-after-adding-markdown-4lpi).
- Double rendering: Markdown rendered at save time and again at display time, or text escaped and then marked safe, shows entities such as `&amp;`.

### Pitfalls the spec should guard against

1. Use an inline-only render (no paragraph wrapper, no block elements) for the category description. Check how FLS's existing Markdown renderer in `content_engine` behaves: reuse it if it can emit inline output, and do not add a second Markdown stack.
2. Escape raw HTML in the source and sanitise the output. Allow only a small set of inline tags (strong, em, code, a). A site admin is trusted less than the code, and the field is shown to signed-out visitors on `/`.
3. If links are allowed, check the card markup for nesting. If the description is inside an anchor, strip links or render the card so the description is outside it.
4. Test the exact sample: `**IMPORTANT:** First Class will route you...` must output `<strong>IMPORTANT:</strong>` and no literal asterisks. Add tests for HTML injection (`<script>`, `javascript:` links), multi-paragraph input, and empty input.
5. Check other places the same field appears (course category lists, educator views, admin) so they all render the same way. A fix on the dashboard alone leaves raw asterisks elsewhere.
6. Update the help text on the editing field to say what syntax it takes, whichever way the fix goes. Update the user manual capture (`learner-create-an-account-07.png`) once rendered.
7. Check whether existing data holds characters that now render unexpectedly (underscores in names, `*` in prose, stray `<`). Inline Markdown can italicise `snake_case` words or swallow asterisks used as footnote marks.

status: ok
