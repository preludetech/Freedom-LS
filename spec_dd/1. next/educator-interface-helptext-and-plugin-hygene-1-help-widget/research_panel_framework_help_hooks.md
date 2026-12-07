# Research: where a help widget attaches in the panel framework

Source read: package main checkout `/home/sheena/workspace/software_factory/django-panel-framework.git/main`
(`PKG` below = `PKG/panel_framework`), the paired worktree
`.../django-panel-framework.git/extract_panels_framework-6-claude-plugin` (the plugin spec's branch),
`claude_plugins/fls-dev/skills/panel-framework/SKILL.md`, and the FLS icons app. No Bash was available, so
nothing was run; everything below is from reading files.

## 1. How things are declared and rendered, and where `help_text` would attach

No framework class has a help/tooltip/popover attribute today. The only `help_text` uses are Django form
field help text and `ReasonForm.reason_help_text` (see "Already exists").

| Thing | Declared in | Rendered by | Natural attach point |
| --- | --- | --- | --- |
| Panel (`Panel`, `PanelStack`, `TabSet`, `DataTablePanel`, `InstanceDetailsPanel`, `EditableListPanel`, `FormPanel`) | `PKG/panels.py`: class attrs `title`, `template_name`, `region_template_name`, `model`, `children`, `capability`, `refresh_events`, `card_flush`. The panel instance is bound per request from `PanelContext` | `templates/panel_framework/panels/_panel_base.html` wraps `<c-panel-card :title="title" heading_level="2">`; the card is `templates/cotton/panel-card.html` (vars `title description heading_level landmark flush`; slots `header_action`, `actions`, default) | A new `Panel.help_text` class attr (beside `title`), passed to `<c-panel-card>` and drawn in the header `<div class="min-w-0">` after the `<h2>`. `panel-card` is also used hand-placed, so the card gets the matching var |
| Tab (panel tab) | A `TabSet.children` entry; its `title` is the tab label. `TabSet.get_tabs()` (~line 378 of `panels.py`) returns one entry per shown child: name, label, count | `templates/panel_framework/panels/tab_set.html`; Alpine `tabStrip` in `alpine-components.js`; markup is navigation links, not an ARIA tab widget (test `test_tab_set_markup_is_navigation_not_an_aria_tab_widget`) | A tab label is a link, so a help control inside it would nest an interactive element in a link. The child panel's own `help_text` (its card heading) is the safer place |
| Data table column header | `Column` dataclass in `PKG/tables.py` (line ~199): `header`, `template_name`, `attr`, `text_attr`, `sortable`, `sort_field`, `header_class`, `header_hidden`, `cell_class`, `card`, `empty_text`. `BadgeColumn` and `RelatedListColumn` subclass it | `templates/cotton/data-table.html`: `<th scope="col" ...>` around lines 116-136 prints `header.column.header`, as a sort link when sortable, as `sr-only` when `header_hidden`. Cards: `data-table-card.html` line 91 `<c-panel-definition-row :label="column.header">`. Sort menu: `partials/table_toolbar.html` line 35 prints `header.column.header` in a `<c-panel-button>` | A new `Column.help_text` field. It would show in the `<th>` (next to, not inside, the sort link) and, if wanted, in the card's definition row label. Because `Column` is a dataclass, a typo'd name fails loudly |
| Data table filters / toggle filters | `PKG/filters.py`: `TableFilter`, `ChoiceFilter`, `RelatedChoiceFilter`, `BooleanFilter`, `ToggleFilter`, `PeriodFilter` (key, label, field...) | `cotton/panel-filter-toggle.html` (a `<details>` chip popover), `partials/table_toolbar.html` | `TableFilter` would be the place if filters ever need help; not asked for |
| Details rows | `InstanceDetailsPanel.detail_row(label, value, kind)` returns a dict `{label, value, kind}` (`panels.py` ~624) | `panels/instance_details.html`, `cotton/panel-definition-list.html`, `cotton/panel-definition-row.html` (`<dt>{{ label }}</dt><dd>`) | Optional extra key in the dict and a `help` var on `panel-definition-row` |
| Form fields | Plain Django `Form` fields, in `FormPanel` / `FormPanelAction.form_class` | `templates/panel_framework/partials/form.html` (lines 6-10: `{% if field.help_text %}<p class="text-sm text-muted mt-1">`), `partials/inline_record_form.html` line 44 (`<p id="{{ field.auto_id }}_helptext" ...>`), `modal/form.html` | Already rendered as a hint under the field. A help widget would be a second, optional channel (for example a widget attr or a form-level dict), not a replacement |
| Actions / triggers / buttons | `PKG/actions.py`: `PanelAction` (`label`, `variant`, `action_name`, `trigger_template_name`, `template_name`, `capability`, `success_events`, `renders_in_footer`, `renders_in_header`, `row_param`); `ModalPanelAction`, `FormPanelAction`, `CreateInstanceAction`, `EditAction`, `ConfirmAction`, `DeleteAction`, `ReasonMixin`, `EditableList*Action` | `{% render_action action ctx %}` (templatetag in `PKG/templatetags/`) picks `trigger_template_name`; default `templates/panel_framework/partials/action_button.html` is one line: `<c-panel-button variant="{{ variant }}" size="small">{{ label }}</c-panel-button>`. Modal actions render `cotton/modal-trigger.html` (a `<c-panel-button hx-get=... aria-haspopup="dialog">`). Buttons are `cotton/panel-button.html` (`<c-vars variant type href ... aria_label aria_describedby dropdown class tone size icon_left icon_right loading>`) and the place wrappers `panel-button-table-cell/-footer/-header/-dialog` | A `PanelAction.help_text` class attr, passed through `render_action` / `trigger_template_name`. A help control inside a `<button>` is invalid HTML (nested interactive content), so it would sit beside the button (inside `<c-data-table-actions>` or the header/footer group), not within it. The idea's "show up inside a button" needs a decision |
| Quick view | `PKG/quick_view.py` `QuickView` (`template_name`, `refresh_events`, `get_title()`, `get_subtitle()`, `get_context_data()`) | Drawer `partials/quick_view_host.html`, trigger `cotton/quick-view-trigger.html` / `partials/quick_view_button.html`; Alpine `quickView` | Title/subtitle are the only slots; a `get_help_text()`-style hook beside `get_subtitle()` would follow the existing pattern. The quick view template body is the host's |
| Dialogs | `modal-header.html`, `modal-body.html`, `modal-footer.html`; `modal/confirm.html`, `form.html`, `message.html` | Same | Header title is the attach point if a dialog ever needs help; the SKILL says "help lives in a dialog the page opens, or in the docs" |

Already exists:

- Django `field.help_text` is drawn as muted text under the field (`partials/form.html`,
  `partials/inline_record_form.html`).
- `ReasonForm.reason_help_text` (`PKG/forms.py` lines 18-54) feeds the reason field's help text.
- The `fls-dev:panel-framework` skill states the current rule: "A list page opens with its heading and its
  toolbar, so the list starts at the top; help lives in a dialog the page opens, or in the docs." A help
  widget changes that rule, so the skill and the visual checklist need an edit.
- A `<c-panel-callout tone="info">` exists for notices, but it is a block, not a widget.

## 2. Tooltip / popover / disclosure components and the icon contract

Framework components (all in `PKG/templates/cotton/`): no tooltip, popover or help component exists.
Closest parts:

- `panel-dropdown-menu.html`: Alpine `panelDropdownMenu` (`alpine-components.js` ~line 1326). A button
  trigger plus a fixed-position panel with `x-show`, click-away, Escape, scroll-close and arrow-key
  navigation. The panel is `role="menu"`, so content must be menu items; it is not suited to arbitrary
  HTML. Slots: default, `trigger`. Vars `class aria_label menu_label trigger_variant trigger_size panel_class`.
- `panel-filter-toggle.html` and `panel-applied-filter.html`: a native `<details>` popover (no JS,
  `list-none marker:hidden`, ends in `<c-panel-icon name="dropdown">`). This is the no-JS disclosure
  pattern, and `test_every_expand_chevron_turns_when_its_control_opens` covers chevrons in it.
- Row detail / child rows: Alpine `rowDetail` and `childRows` (toggle chevron, `aria-expanded`,
  `aria-controls`), `tabStrip`, `filterSearch`, `appModal`, `quickView`, `tableSelection`, `eventRefresh`,
  `refocusAfterRequest`. Shell: `sidePanel`, `refreshTimer` (`js/shell-components.js`).
- `panel-callout.html`: tones `info|warning|error|success`, carries the role itself.

FLS: `claude_plugins/fls-dev/skills/alpine-js/SKILL.md` lists `dropdownMenu` (base), `panelDropdownMenu`
(panel_framework, "changes in the package repo, not here"), `notificationBell` and `messagesPanel`
(header disclosure panels built on `headerPanel`). It lists no tooltip or popover component. No FLS
cotton component named tooltip, popover or help exists (`freedom_ls/icons/templates/cotton/icon.html` and
`freedom_ls/base/templates/cotton/panel-icon.html` are the only icon ones).

Icon contract:

- A framework template draws an icon with `<c-panel-icon name="...">`, never `<c-icon>`
  (`test_no_framework_template_draws_an_icon_through_a_host_component`). Default body per name is
  `PKG/templates/panel_framework/icons/<name>.html`. Names shipped: previous, menu, boolean_true, retry,
  info, error, quick_view, download, next, open_page, filter, search, dropdown, add, close, check,
  boolean_false, loading, more_options, settings, trend_up, sort_asc, sort_neutral, sort_desc, trend_down,
  user, warning, success.
- `REQUIRED_ICON_NAMES` in `PKG/checks.py` lists them. Adding a name needs: the name there, a body file in
  `templates/panel_framework/icons/`, and the `Icons` block in `PKG/CUSTOMISING.md` (the test
  `test_the_icons_block_equals_the_required_icon_names` compares them). The `panel-icon` primitive takes
  `name class aria_label` (`aria-hidden` without a label, `role="img"` with one).
- There is an `info` icon but no `help` / `question` name, in the package or in FLS
  `freedom_ls/icons/semantic_names.py` (which lists `"info"` and no help/question/hint name). FLS's
  `panel-icon.html` forwards to `<c-icon>`, which resolves semantic names through `freedom_ls/icons`
  (`mappings.py`, `data/<set>/icons.json`), so a new name must also be added to FLS's semantic names and
  mappings. Check `fls-dev` icon skill for the exact steps before cutting the spec.

## 3. Docs and plugin structure (spec `extract_panels_framework-6-claude-plugin`)

Package repo today (main): `README.md`, `CHANGELOG.md`, `RELEASING.md`, `DEVELOPING_WITH_A_HOST.md`,
`panel_framework/CUSTOMISING.md` (colours, templates, shell, Tailwind, icons, primitives table, reference
page). The in-progress worktree
`.../django-panel-framework.git/extract_panels_framework-6-claude-plugin` adds:

- `docs/reference.md`: the API reference (sections: Settings, Host requirements, Panels and views,
  Form panels/buttons/rows, Tables and filters, Actions and bulk actions, Dialogs and the quick view,
  Testing, Templates/components/scripts). A help widget's API belongs here, in "Form panels, buttons and
  rows -> Buttons" and "Tables and filters -> The table", plus a new short section if it gets one.
- `claude_plugins/panel-framework/` with `.claude-plugin/plugin.json`; `commands/init.md`, `update.md`;
  `resources/init_steps.md`, `visual_checklist.md`; `templates/config.md`, `settings.json`; and skills
  `panel-framework` (entry: vocabulary, reference page, pointer to `docs/reference.md`, other skills),
  `host-contract`, `defining-a-panel`, `tables-and-filters`, `actions-and-bulk-actions`,
  `dialogs-and-quick-view`, `testing-panels`, `components-and-templates`.
- `.claude-plugin/marketplace.json` at the repo root lists the plugin (per the idea).

Where help-widget docs go (once that spec lands): behaviour and API in `docs/reference.md`; agent guidance
in `panel-framework:components-and-templates` (the component) and `tables-and-filters` /
`actions-and-bulk-actions` (the attributes); the "what to check in a screenshot" line in
`resources/visual_checklist.md`; the component row in `CUSTOMISING.md`'s primitives table; a `CHANGELOG.md`
entry with flags `requires_template_review` / `changed_template_paths` (and `requires_tailwind_rebuild`
if CSS changes). The plugin must contain no FLS words (greppable check), so the `fls-dev` skill keeps FLS
wording and the educator-interface placement rules. The idea's "helptext authoring" plugin placement is
still open and is a separate question from where the widget docs go.

Note the plugin spec is in progress and the worktree is on its own branch, so anything cut now must say
whether it builds on that branch or on package `main`.

## 4. Invariant tests a new component must satisfy

Package `tests/invariants/` (plus `tests/test_import_guard.py`, `tests/components/`):

- `test_cotton_names.py`: no component name owned by two apps unless it overrides a framework primitive
  (so a new `panel-*` name must not clash with a host name).
- `test_templates.py`:
  - `test_every_cotton_tag_in_a_framework_template_is_a_framework_component`: only `c-panel-*`/framework
    components in framework templates (a help widget must be built from them, not `c-icon`, `c-button`).
  - `test_no_framework_template_includes_or_extends_a_path_outside_the_framework`,
    `test_no_framework_template_names_a_host_only_template_or_module`,
    `test_no_framework_template_uses_a_host_button_class`, `test_no_panel_framework_template_uses_safe`
    (no `|safe`: arbitrary HTML content must come from a slot or a template include, not `|safe`).
  - `test_no_panel_component_uses_raw_colours` and `test_forced_colours_rules_live_with_their_components`
    (theme tokens only; `tests/invariants/test_tokens.py` checks every colour role used is defined by the
    reference theme and the theme defines no unused role).
  - `test_the_framework_stylesheet_defines_the_rules_its_templates_use`: new CSS classes need
    `npm run panel_framework_css` in the package.
  - Anchors and buttons: `test_no_control_link_is_hand_styled`,
    `test_every_anchor_with_visible_text_carries_its_own_classes`, `test_no_button_hand_writes_a_touch_height`,
    `test_no_panel_button_rule_sets_a_touch_height`, `test_every_framework_action_trigger_is_small`, and
    the button-wrapper size tests. The 44px phone hit area comes from the shared rule in
    `css/panel_framework.css`.
  - `test_only_the_callout_and_the_field_error_draw_an_alert` (no `role="alert"`, `text-error`,
    `bg-error/`, `bg-warning/` outside the callout and field-error partial).
  - `test_no_template_hand_writes_a_table_outside_the_table_components`,
    `test_every_expand_chevron_turns_when_its_control_opens` (a chevron on a disclosure must rotate).
  - Dialog tests (header/body/footer) apply only if the help content is a dialog; a popover is not.
- `test_alpine_registration.py`: every `x-data` name a framework template uses must be registered with
  `Alpine.data` in `alpine-components.js` or `shell-components.js`. The CSP Alpine build is used
  (vendor `alpine-csp.min.js`), so `x-data` values are names, no inline expressions, and every name a
  component reads must be declared.
- `test_icon_names.py`: `REQUIRED_ICON_NAMES` equals the icon names the templates draw; one body file per
  name. `test_customising_guide.py`: the primitives table has one row per primitive and the listed props
  equal the component's `<c-vars>`; the Icons block equals `REQUIRED_ICON_NAMES`.
- `tests/test_import_guard.py`: no `freedom_ls` import in the package.
- `test_public_names.py`: new Python names a host imports must be in `__all__`.
- `tests/components/`: one `test_<component>.py` per component (render tests via `tests/cotton_helpers.py`);
  the reference page (`PKG/templates/panel_framework/reference/_examples.html`, `PKG/reference.py`,
  `tests/test_reference.py`, `tests/playwright/test_component_reference_flow.py`) shows every component,
  so a new one needs an example there.
- FLS side: `freedom_ls/educator_interface/tests/invariants/test_panel_template_rules.py` and
  `freedom_ls/base/tests/invariants/test_panel_template_rules.py` run
  `panel_framework.testing.template_rules` over FLS templates;
  `test_app_templates_use_app_components.py` bans content-engine widgets and thick start borders;
  `educator_interface/tests/playwright/test_touch_targets.py` (44px hit area, no overlap) must be run after
  any panel template change; `assert_canvas_holds_only_boxes` applies to new pages.

## 5. Can buttons inside help content be non-clickable illustrations of the real button?

Yes, with the existing parts, no new button component needed:

- `<c-panel-button>` renders `<button type="button" class="panel-btn panel-btn-<variant> panel-btn-sm">`.
  It takes `disabled`, `aria_describedby`, `class` and arbitrary attrs through `{{ attrs }}`, so a caller
  can render the same component with `variant`, `size="small"` and the action's label inside the help
  content. The look is the real `panel-btn` classes, so it follows any theme and CSS change.
- It is not inert by default. `disabled` renders a disabled button (the SKILL says a disabled button
  renders `disabled` with no `hx-*` or `x-on`), which is not clickable but is announced as an unavailable
  control and may be drawn dimmed. If the illustration must look enabled and be non-interactive, the
  wrapper needs `aria-hidden="true"` plus `inert` (or `pointer-events-none`) on an element around it; a
  decision for the spec. Rendering `modal-trigger` or `{% render_action %}` must be avoided: they carry
  `hx-get`.
- Constraints from the rules and tests: a `<button>` inside a popover that is itself inside a link, a
  `<button>` or a `role="menu"` is invalid nesting; framework templates may not hand-write button classes
  (`test_no_framework_template_uses_a_host_button_class`, `test_no_control_link_is_hand_styled`), so the
  illustration must use `<c-panel-button>` or the place wrapper (`panel-button-table-cell`, which sets size
  and default variant). The one-primary-per-panel rule counts visible buttons, so an illustrated
  `primary` inside help should not count, which argues for inert/`aria-hidden` markup. Hosts pass the
  button's variant/label from the action, so `PanelAction.variant` and `.label` are what a help template
  would read to draw a matching illustration.
- A real action's trigger is produced by `render_action` from `trigger_template_name`. There is no helper
  that renders a trigger "inert"; the new component or a template tag would be the place for it.

status: ok
