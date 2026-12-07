# Help widget

Spec 1 of 5 in the Contextual help effort. Read the "Contextual help" section of
`spec_dd/1. next/roadmap.md` first: it holds the build order, what this spec depends on and may
run beside, the decisions already taken and the assumptions every idea in the effort makes.

## What

The panel framework gets one optional help widget: a help icon that opens a short explanation. A panel, a column, a details row or an action takes a `help_text` and the framework draws the icon in the right place. The change is made in the `django-panel-framework` package, in the worktree paired with the current branch (`xpkg:extracted-packages`), with its reference doc and the `panel-framework` plugin skills.

## Why

Educators meet words and buttons whose consequences they cannot guess from the label. The framework has no help affordance today: a form field's `help_text` is a hint under the field, and the `fls-dev:panel-framework` rule sends all other help to a dialog the page opens or to the docs. `educator-interface-helptext-and-plugin-hygene-5-educator-help-text` needs a widget to put text in. Building it once in the package lets every panel, table and action in any host use it the same way.

## What is settled

Where help attaches:
- `Panel` takes optional help shown in its title area. This includes plain panels such as list panels.
- `Column` takes optional help shown in its header, and as the label when the table renders as cards. A header-less column needs a visible header label to carry help.
- A details row takes optional help beside its label.
- An action takes optional help. The icon sits beside the button, never inside it: a control inside a `<button>` is invalid HTML.
- One column-header help may explain several buttons in that column. It shows inert, non-clickable copies of them, built from the real button component, so they follow the theme. It never renders a real trigger.

Content:
- Content is a template slot. It is plain text now, with room for richer content later. It never goes through `|safe`.
- Help never holds the only copy of a consequence. That stays in the confirm dialog or the hint text.
- Tooltips remain only for the labels of icon-only buttons. They are not help.

Behaviour:
- The trigger is a real `<button>` with an accessible name.
- Click, tap and Enter toggle a pinned open state.
- On hover-capable, fine-pointer screens, hover previews the help. This meets WCAG 1.4.13: Esc dismisses it, the pointer can move onto it, and it stays until dismissed.
- Esc closes it and returns focus to the icon.
- Only one help is open at a time.

Contract and rules:
- The icon contract gets a new help icon name. It is added to `REQUIRED_ICON_NAMES`, given a body file, listed in the Icons block of `CUSTOMISING.md`. FLS maps the name in its icons app when it pins the release.
- The `fls-dev:panel-framework` rule "help lives in a dialog the page opens, or in the docs" changes to allow this widget.
- The widget is built from framework components only (`c-panel-*`, `c-panel-icon`, `c-panel-button`), with theme tokens, and follows the package's invariant tests. It needs a component test and a reference-page example.

Docs:
- The package's reference doc gets the widget's behaviour and API.
- The `panel-framework` plugin skills get where help goes, including the column-header rule: help for a button in one column goes once in that column's header.
- The plugin names the `helptext-authoring` skill, through its config, for how to write help text. It does not repeat the writing rules.
- The plugin holds no FLS words. FLS placement rules stay in `fls-dev`.

## Open until the spec

- The announcement pattern: a live region, or an `aria-expanded` disclosure.
- A native popover, or an Alpine-only component (the package uses the CSP Alpine build, so `x-data` values are registered names).
- The hover delay.
- The mobile layout for long content.
- Quick view and tab help. A tab label is a link, so a control inside it would nest interactive content; the child panel's own help may cover it.
- How the inert button copies are marked (`aria-hidden` with `inert`, or another way) so they stay out of the one-primary-per-panel count.

## Out of scope

- Writing any help text, which belongs to `educator-interface-helptext-and-plugin-hygene-5-educator-help-text`.
- The rules for writing help text, which belong to `educator-interface-helptext-and-plugin-hygene-4-helptext-authoring-plugin`.
- Help on filters, form fields (their `help_text` hint stays as it is), animations, diagrams, a help centre, guided tours, and the learner interface.

## Resources

- `spec_dd/1. next/educator-interface-helptext-and-plugin-hygene/research_panel_framework_help_hooks.md` (moves into this directory): attach points, the icon contract, invariant tests, the inert button question.
- `spec_dd/1. next/educator-interface-helptext-and-plugin-hygene/research_help_patterns.md` (stays in the parent).
- `spec_dd/1. next/educator-interface-helptext-and-plugin-hygene/design_brief.md` (stays in the parent): the help icon and its open state. Build to this design.
- Blocked by `extract_panels_framework-6-claude-plugin`, whose plugin skills and `docs/reference.md` this spec edits. Collides with `educator-interface-data-table-columns-and-filters`, which also changes `Column` and the data table header.
