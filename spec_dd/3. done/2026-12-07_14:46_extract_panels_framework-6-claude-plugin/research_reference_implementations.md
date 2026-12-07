# Research: reference implementations for shipping a Claude Code plugin from a library repo

Topic: `reference_implementations`. Read first: `idea.md`, `answers.md`,
`research_plugin_distribution.md` (its marketplace behaviour and source-shape facts are not repeated
here).

## Summary

- **No public example found of the exact shape** (one repo = Python package + marketplace + API skills
  + init + changelog-driven update, with plugin version = package tag). The closest matches are SDK
  vendors that ship skills from the SDK or product repo (Expo, Stripe, incident.io, Supabase) and
  TanStack Intent (skills shipped inside the npm package). None ships an `init` that wires a host or
  an `update` that reads a changelog; they split that work into a separate "upgrade" skill (Expo,
  Stripe). So the panel plugin's `init` and `update` have no external model: the in-house `xpkg` and
  `plugin-base` plugins are the real reference for them.
- **The industry pattern for "skills that document the library" is one entry skill plus one skill per
  API area**, with the entry skill as a router ("start here"). That matches the idea's eight-skill
  split.
- **Versioning in the wild is loose.** Official Anthropic files carry a version only at marketplace
  level or not at all. TanStack Intent is the only found system that ties skill content to the
  installed library version, by shipping skills inside the package so the version is inherent. Our
  "plugin.json version = package tag, bumped by the release step, host pins marketplace `ref` to the
  tag" is stricter than any example found, and sound.
- **Anthropic is moving third parties off `marketplace.json` in its own repo**, to a submission form.
  The repo-root marketplace file for self-hosting is unaffected, but the idea's choice is a
  self-hosted marketplace, not the official directory. Worth stating in the spec as a decision.

## 1. Public reference implementations

### anthropics/skills (marketplace at repo root)
https://github.com/anthropics/skills/blob/main/.claude-plugin/marketplace.json

- Top-level `name`, `owner`, `metadata` (`description`, `version: "1.0.0"`), `plugins[]`.
- Five plugin entries; each has `source: "./"`, `strict: false` and an explicit `skills` array of
  relative paths (`./skills/pdf`, ...). There is **no `plugin.json`** per plugin: with
  `strict: false` the marketplace entry is the manifest. Plugins group skills (`document-skills` with 4,
  `example-skills` with 12, single-skill ones like `claude-api`).
- Versioning: only the marketplace-level `metadata.version`. No per-plugin version.
- Takeaway: a repo can be marketplace and skill source at once with no `plugin.json`. Our idea uses
  `plugin.json` plus a relative-path entry. That is the better fit, since `plugin.json`'s version is the
  thing the release step bumps.

### anthropics/claude-plugins-official (Anthropic's own directory)
https://github.com/anthropics/claude-plugins-official

- Layout: `/plugins` (Anthropic-maintained, every folder checked on each PR), `/external_plugins`
  (third parties added before submissions moved; also Anthropic channel plugins),
  `/plugins/example-plugin` as the reference plugin.
- The README states `.claude-plugin/marketplace.json` "is being phased out for third-party plugins";
  third parties now submit at claude.ai/directory/manage and PRs are not monitored.
- It documents the exact shape for "skills living in an SDK repo": a `git-subdir` source
  (`url` of the SDK repo, `path` such as `packages/agent-skills`, `ref`, `sha`), `strict: false`, a
  `skills` array relative to `source.path`, and `homepage` pointing at the SDK repo. Each skill is
  registered as `<plugin-name>:<skill-name>`. `name` is an immutable slug.
- Takeaway: Anthropic's own example of a library shipping skills is a subdirectory of the SDK repo,
  pinned by `sha`. This confirms the idea's layout (plugin in a subdirectory of the package repo) and
  the pin-by-ref approach. It does not use `plugin.json` versions.

### incident-io/skills (vendor marketplace, release mirror)
https://github.com/incident-io/skills

- Root `.claude-plugin/marketplace.json` plus `.agents/plugins/marketplace.json` (Codex). One plugin,
  `plugins/incident-io/`, with `.claude-plugin/plugin.json`, `.codex-plugin/plugin.json`, other agents'
  manifests, `.mcp.json`, and a single `skills/` directory shared by all formats.
- The repo is a read-only mirror of releases; install is `/plugin marketplace add incident-io/skills`
  then `/plugin install incident-io@incident-io-skills`. Repo-installed marketplaces do not auto-update
  by default; auto-update is a user setting.
- Takeaway: one `skills/` tree can serve several agents' manifests. Out of scope for us, but it shows the
  shared-`skills/` shape if the Cursor or Codex agents ever matter. It also confirms that a
  repo-installed (non-official) marketplace needs the user to opt in to updates, which is another reason
  `update` and the pin by `ref` are explicit.

### expo/skills (framework vendor)
https://github.com/expo/skills

- Root `.claude-plugin/`, `.agents/plugins/`, `plugins/`, `AGENTS.md`, `CLAUDE.md`, `skills.sh.json`,
  `scripts/`, `tests/`.
- Skill set: `expo-overview` ("start here" for vague requests), then one skill per API area
  (`expo-router`, `expo-data-fetching`, `expo-dev-client`, `expo-module`, ...), service skills, and a
  separate **`expo-upgrade`** skill that handles SDK upgrades, dependency conflicts, deprecated
  packages and cache cleanup. An `expo-experiments` plugin holds unstable skills.
- Install: `claude plugin install expo@claude-plugins-official`, or `npx skills@latest add expo/skills`
  for other agents. Updates through the marketplace or `npx skills@latest update`.
- No stated versioning policy tying skills to SDK releases (178 commits on `main`, tags exist).
- Takeaway: the entry-skill plus one-per-area split matches our design. Expo handles "follow the
  changelog" as a skill (`expo-upgrade`), not a command. For us a command is fine (the idea fixes
  `/panel-framework:update`), but the same logic could be a skill that the command wraps if a subagent
  must call it (`claude-code-authoring`: subagents cannot invoke slash commands).

### stripe/ai
https://github.com/stripe/ai

- Root holds `.claude-plugin`, `.cursor-plugin`, `.agents/plugins`, `.grok-plugin`, `skills/`,
  `providers/`, `scripts/`, `tests/providers/claude/plugin/scripts`, `tools/`. Install via
  `claude plugin install stripe@claude-plugins-official`, or `npx skills add`.
- Stripe also publishes a separate upgrade skill (`upgrade-stripe`, per aggregator listings; not
  confirmed in the repo page I could read).
- Takeaway: again a separate upgrade skill, and a `tests/` directory that tests the plugin scripts.
  A check in the package's own test suite (our FLS-word grep) is consistent with this.

### supabase/agent-skills, convex
Listed in third-party aggregators only (claudepluginhub, awesome lists); I did not open the repos, so
nothing is confirmed beyond "vendors publish API skills as Claude Code plugins". Do not cite as
reference designs.

### TanStack Intent: skills shipped inside the library package
- https://tanstack.com/intent/latest
- https://tanstack.com/intent/latest/docs/overview
- https://tanstack.com/blog/from-docs-to-agents
- https://vercel.com/kb/guide/using-tanstack-intent-to-ship-and-consume-agent-skills

What it does: skills live in the npm package (`node_modules/<package>/skills/<name>/SKILL.md`) and ship
through the library's normal release pipeline, so an upgrade updates the skills and "the skill's version
always matches the library's installed version". Consumers run `intent list` / `intent install` (writes
guidance into `AGENTS.md` / `CLAUDE.md`; optional hooks for Claude Code and Codex) and
`intent load <pkg>#<skill>` to print the skill for the installed version. Maintainers have
`maintainer stale` (reports version drift, coverage gaps), `maintainer check` and CI hooks. Labelled
alpha.

Takeaways for us:
- The strongest argument for "ship the guidance with the package so the version matches" is exactly
  this, and it is what the idea does. The Python equivalent of reading `node_modules` would be loading
  skills from `site-packages`; Claude Code has no such mechanism, so the idea's marketplace `ref` pin
  to the package tag is the substitute. That pin is the weak point: a host can bump the Python pin and
  forget the plugin `ref`. `/panel-framework:update` moving the `ref` is the mitigation the idea
  already has.
- A **staleness check** (skills reference symbols that no longer exist) is a cheap addition worth
  considering for the package's `tests/invariants/`, next to the FLS-word grep: for example assert
  every `panel_framework.<module>.<Name>` mentioned in `SKILL.md` files imports. Offered as an option,
  not required by the idea.

### Other ecosystems: agent docs shipped with a package
- Cursor rules in npm packages: no built-in mechanism. A Cursor forum thread asks for exactly that
  (https://forum.cursor.com/t/cursor-rules-for-node-packages/82523). Community tools bridge it:
  `vibe-rules` (https://unpkg.com/vibe-rules@0.3.41/README.md) scans dependencies for an `llms` export
  and writes it into `AGENTS.md` and similar files; `aicm` (https://unpkg.com/aicm@0.20.6/README.md)
  installs preset packages with `rules/*.mdc`, commands, skills and agents into Cursor or Claude
  locations; `@nitra/cursor` copies `.mdc` rules and generates `AGENTS.md`.
  Lesson: every ecosystem ends with "ship the files in the package, then a small tool copies them into
  the host". Our `init` plus `plugin-base` copying templates is that same shape; the extra step is the
  marketplace for load-time discovery.
- `llms.txt` and `AGENTS.md`: I did not research the llms.txt standard in this pass, so make no claim.
  `AGENTS.md` / `CLAUDE.md` are the files that Intent and the tools above write into hosts. Our init
  deliberately writes only `.claude/panel-framework/config.md` and does not touch `CLAUDE.md`, which
  fits `plugin-writing` ("one job").

## 2. In-house references

### `plugin-base` (the init contract)
`claude_plugins/plugin-base/skills/plugin-writing/SKILL.md`, `commands/init.md`, `scripts/init_plugin.py`.

- One-line plugin `init` that runs `/plugin-base:init ${CLAUDE_PLUGIN_ROOT}`; the plugin ships only the
  files it needs among `templates/{settings.json,config.md,config.local.md,gitignore,wrapper_scripts/*}`,
  `resources/init_checks.md`, `resources/init_steps.md`.
- `init.md` resolves `<plugin>` from `$ARGUMENTS` when it is a directory, otherwise the sibling
  directory whose `plugin.json` name matches. Order: checks, merge script, extra steps, project
  conventions (launcher script line), report. Idempotent.
- **Gap that matters for this spec**: the init command locates `scripts/init_plugin.py` via
  `${CLAUDE_PLUGIN_ROOT}` of `plugin-base`, so it works only where `plugin-base` is loaded. A host that
  loads only `panel-framework` from a marketplace has no `/plugin-base:init`. This is the open point
  already resolved in `answers.md` (README gives manual steps). Implication: the manual steps must be
  derived from what `init_plugin.py` does for the files the plugin ships, so keep the plugin's
  templates minimal (`config.md` and, if needed, nothing else) so the manual steps stay a few lines.
  Also note `plugin-writing` says a plugin "depends on nothing but itself and `plugin-base`"; a
  marketplace install of `panel-framework` without `plugin-base` breaks that sentence for the
  README-only route. The spec should say so explicitly.
- Config rule: "What each config key means lives in one skill or resource of the plugin, and the config
  template points at it" and "A plugin reaches another plugin through a key in this config or by skill
  name, never by path."

### `xpkg` (extracted-packages): the pin and release side
`claude_plugins/extracted-packages/` (`README.md`, `skills/extracted-packages/SKILL.md`,
`commands/{init,sync_pin,finish_packages,start_package}.md`, `scripts/`, `resources/init_steps.md`,
`templates/config.md`).

- Structure: one skill that explains the model ("host", "package", "paired worktree", "pin"),
  commands that do the steps, scripts that carry the deterministic parts (`pin_package.sh`,
  `packages.py`, `check_package_pins.py`). Reusable logic in a skill, mechanics in scripts.
- `init_steps.md` is the pattern for "extra init steps": add a finish hook only when the host's list
  exists, otherwise list it as an outstanding action; report what is missing rather than stopping. The
  panel plugin's `init_steps.md` (run host-contract system checks, report) follows this directly.
- `finish_packages` is the release side: it reads the package's `Release guide`, tags, pushes, and pins
  the host. The panel plugin's `update` must not duplicate it. `finish_packages` follows the package's
  own `RELEASING.md`, so the plugin.json version bump belongs in `RELEASING.md` (as the idea says), and
  `finish_packages` then does it without knowing about plugins.
- Its `templates/config.md` is a stub that points at the skill section defining each key, the pattern
  for "template points at where each key is defined".
- Its output convention for commands: end with `status: ok · ...` / `status: failed · reason: ...`.
  `update` can end the same way.

### `fls-dev` (the FLS layer)
`claude_plugins/fls-dev/` (`templates/config.md`, `resources/init_steps.md`, `README.md`,
`skills/panel-framework/SKILL.md`).

- Its `templates/config.md` holds only plugin directories ("Where the plugins fls-dev builds on live,
  as paths from the project root"), with a comment pointing at the README section that says what reads
  each key. This is how FLS reaches `sdd`, `ds` and `xpkg` without naming a path: a config key.
  `panel-framework` config can do the same for a host's related skills, but by skill name, per the idea.
- `skills/panel-framework/SKILL.md` today (a long skill, its `description` opens "How a FreedomLS
  panel-framework page looks and behaves") already says its rules live "here, not in the brand
  guidelines and not in a generic plugin" and delegates page-by-page rules to
  `Skill(fls-dev:educator-interface)`. Its body holds the file-by-file API tour (`panels.py`,
  `views.py`, `tables.py`, `actions.py`...), which is the generic content that moves. Its
  frontmatter has `allowed-tools: Read, Grep, Glob`. The split is by "what it looks like (FLS rules)"
  versus "what the API is", not by file.
- `fls-dev:init` and `plugin-base` both treat the launcher script (`claude.sh`) as a convention to
  follow, never to require. The panel plugin inherits this.

## 3. What this means for the spec

1. **Layout is validated** by Anthropic's own SDK-skills example (plugin in a subdirectory of the SDK
   repo, a marketplace entry with a path) and by Expo/Stripe/incident.io. A root `marketplace.json`
   with `"source": "./claude_plugins/panel-framework"` is conventional. Keep the entry `name` equal to
   `plugin.json` `name`; treat it as immutable (Anthropic calls it an immutable slug).
2. **Skill shape**: entry skill as router (Expo `expo-overview`), then one skill per API area. Use the
   idea's eight. Put the upgrade-path knowledge in `update` (or in a skill the command wraps), as Expo
   and Stripe do with their upgrade skills; keep the changelog-flag semantics in one place.
3. **Version coupling**: no found example does the idea's version-equals-tag rule; it is justified by
   the TanStack Intent argument. Consider a `tests/invariants/` check that `plugin.json` version equals
   `pyproject`'s version (or the latest tag) so the release step cannot be forgotten, and the optional
   "skills reference symbols that exist" check.
4. **`init` and `update` have no external prior art**; build them from `plugin-base` (init) and the
   existing changelog flags, borrowing `xpkg`'s "report outstanding actions, stop only to avoid damage"
   and `status:` end line.
5. **Hosts without `plugin-base`**: all vendor plugins found ship no init at all; they are plain
   skill bundles. TanStack solves host wiring with a CLI the host runs. The README-manual-steps answer
   in `answers.md` is the minimal option; keep the template list short so the manual route stays short.
6. **Per-project config**: none of the external plugins has per-project config; `.claude/<plugin>/config.md`
   is an in-house convention. It is not in tension with marketplace installs (the file is in the host
   project, not in the plugin cache).
7. **Marketplace route caveat**: official-directory submission is Anthropic's preferred path for third
   parties, but this plugin is project-pinned to a tag, which the official directory (auto-updating
   from `main`) cannot give. State that the self-hosted marketplace is deliberate.

## Sources

- https://github.com/anthropics/skills/blob/main/.claude-plugin/marketplace.json
- https://github.com/anthropics/claude-plugins-official
- https://github.com/incident-io/skills
- https://github.com/expo/skills
- https://github.com/stripe/ai
- https://tanstack.com/intent/latest
- https://tanstack.com/intent/latest/docs/overview
- https://tanstack.com/blog/from-docs-to-agents
- https://vercel.com/kb/guide/using-tanstack-intent-to-ship-and-consume-agent-skills
- https://forum.cursor.com/t/cursor-rules-for-node-packages/82523
- https://unpkg.com/vibe-rules@0.3.41/README.md
- https://unpkg.com/aicm@0.20.6/README.md
- https://code.claude.com/docs/en/plugin-marketplaces
- In-house: `claude_plugins/plugin-base/`, `claude_plugins/extracted-packages/`,
  `claude_plugins/fls-dev/` in this worktree.

status: ok
