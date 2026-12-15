# Research: known complaints about modal dialogs and no-JS fallbacks in server-rendered + HTMX apps

Evidence level: the web sources below cover caching/Vary, open redirects and dialog accessibility. The other items (PRG, double submit, filter loss, middle-click) are standard, well-known web behaviour. I did not find a specific source for them in this pass, so they are marked "general knowledge". Each row ends with what the spec should require.

## 1. Trigger silently does nothing without JS
- Complaint: `hx-get` on a `<button>` with no `href` or `action` is dead markup when JS fails, is blocked, or has not loaded yet. This is the current `modal-trigger.html` bug. General knowledge. Progressive enhancement is the htmx-recommended approach: a real link/form with `hx-*` layered on top.
- Spec should require: the trigger is an `<a href=action_url>` or a GET `<form>`, and `hx-get` is added on top. The same element works with JS on and off. Cover every trigger in the idea's list, not only `modal-trigger.html`. Check for other templates that hand-roll `hx-get` onto `#app-modal`.

## 2. Losing filters, sort, page and tab after open, cancel or submit
- Complaint: a non-JS dialog is a full page navigation. The page underneath is rebuilt from the dialog URL, which does not carry the list query string. Cancel then goes to a bare list (page 1, filters cleared). The same happens after a successful POST redirect. General knowledge.
- Spec should require (matches answers.md Q3): the trigger carries the originating page URL, and that URL is used for both the page rendered underneath and Cancel and the post-submit redirect. Test with a filtered, sorted, page-2 list and a non-default tab.

## 3. Landing at page top after reload or redirect
- Complaint: a full-page response resets scroll to the top. The person loses their place in a long list or outline. General knowledge.
- Spec should require: at minimum, redirect or Cancel back to the originating URL, with a fragment anchor to the triggering row/record where one is cheap (`#row-<pk>`). State plainly whether scroll restoration is required or out of scope. Do not promise pixel-exact scroll.

## 4. Double submission on a plain POST
- Complaint: without JS there is no `hx-disabled-elt` or button disabling. An impatient double click sends two POSTs, which gives a duplicate side effect or a second "already deleted" error page. General knowledge.
- Spec should require: confirm actions are idempotent, or the second submit is handled gracefully (for example, a 404 or "already done" redirects back with a message). Post-redirect-get on success. Optionally a tiny `onsubmit` guard as an enhancement only.

## 5. Back button after PRG with an open dialog URL
- Complaint: if the dialog is a GET URL, the history holds `list -> dialog URL`. After submit and redirect, Back returns to the dialog URL, which shows the dialog open again, possibly for a record that no longer exists (404). With HTMX enabled and `hx-push-url`, history entries can also hold a fragment. General knowledge.
- Spec should require: successful POST answers 302/303 to the page URL, not a render. The redirect replaces the dialog entry only if the server does so, so say plainly that Back may reopen the dialog. The dialog GET for a missing or no-longer-permitted record must degrade to a clean 404 or to the page with a message. Do not `hx-push-url` the dialog URL on the JS path unless that is a deliberate decision.
- On a validation error (answers.md Q1), re-render at the POST URL with status 422 (project HTMX convention) or 200. A reload then triggers the browser's "resubmit form?" prompt, so state this as a known limit.

## 6. Bookmarking or sharing a dialog URL
- Complaint: the action URL is now a first-class page. Someone bookmarks or shares it. Opened cold, it needs the page-underneath context, authentication and permissions. Without the "came from" URL it has no state to restore. General knowledge.
- Spec should require: a dialog URL opened with no originating URL falls back to a sensible default page (the record's parent list or detail view). It re-checks permission and 404s or 403s like the HTMX path. It is not indexable (`noindex`), and a logged-out visitor goes to login and then back.

## 7. Open redirect through `next` or the origin URL parameter
- Complaint: custom views that read `next` and call `HttpResponseRedirect` on the raw value are the classic CWE-601 open redirect. A phishing link such as `/action/?next=https://evil` then redirects after submit. Django's login view validates, but custom views do not get that for free.
- Mitigation: `url_has_allowed_host_and_scheme(url, allowed_hosts={request.get_host()}, require_https=request.is_secure())`, with a safe fallback when the check fails. The check does not make the URL "safe" in general, so also apply `iri_to_uri` on the path.
- Spec should require (matches answers.md Q3, "same-site-checked"): one shared helper validates the origin URL for all three uses (underneath page, Cancel, post-submit redirect). Reject an off-site, scheme-relative (`//evil`) or `javascript:` URL and fall back to the default. Tests for each bad value. Do not echo the URL into the page unescaped.
- Sources: https://forum.djangoproject.com/t/why-is-the-use-of-url-has-allowed-host-and-scheme-discouraged/35314 , https://codeql.github.com/codeql-query-help/python/py-url-redirection , https://www.stackhawk.com/blog/django-open-redirect-guide-examples-and-prevention

## 8. HTMX returning a full page, or a fragment shown as a bare page (caching, back/forward)
- Complaint: one URL returns a fragment to htmx and a full page to a normal navigation (here: the action URL, dialog fragment versus page with dialog). Without `Vary: HX-Request`, the browser or a proxy caches the fragment under the URL. Back, a reload or a new-tab open then shows the bare fragment with no layout. The reverse also happens (a full page swapped into `#app-modal`). The community thread describes Back reusing the partial that was fetched with `HX-Request: true`.
- The htmx docs say to key the cache on URL plus the `HX-Request` header. django-htmx recommends `vary_on_headers("HX-Request")`. htmx history restore on a cache miss re-requests the URL with `HX-History-Restore-Request: true` and needs a full page. (htmx 4 doc phrasing; check the pinned htmx 2.x for the same header.)
- Spec should require: `Vary: HX-Request` on every action-URL response, success and error. A history-restore request (`HX-History-Restore-Request`) always gets the full page. Tests: a plain GET returns the full page, an HTMX GET returns the fragment, and the Vary header is present on both. Also a Playwright back/forward check.
- Sources: https://four.htmx.org/docs/security/caching , https://redlib.hackliberty.org/r/htmx/comments/1kk65ig/htmx_current_url_and_partial_refresh_problem/mtb0amn/?context=3 , https://django-htmx.readthedocs.io/en/stable/middleware.html , https://four.htmx.org/reference/attributes/hx-history-elt , https://github.com/bigskysoftware/htmx/discussions/919

## 9. Screen-reader issues, especially with a server-rendered or non-modal dialog
- Complaint: with JS off there is no `showModal()`, so the dialog is a non-modal element in the DOM. Focus is not moved into it, the page behind stays reachable by the virtual cursor, and screen readers may not announce it. `aria-modal="false"` is unreliable across browser/AT pairs. Screen-reader focus can stay on the invoking element. Focus is lost on close.
- Spec should require: render the dialog with `role="dialog"`, `aria-labelledby` and `aria-describedby`. Put it early in the DOM after the main heading or use `autofocus` on the first control or heading (`tabindex="-1"`). Mark the page underneath `inert` where supported, or state that it is not inert. Cancel as a real link so focus lands back on the page. Add a visible heading. State a manual NVDA/VoiceOver check as out of automated scope. Do not claim modal semantics the no-JS render cannot deliver.
- Sources: https://www.tpgi.com/the-current-state-of-modal-dialog-accessibility , https://adrianroselli.com/2020/10/dialog-focus-in-screen-readers.html , https://developer.mozilla.org/en-US/docs/Web/Accessibility/ARIA/Roles/dialog_role , https://www.w3.org/WAI/ARIA/apg/patterns/dialog-modal/examples/dialog

## 10. Middle-click and open-in-new-tab on the trigger
- Complaint: a `<button hx-get>` cannot be opened in a new tab or copied as a link. The user middle-clicks and gets nothing. After the fix to a real link, the new-tab load must produce a complete page, not a fragment. If `hx-get` is on an `<a href>`, htmx intercepts plain left clicks only. Modifier-key clicks (ctrl/cmd/middle) go to the browser's native handling. General knowledge. htmx's default for `<a>` with `hx-get` calls `preventDefault` on the click, so check its modifier-key handling in the pinned version.
- Spec should require: the trigger is a real `<a href>`, and a modifier-key click or middle-click opens the full page-with-dialog (ties to #8 and #6). Add a Playwright test with ctrl-click or `context.expect_page`.

## Cross-cutting requirements to carry into the spec
1. One shared origin-URL validator (same-site check, fallback).
2. `Vary: HX-Request` plus full page on history restore.
3. POST success is a redirect, with a status code chosen for validation errors.
4. Idempotent or tolerant confirm actions.
5. A JS-off test for a single-record dialog, covering open, cancel, submit, validation error, and state kept (filters/page).
6. The a11y attributes listed in #9 on the non-JS dialog.

status: ok
