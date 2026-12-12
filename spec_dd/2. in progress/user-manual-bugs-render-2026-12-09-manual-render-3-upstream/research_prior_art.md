# Prior art: course outline lag after Next, and raw Markdown in a dashboard section description

Limit of this research: the worker had no shell, so `git log -S` and `git log --grep` could not run. Findings come from the spec_dd/ tree (specs, plans, QA reports), current source and the web. Commit hashes are not given. Run `git log --oneline -S "hx-select-oob"` to date the first appearance.

## Here

### Bug 1: course outline (`#course-toc-region`)

- **Added in** `spec_dd/3. done/2026-06-08_14:54_visual-fixes/spec.md` (lines ~100-116). `c-player-nav` was created with `hx-boost`, `hx-target="#interface-main"`, `hx-select="#interface-main"`, `hx-swap="outerHTML show:window:top"` and `hx-select-oob="#course-toc-region"`. The stated goal: the current-item highlight and progress icons update without a reload. The wrapper `<div id="course-toc-region">` sits in `_course_base.html` `sidebar_content` (about line 99).
- **Re-confirmed, not tested against completion.** `spec_dd/3. done/2026-06-09_12:22_visual-bug-hunt/1. spec.md` (line 61) says the OOB swap "already swaps content and outline together". The plan (line 60) restates it. Both only discuss Previous/Next links.
- **QA that saw it work:** `spec_dd/3. done/2026-09-08_17:31_better-form-start-page/qa_report.md` (line ~256) says the sidebar outline "came through the hx-select-oob swap intact". `spec_dd/3. done/2026-09-07_18:13_misc-small-fixes-manual/qa_report.md` (line ~113) only checks that the attributes are present.
- **Later specs built on the swap without re-testing it:**
  - organisations (2026-08-21) put the organisation chip in the region.
  - learner-facing-ux-refinements (2026-10-28) added a panel `hx_select_oob` option.
  - learner-interface-deadlines (2026-11-10) put a deadline card in the region and tested it with `HTTP_HX_REQUEST="true"` (plan lines 688, 775).
  - reference-material-content-2 (2026-11-23) added the Reference `<nav>` and a Playwright check that the region survives (plan line 503).
  - footer-area (2026-09-17) research notes the footer lives outside `#interface-main`.
- **Existing tests assert only the attribute or the markup.** `tests/views/test_course_player.py:1056` checks that the string `hx-select-oob="#course-toc-region"` is in the response. Other tests check the region's contents or that it is absent (`test_course_access.py:1459,1477`, `test_course_reference.py:698`). `tests/playwright/test_revision_flow.py:117` is the only browser check on the region. No test drives Next on a topic that triggers a completion POST, 302 and GET, then asserts the swapped outline. This matches the idea's report that the manual render found the bug.
- **Where boost is used.** `player-footer.html:28` wraps `c-player-nav`, and `course_reference_topic.html:24` uses it directly. The completion form and Next control are slotted inside it, so they inherit the OOB config.
- **Same console error seen before.** `spec_dd/3. done/2026-11-15_09:21_learner-public-profile-1-profile-picture/qa_report.md:110` logged `htmx:oobErrorNoTarget` on the educator sidebar when a second click landed mid-load. It was dismissed as a pre-existing navigation race. That shell is a different region from `#course-toc-region`, but it shows `oobErrorNoTarget` has appeared before and was never investigated.
- **No spec, bug report or idea about the outline lagging was found.** Sibling `spec_dd/1. next/reference-material-content/research_learner_player.md` only mentions the region.

### Bug 2: section description

- `course_list.html:111-112` renders `{{ section.description }}` as plain escaped text. No earlier spec covers category or section descriptions or inline Markdown for short fields.
- **Existing Markdown pipeline.** `freedom_ls/content_engine/templatetags/content_tags.py` has a `{% markdown %}` tag that calls `render_markdown` from `freedom_ls/markdown_rendering/markdown_utils.py` (nh3-sanitised). It produces block HTML (`<p>`), which would nest a `<p>` inside the template's `<p class="text-sm text-muted">`. There is no inline-only renderer. The recorded answer asks for inline Markdown, so the spec needs a small inline path or a block render with the wrapper changed to a `<div>`.
- Grep found no other template that renders a short field through Markdown.

### Sibling spec directories in `spec_dd/2. in progress/`

- `user-manual-bugs-render-2026-12-09-upstream`: its idea is only the educator Staff table overflowing at 1280px. No overlap with either bug.
- `user-manual-bugs-render-2026-12-09-manual-render-3-upstream` is this spec.
- Closely related done specs: `3. done/2026-12-10_16:42_user-manual-bugs-render-2026-12-08-upstream` (an earlier render round) and `3. done/2026-12-11_07:23_user-manual-bugs-read-the-audit-log-and-history-2026-12-09`. Neither touches the outline or section descriptions, going by grep. This is the third render round.

### Candidate cause for Bug 1 (hypotheses, not verified)

1. `oobErrorNoTarget` means htmx found a `#course-toc-region` in the response with no matching element in the live page. This happens when the page shows no region, for example when `hide_outline_panel` is true on the page the click came from.
2. The completion POST responds 302. XHR follows it transparently, so the final GET should be fresh. The idea's server log shows a fresh 200. So the stale HTML probably comes from how the swap is applied, not from the server. Check for a duplicated `id="course-toc-region"` in the response (header and sidebar both rendering it), and check where the OOB element sits relative to `#interface-main` after `hx-select` runs.
3. Mobile and desktop layouts may both render the region, since it sits inside a `<dialog>` and side panel. htmx swaps the first match, which could be the hidden copy.

## Elsewhere (htmx)

No single upstream issue combines `hx-select-oob`, boosted links, redirects and `oobErrorNoTarget`.

- `htmx:oobErrorNoTarget` not firing, with the check for an empty target list in `oobSwap`: PR https://www.github.com/bigskysoftware/htmx/pull/2387 (fixes issue #2314).
- OOB swap error handling fix: https://www.github.com/bigskysoftware/htmx/pull/2215.
- `hx-select` is still applied when the server overrides the target with `HX-Retarget` or `HX-Reswap`: https://github.com/bigskysoftware/htmx/issues/2518. It was closed "not planned" in September 2026 as a duplicate of #3152. This is only indirectly relevant.
- Boosted-redirect workaround using `hx-target="body" hx-swap="outerHTML" hx-push-url="true"`: https://www.github.com/bigskysoftware/htmx/discussions/876.
- `HX-Redirect` leaves the `successful` and `failed` fields undefined: https://github.com/bigskysoftware/htmx/issues/2523.
- Official docs: https://htmx.org/attributes/hx-select-oob/ says it is always paired with `hx-select`, and an OOB element whose id is missing from the page raises `htmx:oobErrorNoTarget`.
- Not fetched: the pages for #2387, #2215, #2523, #876 and the docs. Their descriptions come from search-result summaries only.

status: ok
