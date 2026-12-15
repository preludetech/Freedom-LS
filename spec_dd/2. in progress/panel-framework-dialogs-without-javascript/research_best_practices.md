# Research: best practices for JS-off modal dialogs (HTMX 2.x + Django)

Scope per answers.md: `#app-modal` dialogs only; open AND submit must work JS-off; page state (filters, sort, page, tab) kept via a same-site-checked URL used for both the page under the dialog and Cancel.

Note: the claims below come from established documentation and standards that I know well. I did not re-fetch the pages this run, so check version-specific details (marked "verify") against the linked docs when writing the spec.

## 1. Progressive enhancement with HTMX

- **Core pattern (htmx docs, "Progressive Enhancement" / `hx-boost`)**: the baseline is a real `<a href>` or `<form method>` that works with no JS. htmx is layered on top. For this spec the trigger becomes `<a href="{action_url}?next={page_url}" hx-get="{action_url}" hx-target="#app-modal" ...>`. Without JS the browser follows the `href`. With JS htmx intercepts the click and issues the `hx-get`.
- **Prefer explicit `hx-get` on `<a href>` over `hx-boost`** here. `hx-boost` swaps the whole `<body>` and issues a normal-looking request, so it is a poor fit for fetching a fragment into `#app-modal`. The explicit `hx-get` + `hx-target` path already exists, so only the `href` needs adding.
- **Use a bare `href` and `hx-get` that differ on purpose.** The `href` carries `?next=<page url>`. The `hx-get` can use the same URL (simplest, since `hx-get` need not repeat it) or the bare action URL. If `hx-get` is omitted and `hx-boost="false"` is set, behaviour is unclear, so keep both explicit. htmx 2 also reads `href` for `<a hx-get>` only if `hx-get` has no value, so repeat the URL in both.
- **Branch on `HX-Request: true` on the server.** htmx sends `HX-Request`. The `django-htmx` package exposes `request.htmx`. The pattern is one URL with two representations: htmx request returns the dialog fragment, plain GET returns the full owning page with the dialog embedded. That is exactly the existing bulk path (`server_modal_html`). Reuse it rather than inventing a second renderer.
- **Do not key the branch on `HX-Boosted`.** A boosted request also sends `HX-Request: true`. Check `HX-Target`/`HX-Boosted` only if boost is later used elsewhere.
- **Caching: add `Vary: HX-Request`** (Django `django.views.decorators.vary.vary_on_headers("HX-Request")` or `patch_vary_headers`) on every view that returns two representations from one URL. Without it, a browser or proxy may serve the fragment on back/forward or a reload. This is the well-known htmx back-button bug (htmx docs "Caching" and issue discussions). The htmx history cache can also store the fragment, so confirm that pressing Back after a dialog open shows the full page (verify).
- **Dialog fragment responses should set `Vary: HX-Request` and be non-cacheable** (`Cache-Control: no-store` is reasonable for forms with CSRF tokens).
- **On form submit with JS on**: keep the existing 422-on-validation-error convention for htmx (CLAUDE.md). With JS off the same POST must instead return a full page; whether that is 200 or 422 is a choice (see section 4).
- **Redirect in htmx**: a 302 after an htmx POST is followed by XHR transparently, so PRG works for both modes. For a JS-on success the existing flow (e.g. `HX-Redirect`, `HX-Refresh`, or out-of-band swaps) stays as is.

## 2. Post/Redirect/Get

- Standard guidance (MDN HTTP redirects; Wikipedia PRG; Django tutorial part 4 "always return an HttpResponseRedirect after successfully dealing with POST data"): on success, answer a POST with `302` or `303` to a GET URL. `303 See Other` is the semantically precise code. Django's `redirect()` gives 302, which is fine for browsers.
- Redirect target is the validated `next` URL, with a fallback to the page's default URL (the owning panel's list or detail) if `next` is missing or invalid.
- On validation error, **do not redirect**. Re-render the owning page with the dialog open and the bound form with errors. Return status 200 or 422 (browsers render either). 422 is consistent with the project's HTMX rule and is harmless to browsers; but see the caveat that Playwright/Django test assertions must expect the same code for both modes. The user can refresh and get the browser's resubmit prompt: acceptable, and standard.
- Re-render must carry `next` forward as a hidden field in the dialog form (or leave it in the form's `action` query string), otherwise it is lost on a failed submit.
- Keep the URL after a failed JS-off POST equal to the action URL (POST target). Cancel must still be a link to `next`.

## 3. Open-redirect prevention for `next`

- Django docs: `django.utils.http.url_has_allowed_host_and_scheme(url, allowed_hosts, require_https=...)`. Use `allowed_hosts={request.get_host()}` and `require_https=request.is_secure()`. This is what `LoginView` does for `next` (`get_redirect_url` / `REDIRECT_FIELD_NAME`).
- OWASP "Unvalidated Redirects and Forwards Cheat Sheet": avoid user-supplied redirect targets; if needed, validate against an allowlist or restrict to relative same-site paths. Backslash tricks (`/\evil.com`), `//evil.com`, and `javascript:` schemes are the typical bypasses; Django's helper handles these (including leading-whitespace and control-character cases from past CVEs, so use a current Django, 6.x here).
- **Recommendation**: one helper, e.g. `get_safe_next_url(request, default)`, used by the trigger renderer, GET view, POST view and Cancel link. It reads `next` from `request.GET` (trigger) or `request.POST` (form), validates, and falls back to `default`. Never echo an unvalidated `next` into `href`, `Location`, or a hidden field. Validate on read each time, because a hidden field can be tampered with.
- Prefer a **path-only** value (`request.get_full_path()` of the owning page, including the query string) so the allowed-host check passes trivially, and URL-encode it with `urlencode` / `{{ value|urlencode }}` when building `?next=`.
- Do not trust `Referer` as the source of state; it can be absent or stripped by `Referrer-Policy`. Pass state explicitly.
- Nested encoding: `next` itself contains `?filter=...&page=2`; it must be percent-encoded in the trigger URL, or the inner params will be parsed as outer params. Test with a `next` that holds `&` and `?`.
- Also guard against `next` pointing back at the action URL (a loop where Cancel re-opens the dialog) and against a `next` that is itself a dialog URL. Strip the dialog from state: the page URL `next` should be the owning page, not the action URL. The trigger should build `next` from the current page's path+query when rendered in the page.

## 4. Accessible no-JS modals

- **`<dialog open>` without `showModal()` is non-modal** (MDN `<dialog>`; HTML spec): it does not render in the top layer, there is no `::backdrop`, no focus trap, the page behind is not inert, and Esc does not close it. With JS off, `showModal()` is unavailable, so server-rendered `<dialog open>` gives a non-modal dialog only.
- Options for the server-rendered state:
  1. `<dialog open>` styled as a fixed overlay with Tailwind (positioned `fixed inset-0`, a semi-opaque scrim as a sibling element, centred panel). Simple; reuses the existing modal markup if it is `<dialog>` based. Scrim is a styled element rather than `::backdrop`.
  2. A `div role="dialog" aria-modal="true" aria-labelledby=...` overlay. `aria-modal="true"` tells assistive tech to treat the rest as inert, but browsers do not enforce it. Per the WAI-ARIA Authoring Practices "Dialog (Modal)" pattern, it is the author's job to supply focus management and inertness.
  3. The `:target` pattern (CSS-only open/close via a fragment id). It is useful for pure-CSS modals but unnecessary here, because the server already knows the dialog is open. It also breaks Back-button expectations and cannot carry validation errors. Not recommended.
- **Inert background without JS**: the `inert` attribute is HTML-only (MDN `inert`; Baseline widely available since 2023). Server-render `inert` on the page content wrapper (the sibling of the dialog) when the dialog is open. It needs no JS, removes the background from the tab order and the accessibility tree, and blocks clicks. This is the strongest no-JS substitute for modality. The dialog must **not** be inside the inert subtree, so render it as a sibling of the main content wrapper rather than inside it. Check how `server_modal_html` is positioned in the bulk path.
- **Initial focus**: use the `autofocus` attribute on the dialog's first sensible control (for `<dialog>`, the spec moves focus on open to the first `autofocus` element, else the first focusable). For a destructive confirmation, autofocus Cancel (APG recommendation) or the dialog heading with `tabindex="-1"`. `autofocus` does work on full page load without JS (verify per browser for non-`showModal` dialogs; test in Playwright by checking `document.activeElement`, which still works with JS disabled via a `page.evaluate`? No: evaluate is unavailable with JS off, see section 8, so use `to_be_focused()`, which is a Playwright locator assertion that reads the browser's state).
- **Landmark and labelling**: give the dialog `aria-labelledby` pointing at its heading and, for confirmations, `aria-describedby`. `role="alertdialog"` is the APG pattern for destructive confirmation. Do not duplicate `<main>`. Keep one `<main>`, and make the dialog a sibling with a labelled role.
- **Cancel as a link**: `<a href="{safe_next}">Cancel</a>`. This works in both modes. With JS on, htmx or Alpine can still handle closing without navigation, e.g. an `@click` that closes the dialog, but the `href` is the baseline. Close ("X") button should likewise be a link.
- **Escape key**: no JS means no Esc handler. This is acceptable provided Cancel is a visible link. Mention it as a known limitation.
- **Scroll lock**: `overflow: hidden` on `body` needs JS or `:has()`. A CSS-only option is `body:has(dialog[open]) { overflow: hidden }`. Optional.
- **Submit-button guard against double submission**: not possible without JS; the server must be idempotent (deleting an already-deleted record should redirect harmlessly, 404 handling).
- **Screen reader announcement on page load**: after a full page load, focus on the dialog (autofocus) is what announces it. Test with the accessibility tree snapshot (`aria_snapshot`).

## 5. CSRF for plain form posts

- Django CSRF docs: the project currently sets `X-CSRFToken` via `hx-headers` on `<body>`, which only covers htmx requests. A plain browser POST needs the token in the form: `{% csrf_token %}` inside every dialog `<form method="post">`. Audit every dialog template that is currently submitted through htmx only; any without `{% csrf_token %}` will 403 JS-off. (Likely candidate for a shared cotton component, so add it once.)
- CSRF cookie: Django sets it when `{% csrf_token %}` renders; cookie `SameSite=Lax` default is fine for same-site form posts.
- A GET must never change state. The trigger being a plain link to a GET URL is safe because the GET only renders a confirmation. The state change is the POST. This is the reason a confirmation step exists; do not turn a GET link into a direct action.
- Referrer/Origin checks apply with HTTPS (`CSRF_TRUSTED_ORIGINS`) unchanged.

## 6. Messages framework for success feedback

- Django messages docs: `messages.success(request, "...")` before the redirect. The message is stored in the cookie or session and shown on the next rendered page. That fits PRG perfectly and works JS-off.
- With JS on, if the existing flow replies with an htmx fragment or trigger, ensure the two paths do not both add a message and double up. Keep the success message generation in one place, in the view after a valid POST, regardless of mode.
- Make sure the base layout renders messages on the owning page (the panel framework page template), and that they have `role="status"` (or `alert` for errors) so they are announced after the redirect.
- Error feedback after failed validation is rendered inline in the dialog; do not use messages for it.

## 7. Recommended design (tied to this problem)

1. `modal-trigger.html` (cotton): render `<a href="{action_url}?next={page_url|urlencode}" hx-get="{action_url}?next=..." hx-target="#app-modal" ...>`, styled like the button. If a button look is needed use classes; a GET `<form method="get">` with a hidden `next` is the alternative when the trigger must be a real button, but a link is simpler and semantically a navigation.
2. Action view GET: if `request.htmx`, return the dialog fragment (as today). Otherwise render the owning page with `server_modal_html` (reuse the bulk path), `inert` on the page body wrapper, with `next` validated. Add `Vary: HX-Request`.
3. Action view POST: validate form. Valid: perform the action, `messages.success`, redirect to safe `next` (or the htmx equivalent when `request.htmx`). Invalid: htmx gets the fragment with 422; non-htmx gets the owning page with the dialog open and errors.
4. Shared helper for safe `next`, with unit tests for: absolute foreign URL, `//host`, `/\host`, `javascript:`, missing, empty, relative path with query string, URL with encoded `&`.
5. Hidden `next` in every dialog form (or in the form `action` query), and `{% csrf_token %}`.
6. Cancel and close: `<a href="{safe_next}">`.
7. Make the owning-page rendering capable of reading page state from `next` (filters/sort/page/tab) rather than from the action URL's own query string. Decide explicitly whether the owning page view is called with `next`'s query params (rebuild the request) or the action URL carries the same params as the owning page. The second is simpler (same-query-string convention), but the first better matches the stated answer ("used for both the page underneath and Cancel").
8. Accept the non-modal limitations (no Esc, no focus trap) while using `inert` and a labelled dialog to approximate modality.

## 8. Testing JS-off with Playwright

- Playwright Python: `browser.new_context(java_script_enabled=False)`. In pytest-playwright, override the `browser_context_args` fixture to return `{"java_script_enabled": False}` for a marked test or module. This is the documented option (Playwright docs, "BrowserContext options").
- With JS off, `page.evaluate`, `wait_for_function` and anything depending on injected scripts fail. Locator assertions (`expect(locator).to_be_visible()`, `to_be_focused()`, `to_have_attribute("open", "")`) and `click`/`fill` still work, since they run through the browser protocol rather than page scripts. Verify the project's Playwright helper fixtures (login, console error collectors) do not use `evaluate`.
- Test list for the spec:
  - Click a single-record trigger JS-off: URL changes to the action URL (`expect(page).to_have_url(...)`), the page underneath is visible, the dialog is visible with the expected heading.
  - State preserved: start from a filtered, sorted, page-2 list; after opening, the same rows are underneath; Cancel returns to the exact URL.
  - Submit success: lands on `next`, success message visible, data changed.
  - Submit validation error: dialog remains open, error visible, `next` preserved.
  - Open redirect: request with `next=https://evil.example/` falls back to the default; assert the redirect `Location`. Cover this as a Django client test (cheaper), not Playwright.
  - JS-on regression: the same trigger still opens the dialog in `#app-modal` without a full navigation (assert the URL stays on the list page, or a marker script variable persists).
  - Background inert: `expect(page.locator("main")).to_have_attribute("inert", "")`.
  - Place beside the bulk JS-off test in `panel_framework/tests/playwright/test_data_table_flow.py` and reuse its setup.
- Django `Client` tests: a request with `HTTP_HX_REQUEST="true"` returns the fragment; without it returns the full page containing the dialog; both with `Vary: HX-Request` present.
- Cheap guard: an HTML-level test that every `modal-trigger` render has an `href` (so no `hx-get`-only triggers return).

## 9. Risks and open questions to resolve in the spec

- `<dialog open>` versus the current modal markup. Check what `#app-modal` and `server_modal_html` already render, and whether Alpine or htmx scripts call `showModal()` on it. A server-rendered `open` dialog and a JS enhancement that calls `showModal()` on an already-open dialog throws `InvalidStateError`; guard with `if (!dialog.open)` or close then reopen.
- The same page being server-rendered with the dialog open then enhanced by JS on load: decide whether a JS-on direct GET (bookmark, middle-click, open in new tab) should show the server-rendered dialog as-is. It should, and it is a free benefit.
- Whether trigger buttons in table rows use `hx-vals`, `hx-include` or other state that the `href` cannot carry. Anything the htmx request sends in a header or body that the view relies on must also be reachable by the plain GET.
- Status code for JS-off validation failure (200 vs 422).
- Back-button behaviour after JS-off open: each open adds a history entry, which is acceptable.
- Large `next` values (long filter query strings) are fine in URLs but keep within server URL limits.

## Reference URLs

- htmx docs, progressive enhancement and boost: https://htmx.org/docs/#boosting and https://htmx.org/docs/#progressive_enhancement
- htmx request headers (`HX-Request`, `HX-Boosted`): https://htmx.org/reference/#request_headers
- htmx caching and history (Vary): https://htmx.org/docs/#caching
- htmx essay, "Hypermedia-driven applications / progressive enhancement": https://htmx.org/essays/
- django-htmx middleware (`request.htmx`): https://django-htmx.readthedocs.io/en/latest/middleware.html
- Django `url_has_allowed_host_and_scheme`: https://docs.djangoproject.com/en/stable/ref/utils/#django.utils.http.url_has_allowed_host_and_scheme
- Django `vary_on_headers` / `patch_vary_headers`: https://docs.djangoproject.com/en/stable/topics/cache/#using-vary-headers
- Django CSRF: https://docs.djangoproject.com/en/stable/howto/csrf/
- Django messages framework: https://docs.djangoproject.com/en/stable/ref/contrib/messages/
- Django tutorial part 4 (redirect after POST): https://docs.djangoproject.com/en/stable/intro/tutorial04/
- MDN `<dialog>`: https://developer.mozilla.org/en-US/docs/Web/HTML/Element/dialog
- MDN `inert`: https://developer.mozilla.org/en-US/docs/Web/HTML/Global_attributes/inert
- MDN HTTP redirections: https://developer.mozilla.org/en-US/docs/Web/HTTP/Redirections
- MDN 303 See Other: https://developer.mozilla.org/en-US/docs/Web/HTTP/Status/303
- WAI-ARIA APG, Dialog (Modal) pattern: https://www.w3.org/WAI/ARIA/apg/patterns/dialog-modal/
- WAI-ARIA APG, Alert and Message Dialogs: https://www.w3.org/WAI/ARIA/apg/patterns/alertdialog/
- OWASP Unvalidated Redirects and Forwards Cheat Sheet: https://cheatsheetseries.owasp.org/cheatsheets/Unvalidated_Redirects_and_Forwards_Cheat_Sheet.html
- Playwright Python, BrowserContext options (`java_script_enabled`): https://playwright.dev/python/docs/api/class-browser#browser-new-context
- Playwright Python, pytest plugin (`browser_context_args`): https://playwright.dev/python/docs/test-runners

status: ok
