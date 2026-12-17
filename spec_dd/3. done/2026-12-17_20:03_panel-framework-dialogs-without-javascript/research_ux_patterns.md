# Research: UX patterns for panel-framework dialogs with JavaScript off

Scope (from answers.md): `#app-modal` dialogs only (quick view out); opening AND submitting work without JS; the page underneath and Cancel keep the person's state (same-site-checked "came from" URL carried by the trigger).

## 1. House rules already in force (read first)

Sources: panel-framework `dialogs-and-quick-view` skill (`/home/sheena/workspace/software_factory/django-panel-framework.git/main/claude_plugins/panel-framework/skills/dialogs-and-quick-view/SKILL.md`) and FLS `claude_plugins/fls-dev/skills/panel-framework/SKILL.md`.

- "A confirmation is a modal in `#app-modal`, never a page of its own. Without JavaScript the confirmation URL renders the page it came from with the same modal chrome open over it, its Cancel a link back to that page." This settles overlay-vs-separate-page: **overlay over the originating page, same chrome**. Do not build a standalone dialog page.
- Dialog = three siblings `c-modal-header`, `c-modal-body`, `c-modal-footer`; shapes `confirm.html`, `message.html`, `form.html`. Footer renders its own Cancel (`cancel_href` exists already, which fits "Cancel is a link"). Footer Cancel never asks to discard; only the header X and Esc go through the dirty-form guard (a JS-only feature, so absent here).
- Confirm tone: deletes or irreversible (Delete, Remove, Restart course) = `error` variant; reversible flips (Deactivate/Reactivate) = `primary`. Deactivate copy says what changes and that it can be undone, never mentions deleting. Verbs come from the vocabulary skill.
- Validation: 422 re-render, dialog never closes, focus goes to `[data-error-summary]` else first `[aria-invalid="true"]`; confirm/message dialogs put `autofocus` on Cancel (`focus_cancel`); form dialogs on first field. `appModal` (JS) applies focus then strips `autofocus`; with JS off the attributes stay, so native autofocus does the job.
- Notices are `c-panel-callout` (error summary via `partials/error_summary.html`); a field's own error is `partials/field_error.html`.
- Success feedback: FLS uses an out-of-band toast from `partials/messages.html` (Django messages). A response carrying it gets no framework error message. JS-off success should therefore be a normal redirect with `messages.success(...)`, rendered by the same messages partial (verify it renders non-OOB on a full page load; if the toast is JS-timed, a no-JS fallback must stay visible, see 6).
- Existing invariants to respect: dialog structure rules, `loading_texts_ending_in_three_dots`, touch-target test (44px hit area, footer buttons no overlap), `assert_canvas_holds_only_boxes`.

## 2. Look and behaviour without JS

Facts: a `<dialog open>` set in markup renders as a non-modal dialog: no top layer, no `::backdrop`, no inert page, no focus trap, no Esc handling (those need `showModal()`). So the server-rendered no-JS dialog must fake the modal parts with markup and CSS:

- **Overlay, not new page** (house rule). Render the origin page then the dialog markup (`server_modal_html`, as the bulk path does) with `open`.
- **Fixed positioning, not document flow.** The POST/GET response loads scrolled to top (no scroll restoration for a new document), so a dialog positioned relative to the click is lost. Use `position: fixed` centred (or bottom-sheet on phone, per shared chrome) with a fixed full-screen scrim element that is a sibling before the dialog. Visible regardless of scroll position; no dependence on where the trigger was. Also lock background scroll with CSS only, e.g. `body:has(dialog[open][data-server-modal]) { overflow: hidden }`. Accept the person loses their scroll offset on the list underneath (limitation of no-JS; state in the spec as known, mitigated by short lists/pagination). Optional: a trigger URL `#row-id` fragment is not worth the complexity.
- **Background not interactive.** Put the `inert` HTML attribute on the page wrapper (everything except the dialog) server-side. `inert` is Baseline widely available (since 2023): blocks click, focus and hides from AT, which is exactly what `showModal()` does. Add `aria-modal="true"` on the dialog only because the background really is inert (APG: use it only when interaction outside is blocked and visually obscured). Scrim should be a plain `<a href=cancel_url>`-less div: NN/g/house skill says backdrop click closes only a fragment with no form; with JS off, make the scrim non-clickable (safer, avoids accidental loss of typed input). Decision for the spec author.
- **No Esc, no focus trap.** APG expects Tab to stay inside and Esc to close. Without JS neither is available; `inert` gives the trap (focus cannot reach the page, and wraps to browser chrome), and a visible Cancel/X link is the only close. APG says a visible close/cancel button is "strongly recommended in the tab sequence", so it is mandatory here, and first/last in tab order is acceptable.
- Role: `role="dialog"` with `aria-labelledby` pointing at the header title; for the destructive confirm shape consider `role="alertdialog"` (APG points there) with `aria-describedby` on the body when it is short single-paragraph text. Keep consistent with whatever `modal_host.html` sets so JS and no-JS dialogs read alike.
- **Same look.** Reuse the identical fragment templates so JS/no-JS look the same; only the host wrapper differs (static `<dialog open>` + scrim + inert page vs the JS host). Avoid a second dialog stylesheet; reuse `bottom-sheet` chrome so phones keep the rounded sheet.
- Page title: prefix `Error:` when re-rendered with errors (GOV.UK error summary guidance) so the reload announces the problem; otherwise keep the page title, optionally prefix the action name for AT users. Low cost.

## 3. Close (X) as a link

- The header close control is a `c-panel-close-button`; with JS it calls `requestClose()`. For no-JS render it as `<a href="{{ cancel_url }}" aria-label="Close">` styled as the same icon button (same `aria-label="Close"`, same size, 44px target). With JS present, `hx`/Alpine behaviour layers on; the link `href` is the fallback (progressive enhancement, same pattern the idea wants for triggers).
- X and footer Cancel point at the **same** URL (the origin page with its state). No discard prompt for no-JS: the dialog is a fresh page, the server holds nothing, Cancel simply navigates. A form dialog with typed text loses it on Cancel; accept (no JS = no dirty guard); say so in the spec.
- Cancel should be a plain GET link (not a form button) so back/forward and middle-click work; use a normal navigation, not `replace`, unless history pollution is a problem (see 7).

## 4. Focus landing

- On a full page reload the browser starts at the document top; with no JS nothing moves focus into the dialog. Per MDN, `autofocus` "takes effect when that container is shown" for dialogs and on page load otherwise; a static `<dialog open>` is shown at parse. Behaviour of `autofocus` inside a parser-opened `<dialog>` varies; **verify in Playwright (chromium + the browsers FLS supports)** rather than assume. MDN also notes a URL fragment targeting an element beats `autofocus`.
- Recommended order (matches house rule and APG):
  1. Confirm/message dialog: `autofocus` on Cancel (least destructive; APG: "focus the least destructive option"). Already `focus_cancel`.
  2. Form dialog on first load: `autofocus` on first field (house rule). MDN warns: autofocus can scroll the page, pop the on-screen keyboard on touch and teleports screen-reader users without context. Mitigation: dialog is fixed so scroll side effect is harmless; context comes from `aria-labelledby`/`role=dialog` announcement. Accept.
  3. Re-render with errors: focus `[data-error-summary]` (give it `tabindex="-1"` and `autofocus`) else first `aria-invalid` field. Without `appModal`, nothing else performs this, so the template itself must carry `autofocus` on the error summary when errors exist. Only one `autofocus` per dialog (MDN: first focusable wins), so the template logic must be exclusive: error summary if errors, else Cancel/first field.
- Fallback if autofocus proves unreliable: make the dialog heading focus target via URL fragment `#modal-title` (heading `tabindex="-1"`) on the form action/redirect URL; fragment scrolls/focuses the title. Skip links: not needed, since the background is `inert`; the dialog is the only reachable content, so the first Tab lands in it. If `inert` is not used, add a skip link "Skip to dialog" as first element, but `inert` is the cleaner answer.
- On close (Cancel link), the JS host returns focus to the trigger. No-JS cannot; the navigation reloads at top and focus starts at document start. Mitigate by letting the Cancel URL include a fragment of the trigger's row id when one exists (cheap, optional); otherwise note as accepted loss. APG's "return focus to opener" cannot be met without JS.

## 5. Validation errors in the re-rendered dialog

- JS-off POST with invalid input: respond with the **origin page with the dialog open and errors in it** (answers.md). Status 422 is the house convention for htmx; for a plain browser POST a 422 with a full HTML body is displayed normally by browsers, so keep 422 for consistency (check test client expectations).
- Error summary at the top of the dialog body, above the fields (GOV.UK: top of main container, heading "There is a problem", each entry links to the field with the same wording as the inline error; for radios/checkbox groups link the first option; multi-field links the first erroring field). Reuse `partials/error_summary.html` (house) and field errors via `partials/field_error.html`. Entry links `#id_field` work without JS, and fragment focus is native.
- Preserve the user's typed values (bound form); never clear on error (house: picker keeps typed value). File inputs cannot be preserved; tell the user via the field error.
- The dialog never closes on error (house rule) and the page underneath stays as the origin page with the same state (use the carried origin URL for rendering the list).
- CSRF/permission failures: render the `message.html` shape in the same overlay, with Close as a link.

## 6. Success feedback

- Post/Redirect/Get: on success, `302` to the origin URL (with its filters/sort/page/tab) and `messages.success(request, ...)`. A refresh must never re-submit. Same-site check on the `next` value is mandatory (`url_has_allowed_host_and_scheme`, `require_https` as appropriate); on failure fall back to the action's default page, not an error.
- Messages: house toast (`partials/messages.html`) is out-of-band for htmx; on a full page load Django renders messages inline. GOV.UK/NN/g-style rule: the confirmation must be perceivable without JS and not auto-dismiss with only a JS timer; if the toast is JS-dismissed, no-JS leaves it visible (acceptable, or dismissible with a link). Announce via `role="status"` so a full page load announces it. Verify in the no-JS Playwright test that the success message text is visible after redirect.
- JS path unchanged: 204 + `closeModal` event as today; only the non-htmx POST path redirects. Detect with `request.htmx` false, not by user agent.

## 7. Preserving list state

- The trigger carries the **page it came from** (query string includes filters, sort, page, tab); recommend `?next=<same-site URL>` (or the existing name the bulk path uses) on the trigger link, for both the page rendered underneath and Cancel/X/success redirect. Carry it as a hidden field in the dialog's POST (form actions keep the URL clean) as well as in the link.
- Tabs: if tab state is in the path or query, it is carried by the URL; if it is Alpine-only state it is not recoverable without JS; check how panel tabs are routed.
- Validate `next`: same-host only; reject protocol-relative `//evil`, backslashes, `javascript:`; cap length; fall back to the action's own page. Also reject a `next` that points back at the dialog URL itself (loop).
- Browser history: GET-opening the dialog adds a history entry; Back then closes the dialog (a decent natural behaviour, matches "Back never reopens" only if the JS host's rule is not required without JS). POST success redirect replaces the dialog entry's effect; after success Back goes to the dialog URL, which re-opens a confirm for an already-done action (e.g. a deleted record 404s or shows "unavailable"). Handle by rendering the `message.html` "unavailable" shape when the record is gone, rather than a bare 404. Consider `Cache-Control: no-store` on the dialog GET response.

## 8. Destructive confirm tone (no JS)

- NN/g: interrupt "when an action may have destructive, irreversible consequences"; keep modals for justified interruptions; show form errors next to the fields, not in a second modal. Reversible actions (Deactivate) are acceptable as a simple confirm, consistent with house `primary` tone, but there is no case to add extra interruptions beyond what the JS dialog already shows.
- Confirm shape: title states the action and object ("Remove profile picture?"); body states consequence and whether it can be undone; primary button names the verb ("Remove picture", not "OK"/"Yes"); `error` variant for irreversible; Cancel at left, confirm at right, focus on Cancel. Same copy and order as with JS, so there is one set of strings.
- Do not add type-to-confirm or typed phrases for no-JS; not in house rules (do not build unrequested features).
- Double-submit: without JS there is no `hx-disabled-elt`; the PRG pattern makes a double POST harmless for idempotent actions; make sure the actions tolerate a repeated POST (second one finds the record gone and returns the "unavailable" shape, not a 500).

## 9. Trigger pattern (how it opens)

- `modal-trigger.html`: render as `<a href="{{ action_url }}?next={{ origin }}" hx-get="..." hx-target="#app-modal-body" ...>` (or `<form method="get">` with a button when the trigger is a button-like control, e.g. inside a dropdown menu `role="menuitem"`, where a link role is wrong). A link navigates (GET), is safe, can be opened in new tab; htmx intercepts when JS runs. For a button-styled link keep the visual `c-button` styling (`c-button` may need an `href` mode; FLS already uses `<c-button variant="link">`; check for an `href` prop).
- Non-htmx GET of the action URL renders the origin page + overlay; htmx GET (`HX-Request`) still returns the fragment; `Vary: HX-Request` on those responses so caches do not mix them.
- Dropdown triggers (dropdown menus open with Alpine) will not open with JS off: the menu items inside a closed menu are unreachable. Confirm the educator triggers listed (staff/membership actions, "More" menu) are not hidden inside JS-only dropdowns when JS is off; if so a no-JS fallback (`<details>`) is a separate decision to flag.

## 10. Test recommendations (JS-off Playwright test beside the bulk one)

- `browser.new_context(java_script_enabled=False)`. Assert: trigger link `href` present; click opens page with `dialog[open]`, heading visible, page wrapper `inert`, Cancel link href equals origin URL including query; click Cancel returns to origin with filters/sort preserved; submit valid -> redirected to origin with success message visible; submit invalid -> 422 page with dialog open, error summary visible, typed value retained; assert `document.activeElement` (or `:focus`) per section 4 (needs JS-enabled evaluate; use `page.evaluate` is JS from the driver, works even with page JS disabled? It does in Playwright, since evaluate runs in the page world regardless of the page-script setting; confirm).
- Touch-target test must also cover the static dialog on a phone viewport (fixed dialog, footer buttons >= 44px).
- Add a unit test for `next` validation (open-redirect cases).

## 11. Recommendations summary

1. Overlay on the origin page via existing `server_modal_html`; fixed-position dialog + fixed scrim + `inert` page + CSS scroll lock; `aria-modal` only because inert.
2. Header X and footer Cancel are the same `<a href>` to the carried, validated origin URL; no discard guard.
3. One `autofocus` per render: error summary > form first field > Cancel (confirm). Verify in browser; fall back to fragment-focused heading.
4. Success = PRG redirect to origin URL with a visible Django message; failure = same overlay with error summary + inline errors, typed values kept, 422.
5. State carried by one validated `next`-style parameter used for underneath-page, Cancel, X and success redirect.
6. Same copy and tone as the JS dialog (error for irreversible, primary for reversible, focus Cancel); no extra confirmation mechanics.
7. Known/accepted limitations to record in the spec: no Esc, no scroll-position or focus-return, typed input lost on Cancel, JS-only dropdowns may hide triggers.

## Sources

- W3C ARIA APG Modal Dialog pattern: https://www.w3.org/WAI/ARIA/apg/patterns/dialog-modal/
- MDN `autofocus`: https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Global_attributes/autofocus
- NN/g, Modal & Nonmodal Dialogs: https://www.nngroup.com/articles/modal-nonmodal-dialog/
- GOV.UK Design System, Error summary: https://design-system.service.gov.uk/components/error-summary/
- Claims about `<dialog open>` being non-modal without `showModal()`, `inert` baseline support, and 422 rendering in browsers are from general platform knowledge (MDN `<dialog>`, `inert`), not re-fetched in this run; verify in the browser test.

status: ok
