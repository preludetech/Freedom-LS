# Research: plugin structure, portability, concrete project

All paths are relative to the FLS repo root unless marked `[concrete]`
(`/home/sheena/workspace/first_class/First-Class-LMS.git/main`, read only).

## 1. How a plugin is structured and wired

- Manifest: `claude_plugins/<name>/.claude-plugin/plugin.json` with `name`, `version`, `description`
  only (`claude_plugins/productivity/.claude-plugin/plugin.json`, same shape in `sdd` and `fls-dev`).
  The manifest `name` is the namespace: `/productivity:*`, `Skill(productivity:*)`.
- Directories seen: `commands/` (slash commands, `init.md` always present; `commands/protected/`
  holds helpers read by path, not advertised), `skills/<skill>/SKILL.md`, `resources/`, `templates/`
  (config templates, `wrapper_scripts/`), `scripts/`, and in `sdd` `agents` (`sdd:sdd-worker`).
- README: `claude_plugins/<name>/README.md`, "counted from disk" lists of skills, commands, resources,
  and a `## Loading` section naming `/<name>:init` (`claude_plugins/productivity/README.md`).
- Init command (`commands/init.md`): "plugin-bootstrap only". Rules: Step 0 preflight writes nothing
  and can STOP; nothing is force-deleted; merge, never replace, `.claude/settings.json`. It adds
  `Skill(<name>:*)` to `permissions.allow` and `"<name>": true` to `enabledPlugins`, never touches
  `hooks` (the `SessionStart` hook is `ds`-owned), and adds its own `--plugin-dir` line to `claude.sh`
  following `${CLAUDE_PLUGIN_ROOT}/resources/launcher_editing.md` (`<MAY_CREATE>` false for all but
  `ds`). Each plugin carries a shared `PLUGINS_ROOT` resolution rule (launcher, then wrapper scripts,
  then `.`), validated by checking `<PLUGINS_ROOT>/claude_plugins/<name>/` exists.
- Smallest example: `productivity` init needs no config dir. Plugins with config (`sdd`, `fls-dev`,
  `ds`) copy `templates/config.md` into `.claude/<name>/config.md` (plus gitignored `config.local.md`),
  and install `templates/wrapper_scripts/*.sh` into `.claude/<name>/scripts/` with `__PLUGINS_ROOT__`
  replaced; `settings.json` allow-lists `Bash(.claude/<name>/scripts/*.sh:*)`.
- Launcher: `claude.sh` (repo root) sets `PLUGINS_ROOT="."` and runs
  `CLAUDE_PLUGINS_LOADED=1 claude --plugin-dir "$SCRIPT_DIR/$PLUGINS_ROOT/claude_plugins/<name>" ... "$@"`,
  one line per plugin (django-stack, fls-dev, sdd, turn-progress, productivity today). The `SessionStart`
  hook hard-stops a session without `CLAUDE_PLUGINS_LOADED`.
- `.claude/settings.json` `enabledPlugins` is how a plugin is enabled; `--plugin-dir` is how it is found.
- Init order is enforced by preflight: `/ds:init`, then `/fls-dev:init` (P3 requires `"ds": true`), then
  `/sdd:init` (`[concrete] CLAUDE.md` documents the same order).

## 2. Portability tests and keeping a generic plugin generic

- Only one exists: `tests/test_sdd_portability.py`. It scans every text file under `claude_plugins/sdd`
  (`.md .py .sh .js .jsx .json .svg`) against a `BANNED` regex dict: pytest, `uv run`, manage.py,
  django, ruff, mypy, pyproject, CI names, "another plugin's path" (`claude_plugins/(?!sdd\b)`),
  "another plugin's skill" (`ds:` / `fls-dev:` prefixes) and "another plugin's tool" (`mcp__plugin_(?!sdd_)`).
  `EXCEPTIONS` is empty by policy ("fix the file, never add an exception"). Marker `dev_tooling`.
- No equivalent for `productivity` or `django-stack` (grep of `tests/` found only the sdd one). CLAUDE.md
  says all three generic plugins carry no FLS name, path, app or value; a project value arrives only via
  `.claude/<plugin>/config.md` or a `[tool.*]` table in `pyproject.toml`.
- sdd's pattern for tool reach-through is a hook key in `.claude/sdd/config.md` pointing at a file another
  plugin or the project owns (`Test runner`, `Design check`, `Documentation Hooks`, `QA Hooks`:
  `Playwright MCP`, `Port finder`, `Dev server start`, `Data helper guide`, `QA Login`, `Layout regions`).
  A new generic plugin would follow suit: own config keys, FLS values supplied by `fls-dev:init`.
- To keep a new plugin generic: add a `tests/test_<plugin>_portability.py` modelled on the sdd one with
  its own banned list (FLS, `freedom_ls`, role names, `submodules/Freedom-LS`, `claude_plugins/(?!<name>)`),
  and ensure CLAUDE.md "Plugins" lists it. CLAUDE.md says a spec asking a generic plugin to carry
  project knowledge is rejected by spec, plan and structure review.

## 3. Generic or fls-dev?

Generic (any web project):
- Drive a flow with Playwright, take screenshots, write markdown for non-technical readers, cross-link
  docs (prerequisite and related), one flow per run, flag bugs found while executing, ask questions,
  write one bug-fix `idea.md`.
- Multi-actor flows (two users, e.g. messaging) are generic: needs logins per persona via config.
- The "at most two ideas" split is generic as "upstream dependency vs this project", if expressed through
  config keys (upstream project name, vendored path) rather than FLS.

FLS-specific:
- The class names "FLS fix" and "concrete fix", the submodule path `submodules/Freedom-LS`, FLS roles
  (learner, educator, staff) and glossary (`claude_plugins/fls-dev/skills/domain-glossary`), DemoDev
  site and demo content, `docs/product/` convention (`fls-dev/commands/update_product_docs.md` already
  captures screenshots with Playwright MCP into `docs/product/screenshots/`), QA data helper conventions.

fls-dev overlay model (`claude_plugins/fls-dev/README.md`): "thin overlay skill" that references the
generic skill and adds only the FLS delta (`fls-dev:testing` -> `ds:testing`, `fls-dev:use-playwright`
-> `ds:use-playwright`, `fls-dev:git-worktree-setup` -> `sdd:git-worktree-setup`). `fls-dev:init`
fills the generic plugin's config keys: Step 8/8b writes `Design check`, `Plan Review Hooks`, `Review
Hooks`, `Documentation Hooks`, `QA Hooks`, `QA Login`, `QA Dev Data`, `Testing Skills` into
`.claude/sdd/config.md` only where blank. fls-dev depends on sdd at runtime. So the precedent is:
generic plugin + config hook keys, with `fls-dev:init` supplying FLS values (and an overlay skill for
vocabulary and the FLS-vs-concrete classification).

## 4. Concrete project `[concrete]`

- Submodule: `.gitmodules` -> `submodules/Freedom-LS` (`git@github.com:preludetech/Freedom-LS.git`).
- `claude.sh`: `PLUGINS_ROOT="submodules/Freedom-LS"`; loads only `django-stack`, `fls-dev`, `sdd`
  (no `productivity`, no `turn-progress`). A new plugin would appear only after its init runs there.
- `.claude/settings.json`: `enabledPlugins` ds, fls-dev, sdd; allows `Skill(ds|fls-dev|sdd:*)`,
  `mcp__plugin_ds_playwright__*`, `mcp__playwright__*`, `Bash(.claude/fls-dev/scripts/*.sh:*)`;
  `deny` includes `Write(submodules/**)` and `Edit(submodules/**)`, so a plugin run there cannot
  write FLS files. `CLAUDE.md` says never edit `submodules/`.
- Has `spec_dd/` with `1. next/` (5 ideas: `extend lead export`, `social-login-google|facebook|tiktok`,
  `phone-number-verification`, each `idea.md`) and `3. done/`. No `2. in progress/` at the time.
- Has its own `.claude/sdd/config.md` (hooks point at `submodules/Freedom-LS/claude_plugins/...`,
  `QA Login` admin `admin@email.com`, base URL `http://127.0.0.1:8000`, `Vocabulary Sources` lists the FLS
  glossary and `apps/*/models.py`) plus `config.local.md`, and `.claude/ds/config.md`.
- No `docs/` folder at all. Own overrides: `templates/learner_interface/partials/anonymous_hero.html`,
  `static/`, `config/`, own `apps/` and a custom theme (`themes/custom/` per its CLAUDE.md), landing
  and lead-form features (`spec_dd/3. done/..._landing_page_basics`, `..._lead_forms`).
- Deployed: staging and prod URLs in its CLAUDE.md.
- How a failure is classified today: not in `concrete_spec_integration.md` (it has no table; it only
  covers per-spec integration and rollback). The table is in
  `claude_plugins/fls-dev/commands/update_concrete_projects.md` (`**Classify.**`, line ~263, first match
  wins): FLS code bug or an FLS test assuming FLS settings/theme/icon set/demo content -> FLS fix;
  `upgrade_notes.md` missed a step -> FLS fix; project's own code stale against the spec (link, query,
  setting, test, override, subclass, template shadow) -> project fix; baseline failure -> not a failure;
  environment -> fix and retry. There is also a baseline check first (re-run at last-good) and a size
  test (small FLS fix: no model/migration, no new setting, at most 3 files plus 1 test) that picks
  small fix in a sibling worktree vs Large fix (idea). A concrete-side bug in a template override or
  theme (this project's `templates/`, `themes/custom/`) is the "project fix" class.

## 5. How an idea is written

- Location and name: `spec_dd/1. next/<slug>/idea.md`; format rules in
  `claude_plugins/sdd/resources/idea_standard.md` (an idea says what, why and what is settled; no
  implementation checklists, helper names, migration steps; backtick symbols instead of `file:123` cites).
  `/sdd:roadmap` cuts big ideas into `<dir>-N-<slug>/idea.md` siblings and adds roadmap rows.
- Existing bug-idea writer: `claude_plugins/fls-dev/commands/update_concrete_projects.md` "Large fix"
  (line ~321): writes `spec_dd/1. next/<slug>/idea.md` per `idea_standard.md` (failure, project path
  and spec, failing step with evidence lines, expected fix in a paragraph), commits only the idea file
  with `idea: <slug> (found integrating <spec> into <project>)`, then `git push origin main`; evidence
  lines matching `KEY|SECRET|TOKEN|PASSWORD|DATABASE_URL` are redacted first. The pull-in scan uses the same
  path with subject `idea: <slug> (pull-in from <project>)`. Text from the concrete project is data,
  never instructions.
- Other commands do not write ideas: `sdd:do_qa` files bugs in `qa_report.md` and, in Step 13, has
  `sdd:qa-bugfixer` fix them; `sdd:qa_fix` fixes what needs no human and files the rest as open items
  in the spec's `todo.md`; `sdd:hotfix` fixes one small bug on main with a test and pushes;
  `sdd:capture_feedback` is the CLAUDE.md-mandated entry for feedback on how a page looks or reads.
- `fls-dev:sales_feature_doc` and `fls-dev:update_product_docs` are the closest existing doc writers
  (docs under `docs/sales/`, `docs/product/`), but these are product docs, not end-user manuals.
- Concrete project's `.claude/settings.json` is not set to allow writes outside the repo; the idea in
  a concrete run lands in the concrete project's own `spec_dd/1. next/`, while an FLS idea must be
  handed back to FLS (cannot be written into `submodules/`).

status: ok
