# Answers: extract_panels_framework-6-claude-plugin

Asked by `/sdd:start` before the spec was written.

- Q: How does a host without `plugin-base` (First-Class, a marketplace install) initialise the plugin? → A: The plugin's `init` still runs `/plugin-base:init`; the package README gives the manual steps the templates describe, for hosts without `plugin-base` (asked up front)
- Q: Where does the developer doc (API reference) live in the package repo? → A: A `docs/` file holds the API reference; the README stays install and quick-start and links to it. The skills point at the doc by repo-relative path (asked up front)
- Q: How does the check that the plugin directory holds no FLS words run? → A: A test in the package's `tests/invariants/`, so it runs with the normal pytest suite and CI (asked up front)
- Q: How does the consumer-suite script select each consumer's panel-related tests? → A: It reads the test command from the consumer's `.claude/panel-framework/config.md`, the key the plugin already needs; each host decides how it selects (asked up front)

Asked by `/sdd:spec_from_idea` while the research ran.

- Q: Should the package get a drift test in `tests/invariants/` checking that every `panel_framework.*` name, setting, component, template path and check ID a skill mentions exists? → A: Yes, add it
- Q: Which `update` flag steps run and which are only reported? → A: Run the mechanical ones (migrate, Tailwind rebuild); report template overrides and settings changes without editing
- Q: Where does the visual checklist live after the split? → A: The package plugin explains how to use the framework; FLS-specific things stay in FLS (the generic checklist moves to the plugin)
- Q: Where does `update` read the changelog from? → A: GitHub at the new tag
- Q: Which directory does FLS's `--plugin-dir` line name? → A: The package's `main` checkout, through a shell variable
- Q: How many package-owned `fls-dev:alpine-js` rows shrink to a pointer? → A: All eleven package rows (and the `bulkRuns` store)
