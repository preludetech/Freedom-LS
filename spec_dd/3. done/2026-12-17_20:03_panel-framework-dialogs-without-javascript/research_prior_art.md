# Prior art: panel-framework dialogs without JavaScript

Paths: FLS = `/home/sheena/workspace/lms/freedom-ls-worktrees/panel-framework-dialogs-without-javascript`; PF = `/home/sheena/workspace/software_factory/django-panel-framework.git/main`.

## Headline

- No earlier attempt at a JS-off single-record dialog exists, and none was rejected. The only mention is the account-page todo (below). No spec in `spec_dd/1. next/` or `3. done/` covers it.
- The bulk path is the only working precedent. It is a POST-to-page mechanism, and single-record dialogs are GET. That difference is the main design point.
- The "JavaScript on or off" promise in the idea is not in any skill under `$CONTROL_PLANE_PLUGINS` or `claude_plugins/` (grep: no match). The nearest text is in PF's `dialogs-and-quick-view` skill (see "Skill text").

## The bulk JS-off path

### When and why it was built

- It was planned in `spec_dd/3. done/2026-10-03_05:29_educator-interface-2-panel-framework-tables/2. plan.md`.
  - Slice 7 (line 548-553) states the goal: "confirming runs the action and returns to the table with its state, with JavaScript on or off".
  - Lines 605-622 define the mechanism. `_handle_action` returns a `_BulkConfirmation(count, noun, action, action_url, selection, error, status)`.
  - Originally `panel_framework_view` rendered it as a full page with `main_template_name = "panel_framework/views/bulk_confirmation.html"`. That was a confirmation page with page chrome, not a modal.
  - An htmx request gets `confirm_template_name` rendered with `modal_open=True`.
  - A plain request gets the `_BulkConfirmation` at the step's status (403, 422 or 200), so the JS-off user sees the message with page chrome.
- The reason is in `.../research_row_selection_bulk_actions.md` lines 291-324.
  - The table's invariant was "every URL a table can push renders a full page on a plain GET, bulk actions are POST".
  - The recommendation was a real `<form>` with named checkboxes.
  - It suggested the no-JS confirmation be a "real intermediate page/POST, not only a modal", following `DeleteAction`'s confirm-then-act shape and the CSV import's upload, preview, result shape.
  - Rejected there: a modal-only flow with no JS-off equivalent.
- It was later changed to render over the page, as a modal.
  - `3. done/2026-11-11_06:57_design_educator-interface-bulk-action/1. spec.md:211` says: "With JavaScript off, ticking rows and pressing an action shows the confirmation as a modal over the list".
  - The frontend QA is `.../3. frontend_qa.md` Test 7 (line 159).
  - `2026-11-01_14:50_educator-interface-8-bulk-operations/1. spec.md:99` and `2. plan.md:23,142-147` describe `_BulkConfirmation` and `_BulkResultPage` as two JS-off page forms.
  - I did not find the exact commit that introduced `server_modal_html`. It is in PF only, and it appears in the extraction (`extract_panels_framework-1`, 2026-11-16).

### Current implementation (PF source of truth)

- `PF/panel_framework/views.py:1937-1953`, in `panel_framework_view`:
  - If `_handle_action` returns a `_BulkConfirmation`, it calls `_main_for(request, resolved)`.
  - It then adds `"server_modal_html": render_to_string(result.action.confirm_template_name, {**result.context(), "page_url": resolved.panel.ctx.page_url}, request=request)`.
  - It sets `bulk_status = result.status`.
- `PF/panel_framework/templates/panel_framework/partials/modal_host.html`:
  - Line 153 adds the `open data-server-open` attributes when `main.server_modal_html` is set.
  - Line 166 renders `<div id="app-modal-body">{{ main.server_modal_html }}</div>`.
  - Line 65 has the CSS for a server-opened dialog.
- `PF/panel_framework/templates/panel_framework/modal/confirm.html` already supports `page_url`:
  - The header close link is `close_href="{{ page_url }}"` and the footer `cancel_href="{{ page_url }}"`.
  - The form has `method="post"`, `action` and `{% csrf_token %}` alongside the `hx-post` attributes.
  - `partials/bulk_confirmation.html:11` says the same.
  - So the confirm dialog's JS-off submit and Cancel are already built. What is missing is a way to reach it with a GET.
- Playwright precedent: `PF/tests/playwright/test_data_table_flow.py`.
  - The `no_js_page` fixture is at line 49 ("fresh browser context with JavaScript disabled").
  - The bulk JS-off test is at ~820-898.
  - It checks `#app-modal` is visible, the "This will affect 2 stub models." text, a `Cancel` link, `#stubs-table` still attached, then confirm, then the URL back at the list, then a flash.
  - FLS has `freedom_ls/panel_framework/tests/playwright/test_data_table_flow.py`, as the idea says. I did not read it.
- Unit test hint: `PF/tests/test_actions.py:3202` ("A POST as a browser with JavaScript off sends it: no HX-Request header").
- `PF/panel_framework/actions.py:583` documents the JS-off outcome of an inline form (303 to the page, outcome as a flash).

### Decisions and bugs from the bulk JS-off work (reuse these)

- `educator-interface-8-bulk-operations/todo.md:39-43`: the picker bulk actions "cannot be confirm with JS off" bug was a QA-procedure miss.
  - A noscript "Show what changes" button re-posts with `refresh=1`.
  - A no-JS test was added.
  - Lesson: a dialog whose form depends on an htmx refresh needs a noscript submit.
  - This is relevant to any single-record dialog with dependent fields, such as the `ReasonMixin` forms.
- `educator-interface-2-panel-framework-tables/qa_report.md` bug B3, "No-JS mobile Filter & sort form invisible".
  - The `<noscript>` override needed `opacity: 1; transform: none`.
  - Lesson: JS-off visibility of animated chrome needs a noscript override.
- `design_educator-interface-bulk-action/qa_report.md` B1, the No-JS More menu overflow.
  - The fix was attempted, crushed the panel, and was reverted (commit ab80c5092).
  - It is UNRESOLVED and unrelated, but shows CSS-only JS-off layouts are fragile.
  - Also: `x-show` hidden elements stay visible without Alpine, and `x-cloak` is needed.
- `educator-interface-2-panel-framework-tables/2. plan.md:405` and spec lines 125-131: with the `HX-Current-URL`-style header absent (JS off), a request resolves state from the plain GET query string.
  - That fits the answers.md decision to carry a same-site-checked "page it came from" URL.

## The account-page spec and PR 263 finding 3

- `spec_dd/3. done/2026-11-20_19:09_learner-profile-use-panels-framework-3-account-page/todo.md:26` records the item.
  - It reads: "(user) Decide whether framework modal triggers should work with JavaScript off: `cotton/modal-trigger.html` is an `hx-get` button only, so 'Remove picture' on Personal details (and every other dialog trigger) does nothing without JavaScript. The inline name and picture forms now post plainly; this is what remains of code-review finding 3 on PR 263".
  - It is ticked `[x]`: the decision was to defer it to this spec. There is no other detail.
- The part of finding 3 that was fixed is in `upgrade_notes.md:82-87`.
  - `inline_record_form.html` gained `method="post"`, `action` and `{% csrf_token %}`.
  - A `FormPanelAction` with `renders_in_footer = False` answers a POST without `HX-Request` with a 303 to the page, with the outcome as a flash.
  - A test that posts to it and reads the fragment must send `HX-Request: true`.
  - PF's `actions-and-bulk-actions/SKILL.md:234-237` records this.
  - Trap for this spec: any single-record dialog POST route that changes behaviour on a missing `HX-Request` (a 303 versus a fragment) affects existing tests.
- I did not find PR 263 itself locally. It is reached only through that todo line.

## Skill text and docs about JS on or off

- `PF/claude_plugins/panel-framework/skills/dialogs-and-quick-view/SKILL.md:30-32`: "A confirmation is a modal in `#app-modal`, never a page of its own. Without JavaScript the confirmation URL renders the page it came from with the same modal chrome open over it, its Cancel a link back to that page."
  - This is the promise the idea cites, though the wording differs. It says "confirmation URL" in general, but the code only does it for bulk POSTs.
  - The skill therefore over-promises for single-record confirmations. The spec should reconcile it, and a skill and doc update is part of the change.
- `PF/panel_framework/templates/cotton/modal-trigger.html` (the source of the problem): a `<c-panel-button>` with `hx-get`, `hx-target="#app-modal-body"` and `aria-haspopup="dialog"`, and no `href`.
  - `c-vars` are `url label variant aria_label size class`.
  - The FLS-side `freedom_ls/panel_framework/templates/cotton/modal-trigger.html` named in the idea does not exist in this worktree. Triggers live in the package, so the change is an upstream (xpkg) one. Follow `Skill(xpkg:extracted-packages)`.
- Precedent for a trigger that has both an href and an hx-get: `PF/panel_framework/templates/cotton/quick-view-trigger.html`.
  - It is `<a href="{% firstof href url %}" hx-get="{{ url }}" ...>`.
  - A plain click opens the drawer. A modified click or "open in new tab" reaches the page natively.
  - Quick view is out of scope per answers.md, but this is the in-house idiom for link-plus-hx-get.
- `PF/panel_framework/templates/panel_framework/partials/table_toolbar.html:11,44` and `cotton/panel-applied-filter.html:11` give the pattern of GET forms or links that carry other state as hidden inputs, to work JS-off.
- `defining-a-panel/SKILL.md:65`: `load_label` is "the link text a browser without JavaScript follows" for lazy panels (`lazy_panels.py`). It is another instance of the link-fallback idiom.
- `PF/docs/reference.md:267` says a toast "with JavaScript off ... shows on the page the...".
- In the FLS repo, "JavaScript on or off" appears only in the tables plan (`2. plan.md:553`), which is bulk-only, and `.claude/skills/brand-guidelines/visual.md:157`, which is about navigation and unrelated.
- No match in `claude_plugins/` (fls-dev) or `$CONTROL_PLANE_PLUGINS`.
- No CHANGELOG entry for JS-off dialogs. `PF/CHANGELOG.md` has only bulk and inline-form mentions.

## Elsewhere (web)

- Link plus `hx-get` pitfalls (Ben Nadel, https://bennadel.com/4802): htmx does not "boost" an element that has both `href` and an `hx-get` verb. Cmd/Ctrl-click and open-in-new-tab can break on an `a` with both. History-cache inconsistencies appear when `href` is combined with `hx-push-url`.
  - Mitigation: PF's quick-view-trigger already shows the pattern working, with no `hx-push-url` and no boost.
  - A modifier click reaching the full page is the desired result here too.
  - Don't add `hx-push-url` to modal triggers.
- Native `<dialog>` cannot be opened without JS. The `:target` and `<details>` tricks exist (https://dev.to/begin/an-accessible-modal-without-javascript-the-final-boss-2omm). Escape-to-close is not available without JS, so Cancel and close must be real links. The server-rendered `open` attribute already suits this, and `modal_host.html` does it.
- htmx's own dialog pattern (https://four.htmx.org/patterns/dialogs) depends on JS and offers no no-JS fallback. The htmx guidance is to keep a real `href` to a full server-rendered page and treat `hx-get` as the enhancement.
- Progressive-enhancement advice (https://flaviocopes.com/courses/htmx/progressive-enhancement/, https://flaviocopes.com/courses/htmx/test-without-javascript/): a destructive action needs a POST fallback route. Test with a failed script load as well as with JS disabled.
  - Failed-script case: Alpine and htmx not loading means the `href` is followed on a page with server-rendered dialog markup. `data-server-open` handling must not depend on Alpine.
  - With the dialog `open` but Alpine absent, Escape and backdrop clicks do nothing, so Cancel as a link is mandatory. It is already in `confirm.html`.

## Open design points surfaced by the prior art

1. **GET versus POST, and a state-changing GET.**
   - The bulk path renders the dialog in response to a POST, because selection posts. A single-record GET to the action URL currently returns a fragment for htmx. A plain GET today presumably renders the fragment alone, or a 404 or odd page.
   - A new branch in `panel_framework_view` is needed: no `HX-Request` and a GET on an action URL leads to `_main_for(...)` plus `server_modal_html`.
   - The bulk branch catches `_BulkConfirmation` from `_handle_action`, so a similar sentinel or return type is the obvious reuse.
2. **Page URL and state.**
   - `page_url` is `resolved.panel.ctx.page_url`.
   - The answers.md decision (keep filters, sort, page and tab via a same-site-checked URL the trigger carries) has no precedent for single-record triggers.
   - The nearest precedents are the bulk redirect to `page_url` plus the request's query string (plan 617-619), and the table query-state prefix keys.
   - Open-redirect and same-site validation are new.
3. **Every dialog shape, not only confirm.**
   - `modal/confirm.html` has JS-off form attributes. `modal/form.html` and the multi-step dialogs may not.
   - Check method, action, csrf and `hx-post` across the shapes. The educator triggers include forms (deactivate registration with a reason, staff role).
   - answers.md requires a validation error to re-render the page with the dialog open and the errors in it. That is a new 422-for-plain-POST path, with no precedent except `bulk_status`.
4. **Trigger markup.**
   - `modal-trigger` renders a `<c-panel-button>`. A link-styled button, or a GET `<form>`, needs `c-panel-button` support for `href`.
   - The "Remove picture" trigger is on an inline form panel. A GET form with a hidden field is an alternative to a link.
5. **Docs and tests.**
   - Update the `dialogs-and-quick-view` skill at lines 30-32 so it matches reality.
   - Add the changelog entry and the upgrade notes.
   - Add Playwright tests to PF and FLS, using the `no_js_page` fixture pattern.
   - Watch for the `HX-Request`-absent 303 behaviour change from the account spec when testing.

status: ok
