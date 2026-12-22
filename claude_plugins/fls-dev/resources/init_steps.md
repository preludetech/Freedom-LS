# fls-dev init: extra steps

`<plugins>` is the directory that holds `<plugin>`.

## 1. Point at the other plugins

Under `## Plugins` in `.claude/fls-dev/config.md`, a blank key takes the value below when that
directory exists. A non-blank key stays as it is.

- `sdd directory: <plugins>/sdd`
- `ds directory: <plugins>/django-stack`
- `xpkg directory: <plugins>/extracted-packages`

List each of `sdd directory` and `ds directory` still blank as an outstanding action: "set
`<key>` in `.claude/fls-dev/config.md` to where that plugin lives". `xpkg directory` may stay
blank.

`<ds>` below is the `ds directory` value.

## 2. Fill the sdd hooks

`fls-dev` supplies the FreedomLS values for the hook keys in `.claude/sdd/config.md`. Without that
file, list "run `/sdd:init`, then `/fls-dev:init` again" as an outstanding action and skip this
step.

A blank key takes the value below. An empty list takes the bullets below, in this order. A
non-blank key and a non-empty list stay exactly as they are.

`## Design Hooks`

- `Design check: <plugin>/commands/protected/design_check.md`

`## Plan Review Hooks`

- `Structure: <plugin>/resources/plan_review_structure.md`
- `FLS threats: <plugin>/resources/plan_review_fls_threats.md`

`## Review Hooks`

- `Test standard: <plugin>/skills/testing/SKILL.md`
- `Comment standard: <ds>/skills/code-comments/SKILL.md`

`## Documentation Hooks`, skill names that `/sdd:document` invokes with the `Skill` tool

- `App map: ds:app_map`
- `Upgrade notes: fls-dev:update_upgrade_notes`
- `Product docs: fls-dev:update_product_docs`
- `Course-author plugin: fls-dev:update_claude_plugin_fls_content`
- `User manual: user-docs:update_user_manual`

The `User manual` bullet is the one exception to the non-empty-list rule: append it when no bullet
there names `user-docs:update_user_manual`, whatever else the list holds, and whether or not
`/user-docs:init` has run. Step 3 tells the owner what to run.

`## QA Hooks`

- `QA command: sdd:do_qa`
- `Playwright MCP: mcp__plugin_ds_playwright__`
- `Screenshot directory: qa-screenshots`
- `Port finder: .claude/ds/scripts/find_available_port.sh`
- `Dev server start:` set to `uv run --directory <PROJECT_ROOT> python manage.py runserver <PORT>`
- `Dev server stop: .claude/ds/scripts/kill_runserver.sh <PORT>`
- `Branch badge: debug-branch-badge`
- `Diff scoping: <ds>/resources/qa_diff_scoping.md`
- `Data helper guide: <plugin>/resources/qa_data_helper.md`
- `Screenshot prep: if #djDebugToolbar is visible, click #djHideToolBarButton so the Django debug toolbar collapses to its tab`
- `Layout regions: {"header": "#interface-main > div:first-of-type", "content": "#interface-main > :not(div:first-of-type)", "sidebar": "dialog.side-panel-dialog"}`

`## QA Login` and `## QA Dev Data`, the dev defaults; `Content reset` has none and stays blank

- `Admin email: demodev@email.com`
- `Admin password: demodev@email.com  # pragma: allowlist secret`
- `Base URL: http://127.0.0.1:8000`
- `DB drop: .claude/fls-dev/scripts/dev_db_delete.sh`
- `DB create: .claude/fls-dev/scripts/dev_db_init.sh`
- `Migrate: uv run python manage.py migrate`

`## Testing Skills`

- `ds:testing`
- `fls-dev:testing`
- `ds:playwright-tests`
- `fls-dev:playwright-tests`

Done when each key and list above holds that value or the one it already had.

## 3. Fill the user-docs config

Without `.claude/user-docs/config.md`, list "run `/user-docs:init`, then `/fls-dev:init` again" as
an outstanding action and skip this step. Never read or write `.claude/user-docs/config.local.md`.

A blank key takes the value below. `Audiences` takes its bullets only when the list is empty. A
non-blank key stays as it is.

| Key | Value |
| --- | --- |
| `Manual directory` | `docs/user_manual` |
| `Base branch` | `main` |
| `Audiences` | `learner \| Learner \| People taking courses: finding their courses, working through content, tracking progress and messaging.`, `educator \| Educator \| Staff who run cohorts: following learners' progress, sending messages and managing registrations.`, `author \| Course author \| People who write and publish course content: quiz settings, presence rules and publishing or retiring content.`, `admin \| Administrator \| People who set up and look after the learning system: sites, users, content and settings.` (one bullet each, `-` then the three fields separated by ` | `) |
| `Flow map` | `.claude/user-docs/flows.md` |
| `Playwright MCP` | `mcp__plugin_ds_playwright__` |
| `Screenshot directory` | `qa-screenshots` |
| `Port finder` | `.claude/ds/scripts/find_available_port.sh` |
| `Dev server start` | `uv run --directory <PROJECT_ROOT> python manage.py runserver <PORT>` |
| `Dev server stop` | `.claude/ds/scripts/kill_runserver.sh <PORT>` |
| `Base URL` | `http://127.0.0.1:<PORT>` |
| `Screenshot prep` | the `Screenshot prep` sentence under `## QA Hooks` in `.claude/sdd/config.md`, then "; hide `#debug-branch-badge`" |
| `Document pages command` | `pdftoppm -png -r 110 <FILE> <DIR>/document-page` |
| `Image compressor` | `<plugins>/sdd/scripts/compress_screenshots.sh --max-kb <KB> <DIR>` |
| `Image size limit (KB)` | `1024` |
| `Data helper` | `sdd:qa-data-helper \| <plugin>/resources/qa_data_helper.md` |
| `Page sources guide` | `<plugin>/resources/user_manual_page_sources.md` |
| `Vocabulary` | `<plugin>/skills/domain-glossary/SKILL.md` |
| `Phone audiences` | `learner, educator` |
| `Role table audiences` | `educator` |
| `Permission sources guide` | `<plugin>/resources/user_manual_permission_sources.md` |
| `Commit command` | `git commit` |
| `Todo helper` | `<plugins>/sdd/commands/protected/update_todo.md` |
| `Hotfix command` | `<plugins>/sdd/commands/hotfix.md` |
| `Idea folder` | `<Spec root>/1_next` when `## Specs` in `.claude/sdd/config.md` sets a `Spec root`, else `spec_dd/1. next` |
| `Idea commit command` | `<plugins>/sdd/scripts/commit_paths.sh` when the row above fills `Idea folder` from a `Spec root` outside the project, else blank |
| `Idea standard` | `<plugins>/sdd/resources/idea_standard.md` |
| `Diagram skill` | `drawio:drawio-diagrams`, the skill of the `drawio` plugin from the control-plane marketplace. Its theme lives in `.claude/drawio/config.md` |
| `Baseline seed`, `After seed`, `Example organisation`, `Persona map` | Stay blank. A project fills the `## Project data` keys itself. |
| `Upstream name`, `Upstream path`, `Bug classification`, `Upstream flow map`, `Upstream manual` | A concrete project only, recognised by a `submodules/Freedom-LS` entry in `.gitmodules`: `FreedomLS`, `submodules/Freedom-LS`, `<plugin>/resources/user_manual_bug_classification.md`, `submodules/Freedom-LS/.claude/user-docs/flows.md`, `submodules/Freedom-LS/docs/user_manual`. Blank in FLS itself. |

Report the `User manual` Documentation Hooks bullet and the keys this step filled.

Done when every key above holds its value or the one it already had, or the outstanding action is
listed.

## 4. Set the database prefix

Each project on the shared dev database server names its databases
`db_<DB_PREFIX>_<branch>`. The project's dev settings module (`config/settings_dev.py` in FLS)
sets `DB_PREFIX = "<prefix>"`, and each wrapper in `.claude/fls-dev/scripts/` exports the
same value for the plugin scripts.

In each wrapper, replace `{{db_prefix}}` with the `DB_PREFIX` value from the
project's dev settings. A wrapper with no `{{db_prefix}}` stays as it is. When the dev settings
set no `DB_PREFIX`, leave the placeholder and list "set `DB_PREFIX` in the dev settings, then
`/fls-dev:init` again" as an outstanding action: the scripts refuse to run until it is set.

Done when no wrapper holds `{{db_prefix}}`, or the outstanding action is listed.
