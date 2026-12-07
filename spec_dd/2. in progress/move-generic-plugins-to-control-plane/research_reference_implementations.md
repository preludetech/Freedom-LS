# Research: how reference implementations solve it

Topic: `reference_implementations`. Question: how do real plugin marketplaces and analogous
ecosystems lay out, test, release, pin and cross-reference their plugins?

Context taken from `idea.md` and `answers.md`: four generic plugins (`ds`, `sdd`, `plugin-base`,
`productivity`, the last merged into `writing`) move into the private repo
`control_plane_plugins`; FLS loads them with `claude --plugin-dir "$CONTROL_PLANE_PLUGINS/<name>"`;
CI and pre-commit must not depend on plugins; plugin tests move with the plugins and the marketplace
repo gets its own pytest setup; `claude.sh` is a hard switch with no fallback.

## 1. The in-house reference: `/home/sheena/workspace/control_plane_plugins`

What exists today (read directly):

- **Layout.** `.claude-plugin/marketplace.json` at the root; `plugins/<name>/` for each plugin, each
  with `.claude-plugin/plugin.json`, then `skills/`, `commands/`, `hooks/hooks.json`, `scripts/`,
  `templates/`, `README.md`. Plugins present on disk: `drawio`, `fc-brand-plugin`,
  `prelude-tutorial`, `reg-mirror`, `writing`.
- **marketplace.json** (name `control-plane-plugins`, `$schema`
  `https://anthropic.com/claude-code/marketplace.schema.json`, `metadata.pluginRoot: "./plugins"`).
  Entries use `"source": "./plugins/<name>"` plus `description`. No `version` on entries; the version
  lives only in each `plugin.json`. Drift to know about: `fls-content` is listed in the catalogue but
  has no `plugins/fls-content/` directory on disk, and `fc-brand-plugin` is on disk but not listed.
  Nothing in the repo checks this, because there is no CI.
- **README rule set.** "Adding a plugin" is: create `plugin.json` (`name`, `description`,
  `version`), add components, add the catalogue entry, run `claude plugin validate .`, commit, push,
  `/plugin marketplace update control-plane-plugins`. "Bump `version` when you change a plugin, or
  installed copies won't pick up the update." Local development is
  `/plugin marketplace add /home/sheena/workspace/control_plane_plugins`.
- **Tests.** Only `reg-mirror` has any, and they live inside the plugin:
  `plugins/reg-mirror/tests/test_*.py` with `tests/fixtures/`. They import the scripts with
  `sys.path.insert(0, Path(__file__).resolve().parent.parent / "scripts")`. There is no root
  `pyproject.toml`, no root `conftest.py`, no `.github/`, no lint config. `.pytest_cache/` and
  `__pycache__/` show up inside `plugins/reg-mirror/`, which shows pytest is run from that plugin's
  directory. `.gitignore` already covers `__pycache__/`, `.pytest_cache/`, `.venv/`, `.ruff_cache/`.
- **Scripts reached from Claude.** `reg-mirror/bin/reg-mirror` is a launcher, called by a hook as
  `"${CLAUDE_PLUGIN_ROOT}/bin/reg-mirror" guard`. `drawio` has `scripts/export.sh` and
  `scripts/render_svg.py`, which its skill and command reach through `${CLAUDE_PLUGIN_ROOT}/...`.
  So the working convention is: scripts live in the plugin, are named by `${CLAUDE_PLUGIN_ROOT}`,
  and are never named by a repo-relative path.
- **Per-project config.** `drawio` ships `templates/config.md` and a `commands/init.md` that copies
  it to `.claude/drawio/config.md`, keeping existing values. `reg-mirror` has the same `init`
  pattern for `.claude/reg_mirror/config.md`. This is the same split `idea.md` wants: the plugin is
  generic, the project holds its own values in `.claude/<plugin>/config.md`.
- **Cross-plugin references.** By namespaced skill name only. `drawio/README.md`: "Other plugins use
  it by skill name, `drawio:drawio-diagrams`, usually through a key in their own config." No plugin
  reaches into another plugin's directory.
- **Per-plugin changelog/README.** `reg-mirror` has `CHANGELOG.md` and a detailed `README.md`;
  `drawio` and `writing` have short READMEs with Install, What's inside.
- **How FLS loads it today.** `claude.sh` sets
  `CONTROL_PLANE_PLUGINS=/home/sheena/workspace/control_plane_plugins/plugins` and passes one
  `--plugin-dir "$CONTROL_PLANE_PLUGINS/<name>"` per plugin, with no marketplace install involved.

Gaps the in-house repo has that the move will expose: no CI, no repo-wide test runner, no
catalogue-vs-disk check, and per-plugin versions bumped by hand.

## 2. Anthropic's official repos

Sources:
- https://github.com/anthropics/claude-plugins-official
- https://github.com/anthropics/claude-code/tree/main/plugins
- https://github.com/anthropics/claude-plugins-official/blob/main/.github/workflows/validate-plugins.yml

Findings:

- **Layout.** `claude-plugins-official` has `.claude-plugin/marketplace.json`, `plugins/` (Anthropic's
  own, with `plugins/example-plugin` as the reference), `external_plugins/`, `README.md`, `LICENSE`.
  Each plugin: `.claude-plugin/plugin.json`, optional `commands/`, `agents/`, `skills/`, `hooks/`,
  `.mcp.json`, and a `README.md`. This is the same shape as `control_plane_plugins`.
- **The `claude-code` repo no longer holds plugins.** Its `plugins/` folder is just a README saying
  they moved to `claude-plugins-official`. Lesson: a plugin's home is a marketplace repo, not the
  product repo; the product repo keeps a pointer.
- **CI.** Seven workflows under `.github/workflows/`: `validate-plugins.yml`, `scan-plugins.yml`,
  `validate-licenses.yml`, `check-mcp-urls.yml`, `bump-plugin-shas.yml`, `revert-failed-bumps.yml`,
  `close-external-prs.yml`. `validate-plugins.yml` runs on `pull_request`, push to `main` and
  `workflow_dispatch`, with `contents: read`, no path filter (so a required status check always
  reports), and: checkout with full history; install Claude Code from npm with retries; a script that
  validates every folder under `plugins/`; a frontmatter validator run per plugin directory; and a
  marketplace.json validator only when `.claude-plugin/` changed. "Every folder in `/plugin` is
  checked on each pull request, whether or not `marketplace.json` lists it", which closes the
  catalogue-vs-disk drift the in-house repo has.
- **Names are permanent.** The official README: once published a plugin `name` must not change,
  because renames cause "plugin-not-found" for installed users; change `displayName` instead, or add
  a `renames` entry. Relevant because `ds` has a directory called `django-stack` but the plugin
  prefix is `ds`; the name in `plugin.json` is what users and `enabledPlugins` see.
- **Tests.** No plugin unit tests are described in the repo README or workflow; CI is structural
  validation (folders, frontmatter, marketplace schema, licences, URLs), not behaviour tests of
  plugin scripts.

## 3. Claude Code's own docs on marketplaces and `--plugin-dir`

Sources:
- https://code.claude.com/docs/en/plugin-marketplaces
- https://code.claude.com/docs/en/plugins/marketplace-reference.md
- https://code.claude.com/docs/en/plugins/host-marketplace.md
- https://code.claude.com/docs/en/plugins/create.md
- https://code.claude.com/docs/en/plugins/dependencies.md

Rules that bear directly on the move:

- **Loading a local checkout.** `claude --plugin-dir ./a --plugin-dir ./b` loads each plugin for one
  session, repeatable. `--plugin-dir` takes a plugin root (the dir with `.claude-plugin/plugin.json`).
  Pointing it at a marketplace root does not load the plugins under `plugins/` and shows no error.
  Since v2.1.265 it also accepts a folder of plugins: a folder with no `.claude-plugin/` of its own is
  scanned, and each immediate subfolder with a `plugin.json` loads (a marketplace root with a
  `marketplace.json` but no `plugin.json` also works from v2.1.281, and `marketplace.json` is not
  read). `CLAUDE_CODE_PLUGIN_DIRS` (v2.1.280+) lists absolute paths in an env var. This means
  `claude.sh` could pass one `--plugin-dir "$CONTROL_PLANE_PLUGINS"` instead of one per plugin, at the
  cost of loading every plugin in the repo (`reg-mirror`, `fc-brand-plugin`, ...) into every
  session. Worth a decision.
- **Live edits.** For a marketplace added from a local directory with relative-path sources, "Claude
  Code reads the plugin's files directly ... Your edits take effect at the next session start or when
  you run `/reload-plugins` ... with no change to the plugin's `version`." `--plugin-dir` has the same
  property. That is what fixes the "fixing a plugin on `main` doesn't reach a worktree" problem: all
  worktrees read one checkout. The version bump only matters for people who install from a cached
  copy.
- **Name conflicts.** Two plugins with the same name loaded different ways are resolved by a
  documented precedence ("Name conflicts" in the loading reference). Not needed for a hard switch,
  but it is the failure mode of a worktree that still has the old `claude_plugins/` directories
  while the new `claude.sh` loads the control-plane copy: `claude.sh` only loads from
  `$CONTROL_PLANE_PLUGINS`, so the old directories are simply not loaded.
- **`claude plugin validate <path>`** checks JSON, required fields, naming, `..` in sources, unknown
  keys (warning), each relative plugin's `plugin.json`, and skill/agent/command frontmatter. `--strict`
  turns warnings into failures; exits 0 on pass. It is the one validation command, usable in CI.
  It does not check that a relative source directory exists (that fails at install).
- **Versioning.** "Don't set `version` in both `plugin.json` and the marketplace entry"; if both,
  `plugin.json` wins and validate warns. Either bump `version` on every release or omit it (users
  then track commits). The in-house repo already follows this: version in `plugin.json` only.
- **Tags for dependants.** `claude plugin tag --push` creates `<plugin-name>--v<version>` tags
  (checks `plugin.json` and the marketplace entry agree, clean tree, no existing tag). The prefix lets
  one marketplace repo host several plugins with independent histories. For relative-path plugins the
  tags live on the marketplace repo.
- **Plugin dependencies.** `plugin.json` accepts `"dependencies": ["name", {"name":..., "version":
  "~2.1.0"}]`, resolved in the same marketplace by default. When developing both, "load both with
  `--plugin-dir`"; "the local copy of the dependency satisfies your plugin's dependency entry", and
  no `version` is needed locally. If the dependency is absent, the dependant "stops loading". This is
  the sanctioned way to say `sdd` needs `ds`, if they do. It is stronger than prose in a README
  because it fails loudly.
- **Sharing files across plugins.** A symlink inside a plugin that points elsewhere in the same
  marketplace is dereferenced (copied) into the cache; a symlink outside the marketplace is skipped.
  For a plugin loaded straight from a local path, only symlinks that resolve inside the plugin's own
  directory are kept. So cross-plugin file sharing by symlink works for installed copies but not for
  `--plugin-dir`. Cross-plugin reference by skill name or command name needs no files at all.
- **Scripts.** Executables referenced from hooks or config use `${CLAUDE_PLUGIN_ROOT}/<path>`. A
  top-level `bin/` directory is rejected by claude.ai org sync; docs suggest `scripts/` instead.
  `reg-mirror` uses `bin/`; irrelevant while the repo is used via `--plugin-dir` and git, but a
  portability note.
- **Private repos.** Claude Code uses the user's existing git credentials with prompts off; there is
  no token field. Matches the answer "keep the repo private, user already has access".
- **Release channels / renames.** Two marketplaces with different names pointing at different refs;
  `renames` map (append-only) and `forceRemoveDeletedPlugins` for removals. `ref`/`sha` on a marketplace
  source (`owner/repo#ref`, or a full SHA from v2.1.324) pins the catalogue itself.

## 4. Other public Claude Code marketplaces

Sources:
- https://github.com/wshobson/agents
- https://github.com/obra/superpowers-marketplace

- `wshobson/agents`: one repo, `plugins/<name>/` each with agents, skills and commands;
  `.claude-plugin/` (plus Cursor and Codex equivalents) holds the registration; a `Makefile`
  (`make generate-all`, `make validate STRICT=1`), `tools/` generators/adapters, `evals/`, and CI that
  regenerates and validates. Its own `CLAUDE.md`/`AGENTS.md`/`ARCHITECTURE.md` describe the repo. It
  is the closest public analogue of a multi-plugin monorepo with tooling, and it keeps repo-level
  scripts under `tools/` and a `Makefile` rather than inside plugins. The page does not describe
  cross-plugin references.
- `obra/superpowers-marketplace`: a catalogue-only repo; each plugin lives in its own repo
  (`obra/superpowers`, ...). Install commands carry no version, so users track the branch. This is the
  opposite model (one repo per plugin) and would give the plugins independent history/CI, at the cost
  of the in-repo, one-checkout convenience the idea wants.
- Trade-off summary: official repo and `wshobson/agents` use the monorepo shape (matches the
  decision); `superpowers-marketplace` uses the catalogue-of-repos shape. Claude Code supports both
  through relative-path vs `github`/`git-subdir` sources.

## 5. Analogous ecosystems

- **pre-commit hook repos** (https://pre-commit.com/#creating-new-hooks): the hook repo ships its
  own `.pre-commit-hooks.yaml`; consumers pin with `rev:` (a tag or SHA, "assumed immutable"), and
  `pre-commit autoupdate` moves it. `pre-commit try-repo ../path` runs a hook repo from a local
  checkout without committing; `repo: local` defines hooks inline in the consumer. The docs describe
  no test framework for hook repos beyond `validate-manifest` and `try-repo`. Relevance: the answer
  "CI and pre-commit must not rely on Claude plugins" matches the `repo: local` pattern, where FLS
  keeps `generate_app_map.py`/`check_test_mirroring.py` as its own local hooks (or drops them), not as
  a pinned dependency on the plugin repo. If FLS ever wants those scripts from the plugin repo
  anyway, the pre-commit way is a pinned `rev:` of a public or accessible repo, not a sibling path.
- **copier templates** (https://copier.readthedocs.io/en/stable/updating/): consumers pin through git
  tags on the template repo (PEP 440, latest tag by default; `--vcs-ref` overrides); `copier update`
  re-renders and three-way merges into the project. Relevance: `/fls-dev:update_concrete_projects`
  is a hand-built analogue. Tagging plugin releases is how a consumer would later pin a version
  instead of tracking a checkout.
- **VS Code extension samples monorepo** (https://github.com/microsoft/vscode-extension-samples):
  one top-level folder per self-contained extension, each with its own README, shared lint/format
  config at the root (`.editorconfig`, `.prettierrc.json`, ESLint). The page does not describe CI.
  Relevance: a root-level shared tooling config with plugin-local code and tests, as in the
  in-house `reg-mirror` layout.

## 6. Patterns worth lifting for the spec

1. **Keep the existing layout.** `plugins/<name>/` with `.claude-plugin/plugin.json`, the catalogue
   entry with `source: "./plugins/<name>"`, no `version` on the entry. Entry `name` must equal the
   manifest `name` (Claude Code reports plugin-not-found otherwise). Check what `ds` calls itself
   in `plugin.json` against the directory name `django-stack` before writing the entry.
2. **Tests live in `plugins/<name>/tests/` next to `scripts/`** (the `reg-mirror` convention). Because
   25 test files are coming from FLS's `tests/`, which mirrors the source tree, choose between
   per-plugin test directories and one root `tests/` mirrored per plugin. The `reg-mirror` example
   uses a `sys.path.insert` line in each test file; with more plugins a root `pyproject.toml`
   (`[tool.pytest.ini_options] testpaths`, `pythonpath`) and `conftest.py` avoid repeating it. The
   public repos reviewed have no precedent for plugin script tests, so this is a local design
   decision, not a copy-able pattern.
3. **A single repo-wide check** the way `validate-plugins.yml` does it: validate every directory
   under `plugins/` (not just listed ones), plus `claude plugin validate . --strict`, plus pytest, on
   `pull_request` and push to `main`, with no path filter so it can be a required check. The
   in-house repo has none of this, so adding CI is new work in the other repo. The official workflow
   installs Claude Code from npm to run `claude plugin validate`; FLS-style projects may prefer to run
   only pytest and a small catalogue-vs-disk script in CI.
4. **Cross-plugin references by namespace, not path.** `drawio:drawio-diagrams`, `/ds:...`,
   `Skill(plugin-base:plugin-writing)`. Files a plugin ships itself use `${CLAUDE_PLUGIN_ROOT}/...`.
   Where one plugin truly needs another (`sdd` using `ds` skills), declare it in `plugin.json`
   `dependencies`; with `--plugin-dir` the local copy satisfies it. `fls-dev/resources/
   plan_review_plugin_portability.md` and the `claude_plugins/...` paths in `sdd`/`ds` docs map to
   these two forms.
5. **Project values live in `.claude/<plugin>/config.md`, filled by `/<plugin>:init`** from a
   `templates/config.md` (`drawio`, `reg-mirror`). That is the mechanism for keeping FLS names out of
   the moved plugins.
6. **One checkout, many worktrees, no cache.** Because `--plugin-dir` reads files in place, a fix in
   `control_plane_plugins` reaches every worktree at the next session or `/reload-plugins`, with no
   version bump. Version bumps matter only to anyone installing through the marketplace.
7. **Tag releases per plugin** (`<plugin>--v<version>`, `claude plugin tag`) if a consumer ever needs a
   pinned version; not required while consumers load a local checkout.
8. **History move.** None of the public repos reviewed documents moving a plugin with its git history;
   this research found no reference implementation for it, so that step needs its own approach in the
   spec.

## 7. Not found / limits

- No public marketplace repo with unit tests for plugin scripts was found; the closest is
  `wshobson/agents` (static validation and CI regeneration) and the in-house `reg-mirror`.
- `obra/superpowers-marketplace` and `wshobson/agents` pages did not show their `marketplace.json`
  contents or workflows in the fetched summaries, so those details were not verified.
- How the official repo's workflow scripts (`validate-plugin-folders.ts`, `validate-frontmatter.ts`)
  work internally was not read.
- The official repo's CI summary is from a model-condensed fetch of the raw workflow file, not a
  verbatim read.

status: ok
