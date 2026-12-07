# Domain knowledge plugin

Spec 2 of 5 in the Contextual help effort. Read the "Contextual help" section of
`spec_dd/1. next/roadmap.md` first: it holds the build order, what this spec depends on and may
run beside, the decisions already taken and the assumptions every idea in the effort makes.

## What

A generic `domain-knowledge` plugin in the control plane (`/home/sheena/workspace/control_plane_plugins`, `plugins/domain-knowledge`) for tracking and managing a project's domain vocabulary. It gives an agent one way to answer "what is this thing called here?" across every repo whose vocabulary applies. It names no project.

A project lists its vocabulary sources in its own `.claude/domain-knowledge/config.md`, most authoritative first. A downstream project layers on its upstream's sources by listing them too.

The plugin ships a `plugin.json` and a `marketplace.json` entry in the control plane.

## Why

Vocabulary lives in many files across repos today: the panel framework's words in its package repo, FLS's words in `fls-dev:domain-glossary`, and a concrete project's own on top of FLS's. `sdd` finds them through a path list in `.claude/sdd/config.md`, and First-Class repeats FLS's glossary path by hand. Other plugins, such as help-text authoring, also need the words and should not each grow their own list. One plugin owns the list and the lookup rules, so every consumer reads the same sources.

## What is settled

- The plugin lives in the control plane, beside `writing`, which is the precedent for a generic base plugin consumed by skill name.
- It is generic. No FLS, panel framework or First-Class name, path or value appears in the plugin. Those go in each project's `.claude/domain-knowledge/config.md`.
- Each repo keeps its own vocabulary where it already lives: panel framework vocabulary in the package repo, FLS vocabulary in `fls-dev:domain-glossary`, a concrete project's own on top of FLS's. The plugin moves no vocabulary.
- Each project lists its sources in its own config, most authoritative first. A downstream project layers on its upstream's sources.
- Other plugins reach it by skill name or config key, never by path (`plugin-base:plugin-writing`).
- It carries, as its own generic guidance, the rules now in sdd's `domain_vocabulary.md`: look a word up before naming it; search for the concept as well as the candidate word; coin a word only by saying so and defining it; a terminology table only when needed; words borrowed from other systems stay attributed to them.
- Nothing depends on it in the plugin-manifest sense. No dependency syntax exists, so a consumer states in prose that it needs the plugin loaded, as `sdd` does for `productivity`.
- It gets a `plugin.json` (with `version`) and a marketplace entry, and `claude plugin validate .` passes in the control plane.
- This spec notes the marketplace mismatch the research found, as something to check and not fix: `fls-content` is listed with no directory, and `fc-brand-plugin` has a directory but no entry.
- It does not change `sdd`, `fls-dev` or any FLS config. `sdd` reading it, and FLS registering its sources, belong to `educator-interface-helptext-and-plugin-hygene-3-sdd-uses-domain-knowledge`.

## Open until the spec

- How an SDD run started in an FLS worktree makes and commits changes in the control plane repo, given that CLAUDE.md says every file lives inside the current worktree. `educator-interface-helptext-and-plugin-hygene-4-helptext-authoring-plugin` has the same problem and follows whatever this spec decides.
- How the plugin gets `plugin-base` and its init outside FLS, since `plugin-base` lives in FLS's `claude_plugins/`.
- Whether it ships a "check this document's nouns" skill, or only lookup guidance.
- The shape of the config file: sections, how a source is written (path, glob or skill name), and whether each source carries a note.

## Out of scope

- Moving or rewriting any project's vocabulary.
- Changing `sdd` to read the plugin, or registering FLS's and the panel framework's sources.
- Help-text writing rules (`educator-interface-helptext-and-plugin-hygene-4-helptext-authoring-plugin`).
- Fixing the `fls-content` and `fc-brand-plugin` marketplace mismatch.
- A dependency mechanism for plugins.

## Resources

- `spec_dd/1. next/educator-interface-helptext-and-plugin-hygene/research_plugins_and_vocabulary.md` (control plane layout, sdd's vocabulary readers, config and hook conventions, where vocabulary lives now).
- `claude_plugins/sdd/resources/domain_vocabulary.md` (the rules this plugin carries).
- `claude_plugins/plugin-base/skills/plugin-writing/SKILL.md` (plugin rules, config files, reaching other plugins).
- `claude_plugins/fls-dev/skills/domain-glossary/SKILL.md` (FLS's vocabulary, one of the sources).
