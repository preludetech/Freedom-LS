# Prior art: splitting a host-specific skill into a generic package plugin

Limits: no Bash tool was available, so `git log` was not run and the package repo checkout was not
inspected. Findings come from `spec_dd/`, `claude_plugins/` and a short web search. Run
`git log --oneline -- claude_plugins` before relying on commit-level claims.

## Here

### 1. The effort so far (specs 1 to 5, all in `spec_dd/3. done/*extract_panels_framework-N-*`)

Decisions that bind spec 6:

- **Package, tags, changelog.** Spec 5 made the package public MIT `preludetech/django-panel-framework`,
  pinned by git tag in FLS's `[project].dependencies` with no `[tool.uv.sources]`. `CHANGELOG.md`
  opens with the deprecation rule (a breaking change keeps the old surface one tag, with a
  `DeprecationWarning`, `stacklevel=2`), then one entry per tag with the flag block
  (`requires_migrations`, `requires_template_review` + `changed_template_paths`,
  `requires_settings_change`, `requires_tailwind_rebuild`). CI fails a `v*` tag unless tag,
  `pyproject.toml` version and top changelog entry agree. Tags are never moved or deleted: a bad
  release is fixed forward. Spec 6's `plugin.json` version needs to join that agreement check, or it
  becomes the first thing that can drift from the tag.
- **Docs.** The package README is install-focused and points at `HOST_CONTRACT.md`, later renamed
  `CUSTOMISING.md`. v0.2.0 made the package work as installed (default shell, committed compiled
  stylesheet, vendored htmx and Alpine). `DEVELOPING_WITH_A_HOST.md` was added later, uncommitted in
  the paired worktree, and a todo item records the landing problem it caused: committing in the
  package moved it off the locked commit, so FLS's pin check failed until a new tag was pinned.
  Expect the same for every plugin and `docs/` commit in spec 6.
- **Plugins deferred.** Spec 5 put "the Claude Code plugin, its commands, the consumer-suite script and
  the developer doc" out of scope for spec 6 and left room for `claude_plugins/panel-framework/`.
- **Consumer checks.** Spec 5's package CI runs Python 3.13 and Django 6.0 on SQLite only. FLS-side
  checks that matter to spec 6: `check_package_pins.py --landing` (in `xpkg`) fails while a package
  pins a commit or a paired worktree remains, and `/sdd:finish_worktree` runs
  `/xpkg:finish_packages` first. Spec 5 never built the consumer-suite script. The parent research
  said the script "relies on the editable install", and `xpkg` now owns the editable link per paired
  worktree.
- **Spec 5 upgrade notes** (`upgrade_notes.md`, pin v0.5.0) are the template for spec 6's. Steps 7
  and 8 already tell a project that loads FLS plugins to load `plugin-base` and re-run `/sdd:init`
  and `/fls-dev:init`, because every plugin's init now runs through `plugin-base`. Spec 6's note
  should extend that path, not restate it.
- **QA of spec 5** (`qa_report.md`, 12 bugs, all fixed). Two were guidance drift, and they are the
  best evidence for this spec's premise:
  - B2 and B6: the `fls-dev:panel-framework` skill did not state what the code did (Deselect all
    clears everything; the header action wraps rather than stacking). The fix was to edit skill
    and QA plan, with no page change.
  - B5: the educator-interface skill claimed a not-started registration has no progress record. The
    record is created at registration. The skill was corrected afterwards (`1193dd587`).
  - B11: the plan, the skill and a template comment disagreed (set-password page). The skill was
    edited to match the code.
  So the skills had already drifted from code within one effort. `testing-panels` and the other
  generic skills will drift the same way unless a check ties them to code.
- **fls-dev:panel-framework today** (`claude_plugins/fls-dev/skills/panel-framework/SKILL.md`, 894
  lines, sections "What it is", "Sites, bulk runs and the task backend", "How it looks and behaves",
  "What enforces it", "Visual checklist"). Its intro says a panel-framework rule "lives here, not in
  the brand guidelines and not in a generic plugin". Spec 6 reverses that sentence, so the intro is
  the first line to rewrite. 11 files under `claude_plugins/` mention `panel-framework` or
  `panel_framework` (47 hits; 27 in the skill, 11 in `alpine-js`). Those 11 files are the pointer
  set to re-check.
- **Parent research** (`spec_dd/1. next/extract_panels_framework/research_packaging_and_distribution.md`)
  is partly superseded: its `uv.toml`, path-dependency and app-label claims were overtaken by spec 5,
  and its pin-bumping `update` by `xpkg`. Still valid: tags as the release unit, one-tag deprecation,
  the consumer-suite script, and "the plugin follows the `ds`/`fls-dev` split".
- **`research_plugin_distribution.md`** (this spec's input) predates `plugin-base`. Its init design,
  its "no skill exists" premise, its `Package source` config key, its `update` that bumps the tag,
  and its "write the plugin inside FLS first" order are all superseded. The idea says so.

### 2. The `ds` / `fls-dev` / `sdd` split (done 2026-07-28, `3. done/*split-claude-plugin`)

The closest precedent for splitting a host skill into generic core plus host overlay. What it did:
generic core in `ds`, a thin `fls-dev` overlay that "references the ds skill and adds only the FLS
delta (no duplicated content)", one-way pointers only (`fls-dev` -> `ds`, never back).

What went wrong or needed care (`1. spec.md` §8, §10 to §13):
- Claude Code does no cross-plugin validation, so a missed reference fails silently at invoke time.
  The spec made a grep-for-old-names checklist the success criterion (§14).
- Subagent type strings, `Skill()` globs, memory dirs and about 19 hardcoded protected-helper paths
  all had to change. A blanket find-and-replace would have been wrong (three target prefixes).
- `${CLAUDE_PLUGIN_ROOT}` is per plugin, so shared files were duplicated (`agent_memory_guidelines.md`).
  The spec accepted copies "over a cross-plugin dependency".
- A bidirectional `sdd` <-> `fls-dev` dependency was left, deliberately deferred.
- A self-modifying migration needed a frozen external copy of the plugin to drive it. Spec 6 does not
  move tools it drives, so this does not apply, but note that the package repo's plugin will be
  loaded from a sibling checkout the editing agent also uses.
- Success criterion 6: a grep of `ds` for FLS terms returns nothing. This is the pattern spec 6's
  `tests/invariants` check generalises. It was a manual grep then, and here it becomes a pytest.

### 3. `claude-plugin-tidy-up` (done 2026-11-01, `3. done/*claude-plugin-tidy-up`)

Moved skills into plugins and made them generic. Lessons:
- Moving a skill changes how it is named and invoked (`code-comments` -> `ds:code-comments`).
  Bare-name mentions in config, init steps, specs and agents were found by grep and fixed. Its
  testing section ended with a grep for old forms that must find nothing outside `spec_dd/3. done/`.
  Spec 6 has an equivalent: the old `fls-dev:panel-framework` body text and any `Skill(fls-dev:panel-framework)`
  reference to generic sections.
- When splitting `code-comments`, planning-document rules were not generic, so they moved to
  `sdd:planning-references-in-code` rather than being neutralised in place. Examples carrying FLS
  names were replaced with neutral ones. Spec 6's split will meet the same: examples in the
  894-line skill (cohorts, learners, organisations) need neutral stand-ins, not just deletion.
- Project values reach a generic plugin only through `.claude/<plugin>/config.md`, with a blank value
  turning a feature off (the `## QA Hooks` pattern, "Blank means" table). Spec 6's config keys should
  state what a blank means.
- Tightening a file must keep each skill description's trigger branches and every exact string other
  files match on. The generic `panel-framework` entry skill's description should be written to fire
  on the same cases `fls-dev:panel-framework` did, since the old trigger list is the only record of
  when agents were reaching for it.
- "Deliberate copies" (for example `launcher_editing.md`) were tightened identically or not at all.
  `plugin-base` has since declared such copies a defect ("One copy": a section that says edit all
  copies together is a defect). So spec 6 should avoid creating any shared-copy resource.

### 4. `plugin-base` and `xpkg` (no spec under `3. done/`; read from the plugins)

- `claude_plugins/plugin-base/skills/plugin-writing/SKILL.md` rules that bind spec 6: one job, running
  means loaded, follow conventions and never enforce them, find own files through
  `CLAUDE_PLUGIN_ROOT`, reach another plugin by config key or skill name never by path, one-line
  `init` that runs `/plugin-base:init ${CLAUDE_PLUGIN_ROOT}`, template files table, "write a migration
  only when asked", and a four-question cleanup test. The open question of how a host without
  `plugin-base` initialises is already answered in `answers.md` (README gives manual steps).
  `/plugin-base:init` therefore must be loadable by the host for the one-line init to work: First-Class
  loads it through the FLS submodule today, but a marketplace-only host has no copy. This is the real
  gap the answer covers.
- `claude_plugins/extracted-packages/skills/extracted-packages/SKILL.md` and
  `commands/{init,start_package,sync_pin,finish_packages}.md`: the paired worktree, `UV_NO_SYNC=1`,
  `Link worktree: main` (only while a package has no release), and a release guide key in
  `.claude/xpkg/config.md`. `finish_packages` cuts the release and bumps the pin, so the release step
  that bumps `plugin.json` must be inside whatever the package's `Release guide` (`RELEASING.md`)
  tells `finish_packages` to do, or the version bump will be skipped. No xpkg step knows about a
  plugin version today.
- The `fls-dev` to other-plugin boundary was recently tightened: `fls-dev` reaches `sdd`, `ds` and
  `xpkg` through `## Plugins` keys in `.claude/fls-dev/config.md`, guarded by
  `tests/test_fls_dev_reaches_plugins_by_key.py`. Spec 6's pointer from `fls-dev` into the
  `panel-framework` plugin should use a skill name (`panel-framework:<skill>`), not a path, and a
  guard test of this kind is the precedent.

### 5. `extract-semantic-icons-app-4-claude-plugin` (the follower, `spec_dd/1. next/`)

It follows spec 6 and says it takes "the same answer" wherever spec 6 leaves a choice open. What it
expects to inherit from spec 6:
- layout (`claude_plugins/<name>/` plus `.claude-plugin/marketplace.json` at the repo root), install
  routes (`--plugin-dir` for FLS, `github` marketplace pinned by `ref` plus `enabledPlugins`
  elsewhere), version equals tag and is bumped by the release step;
- the FLS-word check on the plugin directory, "following the panel package's choice" (here a test in
  `tests/invariants/`);
- the doc location pattern (here `docs/` file linked from the README, referenced by repo-relative path);
- the `fls-dev` pointer pattern: slim host skill that points at the plugin skill and does not restate;
- whether the plugin has a per-project config file at all, and whether every package plugin carries
  `init` and `update` (it says no commands unless spec 6 settled that every package plugin does).
  Spec 6 should state explicitly that `init` and `update` are panel-specific, or that they are the
  package-plugin norm, since the icons idea waits on that sentence.
- the same split exercise on `fls-dev:icon-usage` (`resources/configuring-icons.md`,
  `custom-icon-backend.md`) and the same First-Class upgrade-note route.
- Spec 6's config keys reference the host's icon skill by name. The icons plugin will make that key
  point at a plugin skill, so the key should hold `<plugin>:<skill>` names, not paths.

## Elsewhere

Brief. I found few accounts of how shipped agent guidance ages, and no postmortem on stale guidance.

- **Next.js** bundles version-matched docs at `node_modules/next/dist/docs/` since 16.2, with a
  root `AGENTS.md` that tells agents to read them first. Upgrading the package updates the docs.
  Vercel's evals found bundled docs reached a 100% pass rate against 79% for skills, and from 16.3
  Next.js retired the separate skills in favour of the bundled docs. Relevance: guidance that ships
  inside the installed package matches the installed version by construction, which is spec 6's
  argument. The caution is the finding that skills alone were less reliable than docs the agent is
  told to read. The `docs/` plus skills split in the answers is consistent with that, if the skills
  point at the doc rather than copy it.
  https://nextjs.org/docs/app/guides/ai-agents, https://nextjs.org/blog/next-16-2-ai,
  https://nextjs.org/blog/next-16-3-ai-improvements,
  https://vercel.com/blog/agents-md-outperforms-skills-in-our-agent-evals
- **npm packages shipping `AGENTS.md`** in the tarball `files` list, so it is read from `node_modules`
  with no network. A proposed `.agents.lib` directory would hold an `AGENTS.md`, an MCP config and a
  skills directory per library. An example, `@teqfw/di`, stamps its `ai/AGENTS.md` with a version
  date and a reading order. Version stamping is a cheap drift signal that spec 6 gets from the
  tag-equals-plugin-version rule.
  https://dev.to/jeetvora331/i-shipped-an-npm-package-with-an-agentsmd-file-heres-why-every-library-should-do-this-3ofn,
  https://gist.github.com/mbleigh/27501034a53ba55521519d3bb0a3073f,
  https://cdn.jsdelivr.net/npm/@teqfw/di@2.7.0/ai/AGENTS.md
- **Drupal** has an open proposal for agent docs in a predictable folder owned by the module and
  versioned with it, with tooling that points `AGENTS.md` at them.
  https://www.drupal.org/project/ai_best_practices/issues/3588230
- No source found on how these age. Take the claim "shipping with the package prevents drift" as a
  reasoned expectation, not a measured result.

## What this means for the spec

1. Drift is real here: four of spec 5's QA bugs were skill or plan text disagreeing with code. Give
   the generic skills a check against code where cheap (the FLS-word test is one; a test that every
   `docs/` path a skill names exists is another, and fits `tests/invariants/`).
2. Split with a one-way pointer (`fls-dev` -> `panel-framework`, by skill name), no restating,
   neutral examples, and a closing grep for FLS words in the plugin and for stale generic text left in
   `fls-dev:panel-framework`.
3. Make the release step carry the plugin version, and add `plugin.json` to CI's tag agreement check;
   put the step in `RELEASING.md`, which `xpkg`'s `Release guide` key points at.
4. Expect every package commit to move the pin: plan the plugin work as commits on the paired package
   worktree, then `finish_packages`, so the pin check is not a surprise at landing.
5. Decide, and write down for `extract-semantic-icons-app-4-claude-plugin`, whether `init` and
   `update` are the package-plugin norm.
6. The generic entry skill's description must carry the trigger branches of the old
   `fls-dev:panel-framework` description.

status: ok
