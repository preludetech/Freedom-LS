# sdd looks words up through domain-knowledge

Spec 3 of 5 in the Contextual help effort. Read the "Contextual help" section of
`spec_dd/1. next/roadmap.md` first: it holds the build order, what this spec depends on and may
run beside, the decisions already taken and the assumptions every idea in the effort makes.

## What

`sdd` stops owning the vocabulary lookup rules and reaches vocabulary through the `domain-knowledge` plugin. The `sdd-worker` agent, `/sdd:spec_from_idea`, `/sdd:roadmap`, the `vocabulary` dimension in `spec_review_dimensions.md`, `config_keys.md`, `templates/config.md` and the README all point at `domain-knowledge` instead of at `sdd`'s own `domain_vocabulary.md` and its `## Vocabulary Sources` list. FLS lists its sources in its `domain-knowledge` config.

## Why

Vocabulary rules are generic and are needed by more than `sdd`: `educator-interface-helptext-and-plugin-hygene-4-helptext-authoring-plugin` also needs words. Each plugin keeping its own copy breaks "each rule written once". Today a downstream project such as First-Class layers FLS's vocabulary by listing FLS's paths in its own `sdd` config. `domain-knowledge` generalises that list, and `sdd` should be its first consumer.

## What is settled

- `sdd` relies on `domain-knowledge` for vocabulary, reached by skill name or a config key, never by path. The README states this the way it states the reliance on `productivity` today.
- The lookup, coining and Terminology-table rules in `claude_plugins/sdd/resources/domain_vocabulary.md` move to `domain-knowledge`. `sdd` keeps only a pointer to it.
- Every `sdd` reader reaches vocabulary through `domain-knowledge`: `agents/sdd-worker.md`, `commands/spec_from_idea.md`, `commands/roadmap.md`, the `vocabulary` dimension in `resources/spec_review_dimensions.md`, `resources/config_keys.md`, `templates/config.md`, `README.md` and `commands/README.md`.
- FLS registers these sources in its `domain-knowledge` config: `fls-dev:domain-glossary`, `freedom_ls/*/models.py`, `docs/product/`, `docs/app_structure.md`, and the panel framework vocabulary from the entry skill of the panel-framework plugin, named by skill name.
- FLS loads the control-plane `domain-knowledge` plugin by the route `educator-interface-helptext-and-plugin-hygene-2-domain-knowledge-plugin` settles (`claude.sh --plugin-dir` or the marketplace). This spec follows that route and does not choose another.
- `sdd` still works when `domain-knowledge` is not loaded. The plugin-writing rule applies: follow project conventions, never enforce them. This spec says only that the fallback exists.
- Concrete projects such as First-Class move their own `## Vocabulary Sources` list to `domain-knowledge` later, through the usual concrete-project update. That is not part of this spec.

## Open until the spec

- Whether `## Vocabulary Sources` in `.claude/sdd/config.md` is removed or kept as the fallback when `domain-knowledge` is not loaded.
- The upgrade note for downstream projects: what they change and when.

## Out of scope

- The `domain-knowledge` plugin itself, its config format and layering (`educator-interface-helptext-and-plugin-hygene-2-domain-knowledge-plugin`).
- Writing the panel framework vocabulary (`educator-interface-helptext-and-plugin-hygene-1-help-widget` and the panel-framework plugin).
- Help text rules (`educator-interface-helptext-and-plugin-hygene-4-helptext-authoring-plugin`) and help text content (`educator-interface-helptext-and-plugin-hygene-5-educator-help-text`).
- Moving First-Class's source list.
- What the fallback does when `domain-knowledge` is absent beyond saying it exists.

## Resources

- `spec_dd/1. next/educator-interface-helptext-and-plugin-hygene/research_plugins_and_vocabulary.md`: section 2 lists every `sdd` reader of vocabulary.
- `claude_plugins/sdd/resources/domain_vocabulary.md`, `claude_plugins/sdd/README.md`, `.claude/sdd/config.md`.
- `claude_plugins/fls-dev/skills/domain-glossary/SKILL.md`.
- `claude_plugins/plugin-base/skills/plugin-writing/SKILL.md`: reach another plugin by skill name or config key; follow, never enforce.
- Blocked by `educator-interface-helptext-and-plugin-hygene-2-domain-knowledge-plugin`.
