# Panel framework: a generic Claude Code plugin

Spec 6 of 6 in the Panel framework extraction effort. Read the "Panel framework extraction" section of
`spec_dd/1. next/roadmap.md` first: it holds the build order, what this spec depends on and may
run beside, the decisions already taken and the assumptions every idea in the effort makes.

## What

The package repo (bare repo `/home/sheena/workspace/software_factory/django-panel-framework.git`, `main` checked out at
`/home/sheena/workspace/software_factory/django-panel-framework.git/main`) gains a generic Claude Code
plugin and a consumer-suite script. The plugin's skills come mostly from splitting the existing
`fls-dev:panel-framework` skill: the generic part moves into the package, and what is specific to FLS
stays in `fls-dev`.

- **The plugin**, `claude_plugins/panel-framework/` in the package repo, with a
  `.claude-plugin/marketplace.json` at the repo root listing it by relative path, so one clone is both
  the package and the marketplace. It is built to `Skill(plugin-base:plugin-writing)`.
- **Skills** describing the framework's API: the entry skill (vocabulary, map of the others, how to
  mount the shipped reference page), defining a panel, tables and filters, actions and bulk actions,
  dialogs and quick view, the host contract, testing panels, and components and templates. Their
  content comes from the generic parts of `claude_plugins/fls-dev/skills/panel-framework/SKILL.md`
  (894 lines today) and from the package's `README.md`, checked against the code.
- **Init, the `plugin-base` way.** The plugin's `init` command is one line that runs
  `/plugin-base:init ${CLAUDE_PLUGIN_ROOT}`. The plugin supplies only the files that need:
  - `templates/config.md` for `.claude/panel-framework/config.md`;
  - `resources/init_checks.md`: the package is installed and in `INSTALLED_APPS`. Each check stops
    the init only when carrying on would damage the project;
  - `resources/init_steps.md`, if needed: run the package's host-contract system checks (from spec 4)
    and report what is outstanding. A failing system check is reported, not a stop.
  It adds no `enabledPlugins` key and never touches how Claude Code is started.
  `plugin-base:init` adds the plugin to a launcher script such as `claude.sh` when the project
  already lists its plugins in one.
- **`/panel-framework:update`** reads the `CHANGELOG.md` entries between two tags, runs the steps
  their flags ask for, runs the host's tests and reports. It does not bump the pin or re-lock: that is
  `xpkg`'s job in a project that uses it (`/xpkg:finish_packages`), and the developer's job in one that
  does not. It follows the host's conventions where they exist. For example, when the host loads the
  plugin through a marketplace pinned by `ref`, it moves the `ref` to the new tag.
- **Per-project config**, `.claude/panel-framework/config.md` (committed). Each key's meaning lives in
  one skill or resource of the plugin, and the template points there.
- **A consumer-suite script** in the package repo. It reads a gitignored list of consumer paths and
  runs each consumer's panel-related tests against the package's working copy before a tag is cut.
- **The release step** in `RELEASING.md` also bumps `plugin.json`'s version to the new tag.
- **FLS side.**
  - Run `/panel-framework:init` in FLS. That writes `.claude/panel-framework/config.md` and adds the
    `--plugin-dir` line to `claude.sh` the way the other plugins are listed.
  - `fls-dev:panel-framework` shrinks to what is specific to FLS and points at the `panel-framework`
    skills for the rest, without restating them. What stays: organisation scope,
    `role_based_permissions` hooks, audit-log events, glossary wording, and anything that names an
    FLS app or component. `fls-dev:educator-interface` keeps the page-by-page rules it holds today.
  - `claude_plugins/fls-dev/skills/alpine-js/SKILL.md` drops its `appModal` and `quickView` detail
    rows and points at the plugin.
  - First-Class's install route for the plugin goes into FLS's upgrade notes.

## Why

The framework is now its own package used by a second project, but its agent guidance still lives
in FLS: `fls-dev:panel-framework` is a long skill that mixes the framework's generic contract with
FLS's organisations, permissions and audit log. An agent in First-Class gets it only because the FLS
tree is a submodule there, and it reads FLS names it cannot use. The generic guidance has to ship with
the package so its version matches the code, and it has to be free of FLS names so another host can
use it. Splitting the skill once stops the package docs and `fls-dev` from drifting apart. The plugin
leaves the FLS tree, so First-Class needs an explicit way to install it.

## What is settled

- **Where the plugin lives and how it is found.** In the package repo at
  `claude_plugins/panel-framework/`, with `.claude-plugin/marketplace.json` at the repo root. Plugin
  `name` and marketplace entry `name` are both `panel-framework`. Skills run as
  `/panel-framework:<skill>`.
- **Plugin rules.** `Skill(plugin-base:plugin-writing)` governs structure, init, config and how the
  plugin reaches other plugins (a config key or a skill name, never a path).
  `sdd:claude-code-authoring` covers command and skill mechanics: reusable logic in skills, deeper
  reading in `resources/`, and a command from another plugin invoked through the `Skill` tool, never
  read by path. An FLS command that wants `update` calls it that way.
- **Install routes are the host's.** The plugin follows how a project loads plugins and never
  requires or checks a route. Upgrade notes describe two that work: a `--plugin-dir` line in a
  launcher script (FLS and its concrete projects today), and a `github` marketplace source in
  `extraKnownMarketplaces` pinned by `ref` to the same tag as the Python dependency, plus
  `enabledPlugins`.
- **Version.** The plugin's `plugin.json` version equals the package tag and is bumped by the same
  release step that tags.
- **Generic, absolutely.** The plugin never contains an FLS name, path or value: not `freedom_ls`,
  `educator_interface`, `learner_management`, organisation, cohort or learner. Project values reach it
  only through `.claude/panel-framework/config.md`. A test or check in the package repo greps the
  plugin directory for FLS words.
- **Skill set** is the eight listed under "What". `testing-panels` is written for pytest and
  pytest-django and leaves a host's own test rules to a host skill named in the config. It covers stub
  models, stub panels, `tests/root_urls.py`, session-scoped table creation, the double-import hazard
  (the URL resolver loads `stub_panels.py` under another module path, so `apps.get_model` runs at call
  time) and Playwright against the reference page. The package's own `tests/` is the source for it.
  `host-contract` mirrors spec 4's system checks. `components-and-templates` points at the shipped
  reference page rather than copying it.
- **Config keys, kept minimal.** A key stays only if a skill or command fails without it. Candidates:
  section modules, the test command and how to select panel-related tests, page-shell component and
  base template, and related host skills by name (how a generic plugin points at FLS's skills,
  including its icon skill, without naming them). No package path and no package source: the plugin
  needs neither, and `xpkg` owns both in a project that uses it.
- **`update` reads the changelog flags** `requires_migrations`, `requires_template_review` with
  `changed_template_paths`, `requires_settings_change` and `requires_tailwind_rebuild`, and relies on
  the deprecation rule (a breaking change keeps the old surface, with a warning, for one tag). Both
  already exist in the package's `CHANGELOG.md`.
- **Rejected, not built:** a `/panel-framework:new_panel` scaffolder, a consumer-test-runner command
  (that is the script), and pin bumping in `update` (that is `xpkg`'s).
- **The consumer-suite script** lives in the package repo (for example `scripts/`), reads a gitignored
  list of consumer paths, and relies on the editable install so it needs no pointer moving. It is the
  small counterpart of FLS's concrete-project update flow.
- **What `fls-dev` keeps:** the domain glossary verbs and nouns (`bulk_action`, deactivate,
  reactivate, remove, unregister), FLS's test-organisation rules (what a sanctioned test-only module
  is, `_panel_test_tables` as the example of the DB-unblock rule), `alpine-js` rows for FLS-only
  components, and the part of `fls-dev:panel-framework` that is specific to FLS. Everything that
  explains how panels, tables or bulk actions work in general leaves.
- **Upgrade notes** for FLS (`fls-dev:update_upgrade_notes`) cover the First-Class route: run
  `/panel-framework:init` in First-Class, which adds the `--plugin-dir` line to its `claude.sh`, or
  the marketplace route above for a setup without sibling clones.
- **`extract-semantic-icons-app-4-claude-plugin` follows this spec**, so the answers here carry over to
  it.

## Open until the spec

- **How a host without `plugin-base` initialises the plugin.** `plugin-base` lives in FLS's
  `claude_plugins/`, so First-Class and a marketplace install do not have it. Options: ship
  `plugin-base` somewhere hosts can load it, have the README give the manual steps the templates
  describe, or something else. The spec picks one.
- **Where the developer doc lives.** The package already has a `README.md` covering install,
  settings, panels and components, plus `DEVELOPING_WITH_A_HOST.md` and `RELEASING.md`. The spec
  decides whether the README grows, or a `docs/` file takes the API reference and the README links
  it. Either way the doc has no links out of the repo, and the skills point at it by repo-relative
  path.
- How the FLS-word check on the plugin directory runs: a test in the package's `tests/invariants/`,
  or a script beside the consumer-suite script.
- How the consumer-suite script selects "panel-related" tests in each consumer: a marker, a path
  pattern, or a command read from the consumer's own `.claude/panel-framework/config.md`.
- Where the split of `fls-dev:panel-framework` falls, section by section. "How it looks and behaves"
  and "What enforces it" are mostly generic; "Sites, bulk runs and the task backend" and the visual
  checklist need a closer read.

## Out of scope

- A scaffolder or generator for host projects or panels.
- A second marketplace repo, or bundling plugins from other repos.
- Pin bumping, re-locking, per-spec commits, rollback scripts or preview matrices in `update`.
- Changing framework code, templates or the changelog format, beyond what the script and checks need.
- Rewriting FLS's product doc `docs/product/educator-interface.md` beyond a link to the package doc.
- Support in `fls-dev:update_concrete_projects` or `concrete:update_fls` for a second plugin source.
- PyPI publishing and a shared core package.

## Resources

- Skill to split: `claude_plugins/fls-dev/skills/panel-framework/SKILL.md`. Neighbours:
  `claude_plugins/fls-dev/skills/educator-interface/`, `claude_plugins/fls-dev/skills/alpine-js/SKILL.md`,
  `claude_plugins/fls-dev/skills/domain-glossary/SKILL.md`.
- Package docs and tests: `README.md`, `DEVELOPING_WITH_A_HOST.md`, `RELEASING.md`, `CHANGELOG.md` and
  `tests/` in the package checkout.
- Plugin rules: `Skill(plugin-base:plugin-writing)`, `/plugin-base:init`
  (`claude_plugins/plugin-base/commands/init.md`), `Skill(sdd:claude-code-authoring)`,
  `CLAUDE.md` "Plugins". `claude_plugins/extracted-packages` (`xpkg`) for the pin and release side.
- Research moved in: `spec_dd/1. next/extract_panels_framework-6-claude-plugin/research_plugin_distribution.md`
  (guidance inventory, marketplace behaviour and source shapes, proposed skills, config, what
  `fls-dev` keeps and drops). Written before `plugin-base` and before `fls-dev:panel-framework`
  existed: its init design and its "no skill exists" premise are superseded.
- Parent research: `spec_dd/1. next/extract_panels_framework/research_packaging_and_distribution.md`
  (the `update` command, the consumer-suite script, the deprecation rule, changelog flags). Its
  `uv.toml` and app-label claims are superseded by the cut, and its pin-bumping `update` by `xpkg`.
- Parent idea: `spec_dd/1. next/extract_panels_framework/idea.md`.
- Claude Code docs: https://code.claude.com/docs/en/plugin-marketplaces,
  https://code.claude.com/docs/en/plugins/org.md,
  https://code.claude.com/docs/en/plugins/marketplace-reference.md.
- Downstream: First-Class at `/home/sheena/workspace/first_class/First-Class-LMS.git/main` (its
  `claude.sh` and `.claude/settings.json`).
