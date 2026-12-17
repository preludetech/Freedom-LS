# Research: codebase (panel-framework-dialogs-without-javascript)

Correction to the idea: nothing lives in `freedom_ls/panel_framework/`. The framework is the `django-panel-framework` package (pinned `v0.16.0` in `pyproject.toml`). Source: `/home/sheena/workspace/software_factory/django-panel-framework.git/main/panel_framework/`. The installed copy is identical in layout. `.claude/xpkg/config.md` has an empty `Link worktree:`, so the package change needs a paired package worktree per `Skill(xpkg:extracted-packages)`. A package release and an FLS pin bump follow. Almost all the work is in the package; FLS changes are small, plus its own bespoke dialog templates (see section 6).

Paths below are relative to `panel_framework/` in the package unless they start with `freedom_ls/`.

## 1. Triggers that open `#app-modal`

One component is the bottleneck. `templates/cotton/modal-trigger.html` takes `<c-vars url label variant="primary" aria_label size class />`. It renders `<c-panel-button ... hx-get="{{ url }}" hx-target="#app-modal-body" hx-swap="innerHTML" hx-disabled-elt="this" aria-haspopup="dialog" :attrs="attrs">`.

- `templates/cotton/panel-button.html` renders `<a href>` when `href` is set and `<button type=...>` otherwise. It spreads `{{ attrs }}`.
- So the JS-off fix is a one-line change in `modal-trigger.html`: pass `href=` (link form), or render a GET `<form>`.
- Giving `href` makes the element an `<a>`. `hx-get` on an `<a>` still works, and htmx cancels the default navigation.
- `hx-disabled-elt="this"` and `aria-haspopup` stay valid.

Every wrapper delegates to it, so they all inherit the fix:

- `cotton/panel-button-dialog.html`: when `url` is given it renders `<c-modal-trigger size="">`.
- `cotton/panel-button-footer.html`: same, `size="small"`.
- `cotton/panel-button-header.html`: same, `size="small"`.
- `cotton/panel-button-table-cell.html`: has three branches:
  - `url` + `post` → `<c-panel-button hx-post hx-swap="none">`. This is the `PostOnClickAction` button. It is not a dialog and is out of scope, but its JS-off behaviour is also broken: a `<button>` with no form does nothing.
  - `url` → `<c-modal-trigger>`.
  - Otherwise a plain button.
- `partials/modal_trigger.html` is `ModalPanelAction.trigger_template_name`. It is one line: `<c-modal-trigger url="{{ action_url }}" label variant size="small" />`.
- `partials/action_button.html` is the `PanelAction` default trigger. It is a bare `<c-panel-button>` with no `url`, used for non-modal actions.
- `partials/editable_list_add_trigger.html` and `partials/editable_list_entry_triggers.html` use `<c-modal-trigger>` with `data-editable-list-action` hooks. They are `EditableList*Action` dialogs in `#app-modal`, so they inherit the fix.
- `scope_landing.html` has `<c-modal-trigger url="{{ main.create_url }}">`. It opens `scope_create_view`, which is not an action. Out of the listed scope but it shares the component. It renders `modal/form.html` and returns `HX-Redirect`/`navigation_response`.
- Triggers by hand in FLS that are not `c-modal-trigger`:
  - `freedom_ls/educator_interface/templates/educator_interface/modal/add_learner_result.html:15`: `<c-panel-button-dialog hx-get=... hx-target="#app-modal-body">` ("Add another"). This is inside a dialog. It has no `url`, so it is a plain button.
  - `.../partials/preview_stepping_footer.html:9,16`: Previous/Next as `hx-get` buttons inside the stepping footer of the course-outline preview. These are not `href`s, so stepping is dead with JS off.
  - `.../panels/learner_other_conversations.html:14`: row `hx-get` to `view_conversation`.
  - `freedom_ls/messaging_policy/.../registration_messaging_settings.html`: an `hx-post` form in a dialog.
- `quick-view-trigger.html` is out of scope.

How actions render their trigger: `{% render_action action ctx %}` (`templatetags/panel_tags.py`) renders `action.trigger_template_name` with `action.get_trigger_context(ctx)`. The context is `{label, variant, action_url}`. Callers are `_panel_base.html` (header and footer), `views/_instance_header.html` and `views/_list_view_base.html`.

- `ctx.request` is available in `render_action`, so a return-URL value can be added there or in `get_trigger_context`.
- Per-row triggers are written in host templates as `<c-panel-button-table-cell url="{{ row_action_urls.x }}?param={{ pk }}">`. The URL already carries a query string, so the return URL must be appended with `&`, not `?`. A cotton component or tag must do this centrally, otherwise ~25 FLS call sites each need editing.
- `row_action_urls` is built from `PanelAction.get_action_url(ctx)`, which is `{ctx.base_url}/__actions/{action_name}`.

Package tests and fixtures that will move when the trigger markup changes:
- `tests/components/test_modal_trigger.py`
- `tests/components/test_panel_button_wrappers.py`
- `tests/fixtures/shell_document.html:183`, which has the golden `hx-get ... hx-disabled-elt="this" aria-haspopup="dialog"` trigger markup.
- `tests/invariants/test_templates.py` around lines 552, 813 and 819.

## 2. The bulk JS-off path (the model to reuse)

All in `views.py`.

**Flow**
- `_panel_view()` ends around lines 1937-1953:
  1. `_resolve_path()` walks `parts` and returns a frozen `_Resolved` (`section, root, panel, instance, instance_view, parents, action`). `action` is a `_ResolvedAction(action, ctx)`.
  2. If `resolved.action`, it calls `_handle_action(request, resolved.action, resolved.panel)`.
  3. `_handle_action` returns an `HttpResponse` or a `_BulkConfirmation`.
- A plain request to a BulkAction makes `_handle_bulk_action` return the `_BulkConfirmation` dataclass through `_confirmation_response(request, conf)`. That function returns the dataclass itself when there is no `HX-Request: true`.
- `_panel_view` then renders the owning page:
  ```
  main_template_name, main, heading = _main_for(request, resolved)
  main = {**main, "server_modal_html": render_to_string(
      result.action.confirm_template_name,
      {**result.context(), "page_url": resolved.panel.ctx.page_url},
      request=request)}
  bulk_status = result.status
  ```
- The tail of `_panel_view` builds breadcrumbs and menu, calls `_respond(...)`, and sets `response.status_code = bulk_status`. So a 422 is a full page with status 422.
- `_main_for(request, resolved)` (about line 1326) picks the template from `resolved.instance_view`, `ListViewConfig`, or `BaseViewConfig`:
  - Instance page → `views/instance_view.html`.
  - List page → `views/list_view.html`.
  - Otherwise → `views/base_view.html`.
- It renders the ROOT page. The active tab comes from `request.path` (`TabSet.get_active_child`, `panels.py` about line 366), and the action URL sits under the tab URL, so the right tab shows. This is untested for tab-nested actions.
- `_respond()`: a non-htmx request, or `HX-History-Restore-Request`, renders the full page with `render(request, template_name, page_context)`. So the owning page can be rendered server-side for any resolved action. This is already true for `resolved.action`: `_resolve_path` binds root and instance view for every `__actions` URL, so `_main_for` works for single-record actions too.

**Shell template that shows the modal**
- `templates/panel_framework/partials/modal_host.html` is included by `shell/overlays.html`, which is included by `shell/base.html`. It renders `<dialog id="app-modal" {% if main.server_modal_html %}open data-server-open{% endif %} x-data="appModal" ...>`.
- Body: `<div id="app-modal-body">{{ main.server_modal_html }}</div>`.
- CSS rule `#app-modal[data-server-open]` gives it `position: fixed; inset: 0; z-index: 50` plus a 100vmax outline scrim. It is non-modal, since `show()` is not called.
- The host reads `main.server_modal_html`, where `main` is the page_context key. FLS shells (`accounts/account_page.html` and `educator_interface/interface.html`) only `{% include main_template_name with main=main ... %}` inside the package base shell. FLS needs no shell change.

**Cancel/close with JS off**
- `partials/bulk_confirmation.html`: when `page_url` is set, `<c-modal-header close_href="{{ page_url }}{{ qs }}">` and `<c-modal-footer cancel_href="{{ page_url }}{{ qs }}" focus_cancel="">`. The `qs` is `{% querystring request.GET as qs %}`. The bulk URL carries the table state (filter, sort, page) in the query string.
- `cotton/modal-footer.html` with `cancel_href` renders `<c-panel-button variant="secondary" href=...>Cancel</c-panel-button>`, an `<a>`. Without it, an Alpine `x-on:click="cancel"` button. The comment says `cancel_href` "only ever receives a URL the server built".
- `cotton/modal-header.html` takes `close_href` (check its markup if the close control needs a href).

**The single-record dialog templates already half-support this**
- `templates/panel_framework/modal/confirm.html` (ConfirmAction, DeleteAction, ReasonMixin dialogs). Its comment says: "With JavaScript off the server renders the dialog open and passes page_url, the page behind it: the close control and Cancel then link back to it, and the form posts plainly, which is why it carries a method, an action and a CSRF token."
  - `<c-modal-header close_href="{{ page_url }}">`
  - `<form method="post" action="{{ action_url }}" hx-post=... >{% csrf_token %}`
  - `<c-modal-footer focus_cancel="true" cancel_href="{{ page_url }}">`
  - Nothing in the package passes `page_url` for single actions yet. With `page_url` empty, `cancel_href=""` falls back to the Alpine button and `close_href=""` renders as before. Note `focus_cancel="true"` is unconditional here.
  - `delete_confirmation.html` and `editable_list_remove.html` extend `confirm.html`.
- `templates/panel_framework/modal/form.html` (FormPanelAction) does NOT. It has `<form hx-post=...>` only: no `method`, no `action`, no `{% csrf_token %}`, no `close_href`, no `cancel_href`. Adding them is required. CSRF: the htmx path gets the token from the `hx-headers` on `<body>`, which a plain form POST never sends.
  - It has `hx-encoding`/`enctype` only when `form.is_multipart`. Keep both.
  - It has a hidden `<button type="submit" hidden>` first for Enter.
  - It has `submit_buttons` with `name`/`value` (the "Add and add another" button posts `action=add_another`, which works as a plain form).
- `modal/message.html` (refusals, `empty_message`) has the footer Close and a header. It is untouched by `page_url` today.
- `templates/panel_framework/partials/form.html` and `reason_field.html` carry the form fields. `reason_field.html` is used by `ReasonMixin`.

## 3. Action views: GET, POST, responses

`actions.py` (package). Dispatch is `views._handle_action`:

- If `not action.has_permission(ctx)`: non-htmx → `raise PermissionDenied` (403 page). htmx → `denied_response` (403 fragment `action_denied.html`).
- `POST` or `DELETE` → `action.handle_submit(ctx)`.
- Otherwise (GET) → `action.render_fragment(ctx)`.

Both of these return the bare fragment when called without `HX-Request`. There is no page-level wrapping for single actions. Only `_BulkConfirmation` gets it.

Wrapped in `_panel_view`:
```
except Http404:
    if _is_htmx_fragment_request(request, parts):   # htmx + (__actions|__runs|__quick-view in parts, or hx_target ends -table or == app-modal-body)
        return render(request, "panel_framework/partials/action_unavailable.html", status=404)
    raise
```
A plain request that 404s raises a normal 404. Any non-htmx request returns `_vary_on_htmx(result)` for a non-`_BulkConfirmation` result, which is the bare fragment today.

**Per class**
- `PanelAction` (base)
  - `render_fragment`: `template_name is None` → `HttpResponseNotAllowed(["POST"])`, else `render(request, get_fragment_template_name(), get_context_data(ctx))`.
  - `get_context_data` defaults to `get_trigger_context`.
  - `get_hidden_fields` returns `{row_param: pk}` for row actions.
  - `get_row_object` reads the POST body else the GET query for `row_param`. A row action GET therefore needs `?row_param=pk` on the URL; the trigger already supplies it.
- `ModalPanelAction`: sets `trigger_template_name = "panel_framework/partials/modal_trigger.html"`. `template_rules.python_files_setting_the_modal_trigger_by_hand` forbids hand-setting this.
- `FormPanelAction` (`modal/form.html`)
  - GET `get_context_data` → `get_form(ctx)` (unbound, or bound to `request.GET` when a `refresh_on_change` field is in the query) → `get_fragment_context` → `form_fragment_context(...)`.
  - POST `handle_submit`:
    - Form valid → `form_valid(ctx, form)`. It is abstract. Subclasses return `changed_response(...)` (204 + `HX-Trigger` with `closeModal`), `navigation_response(url)` (204 + `HX-Trigger closeModal` + `HX-Location` JSON), or `add_another_response` (200 re-render + `HX-Trigger`).
    - Form invalid → `form_invalid` renders the same template with `HttpResponse(html, status=422)`.
  - Already a JS-off precedent for INLINE forms: `_is_plain_inline_post` (`not renders_in_footer and HX-Request != "true"`). On a valid form it returns `_page_redirect(ctx)`, which is a 303 to `ctx.page_url or ctx.base_url`. On an invalid form it queues `messages.error` lines through `_flash_error_lines` and returns a 303 too. That precedent flashes the errors on the redirected page. The user chose different behaviour for dialogs: re-render the page with the dialog open showing errors.
  - `_mark_refresh_fields`: dependent fields carry `hx-get` and fall back to a generic form.
  - Search fields (`SearchChoiceField`) use `hx-get` and `search_url`. They are dead JS-off, as before.
- `CreateInstanceAction.form_valid`: `navigation_response(get_success_url(...))` + `HX-Trigger closeModal` (or add-another 200 re-render).
- `EditAction.form_valid`: saves, 204 + `HX-Trigger` (events, `closeModal` unless inline, `title`). With `success_message`, it queues `messages.success` and returns 200 + `HX-Reswap: none`.
- `ConfirmAction` (`modal/confirm.html`): `get_context_data = _dialog_context + get_confirm_context`. It has `refuse(ctx, message, title)` → `refusal_response` (`modal/message.html`, 422).
- `DeleteAction.handle_submit`: delete in a transaction and:
  - `ProtectedError`/`RestrictedError` → `_blocked_response` (re-render, 422).
  - `success_url` set → `navigation_response(success_url)`.
  - Otherwise → 204 + `HX-Trigger events closeModal`.
- `ReasonMixin`: `get_context_data` adds `reason_form`. `handle_submit` builds `ReasonForm(request.POST)`. Invalid → re-renders the same template with 422. Valid → `handle_confirmed_submit(replace(ctx, reason=..., reason_choice=...))`.
- `PostOnClickAction`: no template (GET → 405); `handle_submit` → `changed_response`.
- Success shape summary: almost everything succeeds with a 204 and an `HX-Trigger`/`HX-Location`/`HX-Redirect` header and no body. A non-htmx browser gets a blank 204, so it stays on the action URL with the dialog still open. The package has no generic conversion layer. A generic non-htmx fix belongs once in `_panel_view` or `_handle_action` after `result` is returned: any non-htmx response with status 204, or with `HX-Location`/`HX-Redirect`, becomes a 303. A `PanelAction` `navigation_response` target would be read from `HX-Location` JSON `path` or `HX-Redirect`; otherwise go to the return URL.
- 422 re-render with JS off: `form_invalid`, `ReasonMixin` invalid, `DeleteAction._blocked_response`, `refusal_response` and `inactive_*_response` all return the dialog fragment HTML with status 422. A non-htmx 422 should be wrapped as `server_modal_html` in the owning page, like bulk's `_BulkConfirmation` (`bulk_status = result.status`). The wrap point is generic: if `not htmx and result.status_code in (200 (GET), 422)` and the content is an `#app-modal` fragment → `main["server_modal_html"] = result.content.decode()`. This reuses the `server_modal_html` mechanism but with an arbitrary rendered body instead of `confirm_template_name`.
- That fragment must be rendered with the `page_url`/return-URL context. The action's own context does not have it, so `get_context_data` or `render_to_string` needs `page_url` injected. For a 422 that re-renders through `get_fragment_context`, `render_to_string` of the template does not see `page_url` today. A cleaner hook is a request-attached value (e.g. `request.panel_return_url`) read by the dialog templates through the `request` context processor, or a context key every dialog render adds.

**"The page the action belongs to"**
- `PanelContext.page_url` (`context.py`). Its doc: the URL the address bar should show while the panel is current. It advances at a tab boundary and stays put through a panel stack.
- `ctx.base_url` is the panel's own path segment URL.
- `ctx.page_url` is set in `_bind_root` and in `panels.py` about lines 222-229 (`replace(self.ctx, base_url=..., name=..., page_url=...)`). So `resolved.panel.ctx.page_url` gives the page URL without query. That is what bulk uses for Cancel, with the query from `request.GET`.
- Query state (filters, sort, page, tab) is NOT in `page_url`. For bulk it rides in the action URL's own query (`{% querystring request.GET as qs %}`). For single-record triggers the action URL's query is used for the row parameter (`?registration=<pk>`, `?cohort=`, `?user=&role=`), so a separate parameter for the return URL is needed. The user's decision is that the trigger carries the same-site-checked full URL of the page it came from, e.g. `?next=<url>`.
- Package precedents for reading the page the person came from:
  - `actions.current_page_within(request, root)` reads the `HX-Current-URL` header, takes only its path and returns it when it equals or sits under `root`. FLS uses it in `cohort/actions.py:199`, `learner/actions.py:231`, `learner/extra_attempts_actions.py:123` and `mark_moderation_action.py:231` for the post-action `navigation_response`. It ignores the query and does not exist on a plain request.
  - `views._merge_current_url_state` and `_is_current_url` also read `HX-Current-URL`. Only path and query are used, never the host.

## 4. Same-site / next-URL validation helpers

- Package: none. `url_has_allowed_host_and_scheme` is not used anywhere in `panel_framework/`. The package only checks path-prefix of `HX-Current-URL`.
- FLS has the Django idiom in three places, each a private helper:
  - `freedom_ls/accounts/views.py:137` `_safe_post_completion_redirect`, reading `next` from POST or GET. It checks `allowed_hosts={request.get_host()}` and `require_https=request.is_secure()`.
  - `freedom_ls/course_applications/views.py:386` `_posted_next_url`, same idiom, returns "" for none or unsafe.
  - `freedom_ls/base/views.py:37` `_reload_url`, reading `HX-Current-URL`; falls back to "/".
- Idiom: `url_has_allowed_host_and_scheme(url, allowed_hosts={request.get_host()}, require_https=request.is_secure())`. A new shared helper in the package (the code is extracted and should not import FLS) is the place to put it. It should return `""` when the URL is unsafe. Also consider rejecting a URL that points at the action's own URL, to avoid a Cancel loop.
- `freedom_ls/accounts/utils.py:169` has a comment: "redirect; validate with url_has_allowed_host_and_scheme first if that".

## 5. FLS call sites

All render a trigger through `c-panel-button-table-cell` (-> `modal-trigger`) or `render_action`, so they all take the `modal-trigger` fix. For each, the question is whether JS-off submit works: framework dialog templates need `method/action/csrf`, bespoke ones need their own form changes.

| Where | File (freedom_ls/...) | Action class | Dialog template | POST today |
|---|---|---|---|---|
| Remove picture (account) | `accounts/panels/personal_details/actions.py:185` `RemoveProfilePictureAction(ConfirmAction)`; panel `ProfilePicturePanel` (`panels.py:53`, a `FormPanel`) | framework `ConfirmAction` | `accounts/modal/remove_profile_picture_confirmation.html` extends `modal/confirm.html` | `account_saved_response(...)` returns 200 with an OOB avatar fragment, `HX-Trigger` events + `closeModal`, and `HX-Retarget: body` / `HX-Reswap: none`. The body is only OOB markup (no page). JS-off needs a 303. The flash `messages.success` is already queued. The page is served by `accounts/views.py:~80-95` calling `panel_framework_view(ACCOUNT_AREA_NAV, ..., template_name="accounts/account_page.html", url_name="accounts:account_profile")`. |
| Account email Remove | `accounts/templates/accounts/panels/email_addresses.html:36` `c-panel-button-table-cell ... ?email=pk`; `RemoveEmailAction(OwnEmailAddressAction, ConfirmAction)` | framework | confirm-based | not listed in the idea but the same shape (a `?email=` row URL) |
| Course outline Preview | `educator_interface/templates/educator_interface/partials/course_outline_actions.html`; `panels/course/content_preview.py:603` `PreviewContentAction`, `:712` `PreviewCourseDetailsAction` | framework `PanelAction`, `renders_in_footer=False` | `modal/content_preview.html`, `course_details_preview.html` (wide, read-only, no form) | GET only; `handle_submit` raises 404. **`get_context_data` raises `Http404` when `HX-Request != "true"` (lines 626 and 722), so a plain GET of these URLs 404s on purpose.** That guard must go for JS-off. Stepping footer Previous/Next (`partials/preview_stepping_footer.html`) are `hx-get` buttons with no href, so stepping is dead JS-off and `_stepping_urls` (`:276`) builds the URLs. The stepping footer has no Cancel (close = header X). There are also no hidden-field/CSRF concerns (no form). Quiz previews write an audit log entry (`_record_view`) on every GET. A plain GET page-render would log it too, so its behaviour with the page-wrapping needs a decision. |
| Deactivate registration (course learners and cohort tables, learner page) | `data-table-cells/course_learner_registration_actions.html`, `course_cohort_registration_actions.html`, `deactivate_registration.html`, `panels/learner_registrations.html`; `panels/common/registration_actions.py:161` `LearnerRegistrationDeactivation(ConfirmAction)` (+ `LearnerRegistrationReactivation` at 227) | framework `ConfirmAction` + `EducatorReasonMixin` | `modal/deactivate_registration_confirmation.html` | `registration_changed_response` → `changed_response` (204 + `HX-Trigger` events + `closeModal`) |
| Staff member actions | `data-table-cells/staff_member_actions.html`; `panels/staff/actions.py:1421` `StaffMemberStateAction(StaffRowMixin, ConfirmAction)`, `DeactivateStaffMemberAction` (reason), `ReactivateStaffMemberAction`; `AddRoleAction` (`:864`, extends `AddStaffMemberAction(ModalPanelAction)` multi-step) | framework `ConfirmAction` / `ModalPanelAction` | `modal/deactivate_staff_member_confirmation.html`, `reactivate_staff_member_confirmation.html`, `add_staff_member.html` (3 hand-written `<form hx-post>` steps, lines 14, 94, 164, and an `hx-get` search at line 41) | `staff_member_changed_response` (`staff/actions.py:284`): 204 + events, plus **`HX-Redirect`** to the first still-visible section when the actor lost access to the section. |
| Membership actions | `data-table-cells/membership_actions.html`; `panels/learner/actions.py:439` `MembershipAction(ModalPanelAction)`, `RemoveFromCohortAction` (`:504`, reason), `MoveToCohortAction` (`:537`, picker with `hx-get` that re-renders with the destination) | framework | `modal/remove_from_cohort_confirmation.html`, `modal/move_confirmation.html` (hand-written form + `hx-get` select, has two submit buttons) | `_membership_changed_response` → `changed_response` |
| Cohort staff | `panels/cohort_staff.html:24-25`; `panels/staff/actions.py:941` `CohortRoleAction`, `ChangeRoleAction` (`:972`), `RemoveStaffFromCohortAction` (`:1075`) | framework | `modal/change_role.html` (two hand-written steps), `modal/remove_staff_from_cohort_confirmation.html` (form at line 7 posts `{{ confirm_url }}`) | `staff_member_changed_response` |
| Learner registrations | `panels/learner_registrations.html:11,17` | `LearnerRegistrationDeactivation`/`Reactivation` | as above | `registration_changed_response` |
| Staff role buttons | `partials/staff_role_buttons.html:14,17`; `panels/staff/actions.py:1120` `StaffRoleAction`, `DeactivateRoleAction` (`:1167`, reason), `ChangeCohortsAction` (`:1290`) | framework | `modal/deactivate_role_confirmation.html`, `modal/change_cohorts.html` (two hand-written steps) | `staff_member_changed_response` |

Other `#app-modal` triggers that the same component change reaches but the idea does not list:
- Cohort actions: `CohortStateAction`, `DeleteEmptyCohortAction` (`panels/cohort/actions.py`). They answer with `navigation_response(current_page_within(...))`.
- `ResendSetupEmailAction`, `RestartCourseAction`, `AddToCohortAction`, `RegisterLearnerForCourseAction`, `RemoveOrganisationLogoAction`/`ChangeOrganisationLogoAction` (`organisation_settings/actions.py`, which return `HX-Retarget: body`), and the messaging-policy action.
- Header actions rendered through `render_action`: `CourseRegisterAction`, `AddCohort...`.

Findings that cut across the sites:
- Bespoke dialog templates in `educator_interface/templates/educator_interface/modal/` write their own `<form hx-post=... hx-target="#app-modal-body">` with no `method`, `action` or `{% csrf_token %}`. Files: `add_staff_member.html` (x3), `change_cohorts.html` (x2), `change_role.html` (x2), `move_confirmation.html`, `change_organisation_logo.html`, `remove_staff_from_cohort_confirmation.html`, `messaging_policy/.../registration_messaging_settings.html`. They need `method="post" action=... {% csrf_token %}`, `close_href`, and `cancel_href` too. Several are multi-step (a "Checking…" step posts, then a confirm step posts back). A plain POST of step 1 must re-render the page with step 2 open. That is the same `server_modal_html` wrap, but each step form's dependent controls (`hx-get` pickers in `move_confirmation.html`, `add_staff_member.html` search, `refresh_on_change`) do not work JS-off. Which of these must work JS-off, and how much, is a scope decision. At minimum: Remove picture, the `ConfirmAction` dialogs, and the single-step form dialogs.
- Many FLS dialogs extend `panel_framework/modal/confirm.html` (e.g. `deactivate_*_confirmation.html`, `remove_profile_picture_confirmation.html`), so they inherit the `page_url` support.
- `change_organisation_logo.html` is `enctype` multipart (`hx-encoding`). Check what its fallback looks like.

## 6. Existing JS-off Playwright tests and how they disable JS

- Package `tests/playwright/test_data_table_flow.py`:
  - Helper `_no_js_page(browser, viewport=None)` is a `@contextmanager` creating `browser.new_context(java_script_enabled=False, viewport=viewport)`, yielding `context.new_page()`, closing it in `finally`.
  - The test at about line 815-898 (`...with JavaScript off`) uses `browser`, `live_server`, `live_server_site`, `mock_site_context`.
  - It ticks row checkboxes, clicks "Mark processed", then asserts `#app-modal` is visible, has the text "This will affect 2 stub models." and has `get_by_role("link", name="Cancel")`, and that `#stubs-table` is still attached.
  - It clicks the confirm button in the modal and expects the URL `{live_server.url}{_FRAMEWORK_PATH}/stubs` and a flash "2 stub models changed.". It asserts DB state afterwards.
  - The single-record test goes beside it. The package stub app (`tests/stub_panels.py`, `_FRAMEWORK_PATH`, `make_stub`, `StubModel`) needs a single-record dialog action. `stub_panels.py:751` already has a `trigger_template_name = ".../modal_trigger.html"` stub.
- Package unit-level JS-off tests: `tests/test_actions.py:3201` `_plain_post` (a `RequestFactory` POST with no `HX-Request`, with session and `FallbackStorage`) and `_page_ctx`. Tests at 985 and 3213-3234 cover the inline-form 303. `tests/test_bulk_actions.py` (JS on and off, e.g. line 927).
- FLS JS-off Playwright examples:
  - `freedom_ls/accounts/tests/playwright/test_profile_picture_flow.py:55` (`test_the_name_and_picture_forms_save_with_javascript_off`). It builds the context with `storage_state=logged_in_page.context.storage_state()` and a `1280x1400` viewport, because toasts cannot be dismissed with JS off.
  - `educator_interface/tests/playwright/test_learners_list_flow.py:337`.
  - `test_mobile_navigation_flow.py:388`.
  - `accounts/tests/playwright/test_sign_in_flow.py:163`.
  - The profile-picture test file is where a JS-off Remove picture test would sit for FLS. It already has the JS-on remove flow at line 191-203 (`get_by_role("button", name="Remove picture")`, `#app-modal` `open` attribute asserted absent after).
- The idea asks for a test "beside the bulk one in `panel_framework/tests/playwright/test_data_table_flow.py`". The path is `tests/playwright/test_data_table_flow.py` in the package repo (not under `panel_framework/`).

## 7. Host invariants that will see the new markup

`freedom_ls/educator_interface/tests/invariants/test_panel_template_rules.py` calls `panel_framework.testing.template_rules` on `educator_interface/templates/educator_interface` and `.../modal/*.html`:
- `buttons_setting_their_own_size(root, ("button","panel-button","modal-trigger"))`: any `<c-modal-trigger ... size="…">` written in an FLS template fails. The wrapper components set size internally, so a change that keeps the wrappers is safe. Do not have FLS templates pass `size`.
- `requesting_elements_inside_a_find_form(DIALOGS)`: no child with `hx-get`/`hx-post` inside a `<form hx-disabled-elt="find …">`. Do not add `hx-get` links inside dialog forms (e.g. adding a Cancel `<a hx-get>`).
- `dialogs_disabling_more_than_their_submit_buttons`: `hx-disabled-elt` must be `find button[type='submit']` (exemptions `MULTI_SUBMIT_DIALOGS = {move_confirmation.html, add_staff_member.html}`).
- `dialogs_missing_a_part` / `dialog_footer_problems` / `dialogs_with_a_footer_inside_the_body`: header, body and footer each present, footer never inside the body, and one footer per step. A `cancel_href`/`close_href` addition keeps this unchanged.
- `forbidden_in_dialogs("button")` bans a hand-written `>Cancel</button>` / `>Cancel</c-button>`. Cancel must stay in `<c-modal-footer>`, so the JS-off Cancel link uses `cancel_href`, never a hand `<a>`.
- `anchors_without_classes` and `hand_styled_control_links`: any hand-written `<a>` in an FLS template needs a class or `{{ attrs }}`. A trigger rendered as `<a>` must come from `c-panel-button`, which has the classes.
- `python_files_setting_the_modal_trigger_by_hand`: forbids `trigger_template_name = "panel_framework/partials/modal_trigger.html"` in FLS Python.
- `loading_texts_ending_in_three_dots`: any new `loading_text` ends in "…".
- Package-side counterparts: `tests/invariants/test_templates.py` (trigger markup, button tags `("panel-button", "modal-trigger")`).
- `testing/action_rules.py` only has `add_actions_not_in_header`, which needs no change.
- A new rule is a good fit in `template_rules`: for example "every dialog form carries `method="post"` and `{% csrf_token %}`". Today only `confirm.html` does. A host-side form without it would be silently JS-only. This rule would flag the bespoke FLS forms in section 5.
- FLS tests asserting hx-* trigger/dialog markup: about 196 matches for `hx-get`/`aria-haspopup`/`get("hx-get")` in 33 files under `freedom_ls/**/tests`. Notable: `educator_interface/tests/panels/common/test_table_toolbar_markup.py` (19), `.../panels/cohort/test_data_table_panels.py` (20), `.../panels/course/test_content_preview.py` (25), `.../panels/learner/test_actions.py` (15), `.../test_staff.py` (14), `.../panels/staff/test_data_tables.py` (14), `base/tests/components/test_panel_primitive_wrappers.py`, and the golden `base/tests/components/test_panel_form_golden_markup.py` (renders `modal/form.html`, asserts `<h2 id="app-modal-title">`, `hx-target="#app-modal-body"`, `hx-disabled-elt=...`). Adding `href`, `method`, `action` or a csrf token to markup may break the golden test and the package's `shell_document.html` fixture.
- Tests reading dialogs in FLS must send `HX-Request: true` (see the skill note in `actions-and-bulk-actions/SKILL.md`: "a test that reads such an action's fragment sends `HX-Request: true`"). A plain GET will now render the whole page, so tests that omit the header will start to receive the page. `tests/helpers.py:658` and `:850` read `#app-modal-title` from responses.

## 8. Conflicts and risks

1. **CSRF.** `hx-headers` on `<body>` supplies `X-CSRFToken` only to htmx. A plain form POST needs `{% csrf_token %}`. `modal/confirm.html` and `bulk_confirmation_form.html` have it; `modal/form.html` and every bespoke FLS dialog form do not. A POST with no token gets the `csrf_failure` 403 page (`freedom_ls/base/views.py:48`, `403_csrf.html`). `{% csrf_token %}` needs a `request` in the render context. `render_to_string(..., request=ctx.request)` does that; `get_fragment_context` callers already pass `request=`. Check `refusal_response` (`render(request, ...)`).
2. **Non-htmx GET of an action URL today** returns a bare fragment (cotton-unstyled HTML, no chrome). The idea's change makes it the page with `server_modal_html`. The `Vary` is already set (`_vary_on_htmx`). The htmx path is unchanged. The checks `request.headers.get("HX-Request") != "true"` in `PreviewContentAction`/`PreviewCourseDetailsAction`.get_context_data (404 for plain), and `ctx.request.headers`-based tests, must be revisited. Also `get_form` binds a GET to `request.GET` only when a `refresh_on_change` field is in the query.
3. **Non-htmx POST success** is a 204/200 with headers (`closeModal`, `HX-Location`, `HX-Redirect`, `HX-Retarget: body`/`HX-Reswap: none` + OOB HTML in `account_saved_response` and `organisation_settings/actions.py:169,214`) that a browser ignores. Each response type needs mapping to a 303 to the return URL: `changed_response`, `navigation_response` (carries a target path in `HX-Location`), the `staff_member_changed_response` `HX-Redirect`, `add_another_response` (200 + `HX-Trigger` without `closeModal`; JS-off would re-render the dialog open: needs `page_url` and probably a status flash), and `account_saved_response`'s body-less OOB 200. A single generic conversion in `_panel_view` avoids per-action edits.
4. **Flash/messages.** `HtmxMessagesMiddleware` (`freedom_ls/base/middleware.py`) appends toasts only to htmx responses. A 303 does not consume the queue, so `messages.success(...)` already queued by FLS actions is shown on the redirected page. This is how the bulk path (`_result_response`) and the inline-form path work. The JS-off Playwright test comment: toasts cannot be dismissed with JS off.
5. **422 + the page status.** Package bulk path sets the whole page's status to 422 for an error re-render (`bulk_status`). The same would apply for a dialog validation re-render. A 422 on a full page works in browsers.
6. **Return URL used for the page underneath.** User decision: the trigger carries the same-site-checked URL of the page it came from, used for the page underneath and for Cancel. Today `_main_for` renders the page from `request.path` (the action URL) and `request.GET`. Table regions read `request.GET` with a namespace prefix (`table_key-`), so rendering the underlying page with the original query means `request.GET` must be swapped for the return URL's query (as `_merge_current_url_state` does by assigning `request.GET`/`META["QUERY_STRING"]`). Otherwise the page underneath loses filter/sort/page state. `TabSet.get_active_child` reads `request.path`, not `request.GET`.
7. **Return URL validation and the action URL.** The return URL must be same-site (`url_has_allowed_host_and_scheme`); consider also requiring that its path is the page URL the action is on (`resolved.panel.ctx.page_url` or its parent) to avoid unrelated redirects. On a failed check, fall back to `ctx.page_url`. It is carried in the trigger URL's query (GET) and as a hidden field in the dialog form (POST), so row-parameter queries (`?registration=`) and the return parameter must not collide with filter names (`{table_key}-...` namespaced) and must not be consumed by `get_row_object`.
8. **`hx-get` + `href` on an `<a>`** needs care for focus and keyboard: `<a>` fires on Enter but not on Space; a `<button>` fires on both. The component uses `aria-haspopup="dialog"` with the `role` unspecified. The `<button>` look/behaviour for existing tests (e.g. `page.get_by_role("button", name="Remove picture")` in `freedom_ls/accounts/tests/playwright/test_profile_picture_flow.py:191` and many FLS Playwright tests using `get_by_role("button", ...)`) would break when the trigger becomes a link (`role=link`). A GET `<form method="get" action=...><button>` keeps `role=button`. That form variant needs the hidden fields for the query (row param, return URL) since a GET form replaces the action's query string, and `hx-get` on the `<form>` or the button. This is a real design choice with test blast radius, and `hx-disabled-elt="this"` on the form would not disable the button.
9. **`autofocus`/`focus_cancel`.** `confirm.html` sets `focus_cancel="true"` unconditionally; with `cancel_href` set, `autofocus` lands on the Cancel link in the server-rendered dialog. The bulk template sets `focus_cancel` only when there is no `page_url`.
10. **Dialog host styling.** `#app-modal[data-server-open]` (outline scrim, `position: fixed`) is already in the host CSS. The dialog is not modal (`open` attribute, no `showModal`), so the page behind stays interactive and not inert; the same limitation the bulk path has.
11. **Cross-tab / nested-panel actions.** `resolved.panel.ctx.page_url` already handles tab boundaries for bulk. For nested panel stacks it stays on the tab's page. `_main_for` renders the root page for any resolved path, with the active tab read from `request.path`.
12. **Quick view / `scope_create_view` / `PostOnClickAction`** are out of scope per the decisions, but `modal-trigger.html` and `panel-button-table-cell.html` are shared, so the component change reaches `scope_landing.html`'s trigger. `scope_create_view` has its own `modal/form.html` render (`form_fragment_context`), so its dialog gets the form fix too, but its POST success is `navigation_response`/`HX-Redirect` outside `_panel_view`.
13. **Release process.** Package changes need a paired package worktree, a `v0.17.0` (or similar) tag, a `/xpkg:sync_pin` and an FLS pin bump in `pyproject.toml`. Docs source of truth: `claude_plugins/panel-framework/skills/dialogs-and-quick-view/SKILL.md` line 30-32 ("Without JavaScript the confirmation URL renders the page it came from with the same modal chrome open over it, its Cancel a link back to that page") and `.../actions-and-bulk-actions/SKILL.md` lines 229-241 (inline forms JS-off). Both need updating. `panel_framework/CUSTOMISING.md` also has a component table.

## 9. Reuse summary

Reuse as is:
- `views._main_for`, `_respond` and the `server_modal_html` plumbing in `_panel_view`.
- `modal_host.html` (`open data-server-open`) and its CSS.
- `modal-footer cancel_href` and `modal-header close_href`.
- `confirm.html`'s existing `page_url`, `method="post"` and csrf support.
- `bulk_confirmation.html`'s `page_url` + `qs` pattern.
- `PanelContext.page_url`.
- `_page_redirect` (303).
- The Django `url_has_allowed_host_and_scheme` idiom.
- `_no_js_page` and the stub app for the package test; `test_profile_picture_flow.py` for FLS.

New:
- A same-site return-URL reader/validator in the package.
- A trigger markup change in `modal-trigger.html`, with the return URL appended.
- `page_url`/`return_url` injected into single-action dialog renders (GET, 422, `refusal_response`, `_blocked_response`, `ReasonMixin`).
- A non-htmx wrapper in `_panel_view`/`_handle_action` for a GET fragment, a 422 fragment and a 204/HX-* success.
- `modal/form.html` and `modal/message.html` JS-off support.
- A decision and edits for the bespoke FLS dialog templates and the two preview actions' htmx-only guard.
- A new test in `tests/playwright/test_data_table_flow.py` (package) and an FLS one (Remove picture).
- A skill and docs update.

status: ok
