---
name: panel-framework
description: "How a FreedomLS panel-framework page looks and behaves: list and instance views, data tables, actions and triggers, filters, the quick view, dialogs and sheets, the selection bar, and the invariant tests that enforce each rule. Use when building or changing a panel, table, action, filter, quick view or dialog, and when capturing feedback on how one looks."
allowed-tools: Read, Grep, Glob
---

# Panel framework

`panel_framework` is an installed package (`github.com/preludetech/django-panel-framework`): a toolkit
for building management pages from panels: tables,
record pages, actions, filters, dialogs. A rule about how a panel-framework page looks or behaves
lives here, not in the brand guidelines and not in a generic plugin: a trigger size, a table
footer, a sheet's chrome. An app built on the framework keeps its own page-by-page rules (which
page holds which action) in its own skill: for the educator interface that is
`Skill(fls-dev:educator-interface)`. `Skill(brand-guidelines)` owns colour, type and the brand
components; `Skill(fls-dev:frontend-styling)` owns the theme tokens.

## What it is

- `panels.py`: a `Panel` subclass is a definition (model, fields, children, template); an instance
  is bound fresh per request from a `PanelContext` and is what renders. `PanelStack`, `TabSet`,
  `DataTablePanel`, `InstanceDetailsPanel` and `EditableListPanel` are the shapes.
  `EditableListPanel` is a short list of the entries that belong to the page's instance, each
  with Edit and Remove and one Add trigger. A subclass sets `form_class` (or overrides
  `get_form_class()`), `parent_field`, `empty_message`, `refresh_events` (the check fails
  without it, since the list would never show a change), and implements `get_entries()` and
  `get_summary(entry)`, which returns an `EditableListSummary(title, detail)`. `max_entries`
  caps the list (the cap line replaces the Add trigger), `noun` names an entry in the dialogs,
  and `layout` is `"list"` (default) or `"table"`.
- `views.py`: `ListViewConfig` (a section's table page, with its quick view) and
  `ObjectViewConfig` / `InstanceView` (one record's page, with its tabs). `StatusBadge` and
  `HeaderStat` feed the page header.
  `in_menu = False` on a section keeps it out of the menu while its paths still resolve: use it
  for a record reached from another section's page rather than from a list. Ask
  `section.is_in_menu(request)`, which also applies `is_visible` and `is_available`; the menu and
  `first_visible_section` both use it. The default is `True`. A section with `list_view = None`
  has no list page. Its bare list path is a 404 when `in_menu = False`, and raises
  `ImproperlyConfigured` when the section is still in the menu.
  `ListViewConfig.get_back_link(request, instance)` returns the `(label, url)` an instance page's
  back link goes to, or `None` for the section's own list (the default). Override it when the
  record is reached from another page's row, so going back returns the reader to that page.
- `tables.py`: `DataTable` and `TableQuery`, each table's own slice of the query string (search,
  sort, page, filters), so two tables on one page never read each other's parameters.
  A table's rows per page are its `page_size`, else the project setting `PANEL_TABLE_PAGE_SIZE`
  (default 10); set `page_size` only for a table that needs another count. `compact = True`
  shortens rows from `md` up, for a dense table (an outline); cards keep their padding.
  `row_detail_template_name` renders a template under each row, behind a toggle (a disclosure
  below `md`); `has_row_detail(row)` hides it for a row with nothing to show. `has_child_rows`
  with `get_child_rows(row)` nests full rows under a group row, and `child_rows_collapsed` starts
  every group closed (see Tables). A per-row template
  `get_row_template_name(row)` replaces a row's cells from the primary column to the last with
  that template (for a note, not a record: it has no checkbox and no row detail); it renders with
  `object` and `row`. A panel whose rows are computed returns them from
  `DataTablePanel.get_row_sequence` (see Tables).
  `InstanceDetailsPanel.detail_row(label, value, kind)` builds one row of a details panel. `kind`
  is `"text"` (default, an already formatted value), `"boolean"`, `"badge"` (a `StatusBadge`),
  `"date"` or `"datetime"`. Use `"datetime"` for a moment in time: it shows the time of day as
  well as the date, where `"date"` shows the date alone. It takes a datetime, never a string.
- `actions.py`: `PanelAction` is a button and what submitting it does; `FormPanelAction`,
  `CreateInstanceAction`, `EditAction` and `DeleteAction` build on it. `renders_in_header` places
  an action in the panel header, beside the heading (`header_actions` in the panel's context);
  `renders_in_footer` places it in the panel footer, or inline (per row) when `False`;
  `submit_buttons` names a form's buttons.
  `ConfirmAction` is the confirm dialog (`confirm_label`, `confirm_variant`, `loading_text`, the
  hooks `get_title`, `get_confirm_context`); `DeleteAction` extends it, and
  its `get_known_blocked_reason(ctx, instance)` returns a refusal known without collecting the
  cascade. `ReasonMixin` adds the reason dialog: a `ReasonForm` (`forms.py`, `reason_form_class`)
  whose field `modal/confirm.html` renders in the body, validated in `handle_submit`. A host
  sets `reason_max_length` on its `ReasonForm` subclass to the length its own store takes.
  `reason_required = True` refuses an empty reason (use it when the record needs a why). A
  `reason_choices` list of `(value, label)` pairs adds a choice ahead of the text, which becomes
  its "Details"; a choice is then always required, whatever `reason_required` says. Override
  `get_reason_choices(ctx)` when the list is per request; the same list renders and validates.
  The submit reads the text from `ctx.reason` and the choice's value from `ctx.reason_choice`.
  With neither option set the dialog is the plain optional reason.
  `refusal_response(ctx, *, title, message, status=422)` renders a refusal in
  `modal/message.html`, and `ConfirmAction.refuse` calls it. `row_param` names the parameter a
  row-scoped action reads, and `get_row_object(ctx)` looks that row up in `get_row_queryset(ctx)`
  (404 when absent), once per request. `get_hidden_fields(ctx)` lives on `PanelAction`: it returns
  the name-to-value pairs the submit posts back as hidden inputs, the row `row_param` names by
  default. `ConfirmAction` and `FormPanelAction` both pass it to their template as
  `hidden_fields`, and `modal/confirm.html` and `modal/form.html` render it. The form
  hooks take `ctx`, and the action's URL is `action_url` in every fragment. A GET to an action
  with no `template_name` answers 405. `CreateInstanceAction`'s form never takes the page's
  instance.
  `EditableListPanel.get_actions()` returns `EditableListAddAction`, `EditableListEditAction`
  and `EditableListRemoveAction`. Each derives its capability from the entry model
  (`add_`, `change_`, `delete_<model>`) and asks it of the parent instance; a subclass sets
  `derive_capability = False` to state its own `capability` (or `None`). On a page whose instance
  `can()` has no rule for (a course), an action overrides `permission_object` and `has_permission`
  as `CoursePageActionMixin` (`educator_interface/panels/common/course_page.py`) does.
- `context.py`: `PanelContext`. `ctx.once(key, load)` reads a value once per request; the key
  names everything the value depends on, because every context of the request shares the store.
- `filters.py`: declared table filters, applied on top of search and sort, in `PanelAction`'s shape.
  `ToggleFilter` widens the table's own queryset when set (`BooleanFilter` narrows);
  `PeriodFilter(key, label, field, presets)` filters `field` to calendar days ending today, each
  preset a `(label, days)`.
- `quick_view.py`: `QuickView` feeds the drawer one row of a list opens.
- `widgets.py`: `PanelClearableFileInput`, the file widget a form action swaps in for Django's
  default one: it names the current file without a link or its storage key.
- `bulk_actions.py`: row selection and the action that runs once over the selected rows.
  `PermittedBulkAction[ActorT]` is the base a host subclasses: it takes the scope from
  `scope_for_request` (no default) and words each skip reason in both tenses
  (`confirmation_skip_line`, `result_line`). `register_bulk_action` and `bulk_actions_for_table`
  are the registry; registration order is the selection bar's order.
- `lazy_panels.py` and `errors.py`: `LazyBodyPanel` renders its body on request (`load_label` is
  the no-JavaScript link text), and a body that raises `PanelBodyTooLargeError` shows its message
  in the region.
  `show_as_of = True` draws "As of <time>" above the loaded body (`partials/as_of.html`, the
  `as_of` block of `panels/_lazy_region.html`). Use it when the data is gathered or cached: return
  the time it was computed as an aware datetime under `"as_of"` from `get_loaded_context`, or the
  stamp is the render time, which is wrong for older data. `None` (nothing computed yet) shows
  the body with no stamp. A naive or non-datetime value raises.
- `housekeeping.py`: the sweeps over `BulkActionRun`, `mark_unpicked_runs_failed`,
  `mark_orphaned_runs_failed` and `delete_finished_records`, or `sweep_run_records` for all three.
  The framework schedules none of them: the host does.
- `static/panel_framework/js/`: `alpine-components.js` and `shell-components.js` (`sidePanel`,
  `refreshTimer`, `visibilityPoller`). FLS's base templates load both.
- `templates/panel_framework/shell/`: the package's default shell, which `panel_framework_view`
  renders when no `template_name` is passed. FLS passes its own shell (`educator_interface/interface.html`,
  `accounts/account_page.html`) and compiles the framework's CSS into its own Tailwind build, so the
  default shell, the compiled `static/panel_framework/css/panel_framework.css` and the scripts in
  `static/panel_framework/vendor/` are unused here. A change to the framework's CSS sources or
  template classes still needs `npm run panel_framework_css` in the package, or its tests fail.
- Public names: a framework module lists what a host may import in `__all__`; `tasks`, `checks`,
  `field_display` and `templatetags` are private.

Components live in `panel_framework/templates/cotton/` inside the installed package: `data-table`,
`data-table-card`, `data-table-actions`, `data-table-cells/{text,link,datetime,date,badge,related_list}`,
`modal-header`, `modal-body`, `modal-footer`, `modal-trigger`, `quick-view-trigger` and the
`panel-*` set (`panel-page-header`, `panel-toolbar`, `panel-search-field`, `panel-filter-toggle`,
`panel-applied-filter`, `panel-close-button`, `panel-table`, `panel-table-card`,
`panel-list`, `panel-list-row`, `panel-heading`, `panel-empty-state`, `panel-person-link`, `panel-avatar-chip`,
`panel-attention-list`, `panel-attention-row`, `panel-stat-row`, `panel-stat-tile`,
`panel-status-badge`, `panel-definition-list`, `panel-definition-row`, `panel-card`,
`panel-progress-bar`, `panel-skeleton`). The page chrome is in
`templates/panel_framework/partials/`: `table_toolbar`, `table_footer`, `table_selection_bar` (the bulk-action bar), `table_sheet`,
`table_empty`, `quick_view_host`, `modal_host`, `discard_prompt`, `reason_field`, `error_summary`,
`sidebar_nav`, `breadcrumbs`. The dialogs are `templates/panel_framework/modal/`: `confirm.html`,
`delete_confirmation.html`, `form.html` and `message.html`.
`panel_framework.__file__` locates the package; `ls <package dir>/templates/cotton/` is the current list.

## Sites, bulk runs and the task backend

The framework imports nothing from another `freedom_ls` app, so it cannot ask `site_aware_models`
which site a request belongs to. The host says so through a setting.

- `PANEL_FRAMEWORK_SITE_RESOLVER` is the dotted path of a callable that takes the request and
  returns its `Site`, or `None` or a `RequestSite` when the request belongs to no site. Whatever it
  raises propagates. The default is `panel_framework.sites.current_site_or_none`, which
  wraps `django.contrib.sites.shortcuts.get_current_site` and answers an unknown host with `None`.
  There `SITE_ID` wins over the host name: a project serving several sites from one process must
  set its own resolver, or every request shares one site's runs. FLS sets
  `freedom_ls.site_aware_models.models.get_cached_site` in `config/settings_base.py`.
- `sites.resolve_site(request)` returns the `Site`, or `None` when the resolver returns `None` or
  a `RequestSite`. It resolves once per request. A path that cannot be imported or is not
  callable, or a resolver that returns anything else, raises `ImproperlyConfigured`.
- `BulkActionRun` is a plain `models.Model` with an explicit `site` foreign key, and
  `BulkActionRun.objects` filters by no site. Scope every read with
  `BulkActionRun.objects.for_request(request)` (a request that resolves to no site sees no runs) or
  `.for_site(site_id)`. A worker or sweep has no request and reads by the site id it was given.
- Name the site when creating a run: `BulkActionRun.objects.create(site=site, ...)`.
  `PermittedBulkAction` does this itself, from `resolve_site(ctx.request)`. When no site
  resolves, the bulk-action view answers 422 ("This request belongs to no site.") before the
  preview, and `execute` raises `PermissionDenied` as a backstop.
- `panel_framework.W001` is a system-check warning (`checks.check_task_backend`). It
  fires when `TASKS["default"]["BACKEND"]` is, or subclasses, Django's or the `django_tasks`
  backport's immediate or dummy backend and `DEBUG` is off, because a bulk action over
  `BULK_BACKGROUND_THRESHOLD` rows then runs inline or never. Run a durable backend with a worker,
  or add the id to `SILENCED_SYSTEM_CHECKS` when that is intended.
- `panel_framework.W002` (`checks.check_site_resolver`) fires when `SITE_ID` is set,
  `PANEL_FRAMEWORK_SITE_RESOLVER` is still the default, and the database holds more than one
  `Site`: every site's runs would be recorded under `SITE_ID`'s. It counts sites, so it runs only
  under `migrate` or `manage.py check --database default`. FLS sets its own resolver and never
  sees it.

## How it looks and behaves

### Triggers and buttons

- A button's size and variant follow from where it sits:

  | Place | Size | Variant |
  | --- | --- | --- |
  | Dialog footer (`<c-modal-footer>`) | default from `md` up, small below | Cancel `secondary`; the one confirm `primary`, or `error` when it deletes |
  | Panel header, panel footer, page header | small | `primary` for the panel's one main create action; `secondary` for the rest |
  | Table row, card | small | `secondary`, a destructive action's trigger included; never `primary` or `error`: the red goes on its dialog's confirm |
  | Toolbar (Filter, Sort, Export), pager | small | `secondary` |
  | Selection bar | small | `ghost`, text only |
  | Text action in content ("Edit", "Change", "Clear all") | small | `link` |

  A hand-written button takes the wrapper for its place, which sets the size and the default
  variant, and never a `size` of its own: `<c-panel-button-table-cell>` in a table row or card,
  `<c-panel-button-footer>` in a panel footer, `<c-panel-button-header>` in a panel or page
  header, `<c-panel-button-dialog>` in a dialog footer. Each renders a `<c-modal-trigger>` when it
  is given `url`, else a `<c-panel-button>`.
  Every trigger the framework renders is `size="small"` (`{% render_action %}`,
  `<c-modal-trigger>`). The dialog footer's pair is full size from `md` up and small below it. A
  panel holds at most one `primary` button outside a dialog.
- A button looks the same at every width. Below `md` the shared rule in
  `css/panel_framework.css` in the package gives every panel button an invisible 44px-tall hit area and leaves
  its look alone, so a small button stays about 32px tall on a phone, a dialog footer's included
  (the footer's 16px padding holds the 6px the hit area reaches past the button). A text field is
  44px tall on a phone. No template or button rule adds a height to a button.
- Buttons in a table cell or a card sit inside `<c-data-table-actions>`, which owns the gap; the
  buttons carry no margins.
- A table row's buttons sit in columns by what they act on. A button for one item in a cell sits
  in its own column, on the same line as its item; the buttons that act on the whole row take the
  last column. One cell never stacks both kinds.
- A list row's or card's buttons for its own entry sit in the entry's item footer: the `footer`
  slot of `<c-panel-list-row>` or `<c-panel-table-card>`, under the title and detail, left edge on
  the title's left edge, inside `<c-data-table-actions>`. Each button is as wide as its label; none
  stretches to fill the line or shares a line with the detail. The row's trailing slot holds a
  badge, figure or progress bar, never the entry's buttons. A quick view trigger
  (`partials/quick_view_button.html`) sits directly after the name of the record it opens, at the
  left: the `trigger` slot of `<c-panel-list-row>` and `<c-panel-attention-row>`. It never sits at
  the row's far end. Its icon is centred on the name's first line at every width; on a phone the
  44px hit area is centred on that line too, not hung below it. A desktop table row keeps its buttons in its actions cell.
- On a card, a button for one item sits under that item, inside the item's block; the card never
  gathers every item's buttons under one shared label. Where the same label repeats for several
  items, each button's accessible name names its item ("Deactivate Organisation admin").
- A table whose columns do not fit its own container shows as cards, never behind a sideways
  scroll. The table declares it (`cards_when_narrow`) and the switch reads the container's width,
  not the viewport's, so it also holds beside an open quick view. `<c-data-table>` takes it from
  `DataTablePanel.cards_when_narrow`; a static `<c-panel-table cards="true">` takes
  `cards_when_narrow="true"` on the tag, and switches its table and its `card_rows` on the width of
  its own container.
- A wide read-only table with no action column (a report's progress table) may scroll sideways
  inside its own region instead. Its name column then has a minimum width, so a person's name
  stays readable at every width, a status badge stays on one line, and no button sits behind the
  scroll.
- A row the viewer cannot act on states its fields and leaves its buttons column empty: no note
  saying why, no link to the page where it can be changed.
  Where a spec keeps a withheld action on the row, it is a disabled button whose own short label
  says why ("Needs permission"); no text sits beside it.
- A cell or card footer that holds buttons holds buttons only. A sentence beside a button wraps
  in the narrow cell and makes the row tall; the reason goes in the button's label or nowhere.
- A disabled button does nothing: it renders `disabled` with no `hx-*` or `x-on` attributes, so a
  click opens no dialog and sends no request. The server still refuses a hand-built request for
  the action with the denied dialog.
- A row's own record is opened in the quick view; detail a row does not need to be scanned (who
  made an entry, and when) lives there, not in the row.
- Two buttons in one row each name their object, so no two share a bare verb.

### Controls are components

Framework templates draw their buttons, chips, callouts, dates, pagination and dropdown menus with
their own `c-panel-*` primitives (`panel-button`, `panel-button-group`, `panel-chip`, `panel-callout`,
`panel-back-link`, `panel-date`, `panel-datetime`, `panel-pagination`, `panel-dropdown-menu`,
`panel-dropdown-menu-separator`, `panel-icon` and `panel-page`) and never include a host component or template. FLS's wrappers
forward to its own `c-button`, `c-back-link` and the rest; the rules here name
the component an FLS panel template writes. The panel framework's own styles (`.panel-surface`,
`.panel-canvas`, `.panel-heading`, `.panel-btn`, the modal host, the selection bar and the compact
table) live in `css/panel_framework.css` in the package, not in `tailwind.components.css`.
`CUSTOMISING.md` in the package lists every primitive and the hooks an override keeps.

Every anchor in a panel-framework page is a control. The base layer underlines every `<a>`, and
that underline means "a link inside prose", which these templates never hold. A control takes the
component for its job: a person gets `<c-panel-person-link>` (avatar and name, the one way a person
is linked from a row, a card, an attention list or a dialog), a back link
`<c-back-link>`, a text action ("Edit", "Change", "Clear all") `<c-button variant="link">`, and a
clickable row, a sort header or a filter choice the row-link style (`no-underline text-on-surface`,
or `text-muted` for a secondary one). An anchor whose class list names neither `no-underline` nor
`btn` has been forgotten.

### Page header

`<c-panel-page-header>` states each fact once. Its `badge` slot carries a state only when it differs
from the default (Inactive, Pending); stats stay out when the tabs already count them; no action
sits in the header, each lives with the thing it changes. A list page opens with its heading and
its toolbar, so the list starts at the top; help lives in a dialog the page opens, or in the docs.

The mobile navigation toggle (`partials/panel_toggle.html`) is the first item in the heading's row,
at the left of the `<h1>` and centred on it. It comes from `<c-panel-page-header panel_toggle="true">`
or from the `_main_base.html` header band, never from a row or wrapper of its own above the heading.

Every page in an area built on panels has the same three layers: the header band
(`.panel-surface`, the heading and its toggle), the canvas (`.panel-canvas`) and the cards on it.
A page whose body another app renders (an allauth page) is wrapped in that structure, its content
inside a `<c-panel-card>`; it never fills the content column bare. Better still, its job becomes a
panel with framework actions that call the other app's forms and flows. The exception is a step on
the way in: set-password (`account/password_set.html`) and reauthenticate keep the entrance layout
(`account/base_entrance.html`, a centred heading and a full-width button, no shell), so the person
finishes the step before anything else is offered.

### Panels

- Everything on the canvas sits inside a box: a `<c-panel-card>`, a boxed `<c-panel-stat-tile>` or
  a table panel. The canvas holds boxes and nothing else. A callout, a date line ("Figures as
  of…"), a paragraph, a button, an empty state or a stepper is never a sibling of the cards. It
  goes inside the card it is about: a notice at the top of that card's body, the date its data is
  from as the card's `description`, an add/create button in the card's header beside the title, a submit in the card's `actions`
  slot. Page navigation (a
  stepper, tabs) goes in the header band. A box carries `data-panel-box`, which the component sets.
- A panel's add/create actions (Add, Create, Register, Import, New) sit in the panel header,
  right of the heading, wrapping under it on a narrow card. The action sets
  `renders_in_header = True` and `_panel_base.html` renders it there; no template overrides
  `panel_header_action` to place one by hand. The footer holds a form's submit and status lines
  such as an editable list's cap line, never an add button. An empty state states that the list is
  empty and repeats no add button: the header already holds it.
- Each panel does one job. A tab that does several jobs is a `PanelStack` of panels, one per job
  (a cohort's Settings tab: Name, Staff, Status), never one card with sub-headings.
- A panel's title is the only heading for its job; nothing inside the panel repeats or nests a
  heading for a different job.
- `<c-panel-card>` looks the same flush or not: the header draws no rule. Flush only drops the
  body padding. A panel never adds its own rule, border or uppercase sub-heading inside the card.
- A part built for its own page and embedded in a panel (a conversation thread) drops its own
  header, sits on the panel's padding, and a bar along the card's bottom edge follows the card's
  rounded corners.
- Inside a panel, space separates items. A list of people or records is rows in a grid with a gap,
  one column per kind of content (person, role, buttons), so the columns line up.
- A list of records the person acts on gives each row its own actions, on the row's line, so
  picking a record and acting on it is one click (a radio plus a shared button below the list is
  the form this replaces).
- `<c-panel-list>` is the one list that draws a rule between its rows. Nothing else inside a panel
  does, and nothing inside a panel is boxed: a group within a panel (one course among several) is
  a section with its own heading, separated from the next by space, never a card inside the card.

### Tables

- The footer states the entry count at the left, in line with the pager, on a single-page table
  too ("12 records", "Showing 1–10 of 80 records"). It renders from `entry_count`, so a table
  never writes its own. A paged `<c-panel-table>` uses the same footer: the count at the left and
  the pager at the right, never a bare pager.
- An empty table shows `<c-panel-empty-state>` inside the data table's empty row, which carries
  `hover:bg-transparent` so the empty state takes no row hover.
- Every empty message is `<c-panel-empty-state>`: full size where it stands in for a whole panel
  body or table, `size="compact"` for a line inside a panel that holds other content. No template
  writes its own muted "No … yet" paragraph. The component owns its padding (24px above and below,
  16px each side), and the row or card that holds it adds none.
- On cards, "Select all on this page" is the header of the card list: it sits above a full-width
  rule that separates it from the first card, as the column headers sit above a table's rows.
- A person in a list row is `<c-panel-attention-row>`: the name `text-sm font-semibold`, the chip
  `size="sm"` with its centre on the name's first line. `<c-panel-avatar-chip size="lg">` is for a
  page header only.
- A person's badges ("You", "Inactive", "Also a learner") go in the `badges` slot of
  `<c-panel-person-link>` or `<c-panel-avatar-chip>`, never beside the component. The slot puts
  them on their own line under the name and email, left-aligned with the name, and the avatar
  stays beside the name and email.
- `<c-panel-avatar-chip>`, `<c-panel-person-link>` and `<c-panel-attention-row>` (with `user_id`) take `picture_url`, a plain URL the caller
  resolves and passes bound (`:picture_url="user.profile_picture_url"`; a quoted `{{ }}` turns
  `None` into the text "None"). Empty shows the initials, which stay under the picture as the
  fallback when the image fails to load.
- An avatar is drawn once per person per row group. A nested row naming the same person as the row
  it expands keeps the name and drops the avatar: `<c-panel-avatar-chip avatar_hidden=True>`. The
  avatar shows by default.
- A table that scrolls sideways in its own region pins its row-header column (`sticky left-0`)
  from `sm` up only. Below `sm` the whole table scrolls, the row header with it, so a pinned
  column never takes the width the other columns need. Every table in that region scrolls or
  wraps; none clips its last column.
- A row of figures is `<c-panel-stat-row>`, a grid at every width (two columns on a phone), so the
  labels line up.
- A record a list cannot show a figure for (a cohort over the report's learner limit) is a row
  like the rest, in its place in the list's order. A short warning takes the place of the figure
  or bar. It is never a callout above the list.
- A list that holds more records than it shows is paged with the table footer
  (`partials/table_footer.html`: the count at the left, `<c-panel-pagination>` at the right). It
  never stops at "Showing N of M".
- A list of records in a panel is rows that share one shape: the name in `font-medium`, the
  detail under it in `text-sm text-muted` ("via Group A", "Individual"), the figure at the end in
  `tabular-nums`. A progress bar in a row is `<c-panel-progress-bar size="small">`: a thin bar, with
  the percentage in a fixed-width, right-aligned span so the figures of stacked rows line up.
  Values are never joined into a sentence with dashes, and one word names a
  relation everywhere ("via", never "via" in one place and "through" in another).
- A numbered list with an action on each entry (the course outline) is a data table inside
  `.panel-data-table`: one `<tr>` per entry with its number, title and type in cells and its
  action in a `<c-data-table-actions>` cell, spaced by the table's own row padding. It is never a
  flex list with `gap-*` between rows and a button at the far end. A short list of records the
  user adds to, edits and removes is an `EditableListPanel`, not a hand-built table.
- After an `EditableListPanel` add, edit or remove, focus lands on a named element and a polite
  announcement is made in `#scope-announcer` (`pendingEntryAction` in `alpine-components.js`).
  Add focuses the cap line when the add filled the list, else the new entry's Edit trigger
  ("Added <title>."). Edit focuses that entry's Edit trigger ("Saved <title>."). Remove focuses
  the next entry's Edit trigger, else the previous one's, else the Add trigger ("Removed
  <title>."). A dialog closed without a change returns focus to its trigger.
- A group row carries the row-detail chevron (`size-8`, `aria-expanded`, `aria-controls` naming
  its child rows) beside its title, and its children are the indented rows under it, open by
  default, unless the table sets `child_rows_collapsed`: then every group starts collapsed once
  Alpine starts, and every row shows without JavaScript. An empty group shows its note as a child row.
- Child rows (`has_child_rows`, `get_child_rows(row)`) are for a hierarchy shown in one table
  (a course outline). They cannot be combined with `row_detail_template_name`, and a table with
  child rows cannot have bulk actions: the framework raises `ImproperlyConfigured` for both.
  The `childRows` Alpine component in `alpine-components.js` runs the chevrons. A note row (an
  empty group's "no items") is `get_row_template_name`, not a column. `CourseOutlineTable` in
  `educator_interface/panels/course/content_preview.py` is the worked example, with `compact = True`.
- A sequence-backed table's panel overrides `get_row_sequence(request)` to return a list of row
  objects for rows that are computed, not stored; `get_queryset` stays a `QuerySet` for every
  other table. It pages and shows its empty state, nothing more: no `search_fields`, no filters,
  no sortable column, no export columns, and `noun` and `noun_singular` must be set (there is no
  model to name them), all checked when the panel class is defined. It has no bulk actions either;
  that, and child rows with bulk actions, raise on render whether or not the user may run them.

### Filters and sorting

- A filter dropdown is a `<details>` whose `<summary>` carries `list-none marker:hidden
  [&::-webkit-details-marker]:hidden` and ends in `<c-icon name="dropdown">`, never the browser's
  triangle. A group nested inside a popover carries no `surface`: the popover is the one box.
- On a phone, Filter and Sort are two controls in the toolbar. Filter opens the filter sheet
  (selects and grouped checklists, one group per facet, never a chip cloud; chips show the values
  already applied). Sort opens a menu of columns; choosing the active column again flips its
  direction.
- A filter with more than `FILTER_SEARCH_THRESHOLD` (8) options opens with a search field above
  its options, in the popover and in the filter sheet. Typing narrows the options by label, case
  ignored, and hides a group with no option left. The `filterSearch` Alpine component runs it. A
  popover's option list scrolls inside the popover.
- Controls that belong together sit together: Filter next to Sort, the search field next to its
  filters, each sized to its content.
- From `md` up the toolbar is one row: search, filters, "Add filter", "Clear all" and Export. The
  search field shrinks (`md:flex-1 md:min-w-40 md:max-w-72`) before anything wraps.

### Dialogs, sheets and the quick view

- Every dialog is three sibling components and nothing else at the top level:
  `<c-modal-header>`, `<c-modal-body>`, `<c-modal-footer>`. The body owns the padding and the gap
  between its blocks; the footer is never inside the body or another padded element. A message
  dialog (`panel_framework/modal/message.html`) ends in a Close footer; a dialog that steps
  through a list ends in the stepping footer. The
  discard prompt (`panel_framework/partials/discard_prompt.html`) puts its body in `<c-modal-body>`
  and ends in the same footer.
- A dialog takes one of three shapes. `modal/confirm.html` is one `<form>` holding the body, the
  reason field when `reason_form` is set, and a footer with one confirm button; a subclass keeps
  only its title, body and hidden fields. `modal/message.html` states something and ends in a
  Close the footer focuses (refusals, "unavailable", empty messages). `modal/form.html` is a
  multi-field form that renders `hidden_fields`. A multi-step dialog keeps its own template but still uses `<c-modal-body>`,
  `partials/error_summary.html` and `<c-panel-callout>`.
- A dialog ends in `<c-modal-footer>`: it renders its own Cancel at the left (`cancel`,
  `cancel_href`, `cancel_click`, `focus_cancel`), the actions in the default slot at the right, the
  primary last; three or more group at the right. No template writes a Cancel button or a `cancel`
  slot. `<c-modal-footer stepping="true">` is the exception, for a dialog that steps through a list:
  Previous at the left (`previous` slot), Next at the right (`next` slot), no Cancel, no Close; the
  header X, Esc and the backdrop close it. `<c-button-group>` is for buttons outside a dialog.
- A footer's Cancel or Close calls `cancel()`: it drops the input and never asks to discard. Only
  the header close control and Esc call `requestClose()`, which goes through the dirty-form
  guard.
- A sentence that stands in for panel content the viewer may not see ("Question detail is
  hidden: …") is a plain `<p>` in the panel body, not a callout.
- An error, a warning, a failed request or any other notice on a panel-framework page is
  `<c-panel-callout tone title>` (`info`, `warning`, `error`, `success`): in a panel, a dialog, a
  sheet, a quick view and a panel form's error summary, in a framework template and in an FLS
  template alike. No template or script draws one as coloured text, and none writes
  `role="alert"`: the callout carries it. A message a script fills in is a callout too: a failed
  request shows in `partials/request_error.html`, the one `[data-request-error]` holder, and the
  script sets its text and never builds markup. The one exception is a field's own error, a line
  under its field drawn by `partials/field_error.html`. A callout sits inside a card, a dialog
  body, a sheet or the quick view, never on the canvas. Panel-framework templates use
  panel widgets. `<c-callout>` is for the rest of the site and `<c-admonition>` for markdown
  content only; neither goes in a panel-framework template. Never a hand-built `bg-error/10` box.
  A host renders `<c-panel-callout>` as its own callout. The close control is
  `<c-panel-close-button>`.
- Tone follows the effect. A confirm that deletes a row (Delete, Remove) is `error`; so is one
  that is irreversible without deleting (Restart course); one that flips `is_active` (Deactivate, Reactivate) is `primary`, as the bulk actions are.
- A confirmation is a modal in `#app-modal`, never a page of its own. Without JavaScript the
  confirmation URL renders the page it came from with the same modal chrome open over it, its
  Cancel a link back to that page.
- Body text in a dialog is one size, the base size; only the title in `<c-modal-header>` differs.
  Lists, consequences, notices and errors in the body take no `text-sm`.
- A confirm dialog states what is true now and what the action changes, naming the records it
  touches. It says each thing once: the body never repeats the title, so a bulk confirm titled
  "Deactivate 2 cohorts?" opens its body with the skip lines and consequences.
- A dialog's body is short and is about the dialog's own action. A Deactivate confirm says what
  deactivating changes and that it can be undone. It says nothing about deleting and gives no
  count the decision does not turn on.
- A dialog waiting on a required field (a bulk confirm's picker) shows no prompt and keeps its
  confirm enabled. Submitting without a value returns the dialog with the field's own error under
  the field (`partials/field_error.html`), as any form does.
- A confirm that would change nothing is disabled, and its reason is a
  `<c-panel-callout tone="warning">` in the body ("Nothing to change: all 3 selected learners will
  be skipped."), which the confirm names with `aria-describedby`. The title is the action's label
  ("Add to cohort?") and the body holds no sentence counting zero records. A disabled confirm's
  reason is never in the footer.
- A list of options in a dialog (radio choices, search results) is separated by space. An option
  draws no border of its own and options have no dividers between them; the group's own container
  is the one box.
- A field's hint sits directly under the field as its help text, and a search's empty message
  takes the results' place below it. An empty result list renders nothing.
- The modal host and the side panel clip horizontal overflow and the title wraps, so a dialog
  stays inside the viewport at every width, 375px included, title and every button included.
- A confirm that runs in the request (a bulk action on `BULK_BACKGROUND_THRESHOLD` rows or fewer, whose
  form carries `data-runs-in-request`) locks the dialog: `appModal`'s `running` is true from the
  request's start until `htmx:afterRequest` (any outcome) or the dialog's `close`. While it is
  true, the footer Cancel (`<c-modal-footer>`) and the header close control
  (`<c-panel-close-button>`) are disabled, Esc does nothing, and a `role="status"` line in the
  body, `bulk-run-status`, reads "This is running and can't be stopped. Wait for it to finish."
  Cancel and the close control name it with `cancel_describedby` and `describedby`. Every host
  of those components declares `running` (the CSP Alpine build throws on an undeclared name), false
  when it has no in-request run. The picker's refresh requests never set it.
- A dialog's loading text ends in the ellipsis character "…", and its `hx-disabled-elt` is
  `find button[type='submit']`.
- Every sheet and dialog shares one chrome: on a phone it rises from the bottom with rounded top
  corners (`bottom-sheet` / `bottom-sheet-bare`) and opens with a header holding the title and a
  close control (`aria-label="Close"`, `<c-icon name="close">`), as `#quick-view`,
  `<c-modal-header>` and the filter sheet have.
- The shell side panel (`side-panel-dialog` in `_base_interface.html`: the educator navigation,
  the learner course outline) is shell navigation, not a framework sheet. On a phone it rises as a
  bottom sheet with no header and no close control, and closes by a backdrop tap, Esc or
  device-back.
- `#quick-view` opens with `show()` at every width, never `showModal()`: no scrim, no inert page,
  the list behind it stays tappable. `#app-modal` is the modal; it dims and blocks the page.
- The quick view header's "Open full page" icon (`#quick-view-open`, its href taken from the
  trigger) is the quick view's one link to the record's full page. A `QuickView` template's body
  carries no link of its own to that page.
- A preview opens in `#app-modal` at the wide size, titled "<title> (Preview)" with its type
  chip. The title says it is a preview, so no callout does.
- `#app-modal` has one wide size, for previews only; no other dialog widens. A fragment opts
  in by putting `data-modal-size="wide"` on its root. It changes the width (about
  `min(92vw, 64rem)` from 640px up) and the max-height (95dvh); the height, the scrolling and the
  sticky header stay the shared rule's.
- Only a dialog's body scrolls. The header and footer stay put and span the dialog's full width,
  so their rules reach both edges, and the body has the same padding left and right.
- The body shows that it scrolls: its scrollbar track is always visible, and a fade sits at the
  body's bottom edge while content lies below the fold, gone once the end is reached.

### Selection bar

The selection bar shows only while rows are selected or a bulk run is going. It has one position
at every width: it replaces the whole toolbar above the table and sticks under the site header
while the page scrolls. From `md` up it is one row at the toolbar's height. On a phone it may be
taller than the toolbar. Search, filters and export are out of reach until the selection clears.
Every control stays inside the bar at 375px.

- Actions are ghost, text-only, `size="small"` buttons. `promote_bulk_actions` gives the first
  `PROMOTED_BULK_ACTION_COUNT` (4) permitted non-destructive actions a button each, from `lg` up.
- On a phone the bar lists every action, one per line, each starting at the same left edge under
  the count, destructive ones last in error text. There is no "More" menu on a phone; the bar
  scrolls when the actions run past its height.
- From `md` to `lg` every action, promoted ones included, sits under "More", so the bar holds the
  count, "Select all N", More and Clear on one row.
- From `lg` up, every action without a button sits under a "More" menu. A destructive action (`BulkAction.destructive`, a
  `variant` of `"error"`) never takes a button: it is last in the menu, in error text, under a rule
  when a non-destructive entry sits above it.
- The count reads "N selected". "Select all N" (a `variant="link"` button) selects every row the
  filters match, and reads "Deselect all" once it has. "Deselect all" empties the whole
  selection, as Clear does; it does not go back to the rows ticked before. "Clear" empties the selection and sits alone at the right edge.
- Changing page, sort or filters clears the selection.
- More is a `<c-dropdown-menu>`. Without JavaScript it is a `<details>` with the same panel, rule
  and error tone, never a row of loose buttons.
- A bulk result states counts: the headline "N records changed", then one line per skip reason
  ("N records already up to date"). It names only the rows that failed, never the skipped ones.

### Adding and editing records

- Adding a record by hand is a form for one record with "Add" and "Add and add another"
  so a person adds one, reads the outcome and adds the next. `ADD_ANOTHER_BUTTON` is the one
  "Add and add another" button. In `form_valid`, `wants_add_another(ctx)` detects it and
  `add_another_response(ctx, events, "Added <name>.")` returns the dialog again with an empty form
  and that status message, keeping it open while the panels behind it refresh. Put the button
  ahead of "Add" in `submit_buttons` (`CreateInstanceAction` does). A textarea that asks for one record per line is an import wearing a form's
  clothes; a list goes to an import page with a preview.
- A record's own name is a field on its Settings panel, posted inline to the `edit` action
  (`renders_in_footer = False`), not a dialog. Dialogs are for confirmations and multi-field forms.
- A form in a panel is a `FormPanel`, which lays every form out the same way: the fields stacked
  one under another in a column capped at `max-w-md`, each with its label above, its help text and
  its error under it. Two fields never share a row and no field stretches to the panel's width. A
  panel adds content around the fields through the `panel_form_before` and `panel_form_after`
  blocks; no panel template includes `partials/inline_record_form.html` itself.
- A form in a panel puts its submit button(s) in the card footer (the `actions` slot,
  right-aligned above the rule, where Deactivate sits), never beside or under the fields. The
  fields and their error lines stay in the body. `FormPanel`'s template renders
  `partials/inline_record_form.html` in `panel_body` and fills `panel_actions` with
  `{{ block.super }}` then `partials/inline_record_form_submit.html` (`form_id`, optional `label`).
  The submit names its form with `form=`, so the form posts with JavaScript off and the button
  survives a 422 swapping the form; the form points `hx-indicator` and `hx-disabled-elt` at the
  button's id (`<form_id>-submit`). A form the framework does not render follows the same shape.
- On an allauth management page (`allauth/layouts/manage.html`), allauth's layout-specific
  elements carry the panel shape: `allauth/elements/h1__manage.html` draws the heading as the
  header band with the toggle, `form__manage.html` draws each form as a card with its buttons in
  the footer, and `button__manage.html` makes those buttons small.
- An inline form works with JavaScript off: `partials/inline_record_form.html` carries a method,
  an action and a CSRF token, and a `FormPanelAction` with `renders_in_footer = False` answers a
  POST that has no `HX-Request` header with a 303 to the page, the save or the field errors as a
  flash. A template that renders its own inline form carries the same three, and a test that
  reads such an action's fragment sends `HX-Request: true`.
- Entering an email for a person who may already exist searches as you type and offers the
  matches, so the person picks rather than remembers.
- An inline form in a panel (a record's name on its Settings tab) shows a field error as one line
  under its field: the message alone, never prefixed with the field's label, with `role="alert"`,
  and the input names it with `aria-describedby` and carries `aria-invalid`. It gets no notice
  box and no error summary.
- An element that takes focus only by script, so a screen reader announces it (a result heading,
  a notice, an error summary: `tabindex="-1"`), shows no outline. One shared rule does this.
  Buttons, links and fields keep their focus rings.

### Forms with a file field

A `ModelForm` with a `FileField` or `ImageField` on a `FormPanelAction` (`EditAction`,
`CreateInstanceAction`), in a dialog or the inline record form, uploads with no host code beyond
the form. The framework does the rest:

- A form with a file field posts as `multipart/form-data` (`form.is_multipart`, in `modal/form.html`
  and `partials/inline_record_form.html`).
- A field whose widget is exactly Django's `ClearableFileInput` gets `PanelClearableFileInput`:
  "Current file:" and the basename, and a "Remove" checkbox when the field is not required. A form
  that declares a widget of its own, a subclass included, keeps it.
- A browser cannot be handed a file back, so after a 422 the file input is empty. Each file field
  the person had filled in and that has no error of its own gets `CHOOSE_AGAIN_MESSAGE`.
- While a file is going up, the submit button's loading text reads "Uploading…".
- The discard prompt counts a chosen file as a change.
- A request that fails with nothing to swap in (a 413 or 5xx, a network error, a timeout) shows an
  error callout, the form's `partials/request_error.html`, and Save works again. A
  413 says the file may be too large; anything else says the changes could not be saved. A 403
  or 404 from a user's own submit reloads the page instead, except inside
  `[data-htmx-owns-errors]`; any other 403 or 404 gets the message. Every form a dialog submits
  includes the partial, a template that renders its own form and the bulk confirm form included.
- A form whose failure the generic message misdescribes passes its own to the partial as
  `message`. The bulk confirm form does: a failed run may have changed some
  records, so "could not be saved" is wrong there.

The host owns:

- The storage alias on the model field, chosen per `Skill(fls-dev:file-storage)`.
- Size and type validators on the form or the model field. The framework limits neither.
- A reverse-proxy body limit (nginx `client_max_body_size`) at or above the largest file the
  validators allow. Below it, the proxy answers 413 before Django runs and the person sees the
  "file may be too large" message, not a field error. A proxy that drops the connection mid-upload
  shows the generic request error instead.
- A form that accepts Django's `(data, files)` arguments. `FormPanelAction.get_form_kwargs` passes
  `files`, so a form whose `__init__` is `def __init__(self, data=None, *, ...)` raises
  `TypeError`. Take `files` after `data` and pass both to `super().__init__(data, files)`.

A response that carries the out-of-band toast from `partials/messages.html` gets no framework
message: the toast is the message. A host that shows a failed response some other way sets
`event.detail.requestConfig.panelErrorShown = true` in its `htmx:beforeSwap` handler; without the
flag, the person sees both.

A `refresh_on_change` request is a GET and carries no files, so a file field's errors do not stop
the dialog re-rendering, and a file already chosen is dropped. Put file fields after the fields
that refresh the dialog.

The "Remove" checkbox's id is the file input's id plus `_clear`, so it follows the form's prefix
and `auto_id`.

### Placement

A control sits beside the thing it changes, as the brand's visual system says; a Settings panel
holds only the actions with no home of their own. A panel that lists a thing the person is meant
to act on offers those actions on that panel, and each row links to the thing's own page. Which
page of an app holds which action is that app's skill.

### Padding, gaps and phones

- Every control has padding on all four sides. The base `<select>` rule draws its chevron inside
  the end padding, clear of the edge.
- Siblings sit apart through the container (`gap-*` or `space-*`); children carry no margins.
- A list value in a details panel sits flush with its label: the bullets line up with the label's
  first letter. Override the base `ul` margin (`ml-0`) and keep wrapped lines under the text.
  Its items sit close together: override the base list spacing (`space-y-1`, `py-0` on each item).
  The exception is a list of rows that each carry a title, a muted line and a bar (the learner
  table's Courses cell): `space-y-2`, at least 8px, with no rule or box between rows.
- On a phone a button is as wide as its label and as tall as at desktop; its 44px hit area is
  invisible (see Triggers and buttons).
- A standalone text link (a name alone on its line or in a row, not part of a sentence) gets an
  invisible 44px-tall hit area on a phone, the way a button does, and sits far enough from the
  control beside it (a quick view icon) that the two hit areas never overlap. A link inside a
  sentence or a comma-separated list stays inline text at its text height (the inline exception
  of WCAG 2.5.8).
- A status badge stays on one line, so its label is short: a few words naming the state, short
  enough to fit a 375px phone card's value cell. The detail goes in the flag's reason beside it,
  never in the label. A reason shows only when it adds a fact the badge lacks (a number of days);
  a sentence that restates the badge is left out. Two badges never say the same thing: a status
  badge that already covers a flag ("Not started" and "No recorded activity") shows alone.
- Vertical space follows one scale, and the components own it:
  - 4px (`space-y-1`) inside one field: the items of one list value (8px, `space-y-2`, for course
    rows).
  - 12px (`gap-y-3`, `mt-3`) between the fields of a card or an inline
    `<c-panel-definition-list>`, and between a card's title block (name, email) and its fields.
  - 16px (`py-4`) above and below a card's content, with the list's rule between cards.

  So a card reads as title, then fields, each field distinct, and a list value stays tighter than
  the space between fields. A card template takes this spacing from `<c-panel-definition-list>`
  and `<c-data-table-card>`, plus `mt-3` above its fields; it sets no `gap-y-1` or `mt-1` of its
  own.
- Every card value except the title reads `<column header>: <value>` ("Type: Form") through
  `<c-panel-definition-row label>`; no value floats under the title without its label. A custom
  `card_template_name` labels its values the same way the default card does.
- A card's buttons sit in its item footer (`data-item-footer`, `mt-3`), 12px under the last field,
  never pressed against it. A card that holds both per-item buttons and whole-row buttons (a staff
  card: each role's buttons, then the person's) draws one rule above the whole-row buttons. The
  rule spans the card's content column, not the card edge to edge. A card with only whole-row
  buttons draws no rule.

## What enforces it

`tests/invariants/test_templates.py` in the package repo fails on most of the above before
QA looks. FLS applies the same rules to its own templates through
`panel_framework.testing.template_rules`, in `freedom_ls/educator_interface/tests/invariants/test_panel_template_rules.py`
and `freedom_ls/base/tests/invariants/test_panel_template_rules.py`. The package's tests: `test_no_control_link_is_hand_styled`, `test_every_anchor_with_visible_text_carries_its_own_classes`,
`test_every_framework_action_trigger_is_small`, `test_every_dialog_ends_in_the_modal_footer_not_a_button_group`,
`test_the_modal_host_and_the_side_panel_clip_horizontal_overflow`, `test_the_filter_sheet_has_a_close_control`,
`test_the_quick_view_is_never_modal`, `test_the_base_select_rule_draws_its_own_chevron_inside_the_end_padding`,
`test_no_panel_component_uses_raw_colours`. For dialogs it also has
`test_every_dialog_is_a_header_a_body_and_a_footer`, `test_no_dialog_footer_sits_inside_the_body`,
`test_no_dialog_pads_its_own_body`, `test_every_dialog_renders_one_modal_footer_outside_its_body`
(one footer per step, none in a template that extends one),
`test_no_dialog_template_hand_writes_what_a_component_owns` (no Cancel button, `text-sm`,
`px-6 py-4` or `bg-error/10`), `test_no_framework_template_calls_the_host_callout` (no `<c-callout>` in any framework
template), `test_no_fls_panel_template_calls_the_site_callout` (none in any accounts or educator
interface template either), `test_only_the_callout_and_the_field_error_draw_an_alert` (no
`role="alert"`, `text-error`, `bg-error/` or `bg-warning/` in a framework, educator or accounts
template outside the callout, the field-error partial and the components listed in the test),
`test_every_request_error_holder_is_the_shared_partial`,
`test_the_request_error_script_builds_no_markup`, `test_every_dialog_loading_text_ends_in_the_ellipsis_character`,
`test_every_dialog_disables_only_its_own_submit_buttons`,
`test_no_dialog_form_with_a_find_selector_holds_an_element_that_issues_its_own_request`,
`test_no_educator_module_sets_the_modal_trigger_template_by_hand`,
`test_no_template_hand_writes_a_table_outside_the_table_components`,
`test_no_button_hand_writes_a_touch_height`, `test_no_panel_button_rule_sets_a_touch_height`,
`test_every_expand_chevron_turns_when_its_control_opens` and
`test_every_entry_trigger_names_its_entry` (every `<c-modal-trigger>` in
`editable_list_entry_triggers.html` passes an `aria_label` naming its entry). Action placement:
the package's `test_an_add_action_renders_in_the_panel_header_and_the_rest_in_the_footer` and
`test_every_framework_add_action_renders_in_the_panel_header`, and FLS's
`freedom_ls/base/tests/invariants/test_panel_action_placement.py`, which runs
`panel_framework.testing.action_rules.add_actions_not_in_header` over every FLS `PanelAction`:
an action whose label starts with Add, Create, Register, Import or New and that renders in the
footer fails it. In the browser,
`assert_canvas_holds_only_boxes` (`freedom_ls/tests/playwright_helpers.py`) fails on any
visible text or control on `.panel-canvas` with no `[data-panel-box]` ancestor; the section smoke
test, the dashboard, import and account-page flows call it. Call it from the browser test of any
new page. `educator_interface/tests/playwright/test_touch_targets.py` checks that a small button keeps its
desktop height on a phone and that its hit area is 44px, a dialog footer's buttons included, with
no overlap between them.
Run that file after any change to a panel template.

`freedom_ls/base/tests/invariants/test_app_templates_use_app_components.py`
(`test_app_templates_use_no_content_widget_or_callout_level`) fails on a content-engine widget such
as `<c-admonition>`, or a `level=` on `<c-callout>` or `<c-panel-callout>`, in any app template
outside the content engine. `test_app_templates_hand_build_no_admonition_look` in the same file
fails on a thick start border (`border-s-4`/`border-l-4` and up, or an arbitrary width) in any of
those templates: that is the admonition look, built by hand.

Three guards cover the standalone backend:

- `tests/test_import_guard.py` in the package repo parses every `.py` file in the package and fails
  on any import of a `freedom_ls` module. Reach host behaviour through a setting, as the site
  resolver does. It runs in the package repo.
- `tests/invariants/test_bulk_run_scoping.py` in the package repo, and
  `freedom_ls/educator_interface/tests/invariants/test_bulk_run_scoping.py` for FLS's own code,
  parse every production `.py` file (`tests/` and `migrations/` directories excluded) and fail on
  any `BulkActionRun.objects.<method>` other than `for_site`, `for_request` and `create`, on
  `BulkActionRun.objects` kept in a variable, and on any use of `BulkActionRun._default_manager` or
  `_base_manager`. A bare `.filter()`, `.get()` or `.all()` reads every site's runs. The package's
  one allowance is the worker's `_base_manager` read in `bulk_runs.py`, which filters by the site id
  its task was given. `BulkActionRun.site` has `related_name="+"`, so there is no
  `site.bulkactionrun_set` to read through.
- `REQUIRED_ICON_NAMES` in the package's `checks.py` lists the icon names the framework's templates
  draw. A framework template draws an icon with `<c-panel-icon>`, never `<c-icon>`; FLS's wrapper in
  `freedom_ls/base/templates/cotton/panel-icon.html` forwards it to `<c-icon>`. The framework's
  default reads each icon's paths from `templates/panel_framework/icons/<name>.html`.
  `uv run manage.py check` reports E010 for a name `c-panel-icon` cannot render and W003 for one it
  renders empty. When a framework template draws a new icon, add its name there and its body
  template beside the others, in the package repo.

`freedom_ls/base/tests/invariants/test_panel_form_buttons.py` fails on any panel template whose `panel_body`, or a
template it includes, renders a submit button. `accounts/tests/test_allauth_pages.py` checks an
allauth management page puts the toggle and the `<h1>` in one row of the header band and its form
in a card with the buttons in the footer, and `accounts/tests/playwright/test_profile_picture_flow.py`
measures footer placement and the toggle's position beside the heading at phone and tablet widths.

Three more files sit beside the template invariants in `tests/invariants/`:

- `test_reason_mixin.py`: every `ReasonMixin` subclass submits through the mixin's `handle_submit`.
- `test_alpine_registration.py`: every `x-data` name a framework template uses is registered by
  `Alpine.data` in `alpine-components.js` or `shell-components.js`, unless the host supplies it.
- `test_public_names.py`: a file outside the framework imports only names a framework module lists
  in `__all__` (and no private module), and every `__all__` entry exists.

## Visual checklist

What QA checks in a screenshot of a panel-framework page, at every viewport.

- A link that acts as a control (a name, a back link, a row, "Edit", a choice in a filter menu)
  has the look of that control, with the prose underline absent.
- Row, card, toolbar and pager buttons are the small size at every width, with no taller look on a
  phone; a dialog footer's buttons are full size from `md` up and small below it. Each button's
  variant matches its place (outline in rows, cards, toolbar and pager, a Remove or Delete trigger
  included, never red; text-only in the selection bar). Buttons that sit together have a gap between them.
- The selection bar is one row, as tall as the toolbar it replaced, from `md` up; at 768 it shows
  the count, "Select all N", More and Clear, with no promoted action buttons.
- A panel's Add, Create, Register and Import buttons sit in the panel header, to the right of the
  heading (below it on a narrow card), never in the footer under the list.
- A list row's or card's Edit, Remove and other entry buttons sit in a footer under the entry's
  title and detail: every entry's buttons start at the title's left edge, the same distance under
  its text, side by side, each as wide as its label.
- Every control has padding on all sides and a select's chevron sits clear of its edge; at the
  phone viewport a button is as wide as its label.
- At the phone viewport a standalone text link (a name in a row) has a 44px-tall tap area that
  does not overlap its neighbouring icon's; a link inside a sentence or a comma list is exempt.
  Every status badge sits on one line inside its card, no edge past the card's border.
- In a card, the fields have clear space between them, more than between the items of one value,
  and the title block stands apart from the fields.
- A dialog's Cancel sits at the left and its actions at the right (a stepping dialog has Previous
  at the left and Next at the right, and no Close); two buttons in one row never share a bare verb.
- A panel that lists things to act on has those actions on the panel, and each row links to its own
  page.
- The table footer states the entry count at the left, in line with the pager, on a single-page
  table and a paged static table too; hovering an empty table's message tints nothing.
- A list of records in a panel has the same fields in the same places on every row, never
  dash-joined sentences; a row of figures lines its labels up in columns at every width; a person
  in a list row has a small name and a small avatar centred on the name's first line; a person's
  badges sit on a line under the name and email, their left edge on the name's left edge; an
  expanded row that names the parent row's person again shows the name with no second avatar.
- A bulk confirm that runs in the request shows its Cancel and close control disabled and the
  "This is running and can't be stopped" line until it ends; Esc does nothing meanwhile.
- An error or a warning is a toned callout box with its icon, in a dialog, a panel, a sheet and
  the quick view, never a bare red or muted line; a field's own error, one line under its field,
  is the exception. A dialog whose request fails (a 5xx, a network error, a timeout) shows an
  error callout in its body and unlocks; a failure is never silent.
- A disclosure, filter chip or menu button shows the icon chevron, never the browser's triangle,
  and the chevron turns up while open; a group opened inside a popover draws no second box.
- A confirmation shows as a modal over the page it came from, JavaScript on or off; body text in a
  dialog is one size.
- A bulk picker dialog with nothing chosen shows no prompt and an enabled confirm; submitted
  empty, it shows the field's error under the picker. A confirm with nothing to change is disabled
  under a warning callout, and its footer holds Cancel and the confirm on one line.
- No dialog body repeats its title, and a Deactivate dialog does not mention deleting.
- Fields in a panel form sit one under another in a narrow column; none shares a row or runs the
  panel's width.
- A quick view eye sits right after its record's name, level with the name's first line at every
  width, never at the row's far end.
- A list that has more records than fit shows a pager, never a bare "Showing N of M".
- No badge is followed by a sentence saying the same thing, and no two badges on one row say the
  same thing.
- A long filter list has a search field above its options.
- On cards, "Select all on this page" sits above a rule, clear of the first card. On a card with
  per-item buttons, one rule the width of the card's content separates them from the whole-row
  buttons below.
- An empty state has even padding on all sides and is no taller than a few rows of the list it
  stands in for.
- A bulk result shows counts ("N records changed", "N records already up to date") and names only
  failed rows.
- The selection bar sits above the table, in the toolbar's place, at every viewport, and stays in
  view while the page scrolls. On a phone its actions are one per line on one left edge, with no
  "More".
- The table toolbar is one row at tablet and desktop widths; the search field is the part that
  shrinks.
- A numbered list with per-entry actions (the course outline) is a data table: rows spaced by
  their cell padding only, the chevron and the small action button inside the row next to its text.
  A short editable list is an `EditableListPanel`.
- A preview dialog is titled "<title> (Preview)" with its type chip and carries no "this is a
  preview" callout; the dialog shows its scrollbar and a bottom fade while more content lies
  below.
- A sheet on a phone has rounded top corners and a header with a close control. The shell side
  panel has no header and no close control, and closes by a backdrop tap or Esc. A quick view
  leaves the page behind it undimmed and tappable, a modal dims it. A quick view has one link to
  the record's full page, the header's "Open full page" icon, and none in its body.
- A dialog, sheet, table or selection bar (More menu included) stays inside the viewport at every
  width, title and every button included. A table with action columns is cards at 768 and beside
  an open quick view, with no button cut off or behind a sideways scroll. In a table that scrolls
  sideways in its own region, every person's name is readable and no badge wraps; at the phone
  viewport no column is cut off, and no row-header column is pinned.
- A page header states each fact once and shows a state badge only for a state that differs from
  the default; a list page starts at its heading and toolbar, with help in a dialog or the docs
  rather than a paragraph above the list.
- A list value in a details panel has its bullets in line with the start of its label, and its
  items sit close together, with less gap than between two rows; the learner table's course rows
  are spaced at least 8px, with their thin bars and percentages lined up.
- A control sits beside the thing it changes; a Settings panel holds only actions that have no
  home beside the thing they change.
- Each panel does one job: no panel holds a second heading for a different job, and no panel
  header has a rule under it.
- Every dialog has a header, a body and a footer, with the header and footer rules running the
  full width of the dialog, edge to edge, and the footer buttons lined up with the body text and
  the close control. The body's padding is the same left and right, and only the body scrolls.
- A heading, notice or error summary that takes focus so a screen reader announces it shows no
  focus box; a button, link or field does.
- A field error in an inline panel form is one line under its field, without the field's label.
- A panel that holds a form shows its Save (or other submit) in the card footer, right-aligned
  under the footer rule, never on the field row or under the fields.
- At phone and tablet widths the navigation toggle sits at the left of the page heading, on the
  heading's line; it never has a row of its own above the heading.
- Nothing sits on the grey canvas except bordered boxes: no loose text, notice, date line, button,
  stepper or empty state between or beside the cards. A notice is inside the card it is about, and
  the date a card's figures are from is the muted line under the card's title.
- Every page of a panel-built area shows the header band, the grey canvas and bordered cards; no
  page shows its content bare on white in the content column. Set-password and reauthenticate are
  the exception: they show the entrance layout, with no sidebar.
- A list of records the person acts on has each row's actions on that row's line, with no radio
  column.
- Options in a dialog (radio choices, search results) are separated by space, with no box around
  each option and no line between them; an empty result list draws nothing.
- A table row's per-item buttons sit on their item's line in their own column, and the
  whole-row buttons sit in the last column.
- On a card, each item's buttons sit under that item; no card lists every item's buttons together
  under one label.
- Content embedded in a panel shows no second header or rule, starts on the panel's left padding,
  and a bottom bar keeps the card's rounded corners.
- A row the viewer cannot act on shows its fields and an empty buttons column, with no
  explanatory note or link in its place; where a spec keeps a withheld action, it is a disabled
  button with a short label ("Needs permission") and no text beside it. Clicking it does nothing.
- No cell or card footer that holds a button also holds a sentence; no text wraps beside a button.
- Every card value but the title has its column header before it ("Type: Form"), and the card's
  buttons sit 12px under the last field.
- A sentence standing in for withheld panel content is plain body text, with no callout box or
  icon.
