# Research: reference implementations of no-JS server-rendered dialogs

Note: written from knowledge of these systems, not live-fetched in this run. URLs are the canonical docs; treat details as "verify before quoting".

## Summary table: how each picks the page underneath, carries the return URL, validates it

| System | No-JS dialog? | Page underneath | Return URL | Validation of return URL |
|---|---|---|---|---|
| GOV.UK Design System | No modals; full "confirm" page | None (separate page) | Back/Cancel link to the previous page, server-known | Not user-supplied; fixed link |
| Rails Turbo Frames modal | Link to a real URL; frame request gets only the frame, full request gets a full page | Usually none: the full-page fallback is a standalone page (a "modal page") | Often `redirect_back fallback_location:` (Referer) or `params[:return_to]` | `redirect_back_or_to` (Rails 7+) rejects other hosts by default (`allow_other_host: false`) |
| Laravel Livewire / Inertia | Inertia modals (inertiaui/modal, momentum-modal): the modal URL is a real route; a direct visit renders the page with the modal as a component over a "base" page | Explicit base URL (`baseURL`, or the Referer), resolved server-side | The base URL, kept in the session or Referer | Same-origin check on the base URL (momentum-modal uses `Referer` and falls back to a configured route) |
| Phoenix LiveView | Live navigation; modal is a `live_action` route (`/posts/:id/edit`). Dead render (first HTTP load) renders the index page with the modal open | The same LiveView with a different `live_action`; the parent is the route | `patch={~p"/posts"}` fixed in the template | None needed; route paths are server-defined |
| django-htmx examples | Pattern: view checks `request.htmx`; non-htmx returns the full template extending the base | Per project | `next` param | `url_has_allowed_host_and_scheme` |
| Django admin delete | Full confirmation page (`delete_confirmation.html`), no JS needed | A separate page, not an overlay | `_changelist_filters` query param holds the urlencoded changelist query string; also `_popup`, `_to_field` | `preserved_filters` is rebuilt server-side from the param. Admin only re-appends it to its own URLs (`add_preserved_filters`). Redirects use admin-built URLs, not a raw `next` |
| Wagtail admin | Modals are JS (Bootstrap-style modal loading HTML via AJAX), but every modal action has a full-page twin (delete = `/delete/` confirmation page) | Full-page twin has none | `next` param on links | Uses `url_has_allowed_host_and_scheme` via `get_valid_next_url_from_request` |
| GitHub | `<details>` + `<details-dialog>`: the summary toggles with no JS, and the dialog is an element already in the page. Destructive actions are server pages or POST forms | The current page, since the dialog is inline markup | Not needed: forms POST then redirect. Validation errors usually flash and redirect | n/a |

## Details

### GOV.UK
- Design System guidance advises avoiding modal dialogs: they trap focus, are hard for assistive tech and break on small screens or zoom, and they hide the page's context. Source: the GOV.UK Frontend and Design System discussions on modals. The Service Manual's "Confirm" / "Are you sure?" pattern is a separate page with a heading phrased as a question, a warning, a red/danger primary button and a "Cancel" link back (the "Check answers" and "Confirmation page" patterns are related).
- Cancel is a plain link to the originating page. There is no overlay and no state-in-dialog problem. Errors use the error summary at the top of the page, with the page re-rendered at 422 or 200.
- Lesson: the progressive baseline is a real URL showing a confirmation; the overlay is optional enhancement. Our spec asks for the overlay over the page without JS, which is more than GOV.UK does. The `<dialog open>` element and CSS suffice.

### Rails Hotwire / Turbo
- Pattern: `<a href="/items/1/edit" data-turbo-frame="modal">`. The server renders the full layout, and Turbo extracts `<turbo-frame id="modal">` for frame requests. Without JS the link navigates to a full page. The full-page fallback usually does not show the originating page behind it. Some write-ups (Hotwire "modal" with `turbo_frame_request?` and `layout: false`) render the index with the modal inline. A frame request is detected by the `Turbo-Frame` header.
- Return: `redirect_back_or_to(fallback)` uses the Referer. Safe by default: Rails 7 `allow_other_host: false`. Errors render `status: :unprocessable_entity` (422), required by Turbo, the same as our HTMX 422 convention.
- Lesson: the same URL serves fragment (htmx/turbo header) and full page (no header). Checking the request header to branch is standard. Our idea matches this (`request.htmx`).
- Docs: https://turbo.hotwired.dev/handbook/frames and https://api.rubyonrails.org/classes/ActionController/Redirecting.html

### Inertia (Laravel) modals
- inertiaui/modal and momentum-modal: the modal is a route. A direct or no-JS hit to the modal URL renders the "base" page behind it. The base is taken from the Referer, or an explicit `baseURL`, or a route default. This is the closest analogue to the idea: "render the page the action belongs to with the dialog open". Livewire (wire:navigate and modal packages such as wire-elements/modal) is JS-only, with no no-JS support.
- Lesson: the base page can't be reliably guessed from the Referer alone (stripped by privacy settings, absent on direct links). A fallback route is required. An explicit param is more robust.
- Docs: https://inertiaui.com/inertia-modal/docs , https://github.com/emargareten/inertia-modal

### Phoenix LiveView
- Modal is a route with a `live_action` (`:edit`) inside the index LiveView. The first HTTP dead render renders index plus the modal open. The close button is `<.link patch={~p"/items"}>`, a plain link and so works without JS for the dead render. The page underneath is always the index. State such as filters travels in the query string of the route itself (`handle_params`).
- Lesson: the page underneath is fixed per action (the action's parent) and the state lives in the URL query string. This matches choosing "the page the action belongs to" and carrying its query string.
- Docs: https://hexdocs.pm/phoenix_live_view/live-navigation.html and `mix phx.gen.live` modal output.

### django-htmx
- The `request.htmx` middleware attribute lets one view render a partial or a full page. Documented examples use `{% if request.htmx %}` base template switching. Docs: https://django-htmx.readthedocs.io/en/latest/ and https://htmx.org/essays/progressive-enhancement/ (hx-boost, `href` on anchors with `hx-get`, so the link works unenhanced).
- The htmx docs recommend this layering: real `href`, `hx-get` on top, `hx-push-url`. For the no-JS form, `<form method="post" action=...>` with `hx-post` layered on top.

### Django admin
- `delete_confirmation.html` is a whole page with a `<form method="post">`, a "Yes, I'm sure" submit, and a "No, take me back" link (`javascript:history.back()` in older versions; the modern template uses `<a href="{% url ... %}">` in newer ones, which varies by version).
- `_changelist_filters`: `ModelAdmin.get_preserved_filters(request)` reads `request.GET["_changelist_filters"]` (or builds one from the changelist's own query on `changelist_view` pages), and `add_preserved_filters(context, url)` appends it to the target URL as `?_changelist_filters=<urlencoded>`. After a POST, `response_delete` redirects to the changelist with the filters merged back. `_popup=1` marks popup mode (related-object lookup windows), which swaps the base template and uses `popup_response.html`. The return URL is never a free-form `next`. Only the query string for the admin's own changelist is carried, and the path is built server-side. This avoids open redirects by construction.
- Code: `django/contrib/admin/options.py` (`get_preserved_filters`), `django/contrib/admin/templatetags/admin_urls.py` (`add_preserved_filters`). Docs: https://docs.djangoproject.com/en/stable/ref/contrib/admin/ and https://github.com/django/django/blob/main/django/contrib/admin/options.py
- Lesson: the cleanest approach is to carry only the query string, with the path derived on the server. That is weaker than our answer ("trigger carries a same-site-checked URL of the page it came from"), but safer. A hybrid is possible: carry the full URL, but validate with `url_has_allowed_host_and_scheme(url, allowed_hosts={request.get_host()}, require_https=request.is_secure())`, and reduce to path plus query.

### Wagtail
- Modal views (e.g. page-chooser, delete) open via JS from AJAX HTML. The delete action also has a full URL `/admin/pages/<id>/delete/` that renders as a full page with a confirmation form and a `next` param (`get_valid_next_url_from_request`, which calls `url_has_allowed_host_and_scheme`) that is used after POST and for the Cancel link. Docs: https://docs.wagtail.org/en/stable/extending/generic_views.html
- Lesson: this is the "full-page twin": a separate non-overlay page is the no-JS fallback. A `next` is validated by Django's own helper.

### GitHub
- Dialogs use `<details class="details-reset"><summary>...</summary><details-dialog>...</details-dialog></details>`. The browser toggles the open state natively, so no JS is needed for open/close. The form inside POSTs normally. The trade-off is that the dialog's content must already be in the page (per record). It is unsuitable when the dialog content needs a server round trip (our case). Docs: https://primer.style/components/dialog (older `details-dialog` element: https://github.com/github/details-dialog-element).
- Lesson: this gives the "page underneath" for free but costs HTML weight per row. We should not copy it.

## Cross-cutting findings

1. Layering: real `href` / `action` first, then `hx-get` / `hx-post`, with the same URL serving both through a header check (htmx: `HX-Request`; turbo: `Turbo-Frame`).
2. Page underneath: either fixed by the route (LiveView, admin changelist) or from an explicit param (`next` / `_changelist_filters`) with a fallback. Referer alone is unreliable.
3. Return URL validation: always `url_has_allowed_host_and_scheme` (Django, Wagtail) or `allow_other_host: false` (Rails). Admin avoids the issue by carrying only the query string.
4. Error rendering: re-render at 422 (Turbo requirement, htmx convention) with the same return URL preserved in a hidden field in the dialog's form, otherwise it is lost after a failed POST.
5. Cancel is a plain `<a href>` to the return URL (GOV.UK, LiveView `patch`, Wagtail `next`).
6. Success: redirect (PRG) to the return URL. HTMX path keeps the existing swap or `HX-Redirect` behaviour.

## What applies here

- Use `<a href="{action_url}?next={return_url}" hx-get=... hx-target="#app-modal">` in `modal-trigger.html`. For action URLs that are POST-only or need a form, a GET form is not needed, since a link works.
- Non-htmx GET on an action URL: resolve the page underneath from `next`. Validate it with `url_has_allowed_host_and_scheme`, reduce it to path plus query, and resolve it to its view, then render that page with `server_modal_html` set. This reuses the bulk path, and it matches the Inertia and LiveView behaviour. If `next` is missing or invalid, fall back to the action's parent page (as LiveView does), or the Referer (Rails) as a second option, so a direct link still works.
- The dialog form carries `next` as a hidden field. After a successful plain POST, redirect (PRG) to `next`. On a validation error, re-render the page with the dialog open, at 422 or 200, with the errors and `next` still present. HTMX requests keep the current fragment behaviour.
- Cancel is `<a href="{next}">`, with `hx` close layered on top. State (filters, sort, page, tab) lives in the query string of `next`, as in admin's `_changelist_filters`.
- Prefer the page-plus-query-string-only form from admin (strip scheme and host) to limit open-redirect risk further.
- Do not copy GitHub's `<details>` approach (per-row markup), nor GOV.UK's "no overlay", since the skill requires an overlay.
- Browser test: JS-off Playwright (`java_script_enabled=False`) opening a single-record dialog by link, submitting a validation error and seeing the dialog still open, then Cancel returning with filters kept.

## References
- https://design-system.service.gov.uk/ and https://www.gov.uk/service-manual/design/confirmation-pages
- https://turbo.hotwired.dev/handbook/frames
- https://api.rubyonrails.org/classes/ActionController/Redirecting.html
- https://inertiaui.com/inertia-modal/docs
- https://hexdocs.pm/phoenix_live_view/live-navigation.html
- https://django-htmx.readthedocs.io/en/latest/
- https://htmx.org/essays/progressive-enhancement/
- https://docs.djangoproject.com/en/stable/ref/contrib/admin/
- https://github.com/django/django/blob/main/django/contrib/admin/options.py
- https://docs.djangoproject.com/en/stable/ref/utils/#django.utils.http.url_has_allowed_host_and_scheme
- https://docs.wagtail.org/en/stable/extending/generic_views.html
- https://github.com/github/details-dialog-element

status: ok
