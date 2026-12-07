# Helptext-authoring plugin

Spec 4 of 5 in the Contextual help effort. Read the "Contextual help" section of
`spec_dd/1. next/roadmap.md` first: it holds the build order, what this spec depends on and may
run beside, the decisions already taken and the assumptions every idea in the effort makes.

## What

A `helptext-authoring` plugin in the control plane (`/home/sheena/workspace/control_plane_plugins`). It holds the rules for writing contextual help: the short text behind a help icon beside a heading, column header, row or button. A writer or agent loads its skill before drafting help and gets the rules and the words to use.

## Why

Help text goes stale or turns into noise when each author invents their own rules. `educator-interface-helptext-and-plugin-hygene-5-educator-help-text` needs one place to read how to write it, and other products need the same rules without pulling in FLS or the panel framework. The research in the parent (`research_help_patterns.md`, section 3) collected twelve rules from Microsoft, GOV.UK, Carbon, Primer, Polaris, Intuit and others. They need a home that is not buried in one project's docs.

## What is settled

- `helptext-authoring` is its own generic plugin in the control plane. It names no project and no UI framework, so it works for help outside the panel framework.
- It takes words from `domain-knowledge` and reaches it by skill name. Product words come from the project's vocabulary sources. UI element words (tab, panel, data table) come from the UI framework's vocabulary source. The plugin lists no words itself.
- The panel-framework plugin names `helptext-authoring` by skill name through its config. That wiring belongs to `educator-interface-helptext-and-plugin-hygene-1-help-widget`, not to this spec.
- The control-plane `writing` plugin's prose rules apply to help text and are not repeated. `helptext-authoring` may point at `writing` skills by name.
- The rules it holds:
  - Say only what the label cannot. Do not repeat visible text.
  - Help is supplementary. It is never the only copy of a consequence or of anything the reader needs to finish a task or avoid harm. That goes in the page, a field hint or the confirm dialog.
  - One to three short sentences, about 200 characters. Longer text goes to a disclosure or a docs page.
  - Plain text. No headings, bold or tables, and no links in a hover bubble.
  - Sentence case, with full sentences and punctuation for definitions and instructions.
  - Name UI elements by their exact visible label, in the same case, never a synonym.
  - Explain what the thing is and why it exists. Leave consequences, irreversibility and "are you sure" to the confirm dialog.
  - Not for errors, warnings or status. Do not explain a disabled control in help on that control; show that inline.
  - Add help sparingly: only where the label is genuinely ambiguous. If many labels need help, fix the labels.
  - Front-load the key fact and cut filler such as "This is where you can...".
  - How to write one help that explains several buttons, and how to illustrate them. A button's help in a single column goes once in that column's header (decided in the effort); the illustrations are inert copies of the real buttons.
- The plugin follows `Skill(plugin-base:plugin-writing)`: one job, depends on nothing but itself, `plugin-base` and `domain-knowledge`.

## Open until the spec

- Whether it ships a review check: a skill that audits existing help text against the rules.
- The exact length limit (about 200 characters is the working figure).
- How a control-plane spec runs from an FLS worktree, and how the plugin gets `plugin-base` outside FLS. `educator-interface-helptext-and-plugin-hygene-2-domain-knowledge-plugin` owns both; this spec follows its answer.

## Out of scope

- The help widget, `help_text` fields and where help goes on a panel (`educator-interface-helptext-and-plugin-hygene-1-help-widget`).
- Vocabulary sources and how they layer (`educator-interface-helptext-and-plugin-hygene-2-domain-knowledge-plugin`), and registering FLS's glossary (`educator-interface-helptext-and-plugin-hygene-3-sdd-uses-domain-knowledge`).
- The educator help text itself (`educator-interface-helptext-and-plugin-hygene-5-educator-help-text`).
- Animations, diagrams, a help centre, guided tours, learner interface help.

## Resources

- `spec_dd/1. next/educator-interface-helptext-and-plugin-hygene/research_help_patterns.md`, section 3: the rules with sources.
- `spec_dd/1. next/educator-interface-helptext-and-plugin-hygene/research_plugins_and_vocabulary.md`: plugin placement, `writing` as precedent for a control-plane plugin.
- `claude_plugins/plugin-base/skills/plugin-writing/SKILL.md`.
