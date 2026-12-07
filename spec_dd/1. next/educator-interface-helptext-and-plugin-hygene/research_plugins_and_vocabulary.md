# Research: plugins and vocabulary (control plane, sdd, hooks, panel framework)

Facts only. Paths are absolute unless under the FLS root `F` = `/home/sheena/workspace/lms/freedom-ls-worktrees/main`.

## 1. Control plane

- Repo root `/home/sheena/workspace/control_plane_plugins`. `README.md`: "Private Claude Code plugin
  marketplace", hosted as `preludetech/control_plane_plugins`.
- Layout: `.claude-plugin/marketplace.json` (name `control-plane-plugins`, `metadata.pluginRoot`
  `./plugins`, one `{name, source: "./plugins/<name>", description}` entry per plugin) and
  `plugins/<name>/.claude-plugin/plugin.json` (`name`, `description`, `version`, `author`), plus
  optional `skills/<s>/SKILL.md`, `commands/`, `agents/`, `hooks/hooks.json`, `.mcp.json`.
- Install route (README): `/plugin marketplace add preludetech/control_plane_plugins`, then
  `/plugin install <plugin>@control-plane-plugins`; local dev: `/plugin marketplace add
  /home/sheena/workspace/control_plane_plugins`. Adding a plugin = plugin.json + marketplace entry +
  `claude plugin validate .`; "bump `version` or installed copies won't update".
- Plugins on disk: `fc-brand-plugin`, `prelude-tutorial`, `reg-mirror`, `writing`.
  `marketplace.json` lists `prelude-tutorial`, `reg-mirror`, `writing`, `fls-content`. Mismatches:
  `fls-content` is listed but has no directory in this checkout; `fc-brand-plugin` has a directory
  but no marketplace entry. Check before adding `domain-knowledge`.
- Dependencies: none declared anywhere. No `dependencies`/`requires` key in any plugin.json
  (grep found nothing). `writing` (skills `writing-for-agents`, `writing-for-humans`, `unslop`; README,
  plugin.json v1.0.0) is a standalone base plugin that others consume by name, not a declared
  dependency. FLS's `productivity` plugin (`F/claude_plugins/productivity`) holds the same
  `unslop` and `writing-for-agents` skills: `writing` is the control-plane counterpart, so yes, it is a
  precedent for a shared generic base plugin living in the control plane.
- How dependence is expressed today: `F/claude_plugins/sdd/README.md` line 5: "`sdd` needs the
  `productivity` plugin loaded, because its writing standard invokes `productivity:unslop`", in prose
  only; reached by skill name.

## 2. sdd and vocabulary today

- sdd lives in FLS only: `F/claude_plugins/sdd`. It is not in the control-plane marketplace.
  First-Class gets it through the Freedom-LS submodule
  (`/home/sheena/workspace/first_class/First-Class-LMS.git/main/submodules/Freedom-LS/claude_plugins/sdd`,
  loaded by `--plugin-dir` in its `claude.sh`). I could not run `git remote`, so any other publishing is
  unverified.
- Generic doc: `F/claude_plugins/sdd/resources/domain_vocabulary.md`. Rules: look the word up before
  naming it; sources are listed under `## Vocabulary Sources` in `.claude/sdd/config.md`
  (`config.local.md` wins); if absent, the code (model/field names) is the vocabulary; search for the
  concept as well as your candidate; coin a new word only by saying so and defining it; a spec
  Terminology table (`Term | Status coined/narrowed | Meaning/source`) only when needed; borrowed words
  from other systems stay attributed.
- Config: `F/.claude/sdd/config.md` lines 98-103: `## Vocabulary Sources` = list of file paths/globs:
  `claude_plugins/fls-dev/skills/domain-glossary/SKILL.md`, `freedom_ls/*/models.py`, `docs/product/`,
  `docs/app_structure.md`. Template: `F/claude_plugins/sdd/templates/config.md:90`; key meaning:
  `F/claude_plugins/sdd/resources/config_keys.md:107`.
- First-Class `.claude/sdd/config.md` lines 91-98 (same section, with note "most authoritative first"):
  `submodules/Freedom-LS/claude_plugins/fls-dev/skills/domain-glossary/SKILL.md (FLS concepts)` and
  `apps/*/models.py (this project's own models)`. This is today's layering: each project lists its own
  sources plus the upstream's by path.
- Every reader of vocabulary in sdd (grep, `agents`/`skills` have only the first):
  - `agents/sdd-worker.md:31` (points workers at `domain_vocabulary.md`)
  - `commands/spec_from_idea.md:78,111`
  - `commands/roadmap.md:72,194`
  - `resources/spec_review_dimensions.md:19` (review dimension `vocabulary`: every noun against
    `## Vocabulary Sources`)
  - `resources/config_keys.md:107`, `templates/config.md:90`, `README.md:97-99`,
    `commands/README.md:256`.
  The idea and plan commands do not name the file directly; `config_keys.md` says "idea, spec and plan
  commands consult" it.
- `fls-dev:domain-glossary` (`F/claude_plugins/fls-dev/skills/domain-glossary/SKILL.md`): one skill, a
  description that triggers whenever naming something; sections by area (Content, Course access, Staff,
  Progress, Tenancy, Account area, Messaging, HR attributes, Changes), each headed by the source dir;
  plus "Words that are already taken" (line 252), "Prose vs. code" (281), "Where else to look" (307).
  It cites models and event nouns (`bulk_action`, line ~181). `.claude/skills/brand-guidelines/voice.md`
  line 40 says the glossary is canonical for code names, and holds UI-copy wording itself (e.g. "staff
  member").
- `F/claude_plugins/fls-content`: no glossary; a content-authoring plugin (skills `content-types`,
  `widget-reference`, `conventions`, `markdown-conversion`). It only mentions "glossary" in
  `skills/content-types/resources/course-files.md` (course content sense). It is in the control-plane
  marketplace list as well.

## 3. Hook / extension-point convention

- `F/claude_plugins/plugin-base/skills/plugin-writing/SKILL.md` rules:
  - "A plugin does one job and depends on nothing but itself and `plugin-base`."
  - Project values live in `.claude/<plugin>/config.md` (committed), machine values in
    `config.local.md` (gitignored). Each value has one home.
  - "A plugin reaches another plugin through a key in this config or by skill name, never by path."
  - Own files via `${CLAUDE_PLUGIN_ROOT}`; never a hardcoded install path.
  - Follow project conventions, never enforce them. Init templates: `templates/config.md` (creates or
    adds missing sections/keys), `settings.json`, `config.local.md`, `gitignore`, `wrapper_scripts/*`;
    `resources/init_checks.md`, `resources/init_steps.md` ("what templates cannot express, such as
    filling another plugin's hook keys"). A plugin's `init` command is one line:
    `/plugin-base:init ${CLAUDE_PLUGIN_ROOT}`. Key meanings live in one resource; the template points at
    it. "Each rule written once" (no shared copies across plugins).
- sdd hook pattern (`F/.claude/sdd/config.md`): sections named `## <Name> Hooks` (Rebase, Design, Test,
  Script, Plan Review, Review, Documentation, Finish, QA), each key a `- Label: value` line. Values are
  a file path (`claude_plugins/.../x.md`), or a skill/command name (`fls-dev:update_upgrade_notes`,
  `xpkg:finish_packages`, `sdd:do_qa`), or a shell command. Blank means "this project has no such step".
  `## Rule Files` and `## Testing Skills` and `## Vocabulary Sources` are plain lists the commands read.
  The plugin names none of the project's values; commands read the key and follow the file/skill.
  `F/claude_plugins/sdd/README.md:20-25`: a hook is invoked as a skill, in hook mode, in order.
- Cross-plugin call rule (`F/spec_dd/2. in progress/extract_panels_framework-6-claude-plugin/research_plugin_distribution.md`
  line 111-116, citing `sdd:claude-code-authoring`): a hook from another plugin is invoked with the `Skill`
  tool, never read by path, because `${CLAUDE_PLUGIN_ROOT}` would resolve to the caller's plugin.
- Convention a `domain-knowledge` plugin would follow: own `.claude/domain-knowledge/config.md` with a
  list section of vocabulary sources (path/glob/skill name, most authoritative first, plus a note per
  source), a `config.local.md` for machine-only paths; consumers (`sdd`) read the sources list by
  key/skill name, not path; a layering project lists the upstream's source by its own skill name or
  repo path in its own config (as First-Class does today); init via `/plugin-base:init`.

## 4. Where vocab lives now

- Panel framework: package repo `/home/sheena/workspace/software_factory/django-panel-framework.git/main`
  holds only `README.md` (sections: Install, Settings, Panels and components, Form panels, Where an
  action renders, Buttons, List rows, Filter search, Component reference, Customising, Developing),
  `CHANGELOG.md`, `DEVELOPING_WITH_A_HOST.md`, `RELEASING.md`. No `docs/`, no `claude_plugins/`, no
  `.claude-plugin/`, no glossary yet (the checked tree has only these four root md files besides code
  and `.venv`). The panel vocabulary (section, three view kinds, panel, tab, action) is today spread
  across `F/claude_plugins/fls-dev/skills/panel-framework/SKILL.md` (894 lines per the spec 6 idea) and
  the README. Spec 6 plans an entry skill whose contents include "the vocabulary".
- First-Class (`/home/sheena/workspace/first_class/First-Class-LMS.git/main`): no glossary of its own.
  Vocab = the `## Vocabulary Sources` list above (FLS glossary + `apps/*/models.py`). Its
  `.claude/` has `ds`, `fls-dev`, `sdd` config dirs only. Docs mentioning "glossary" are inside the FLS
  submodule.

## 5. Panel-framework Claude plugin

- Specified in `F/spec_dd/2. in progress/extract_panels_framework-6-claude-plugin/idea.md` (+ `todo.md`,
  `research_plugin_distribution.md`). It is not built yet: nothing under
  `.../django-panel-framework.git/main/claude_plugins`.
- Settled: lives in the **package repo** at `claude_plugins/panel-framework/`, with
  `.claude-plugin/marketplace.json` at the repo root listing it by relative path (one clone is package
  and marketplace). Generic: never names FLS; project values only via `.claude/panel-framework/config.md`
  (keys include related host skills by name, so a generic plugin points at host skills without naming
  them). `plugin.json` version = package tag, bumped by `RELEASING.md`'s step.
- Skills (8): entry `panel-framework` (vocabulary, map), defining a panel, tables and filters, actions
  and bulk actions, dialogs and quick view, host contract, testing panels, components and templates.
  Init = one line `/plugin-base:init ${CLAUDE_PLUGIN_ROOT}` with `templates/config.md`,
  `resources/init_checks.md`, optional `init_steps.md`. Plus `/panel-framework:update`.
- Install: today FLS and First-Class load plugins with `--plugin-dir` lines in `claude.sh`
  (`PLUGINS_ROOT="submodules/Freedom-LS"` in First-Class); the plugin route is a `--plugin-dir` line
  (written by `plugin-base:init`) or `extraKnownMarketplaces` github source pinned by `ref` plus
  `enabledPlugins`.
- Open point in that idea: `plugin-base` lives in FLS's `claude_plugins/`, so a host without FLS (or a
  marketplace install) lacks it; the spec must choose. This bears on any new plugin that wants
  `/plugin-base:init`.
- A helptext skill would extend it by being a plugin (or skill) that names `panel-framework:*` skills
  by name and reads the panel vocabulary that the entry skill carries; the panel plugin may not name FLS.

## Facts bearing on placement and build order

- A plugin that only holds generic mechanism belongs in the control plane (`writing` is precedent:
  generic, standalone, `plugin.json` + marketplace entry, consumed by skill name). `domain-knowledge`
  fits there. Control plane is one marketplace; its `sdd`-style projects load plugins from FLS's
  tree or `--plugin-dir`, so FLS-family projects need a new `--plugin-dir` line or marketplace
  registration to get it.
- `sdd` lives only in FLS; making it rely on `domain-knowledge` means a prose "needs X loaded" note
  (as with `productivity`) plus a config key/skill-name reach, since no dependency syntax exists.
  `sdd` must keep working when no `domain-knowledge` is loaded (follow-not-enforce rule), so the
  existing `## Vocabulary Sources` key can stay as the fallback.
- Vocab for a project is stored in that project's repo (FLS: `fls-dev:domain-glossary`; panel:
  not yet existing, planned in the panel plugin's entry skill; First-Class: its `.claude/sdd/config.md`
  list). Layering already works by listing upstream sources in the downstream config; the new plugin
  would generalise that list.
- The panel-framework plugin is generic, lives in the package repo, and is not yet written; a helptext
  skill inside it would be generic panel-framework helptext rules (fine), but FLS wording stays in
  `fls-dev`. A separate generic helptext plugin only pays off if a second, non-panel consumer exists.
- Build order implied by dependencies: (1) `domain-knowledge` in the control plane (nothing depends on
  it); (2) `sdd` change to read it (needs 1; touches FLS only); (3) panel-framework plugin (spec 6,
  independent, but is where panel vocabulary gets written down, which the `domain-knowledge` source
  list then points at); (4) helptext skill (needs 1 for vocab lookups and 3 for the panel vocab and
  contract it extends). Unresolved: how `plugin-base:init` reaches hosts outside FLS, and the
  `fls-content`/`fc-brand-plugin` marketplace mismatch.

status: ok
