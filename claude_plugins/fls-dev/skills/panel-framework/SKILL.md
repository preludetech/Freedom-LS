---
name: panel-framework
description: "How FreedomLS uses the panel framework: the FLS wrappers over the framework's components, FLS's shells and site resolver, the FLS examples of each framework rule, and the invariant tests and helpers that enforce them in FLS. Use alongside the panel-framework plugin skills when building or changing a panel, table, action, filter, quick view or dialog in FreedomLS, and when capturing feedback on how one looks."
allowed-tools: Read, Grep, Glob, Skill
---

# Panel framework in FreedomLS

Read `Skill(panel-framework:panel-framework)` first, unless it is what sent you here: then do not
invoke it again. It holds every rule about how a
panel-framework page looks and behaves, and it routes to the skill for the work in hand. This skill
holds only what is specific to FLS: its wrappers, shells, resolver, examples and tests. Each example
below sits under a pointer to the plugin skill that states its rule.

- Which page of the educator interface holds which action: `Skill(fls-dev:educator-interface)`.
- Colour, type and the brand components: `Skill(brand-guidelines)`.
- Theme tokens: `Skill(fls-dev:frontend-styling)`.

## Wrappers over the framework's components

Rule: `Skill(panel-framework:components-and-templates)`, "Controls are components".

Framework templates draw with `c-panel-*` primitives and never include a host component. FLS
overrides these to forward to its own components, and an FLS panel template writes the FLS name:

| Framework primitive | FLS component it forwards to |
| --- | --- |
| `c-panel-button` | `c-button` |
| `c-panel-back-link` | `c-back-link` |
| `c-panel-dropdown-menu` | `c-dropdown-menu` |
| `c-panel-icon` | `c-icon`, through `freedom_ls/base/templates/cotton/panel-icon.html` |

A text action ("Edit", "Change", "Clear all") in an FLS template is `<c-button variant="link">`; a
back link is `<c-back-link>`. A hand-written button for a place takes a framework wrapper
(`<c-panel-button-table-cell>` and the rest), never a `size` of its own.

## Shells, scripts and CSS

Rule: `Skill(panel-framework:host-contract)`, "The shell" and "Scripts".

- FLS passes its own page to `panel_framework_view`: `educator_interface/interface.html` and
  `accounts/account_page.html`. The three layouts (`educator_interface/_shell.html`,
  `accounts/_account_shell.html`, `learner_interface/_course_base.html`) extend the framework's
  `panel_framework/shell/base.html`. `PANEL_FRAMEWORK_SHELL_PARENT = "_base.html"` makes that
  shell fill `_base.html`'s `document_body` block, so the document, head and scripts stay FLS's.
  A layout fills the shell's blocks (`wrapper_class`, `grid_class`, `navigation_content`,
  `navigation_storage_key`, `navigation_variant`, `navigation_label`, `navigation_body_class`). A layout adds head and Alpine script tags in `_base.html`'s `head_extra` and
  `alpine_components` blocks.
- On a page shorter than the screen, the compact footer sits at the bottom of the viewport and the
  page does not scroll. The educator and account layouts' `wrapper_class` is `grow flex flex-col`
  with no viewport min-height: `_base.html`'s flex-column `<body>` is `min-h-dvh`, so the wrapper
  grows to fill the space between the site header and the footer, and the canvas stretches down to
  meet the footer.
- `_base.html` loads the package's `shell-components.js` (which holds `sidePanel`) and FLS's own
  component scripts.
- FLS compiles the framework's CSS, side-panel rules included (`css/side_panel.css`), into its own
  Tailwind build through `tailwind.panel_framework.css`, which `manage.py write_panel_framework_css`
  writes. The package's compiled `static/panel_framework/css/panel_framework.css` and the scripts in
  `static/panel_framework/vendor/` are unused here. A change to the framework's CSS sources or
  template classes still needs `npm run panel_framework_css` in the package, or its tests fail.

## Site resolver

Rule: `Skill(panel-framework:host-contract)`, "Sites".

FLS sets `PANEL_FRAMEWORK_SITE_RESOLVER` to `freedom_ls.site_aware_models.models.get_cached_site` in
`config/settings_base.py`, so every request resolves to its own site. FLS never sees
`panel_framework.W002`.

## Scoping

Rule: the package's panel-framework skills (`Skill(panel-framework:host-contract)` for the public
API and reserved ids, `Skill(panel-framework:defining-a-panel)` for sections). They hold the
generic mechanics: resolving, authorising and remembering a scope, the switcher and the create
dialog.

- `EDUCATOR_SCOPE` in `freedom_ls/educator_interface/scoping.py` is the educator interface's
  `ScopeConfig`: the model is `Organisation`, the request attribute `organisation`, the URL kwarg
  `organisation_slug`. Only a superuser creates an organisation (`may_create_organisation`), through
  `OrganisationCreateForm` at `educator_interface:scope_create`. The switcher's tile uses
  `image_url_of` (`organisation_mark_url`) for the logo and `initials_of` (`organisation_initials`)
  as the fallback. `organisation_initials` returns `Organisation.initials`, or `None` for a name
  with no letters, which draws the `unknown` icon.
- `interface_root` and `scope_create` in `educator_interface/views.py` pass `EDUCATOR_SCOPE` to the
  framework's `scope_root_view` and `scope_create_view`.
- A page outside the panel interface (a download, the learner import pages) calls
  `resolve_organisation(request, organisation_slug)` from `scoping.py`. It authorises the
  organisation with the framework's `resolve_scope`, 404s on a missing slug or no access, and
  returns the request typed as `OrganisationScopedRequest`
  (`educator_interface/panels/common/request.py`).
- `EDUCATOR_SCOPE` sets `refuse=refuse_role_without_staff_member` (`scoping.py`), the framework's
  `ScopeConfig.refuse` hook. The framework calls it with the slug just before it 404s a scope the
  user cannot reach, and with `None` where the user reaches no scope and may not create one. FLS
  raises `RoleWithoutStaffMember` (`freedom_ls/base/exceptions.py`, a `PermissionDenied`) only for
  a user who holds a role in the organisation, or on a cohort in it, without an active
  `StaffMember` (`organisations_with_role_without_staff_membership` and
  `roles_without_staff_membership` in `learner_management/queries.py`). With a slug it looks only
  at that organisation; with `None` it takes the first by name. Everyone else gets the 404, so
  organisation slugs cannot be enumerated. `permission_denied` in `freedom_ls/base/views.py`
  renders the 403 with `base/templates/403_role_without_staff_member.html`, which names the role
  and the organisation. `resolve_organisation` goes through the same hook.
  `educator_interface/tests/test_scoping.py` (`TestRoleWithoutStaffMember`) pins it.
- The shell (`educator_interface/_shell.html`) includes the framework's
  `panel_framework/partials/scope_switcher.html` in its `navigation_content` block. FLS has no switcher template of its
  own.

## Examples by rule

### Actions and buttons

Rule: `Skill(panel-framework:actions-and-bulk-actions)`.

- Permission seam: `CoursePageActionMixin` (`educator_interface/panels/common/course_page.py`) is the
  worked example of an action on a page whose instance `can()` has no rule for (a course). It
  overrides `permission_object` and `has_permission`.
- Where the same label repeats for several items, each button's accessible name names its item
  ("Deactivate Organisation admin").
- A form in an allauth management page (`allauth/layouts/manage.html`) carries the panel shape:
  `allauth/elements/h1__manage.html` draws the heading as the header band with the toggle,
  `form__manage.html` draws each form as a card with its buttons in the footer, and
  `button__manage.html` makes those buttons small.
- Entering an email for a person who may already exist (add staff to a cohort) searches as you type
  and offers the matches, so the person picks rather than remembers.
- The storage alias on a form's file field is chosen per `Skill(fls-dev:file-storage)`.
- A stored image (a logo, a picture) shows the current image, or "No image uploaded", with
  previews of where it appears beside it. Its controls are two buttons: Change (Upload when
  empty) opens a dialog holding the drop zone, the requirements as a key–value list (Formats, Max
  size, Min size) and an example of the image in context; Remove opens a confirm and saves on
  Confirm. The drop zone lives only in that dialog, and no Remove checkbox waits for a Save.
  `RemoveProfilePictureAction` (`accounts/panels/personal_details/actions.py`) is the confirm.
- A response that carries the out-of-band toast from `partials/messages.html` gets no framework
  error message: the toast is the message. A host that shows a failed response some other way sets
  `event.detail.requestConfig.panelErrorShown = true` in its `htmx:beforeSwap` handler.
- Which page of an app holds which action is that app's skill; for the educator interface,
  `Skill(fls-dev:educator-interface)`.

### Page layout and panels

Rule: `Skill(panel-framework:defining-a-panel)`.

- A page whose body another app renders (an allauth page) is wrapped in the panel structure, its
  content inside a `<c-panel-card>`.
- Set-password (`account/password_set.html`) and reauthenticate are the exception: they keep the
  entrance layout (`account/base_entrance.html`, a centred heading and a full-width button, no
  shell).
- A tab that does several jobs is a `PanelStack`: a cohort's Settings tab is Staff, Status.
- A tab row (`ul.panel-tab-strip`, a learner's or a cohort's page) with tabs past an edge fades
  that edge, by `data-overflow-start` and `data-overflow-end` on the `<ul>`; a row that fits fades
  nothing. Tab labels stay on one line and the page never scrolls sideways at 375px: the row
  scrolls instead. Don't add a "More" menu or wrap the labels.
  `assert_tab_row_fades_its_edges` in `educator_interface/tests/playwright/helpers.py` checks
  the fade at phone and desktop widths and no sideways scroll at 375px. The flows in
  `test_register_deactivate.py` (a learner's page) and `test_deactivate_reactivate.py` (a
  cohort's) call it.
- A group within a panel (one course among several) is a section with its own heading, never a card
  inside the card.

### Table examples

Rule: `Skill(panel-framework:tables-and-filters)`.

- A person's badges ("You", "Inactive", "Also a learner") go in the `badges` slot of
  `<c-panel-person-link>` or `<c-panel-avatar-chip>`.
- A cohort over the report's learner limit is a row like the rest, with a short warning in place of
  the figure or bar.
- A numbered list with an action on each entry (the course outline) is a data table. A short list
  of records the user adds to, edits and removes is an `EditableListPanel`.
- `CourseOutlineTable` (`educator_interface/panels/course/content_preview.py`) is the worked example
  of child rows, with `compact = True`, and of `child_rows_on_open`.
- The selection bar's More menu is `<c-dropdown-menu>`.

### Dialog and sheet examples

Rule: `Skill(panel-framework:dialogs-and-quick-view)`.

- FLS panel templates use `<c-panel-callout>`. `<c-callout>` is for the rest of the site and
  `<c-admonition>` for markdown content only; neither goes in an FLS panel template.
- A bulk confirm titled "Deactivate 2 cohorts?" opens its body with the skip lines and
  consequences. A Deactivate confirm says what deactivating changes and that it can be undone, and
  says nothing about deleting.
- Restart course cannot be undone, so its confirm is `error`.
- An action on a record someone else already changed refuses in the dialog. Deactivating a
  registration that is already inactive shows "Registration already deactivated" with "Someone
  else already deactivated this registration, so nothing was changed."; Reactivate and Restart
  course refuse the same way.
- Every dialog a trigger opens stays usable with JavaScript off, a result dialog included. Its
  form posts plainly (`method="post"`, `action`, `{% csrf_token %}` and the hidden `next`); its
  `<c-modal-header>` takes `close_href` and its `<c-modal-footer>` `cancel_href`, both
  `{% panel_return_url %}`; a control that moves within the dialog ("Add another") is a link
  with `hx-get` layered on.
- A choice the dialog itself offers that does not fit the rest of the form (a cohort the chosen
  role cannot be given on) is a field error at 422 naming what does not fit. The access-denied
  dialog answers only a value the dialog never offered.
- A list a person picks from with JavaScript on stays pickable with it off: inside `<noscript>`,
  each entry is a `<c-panel-button type="submit">` showing the entry's name and detail, and one
  press does what a click on the entry does with JavaScript on. The search matches in Add staff
  member are the example: each goes straight to the role step.
- A confirm that would change nothing shows "Nothing to change: all 3 selected learners will be
  skipped." in a warning callout.
- The shell side panel (the `side-panel-dialog` `<dialog>` in `panel_framework/shell/base.html`: the educator navigation,
  the learner course outline) is shell navigation, not a framework sheet. On a phone it rises as a
  bottom sheet with no header and no close control, and closes by a backdrop tap, Esc or
  device-back.
- A course content preview opens in `#app-modal` at the wide size, titled "<title> (Preview)" with
  its type chip. The title says it is a preview, so no callout does.

### Padding and phones

Rule: `Skill(panel-framework:components-and-templates)`, "Padding, gaps and phones".

- The learner table's Courses cell is a list of rows that each carry a title, a muted line and a
  bar: `space-y-2`, at least 8px, with no rule or box between rows.

## What enforces it in FLS

Rule: `Skill(panel-framework:testing-panels)`. The package's own invariants run in the package repo;
FLS calls the same rule functions on its templates and code.

- `freedom_ls/educator_interface/tests/invariants/test_panel_template_rules.py` and
  `freedom_ls/base/tests/invariants/test_panel_template_rules.py` apply
  `panel_framework.testing.template_rules` to FLS's templates. Among them:
  - `test_no_fls_panel_template_calls_the_site_callout`: no `<c-callout>` in any accounts or
    educator interface template.
  - `test_only_the_callout_and_the_field_error_draw_an_alert`: no `role="alert"`, `text-error`,
    `bg-error/` or `bg-warning/` in an educator or accounts template outside the callout, the
    field-error partial and the components the test lists.
  - `test_no_educator_module_sets_the_modal_trigger_template_by_hand`.
  - `test_every_dialog_form_that_posts_through_htmx_posts_plainly`: runs
    `dialog_forms_that_cannot_post_plainly` over every app's `modal/` templates. A dialog `<form hx-post>` with no `method="post"`, `action` or `{% csrf_token %}`
    fails it, because it cannot submit with JavaScript off.
- `freedom_ls/base/tests/invariants/test_panel_action_placement.py` runs
  `panel_framework.testing.action_rules.add_actions_not_in_header` over every FLS `PanelAction`: an
  action whose label starts with Add, Create, Register, Import or New and that renders in the
  footer fails it.
- `freedom_ls/educator_interface/tests/invariants/test_bulk_run_scoping.py` is FLS's copy of the
  bulk-run scoping guard, over FLS's own production code.
- `freedom_ls/base/tests/invariants/test_app_templates_use_app_components.py` fails on a
  content-engine widget such as `<c-admonition>`, or a `level=` on `<c-callout>` or
  `<c-panel-callout>` (`test_app_templates_use_no_content_widget_or_callout_level`), and on a thick
  start border (`border-s-4`/`border-l-4` and up, or an arbitrary width), the admonition look built
  by hand (`test_app_templates_hand_build_no_admonition_look`), in any app template outside the
  content engine.
- `freedom_ls/base/tests/invariants/test_panel_form_buttons.py` fails on any panel template whose
  `panel_body`, or a template it includes, renders a submit button.
- `assert_canvas_holds_only_boxes` (`freedom_ls/tests/playwright_helpers.py`) fails on any visible
  text or control on `.panel-canvas` with no `[data-panel-box]` ancestor. The section smoke test,
  the dashboard, import and account-page flows call it. Call it from the browser test of any new
  page.
- The 44px hit area (`SMALLEST_CONTROL`), a small button's desktop height on a phone
  (`BUTTON_HEIGHT`) and dialog footer hit areas that do not overlap (`HIT_AREA_SPAN`) come from
  `educator_interface/tests/playwright/helpers.py`. In that directory,
  `test_create_cohort_add_and_add_another.py` checks all three, `test_cohort_management_flow.py`
  the first two, and `test_deactivate_reactivate.py` and `test_extra_attempts_flow.py` the hit
  area. Run these flows after any change to a panel template.
- `accounts/tests/test_allauth_pages.py` checks that an allauth management page puts the toggle and
  the `<h1>` in one row of the header band and its form in a card with the buttons in the footer.
  `accounts/tests/playwright/test_profile_picture_flow.py` measures footer placement and the
  toggle's position beside the heading at phone and tablet widths.
- `uv run manage.py check` reports E010 for an icon name `c-panel-icon` cannot render and W003 for
  one it renders empty. When a framework template draws a new icon, add its name to
  `REQUIRED_ICON_NAMES` and its body template in the package repo.

## Visual checklist

The generic checklist is `visual_checklist.md` in the plugin
(`Skill(panel-framework:panel-framework)`, "The visual checklist"). It covers every panel-framework
page at every viewport. These items are FLS's:

- No dialog body repeats its title, and a Deactivate dialog does not mention deleting.
- With JavaScript off, every entry of a pick list in a dialog is a button, never plain text.
- With JavaScript off, every dialog's × and Cancel return to the page it opened over.
- A numbered list with per-entry actions (the course outline) is a data table: rows spaced by their
  cell padding only, the chevron and the small action button inside the row next to its text. A
  short editable list is an `EditableListPanel`.
- A preview dialog is titled "<title> (Preview)" with its type chip and carries no "this is a
  preview" callout; the dialog shows its scrollbar and a bottom fade while more content lies below.
- On a shell page shorter than the screen, the compact footer sits at the bottom of the viewport
  with the canvas reaching down to it; the page does not scroll.
- The shell side panel has no header and no close control, and closes by a backdrop tap or Esc. A
  sheet on a phone has rounded top corners and a header with a close control.
- At 375px a learner's or cohort's tab row fades its right edge while tabs lie past it, and the
  left edge once scrolled; at desktop width neither fades. The page does not scroll sideways.
- A stored image shows its current image, its in-context previews, and Change and Remove buttons;
  no drop zone or Remove checkbox sits on the page.
- The learner table's course rows are spaced at least 8px, with their thin bars and percentages
  lined up.
- Set-password and reauthenticate are the exception to a panel-built area: they show the entrance
  layout, with no sidebar. Every other page of the area shows the header band, the grey canvas and
  bordered cards.
