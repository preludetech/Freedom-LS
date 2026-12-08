# Research: best practices for moving the generic plugins to control_plane_plugins

Topic: `best_practices`. Sources are cited inline. "Claude Code docs" means code.claude.com, fetched 2026-12-07.
Context read first: `idea.md` and `answers.md` in this folder. Settled by `answers.md`: CI and pre-commit do not
rely on Claude plugins; `productivity` merges into `writing`; the repo stays private; tests move with the plugins;
First-Class-LMS is updated in this spec; `claude.sh` hard-switches to `$CONTROL_PLANE_PLUGINS` with no fallback.

## 1. Preserving history when moving a subdirectory between repos

Four plugins come out of one repo (`claude_plugins/<name>/`) and land under `plugins/<name>/` in a repo that
already has history (`fc-brand-plugin`, `prelude-tutorial`, `writing`, `drawio`...). That is a "split a subdirectory
out, then graft it into an existing repo" job.

### Option A: git filter-repo (recommended)

- Work on a **fresh clone** of FLS, never the live repo. filter-repo aborts on a non-fresh clone; for local sources
  the docs recommend `git clone --no-local`. `--force` exists but the docs warn against habitual use.
- Keep only the plugin's history and put it where it will live. The ordering matters: `--path` selects, `--path-rename`
  only renames, and path args apply in order.
  ```
  git clone --no-local <FLS> /scratch/fls-split-<name>
  cd /scratch/fls-split-<name>
  git filter-repo --path claude_plugins/<name>/ --path-rename claude_plugins/<name>/:plugins/<name>/
  ```
  (`--subdirectory-filter` makes the plugin the repo root; use `--to-subdirectory-filter plugins/<name>` after it, or
  the `--path` + `--path-rename` pair above, to land it at the final path in one pass.)
- Graft into the target repo: `git remote add split-<name> /scratch/...; git fetch split-<name>;
  git merge --allow-unrelated-histories split-<name>/main` (on a branch, then merge to `main`). The filter-repo man
  page itself does not cover the merge step, only "preparation for merging with another repo". Because the paths are
  already `plugins/<name>/`, there are no collisions and `git log --follow plugins/<name>/<file>` and `git blame` work.
- Rewrites hashes, and by default rewrites hashes that appear in commit messages; `$GIT_DIR/filter-repo/commit-map`
  records old to new. Signatures are dropped. Tags are rewritten (`--tag-rename old:new` can prefix them, e.g.
  `<name>--v` to match Claude Code's tag convention; see section 2).
- Renames: filter-repo `--path` does not follow renames, so list historical locations. Check whether any plugin lived
  elsewhere earlier (e.g. before `claude_plugins/`, or an earlier name such as `ds` vs `django-stack`) and include
  those paths too, or that part of history is lost.
- Because FLS is the **source of truth until the cutover**, run filter-repo on a clone and leave FLS untouched. The
  old FLS commits keep their hashes; only the copies in `control_plane_plugins` are rewritten. Do not `git pull`/push
  the filtered clone back to FLS (docs warn this re-merges old history).
- Sources: https://raw.githubusercontent.com/newren/git-filter-repo/main/Documentation/git-filter-repo.txt ,
  https://github.com/newren/git-filter-repo

### Option B: git subtree split

- `git subtree split --prefix=claude_plugins/<name> -b split-<name>` creates a branch whose root is the plugin, then
  `git subtree add` / fetch-and-merge into the target. It is in git's contrib set, ships with most git packages, and
  needs no extra install.
- Trade-offs: single-prefix only (one plugin per run, fine here), produces a root-level tree so you still need a
  `git read-tree --prefix=plugins/<name>/` or `subtree add --prefix` to place it; no path rename for pre-move history
  (commits that touched files at older paths are dropped); it is slow on large histories (it walks all commits);
  mainline-only merge-commit handling can drop or duplicate merge parents. Good enough for a one-off if filter-repo
  is unavailable, but filter-repo is faster and more controllable. Git docs: https://git-scm.com/docs/git-subtree
  (contrib page) and git-filter-repo's own comparison text recommending filter-repo over `filter-branch`:
  https://git-scm.com/docs/git-filter-branch#_warning
- `git filter-branch` is explicitly discouraged by git itself; do not use it.

### Option C: format-patch / am

- `git format-patch --root -- claude_plugins/<name>` then `git am --directory=plugins/<name> -p3 *.patch` in the target.
  It preserves author, date and message, and keeps hashes new, linear history. Trade-offs: flattens merge commits
  (this repo uses merge-based worktrees, so history becomes a straight line), mishandles renames/binary files unless
  `--binary` and `-M` are set, fails on patch context conflicts, and it is a long, fragile run for hundreds of
  commits. Best for small, linear subsets only. Docs: https://git-scm.com/docs/git-format-patch ,
  https://git-scm.com/docs/git-am

### Recommendation and checks

- Use filter-repo, one clone per plugin (or one clone with four `--path` pairs; one clone keeps cross-plugin commits
  together but then a commit touching `sdd` and `ds` appears in both histories, which is correct).
- After each graft, verify: `git log --oneline --follow plugins/<name>/.claude-plugin/plugin.json | wc -l` is close to
  the source count for `claude_plugins/<name>`; spot-check authors and dates; `git diff` the tree against the source
  worktree at the cutover commit should be empty apart from the intentional edits.
- Do the **mechanical move** (history graft) as one commit set and the **content edits** (path rewrites, productivity
  merge, test relocation) as separate commits afterwards, so `git log --follow` and blame stay readable and the
  graft can be re-run if FLS changes while the work is in flight. Re-run the filter on a fresh clone just before the
  final merge to pick up new FLS commits.
- Do not let a hook on the target repo rewrite the grafted commits. Merge with a merge commit rather than rebasing.

## 2. Claude Code plugin best practice: paths, names, marketplace, versions

### Paths and `${CLAUDE_PLUGIN_ROOT}`

- `${CLAUDE_PLUGIN_ROOT}` is the absolute path of the plugin's installed version. It resolves inline in hook
  `command`/`args`, MCP/LSP config, and in skill, command and agent Markdown bodies. It is **not** in the environment
  of commands Claude runs through the Bash tool. So in a skill or command, write
  `${CLAUDE_PLUGIN_ROOT}/scripts/foo.py` in the Markdown body (Claude Code substitutes it when loading) and have
  Claude run that literal path; do not assume `$CLAUDE_PLUGIN_ROOT` is set in the shell.
  https://code.claude.com/docs/en/plugins-reference (environment variables section) and
  https://code.claude.com/docs/en/plugins/manifest-reference
- With `--plugin-dir` the directory loads in place, so the root is the checkout path under `$CONTROL_PLANE_PLUGINS`.
  For an installed marketplace plugin it is `~/.claude/plugins/cache/<marketplace>/<plugin>/<version>/` and changes
  every version, so never write state there; use `${CLAUDE_PLUGIN_DATA}` (`~/.claude/plugins/data/<id>/`) for caches,
  venvs and generated files. https://code.claude.com/docs/en/plugins/loading.md
- Plugin files must be self-contained. Component paths in `plugin.json` must start with `./`, stay inside the plugin
  root and exist; `..` or a symlink out of the plugin fails with "path escapes plugin directory". A script that
  reads `../shared` breaks once the plugin is copied into the cache. Share files between plugins in one marketplace
  with a **symlink inside the plugin**: a symlink to elsewhere in the same marketplace is dereferenced on cache copy.
  https://code.claude.com/docs/en/plugins/host-marketplace.md (share files with symlinks)
  Implication: any `sdd`/`ds` file that names `claude_plugins/<other>/...` or `../` must become `${CLAUDE_PLUGIN_ROOT}`
  or a reference by plugin name.
- Do not use `bin/` at the plugin top level if the marketplace might be synced to claude.ai (rejected there); keep
  executables in `scripts/` and call `${CLAUDE_PLUGIN_ROOT}/scripts/<name>`. Not an issue for a private
  `--plugin-dir` setup but costs nothing to follow.
- A `CLAUDE.md` at a plugin root is not loaded and `claude plugin validate` warns. Instructions that must load go in a
  skill.

### Referencing other plugins and their skills

- Every component is namespaced by the manifest `name`: skill `x` in plugin `sdd` is `/sdd:x`; an agent `reviewer` in
  `deploy-tools` is `deploy-tools:reviewer`. Cross-plugin references in prose should therefore use the namespaced
  name (`Skill(plugin-base:plugin-writing)`, which `CLAUDE.md` here already does) and never a file path into another
  plugin. A file path into another plugin cannot be relied on: the other plugin's location differs by install mode.
  https://code.claude.com/docs/en/plugins-reference (name section)
- Declare real runtime dependencies in `plugin.json` `dependencies` (`"plugin-base"` or
  `{ "name": "...", "version": "^1.2" }`). With `--plugin-dir`, a local copy of the dependency satisfies the entry, no
  version needed, but the session errors "dependency not installed" if the dependency's `--plugin-dir` is missing, so
  `claude.sh` must load every plugin that another declares. A parent folder of plugins can be passed to
  `--plugin-dir` once (Claude Code >= v2.1.265) as a "folder of plugins", which could replace four flags with one.
  https://code.claude.com/docs/en/plugins/dependencies.md (Test a plugin and its dependency locally)
  Consider whether `sdd` -> `plugin-base` / `ds` are hard dependencies or just documentation links; if only docs,
  keep them undeclared so a missing plugin does not disable `sdd`.
- Name conflicts: an enabled `--plugin-dir` plugin silently replaces a same-named installed marketplace plugin. If
  a developer ever installs `sdd@control-plane` as well as using `--plugin-dir`, the `--plugin-dir` copy wins, which
  is the behaviour wanted for development. The id of a `--plugin-dir` plugin is `<name>@inline`.
  https://code.claude.com/docs/en/plugins/loading.md (Name conflicts)
- **Two copies at once (cutover hazard):** a feature worktree that still has `claude_plugins/sdd` but whose
  `claude.sh` (taken from `main` after rebase) points at `$CONTROL_PLANE_PLUGINS/plugins/sdd` loads only one copy per
  name because names conflict, not duplicate. An old `claude.sh` in an un-rebased worktree loads the old local
  copy. So with a "hard switch on main" the failure mode is "stale but self-consistent", not "two copies". Ensure
  `claude.sh` takes the plugin dirs from env + a fixed relative `plugins/<name>` path and fails loudly if
  `$CONTROL_PLANE_PLUGINS` is unset or the directory is missing (`[ -d ... ] || exit 1`), to avoid silently starting
  without the plugins.

### marketplace.json and plugin entries

- Marketplace file: `.claude-plugin/marketplace.json`, required `name`, `owner`, `plugins`. Each plugin entry needs
  `name` and `source`; a relative `source` (`./plugins/<name>`) is resolved from the marketplace root, must start with
  `./`, may not contain `..`. `metadata.pluginRoot: "./plugins"` allows bare names. Entry `name` is the install key
  (`<name>@<marketplace>`); manifest `name` namespaces components; keep them identical.
  https://code.claude.com/docs/en/plugins/marketplace-reference.md
- With `--plugin-dir`, `marketplace.json` entries are not what loads the plugin, but the answers say they must still
  be listed, so keep entries valid. Run `claude plugin validate .` on the marketplace root and on each plugin dir
  (add `--strict` to turn warnings into failures) as the repo's CI/pre-commit check. Validate catches stripped
  top-level fields, non-kebab names, escaping paths and missing paths.
  https://code.claude.com/docs/en/plugins/manifest-reference (validate the manifest)
- Plugin names reserved: nothing starting with `claude-`/`anthropic-`. Marketplace names: letters, digits, `.`,
  `_`, `-`; reserved list in the marketplace reference. `control-plane` style names are fine; check what the existing
  marketplace is called.
- A private git-hosted marketplace works for installs too (`/plugin marketplace add <git url>`), using the user's git
  credentials; Claude Code has no token of its own. So the repo can later be installed for other machines without
  design changes. https://code.claude.com/docs/en/plugins/host-marketplace.md (Grant access to a private marketplace)
  Related: a local directory marketplace is loaded **in place** (edits visible at next session start, no version bump).
- Entry `strict` defaults true; when a plugin has its own `plugin.json`, do not also put component fields on the
  entry (conflict). Keep `plugin.json` as the single source and let the marketplace entry carry only `name`, `source`,
  `description`, `category`.

### Plugin versioning

- Precedence: manifest `version`, then entry `version`, else commit SHA (git sources). Setting `version` in both
  places is discouraged (manifest wins; validate warns). Pinning `version` means installed users get nothing until it
  is bumped; omitting it means users track commits. `--plugin-dir` and local-directory marketplaces ignore `version`
  (load in place). https://code.claude.com/docs/en/plugins/host-marketplace.md (Release a new version),
  https://code.claude.com/docs/en/plugins/loading.md (Versions and updates)
- For a small private set used via `--plugin-dir`, the lowest-effort convention is: no `version` anywhere (or one
  `version` in `plugin.json` only), and no tags. If a plugin is ever depended on with a range, tag releases
  `<plugin>--v<version>` (`claude plugin tag --push` does this and checks the manifest and entry agree).
  https://code.claude.com/docs/en/plugins/dependencies.md
- If the grafted history carries old tags from FLS, drop or rename them with `--tag-rename`; do not let FLS release
  tags appear in the shared repo.

## 3. Keeping CI and pre-commit independent of developer tooling

Settled by the user ("CI and pre-commit must not rely on Claude plugins"). Best-practice shape for the leftovers:

- A hook or CI step must be runnable with only the product repo checked out plus its locked dependencies. Do not
  point `.pre-commit-config.yaml` `repo: local` entries at a path outside the repo, a sibling checkout, an env var
  that CI lacks, or a path inside a plugin that will not exist. pre-commit documents local hooks as the mechanism
  for repo-owned scripts, with `language: system` or `language: python`, `entry:` relative to the repo root.
  https://pre-commit.com/#repository-local-hooks
- Options for `generate_app_map.py` and `check_test_mirroring.py`, which are FLS-shaped checks despite living in
  `ds` (they read FLS's app layout and `tests/` mirroring):
  1. **Move them into FLS** (e.g. `scripts/` or `freedom_ls/<dev tools>`), deleting them from `ds`, and have the `ds`
     skill call them by FLS's `.claude/ds/config.md` path. This is in line with "plugins stay generic; FLS names,
     paths and values go in FLS". Best fit: these scripts exist to enforce FLS's own layout.
  2. Keep them in the plugin as a generic tool, but vendor a copy or package into FLS. Duplicates code; it drifts
     (the very reason given for ending two copies). Avoid.
  3. Publish as an installable package (uv-installable git dependency or PyPI). Heavier than needed for two short
     scripts; only worthwhile if First-Class-LMS also runs the same checks in its own CI.
  4. Check the plugin repo out in CI. Rejected by the answers; it also makes a private repo a CI secret.
- The plugin may still call the scripts, in the agreed direction: the plugin (via a skill) invokes the FLS-owned
  script, never CI invoking the plugin. Document the contract in `ds` ("if the project has a `scripts/...` run it").
  This is the "dependency inversion" direction: generic plugin -> project-provided hook, not product CI -> plugin.
- `install_pre_commit_hook.sh`: `CLAUDE.md` currently points at `claude_plugins/django-stack/scripts/...`, and the
  hook is "run by the Setup script". A git hook installer is developer tooling, not CI; it can stay in the plugin
  but then `CLAUDE.md` and Setup must reach it via `$CONTROL_PLANE_PLUGINS/plugins/django-stack/scripts/...`. Better:
  make the **installed hook** call only repo-local files (`pre-commit run`, project `uv` env), and keep the installer
  in the plugin, so a clone without the plugin repo still commits correctly.
- Worktrees: plugin docs/hooks must not assume the plugin is inside the worktree. After the move, a worktree has no
  copy of the plugin, so any `.claude/ds/scripts/*.sh` wrapper that does `exec "$(git rev-parse --show-toplevel)/claude_plugins/..."`
  must instead resolve via `$CONTROL_PLANE_PLUGINS` and fail with a clear message when unset (see section 2,
  `claude.sh`).
- Ruff/pyproject: exemptions for `claude_plugins/sdd/scripts/*` leave FLS's `pyproject.toml` with the move; the
  plugin repo gets its own ruff config. Any FLS `pytest` testpaths/markers that collected `tests/` plugin tests also
  need removing, or FLS CI fails on missing imports.

## 4. Testing scripts that live in a plugin repo (uv + pytest, non-package repo)

- The target repo is a **collection of plugins, not a Python package**. Use a uv "virtual"/non-package project:
  `uv init --no-package` (no `[build-system]`, project not installed into the env), or write a `pyproject.toml`
  without `[build-system]`; uv then treats it as a project that only manages an environment.
  https://docs.astral.sh/uv/concepts/projects/init/ . Add `pytest` (and any script runtime deps) to a dependency
  group: `uv add --dev pytest` (writes `[dependency-groups] dev`), commit `uv.lock` and `.python-version`, run with
  `uv run pytest`. https://docs.astral.sh/uv/concepts/projects/dependencies/
- Pytest layout for scripts that are not importable packages: either add `pythonpath = ["plugins/sdd/scripts", ...]`
  under `[tool.pytest.ini_options]` (pytest >= 7), or have tests load scripts by path with `importlib`. Avoid
  per-plugin `conftest.py` that mutates `sys.path`. Use `testpaths = ["plugins"]` with tests colocated as
  `plugins/<name>/tests/` or one top-level `tests/<name>/`. Colocated keeps a plugin self-contained for later
  extraction; top-level keeps one config. Pytest docs on pythonpath and import modes:
  https://docs.pytest.org/en/stable/explanation/pythonpath.html ; use `--import-mode=importlib` for a tree of
  non-package test directories with duplicate basenames (25 test files, likely collisions such as `test_utils.py`).
- Tests must not rely on the product repo. Audit the ~25 moved tests for: imports of `freedom_ls`/Django, fixtures
  from FLS `conftest.py`, paths such as `claude_plugins/...` or `Path(__file__).parents[2]`, and FLS spec fixtures
  (`spec_dd/...`). Replace with `tmp_path` fixtures that build a throwaway git repo and spec tree. Tests that need
  Django models belong in FLS or must be dropped; plugin tests should need only the stdlib + declared deps.
- A repo-level `pyproject.toml` needs ruff and pytest config copied (line length, type-hint rules) from FLS so moved
  code keeps passing; remove `claude_plugins/` specifics from the copied config.
- Scripts that have dependencies: for single-file scripts use PEP 723 inline metadata and `uv run script.py`, so a
  script works with no project env (`# /// script` block). https://docs.astral.sh/uv/guides/scripts/ Suited to the
  `scripts/*.py` called by skills from an arbitrary project (their cwd is the product repo, not the plugin repo).
  Have skills invoke `uv run ${CLAUDE_PLUGIN_ROOT}/scripts/x.py` rather than rely on the product's venv.
- CI for the plugin repo: run `uv sync --locked`, `uv run pytest`, `uv run ruff check`, and `claude plugin validate`
  for marketplace and each plugin (only if the Claude CLI is available in CI; else a JSON-schema check of
  `plugin.json` / `marketplace.json`). Wire the same via pre-commit in the new repo. Plugins need
  no tests run inside product repos.
- Shell scripts: add `shellcheck` and `bats` only if there are already tests for them; otherwise keep to pytest
  with `subprocess` as the existing 25 tests presumably do.

## 5. Deprecating and merging plugins, and skill-name changes

### Merging `productivity` into `writing`

- Names are identifiers: `enabledPlugins`, `pluginConfigs` and `/plugin install` all use the plugin `name`, and
  skills are namespaced by it (`/productivity:unslop` vs `/writing:unslop`). A merge therefore **changes every
  invoked name** of the moved skills. Claude Code has no alias or deprecation state for plugins; the documented
  options are the marketplace `renames` map (`"productivity": "writing"` or `null`) and, optionally,
  `forceRemoveDeletedPlugins`. "Mark a plugin deprecated: there is no deprecation state; the option is to remove the
  entry, map its name to `null` in `renames`".
  https://code.claude.com/docs/en/plugins/host-marketplace.md (Rename or remove a plugin; Work around what a marketplace can't do)
- Practical for this setup: `productivity` was only ever loaded by `--plugin-dir` in `claude.sh` (FLS and
  First-Class-LMS). So the migration surface is: every `claude.sh`, every `Skill(productivity:...)` / `/productivity:...`
  reference in FLS and First-Class-LMS docs, skills and `.claude/` config, and `settings.json` `enabledPlugins` keys
  `productivity@inline`. Find them all with
  `grep -rn "productivity[:@]" --include=* .` before the move, and update in the same spec.
- Still add `"renames": {"productivity": "writing"}` (append-only history) to the marketplace if it was ever listed
  there, since it costs nothing and covers any machine that installed it. `claude plugin validate .` rejects
  broken rename chains.
- Reconciling duplicates (`unslop`, `writing-for-agents`, which differ): treat as a content merge with history.
  Preferred sequence so history survives:
  1. Graft `productivity` history under `plugins/productivity/` (as for the others).
  2. Merge **in a normal git commit** using `git mv` for non-conflicting skills into `plugins/writing/skills/`.
  3. For the two duplicated skills, decide a winner per skill (diff the two, keep the superset), and record in the
     commit message which one was kept and why. `git log --follow` on the winner then stays attached to whichever
     copy's history matches; the other copy's history remains reachable under the old path in the graft commit.
  4. Delete `plugins/productivity` and its marketplace entry in a separate commit, plus a `renames` entry.
  Do not squash steps 1 and 4, or the history of the deleted copy is hard to find.
- Skill names: a skill's `name` frontmatter (or directory name) is its command name. When folding in, keep names
  unique within `writing`; if two skills share a name with different content, rename the loser, not the winner, and
  leave a one-line redirect note in the old skill's description only if it is kept. Do not leave duplicate-name
  skills in two enabled plugins: both appear (`/writing:unslop`, `/productivity:unslop`) which is confusing but
  not fatal.
- Plugin docs that tell Claude to invoke a skill should reference the **final** namespaced name. After the merge,
  grep for `productivity:` in `sdd`, `ds`, `plugin-base`, `fls-dev`, `user-docs`, FLS `CLAUDE.md`, agents
  (`allowed-tools`/`skills:` frontmatter) and the First-Class-LMS equivalents. The `claude_plugins/` renames within
  FLS (`django-stack` is prefixed `ds` per the idea) need the same grep: note that `idea.md` writes `django-stack`
  (`ds`), so check what the manifest `name` is and which one skills actually use; a manifest `name` of `ds` with a
  directory `django-stack` is fine with `--plugin-dir` (the id comes from the manifest name), but the marketplace
  entry `name` and manifest `name` should match to avoid the `enabledPlugins` ambiguity noted in the loading docs.
- Dependencies on the merged plugin: any other plugin listing `productivity` in `dependencies` must be repointed to
  `writing`.

### Plugin moves and stale references (path to name)

- The rewrite from `claude_plugins/<name>/...` references to `${CLAUDE_PLUGIN_ROOT}/...` (within the same plugin)
  or `Skill(<plugin>:<skill>)` / plugin name (across plugins) is mechanical and testable:
  `grep -rl "claude_plugins/\(django-stack\|sdd\|productivity\|plugin-base\)"` from the idea gives the worklist; after
  the move the same grep, restricted to non-archived files (`spec_dd/3. done/` excluded per the idea), must return
  nothing. Add it as a one-off check in the plan, not as a permanent hook.
- Resources a skill reads (e.g. `resources/*.md`) are referenced as `${CLAUDE_PLUGIN_ROOT}/resources/x.md` in the
  skill body. A relative path (`../resources/x.md`) is resolved against the user's cwd, not the skill file, so it
  silently breaks in the product repo. Check every moved skill/command for relative paths.
- Anything FLS-specific that a generic plugin hard-codes (FLS names, `freedom_ls`, `spec_dd` layout assumptions)
  was already meant to live in `.claude/<plugin>/config.md` per `CLAUDE.md`. The move is the moment those leaks bite:
  grep the four plugins for `freedom_ls`, `fls`, `Freedom` and decide per hit (config.md or remove). This is
  in scope only as "stay generic" per the idea, not as a rewrite of plugin behaviour.

## 6. Risks and checklist items worth putting in the spec

1. History graft done from a fresh clone; FLS untouched until the cutover commit; rerun the filter right before
   merging so late FLS commits are included.
2. Cutover on `main` is one commit in FLS: delete the four `claude_plugins/<name>/` dirs, edit `claude.sh`, remove
   plugin tests and ruff exemptions, rewrite doc references, update `CLAUDE.md` plugin list and the
   `install_pre_commit_hook.sh` path. Order the work so control_plane_plugins is merged and pushed first, otherwise
   `main` references plugins that do not exist yet.
3. `claude.sh` fails loudly when `$CONTROL_PLANE_PLUGINS` is unset or a plugin directory is missing.
4. Un-rebased worktrees keep working with their own old copies and old `claude.sh`; once rebased, they must have the
   environment variable set. State this in the cutover notes, and in `finish_worktree`/rebase docs if they mention
   plugin paths.
5. `/fls-dev:update_concrete_projects` (and First-Class-LMS `claude.sh`) change from "copy or point at FLS
   `claude_plugins/`" to "point at `$CONTROL_PLANE_PLUGINS/plugins/<name>`". Test that command against the real
   First-Class-LMS checkout in `/home/sheena/workspace/first_class/First-Class-LMS.git/main` (listed as an
   additional working directory).
6. The `.claude/ds/scripts/*.sh` wrappers: either delete them (call plugin scripts by `${CLAUDE_PLUGIN_ROOT}` from
   skills) or make them resolve `$CONTROL_PLANE_PLUGINS` with a clear failure message.
7. `claude plugin validate` clean on the marketplace and each moved plugin; `claude --plugin-dir` smoke start from
   the FLS `main` worktree listing each of the four plugins under `/plugin`, with no "path escapes" or
   "dependency not installed" errors.
8. `uv run pytest` green in control_plane_plugins from a clean checkout with no FLS present.
9. Private repo: no secrets, no FLS credentials, and no FLS-only content copied in during the moved tests.

## Sources

- Plugin manifest reference: https://code.claude.com/docs/en/plugins-reference (redirects to /plugins/manifest-reference)
- Marketplace reference: https://code.claude.com/docs/en/plugins/marketplace-reference.md
- Host and maintain a marketplace (renames, versions, symlinks, private access): https://code.claude.com/docs/en/plugins/host-marketplace.md
- Plugin loading reference (version computing, name conflicts, in-place loading, path rules): https://code.claude.com/docs/en/plugins/loading.md
- Plugin dependencies (local `--plugin-dir` testing, version ranges, tags): https://code.claude.com/docs/en/plugins/dependencies.md
- git-filter-repo manual: https://raw.githubusercontent.com/newren/git-filter-repo/main/Documentation/git-filter-repo.txt
- git subtree / filter-branch / format-patch / am: https://git-scm.com/docs/git-subtree , https://git-scm.com/docs/git-filter-branch , https://git-scm.com/docs/git-format-patch , https://git-scm.com/docs/git-am
- uv non-package projects: https://docs.astral.sh/uv/concepts/projects/init/ ; uv dependencies: https://docs.astral.sh/uv/concepts/projects/dependencies/ ; uv scripts (PEP 723): https://docs.astral.sh/uv/guides/scripts/
- pytest import modes and pythonpath: https://docs.pytest.org/en/stable/explanation/pythonpath.html
- pre-commit local hooks: https://pre-commit.com/#repository-local-hooks

Caveats: the Claude Code docs, git-filter-repo manual and uv init page were fetched directly. The git subtree,
format-patch, pytest, pre-commit and the uv dependencies/scripts pages are cited from general knowledge and were
not fetched this session; their specifics (for example `--import-mode=importlib`, `pythonpath` ini key, PEP 723)
are standard but should be spot-checked when the plan is written. I did not inspect the contents of the four
plugins beyond a count of `claude_plugins/` or `CLAUDE_PLUGIN_ROOT` occurrences in `sdd` (142 occurrences in 38
files), so claims about specific wrappers, test fixtures and the `django-stack`/`ds` naming are things to verify,
not findings.

status: ok
